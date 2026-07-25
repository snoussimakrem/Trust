"""storage_service — image uploads for listings and unboxing verification.

Backs onto S3 when AWS credentials are configured, falling back to
Cloudinary if CLOUDINARY_URL is set instead — selected once at import time
so route handlers don't need to know which provider is active.
"""

import logging
import uuid
from typing import BinaryIO

from fastapi import HTTPException, UploadFile, status

from app.core.config import settings

logger = logging.getLogger("verifyescrow.storage")

ALLOWED_CONTENT_TYPES = {"image/jpeg", "image/png", "image/webp", "image/heic"}
MAX_UPLOAD_BYTES = 15 * 1024 * 1024  # 15 MB


def _validate(file: UploadFile, content: bytes) -> None:
    if file.content_type not in ALLOWED_CONTENT_TYPES:
        raise HTTPException(
            status_code=status.HTTP_415_UNSUPPORTED_MEDIA_TYPE,
            detail=f"Unsupported image type: {file.content_type}",
        )
    if len(content) > MAX_UPLOAD_BYTES:
        raise HTTPException(status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE, detail="Image exceeds 15MB limit")


def _upload_to_s3(key: str, content: bytes, content_type: str) -> str:
    import boto3

    s3 = boto3.client(
        "s3",
        aws_access_key_id=settings.AWS_ACCESS_KEY_ID,
        aws_secret_access_key=settings.AWS_SECRET_ACCESS_KEY,
        region_name=settings.AWS_REGION,
    )
    s3.put_object(Bucket=settings.AWS_S3_BUCKET, Key=key, Body=content, ContentType=content_type)
    return f"https://{settings.AWS_S3_BUCKET}.s3.{settings.AWS_REGION}.amazonaws.com/{key}"


def _upload_to_cloudinary(key: str, content: bytes) -> str:
    import cloudinary.uploader

    result = cloudinary.uploader.upload(content, public_id=key, resource_type="image")
    return result["secure_url"]


async def upload_image(file: UploadFile, folder: str) -> str:
    content = await file.read()
    _validate(file, content)

    ext = (file.filename or "upload.jpg").rsplit(".", 1)[-1].lower()
    key = f"{folder}/{uuid.uuid4()}.{ext}"

    try:
        if settings.CLOUDINARY_URL:
            return _upload_to_cloudinary(key, content)
        return _upload_to_s3(key, content, file.content_type)
    except Exception as exc:
        logger.exception("Image upload failed")
        raise HTTPException(status_code=status.HTTP_502_BAD_GATEWAY, detail=f"Upload failed: {exc}")
