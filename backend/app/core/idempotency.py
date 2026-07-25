import hashlib
import json
from typing import Optional

from fastapi import Header, HTTPException, status

from app.core.redis_client import redis_client

IDEMPOTENCY_TTL_SECONDS = 60 * 60 * 24  # 24h retention for replayed responses


def get_idempotency_key(
    idempotency_key: Optional[str] = Header(default=None, alias="Idempotency-Key")
) -> Optional[str]:
    return idempotency_key


class IdempotencyGuard:
    """Prevents double-processing of financially/physically sensitive requests
    (payment capture, QR handoff scans) when a client retries after a timeout
    without knowing whether the first attempt succeeded.

    First call with a given key reserves it and lets the request proceed.
    A concurrent/duplicate call with the same key is rejected immediately.
    Once the original request finishes, its response is cached so retries
    get the same result back instead of re-running the side effect.
    """

    def __init__(self, scope: str):
        self.scope = scope

    def _lock_key(self, key: str) -> str:
        return f"idempotency:lock:{self.scope}:{key}"

    def _result_key(self, key: str) -> str:
        return f"idempotency:result:{self.scope}:{key}"

    def reserve(self, key: str) -> Optional[dict]:
        """Returns cached response dict if this key was already completed.
        Raises 409 if the key is currently in-flight. Otherwise reserves the lock."""
        cached = redis_client.get(self._result_key(key))
        if cached:
            return json.loads(cached)

        acquired = redis_client.set(self._lock_key(key), "1", nx=True, ex=120)
        if not acquired:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="A request with this Idempotency-Key is already being processed",
            )
        return None

    def store_result(self, key: str, response: dict) -> None:
        redis_client.set(
            self._result_key(key), json.dumps(response, default=str), ex=IDEMPOTENCY_TTL_SECONDS
        )
        redis_client.delete(self._lock_key(key))

    def release(self, key: str) -> None:
        """Release the lock without caching a result (e.g. on failure) so retries can proceed."""
        redis_client.delete(self._lock_key(key))


def hash_request_body(body: dict) -> str:
    return hashlib.sha256(json.dumps(body, sort_keys=True, default=str).encode()).hexdigest()
