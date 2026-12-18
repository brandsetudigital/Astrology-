"""Private file upload validation and storage abstraction (S3/MinIO + local fallback)."""

import hashlib
import re
import uuid
from io import BytesIO
from pathlib import Path

from PIL import Image, UnidentifiedImageError

from app.core.config import settings
from app.core.exceptions import ValidationError

ALLOWED_IMAGE_TYPES: dict[str, str] = {
    "image/jpeg": ".jpg",
    "image/png": ".png",
    "image/webp": ".webp",
}

ALLOWED_DOCUMENT_TYPES: dict[str, str] = {
    **ALLOWED_IMAGE_TYPES,
    "application/pdf": ".pdf",
}

_SAFE_FILENAME_RE = re.compile(r"[^a-zA-Z0-9._-]+")


def sanitize_filename(filename: str) -> str:
    """Sanitize a user-supplied filename to prevent path traversal."""
    base = Path(filename or "upload").name
    cleaned = _SAFE_FILENAME_RE.sub("_", base).strip("._")
    return cleaned or "upload"


def validate_upload_content(
    content: bytes,
    declared_content_type: str,
    *,
    image_only: bool = False,
) -> tuple[str, int | None, int | None, str]:
    """Validate file size, magic bytes/content format, and extract image dimensions."""
    if not content:
        raise ValidationError(detail="Uploaded file is empty", error_code="EMPTY_FILE")

    if len(content) > settings.max_upload_size_bytes:
        raise ValidationError(
            detail=f"File size exceeds maximum allowed {settings.MAX_UPLOAD_SIZE_MB} MB limit",
            error_code="FILE_TOO_LARGE",
        )

    allowed_map = ALLOWED_IMAGE_TYPES if image_only else ALLOWED_DOCUMENT_TYPES
    normalized_type = (declared_content_type or "").lower().split(";")[0].strip()

    if normalized_type not in allowed_map:
        raise ValidationError(
            detail=f"Unsupported file content type: {normalized_type or 'unknown'}",
            error_code="UNSUPPORTED_MEDIA_TYPE",
            details={"allowed_types": sorted(allowed_map.keys())},
        )

    checksum = hashlib.sha256(content).hexdigest()
    width: int | None = None
    height: int | None = None

    if normalized_type == "application/pdf":
        if not content.startswith(b"%PDF-"):
            raise ValidationError(
                detail="File content does not match PDF signature",
                error_code="INVALID_FILE_CONTENT",
            )
        return normalized_type, width, height, checksum

    try:
        with Image.open(BytesIO(content)) as img:
            img.verify()
        with Image.open(BytesIO(content)) as img:
            width, height = img.size
            detected_format = (img.format or "").upper()
    except (UnidentifiedImageError, OSError) as exc:
        raise ValidationError(
            detail="Corrupted or invalid image file",
            error_code="INVALID_IMAGE",
        ) from exc

    expected_formats = {
        "image/jpeg": {"JPEG", "JPG"},
        "image/png": {"PNG"},
        "image/webp": {"WEBP"},
    }
    if detected_format not in expected_formats.get(normalized_type, set()):
        raise ValidationError(
            detail="Image binary format does not match declared Content-Type",
            error_code="INVALID_FILE_CONTENT",
        )

    if width < 64 or height < 64:
        raise ValidationError(
            detail="Image resolution is too low (minimum 64x64 pixels required)",
            error_code="LOW_IMAGE_QUALITY",
        )

    return normalized_type, width, height, checksum


class PrivateFileStorage:
    """Private object storage client writing locally with S3/MinIO key structure."""

    def __init__(self, base_dir: Path | None = None) -> None:
        self.base_dir = (base_dir or settings.upload_path).resolve()

    def build_storage_key(self, customer_id: uuid.UUID, filename: str) -> str:
        safe_name = sanitize_filename(filename)
        return f"customers/{customer_id}/{uuid.uuid4().hex}_{safe_name}"

    def save_bytes(self, storage_key: str, content: bytes) -> Path:
        target = (self.base_dir / storage_key).resolve()
        if not str(target).startswith(str(self.base_dir)):
            raise ValidationError(
                detail="Invalid storage key path", error_code="INVALID_STORAGE_KEY"
            )
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(content)
        return target

    def read_bytes(self, storage_key: str) -> bytes:
        target = (self.base_dir / storage_key).resolve()
        if not str(target).startswith(str(self.base_dir)) or not target.exists():
            raise FileNotFoundError(storage_key)
        return target.read_bytes()
