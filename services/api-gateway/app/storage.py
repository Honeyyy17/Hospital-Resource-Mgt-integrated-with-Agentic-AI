"""MinIO S3-compatible PDF storage with local filesystem fallback."""

from io import BytesIO
import logging
from pathlib import Path

from app.config import settings

logger = logging.getLogger("mediflow.storage")


def store_pdf(object_name: str, data: bytes) -> str:
    """Store PDF bytes in MinIO if configured, else in local_pdf_dir. Returns storage URI."""
    if settings.minio_endpoint and settings.minio_access_key and settings.minio_secret_key:
        try:
            from minio import Minio

            client = Minio(
                settings.minio_endpoint,
                access_key=settings.minio_access_key,
                secret_key=settings.minio_secret_key,
                secure=settings.minio_secure,
            )
            if not client.bucket_exists(settings.minio_bucket):
                client.make_bucket(settings.minio_bucket)
            client.put_object(
                settings.minio_bucket,
                object_name,
                BytesIO(data),
                length=len(data),
                content_type="application/pdf",
            )
            return f"minio://{settings.minio_bucket}/{object_name}"
        except Exception as exc:
            logger.warning("MinIO upload failed (%s); falling back to local storage.", exc)

    target_dir = Path(settings.local_pdf_dir)
    target_dir.mkdir(parents=True, exist_ok=True)
    target_path = target_dir / object_name
    target_path.parent.mkdir(parents=True, exist_ok=True)
    target_path.write_bytes(data)
    return f"file://{target_path.resolve()}"
