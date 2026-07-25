"""ai_service — Flow C (visual verification) and Flow D (dispute negotiation).

Supports either Anthropic Claude or OpenAI GPT-4o Vision behind one interface,
selected via settings.AI_PROVIDER, since both accept image+text multimodal
input and can be instructed to return strict JSON. Results are cached in
Redis for AI_CACHE_TTL_SECONDS (30 days) keyed by a hash of the inputs, so a
buyer refreshing the AI Result screen doesn't re-trigger a paid model call.
"""

import hashlib
import json
import logging
from typing import List, Optional

import anthropic
import openai
from fastapi import HTTPException, status

from app.core.config import settings
from app.core.redis_client import redis_client
from app.schemas.verification import AIAnalysisResult

logger = logging.getLogger("verifyescrow.ai")

VERIFICATION_SYSTEM_PROMPT = (
    "You are a product-delivery verification inspector for an escrow marketplace. "
    "Analyze the uploaded delivered photo against the seller's listing photos and "
    "description. Return ONLY a JSON object with keys: "
    "match_percentage (integer 0-100), discrepancy_notes (array of short strings), "
    "recommendation (one of: release_funds, partial_refund_percentage, hold_for_double_check), "
    "and partial_refund_percentage (integer 0-100, or null if recommendation is not "
    "partial_refund_percentage). Do not include any text outside the JSON object."
)

NEGOTIATION_SYSTEM_PROMPT = (
    "You are a neutral dispute-settlement assistant for an escrow marketplace. Given the "
    "buyer's written complaint and the AI visual-discrepancy report from delivery verification, "
    "propose a fair settlement. Return ONLY a JSON object with keys: "
    "suggested_partial_refund (integer 0-100 or null), return_required (boolean), "
    "replacement_offered (boolean), and summary (one short sentence explaining the proposal). "
    "Do not include any text outside the JSON object."
)


def _cache_key(prefix: str, *parts: str) -> str:
    digest = hashlib.sha256("|".join(parts).encode()).hexdigest()
    return f"ai_cache:{prefix}:{digest}"


def _extract_json(text: str) -> dict:
    start, end = text.find("{"), text.rfind("}")
    if start == -1 or end == -1:
        raise ValueError("AI response did not contain a JSON object")
    return json.loads(text[start : end + 1])


def _call_anthropic_vision(system_prompt: str, user_text: str, image_urls: List[str]) -> dict:
    client = anthropic.Anthropic(api_key=settings.ANTHROPIC_API_KEY)
    content = [{"type": "text", "text": user_text}]
    for url in image_urls:
        content.append({"type": "image", "source": {"type": "url", "url": url}})

    response = client.messages.create(
        model="claude-3-5-sonnet-latest",
        max_tokens=1024,
        system=system_prompt,
        messages=[{"role": "user", "content": content}],
    )
    text = "".join(block.text for block in response.content if block.type == "text")
    return _extract_json(text)


def _call_openai_vision(system_prompt: str, user_text: str, image_urls: List[str]) -> dict:
    client = openai.OpenAI(api_key=settings.OPENAI_API_KEY)
    content = [{"type": "text", "text": user_text}]
    for url in image_urls:
        content.append({"type": "image_url", "image_url": {"url": url}})

    response = client.chat.completions.create(
        model="gpt-4o",
        response_format={"type": "json_object"},
        messages=[
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": content},
        ],
    )
    return _extract_json(response.choices[0].message.content)


def _call_vision_model(system_prompt: str, user_text: str, image_urls: List[str]) -> dict:
    try:
        if settings.AI_PROVIDER == "openai":
            return _call_openai_vision(system_prompt, user_text, image_urls)
        return _call_anthropic_vision(system_prompt, user_text, image_urls)
    except Exception as exc:  # provider SDK errors, JSON parse errors, etc.
        logger.exception("AI vision call failed")
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY, detail=f"AI verification provider error: {exc}"
        )


def analyze_delivery_photo(
    delivered_image_url: str,
    listing_images: List[str],
    product_title: str,
    product_description: str,
) -> AIAnalysisResult:
    """Flow C step 1-2."""

    cache_key = _cache_key(
        "verify", delivered_image_url, product_title, product_description, ",".join(listing_images)
    )
    cached = redis_client.get(cache_key)
    if cached:
        return AIAnalysisResult(**json.loads(cached))

    user_text = (
        f"Product title: {product_title}\n"
        f"Product description: {product_description}\n"
        f"The first image below is the photo the BUYER just took after unboxing. "
        f"The remaining images are the SELLER's original listing photos. Compare them."
    )
    raw = _call_vision_model(
        VERIFICATION_SYSTEM_PROMPT, user_text, [delivered_image_url, *listing_images]
    )

    try:
        result = AIAnalysisResult(**raw)
    except Exception as exc:
        logger.error("AI verification response failed schema validation: %s raw=%s", exc, raw)
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY, detail="AI verification returned an unparseable result"
        )

    redis_client.set(cache_key, result.model_dump_json(), ex=settings.AI_CACHE_TTL_SECONDS)
    return result


def propose_dispute_solution(
    complaint_description: str,
    discrepancy_notes: List[str],
    match_percentage: Optional[int],
) -> dict:
    """Flow D. Secondary AI call proposing a settlement given the buyer's
    complaint plus the visual-discrepancy report already on file."""

    user_text = (
        f"Buyer complaint: {complaint_description}\n"
        f"AI visual discrepancy report (match_percentage={match_percentage}): "
        f"{json.dumps(discrepancy_notes)}\n"
        "Propose a settlement from: Full Refund, Partial Refund of X%, Return for Replacement."
    )
    raw = _call_vision_model(NEGOTIATION_SYSTEM_PROMPT, user_text, [])
    return raw
