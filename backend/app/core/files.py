import os
import re
import uuid
from pathlib import Path
from typing import Tuple

from fastapi import HTTPException, UploadFile, status

from app.core.config import get_settings

settings = get_settings()

ALLOWED_EXTENSIONS = {
    ".pdf": "application/pdf",
    ".jpg": "image/jpeg",
    ".jpeg": "image/jpeg",
    ".png": "image/png",
    ".webp": "image/webp",
    ".csv": "text/csv",
    ".xlsx": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
}

ALLOWED_MIME_BY_EXT = {
    ".pdf": {"application/pdf"},
    ".jpg": {"image/jpeg"},
    ".jpeg": {"image/jpeg"},
    ".png": {"image/png"},
    ".webp": {"image/webp"},
    ".csv": {"text/csv", "application/csv", "text/plain", "application/vnd.ms-excel"},
    ".xlsx": {
        "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        "application/octet-stream",
    },
}


def _check_magic_bytes(ext: str, data: bytes) -> bool:
    if not data:
        return False
    if ext == ".pdf":
        return data.startswith(b"%PDF-")
    if ext in {".jpg", ".jpeg"}:
        return data.startswith(b"\xff\xd8\xff")
    if ext == ".png":
        return data.startswith(b"\x89PNG\r\n\x1a\n")
    if ext == ".webp":
        return len(data) >= 12 and data[:4] == b"RIFF" and data[8:12] == b"WEBP"
    if ext == ".xlsx":
        return data.startswith(b"PK\x03\x04")
    if ext == ".csv":
        try:
            data[:2048].decode("utf-8")
            return True
        except UnicodeDecodeError:
            return False
    return False


def sanitize_filename(name: str) -> str:
    base = os.path.basename(name or "file")
    cleaned = re.sub(r"[^A-Za-z0-9._-]", "_", base)
    return cleaned[:120] or "upload"


async def save_private_upload(
    file: UploadFile,
    *,
    allowed_exts: set[str] | None = None,
) -> Tuple[str, str, str, int, str]:
    """
    Validates extension, MIME type, magic bytes, and size, then stores in private UPLOAD_DIR.
    Returns: (file_uuid, original_name, content_type, size_bytes, stored_rel_path)
    """
    original_name = sanitize_filename(file.filename or "upload")
    ext = Path(original_name).suffix.lower()

    permitted = allowed_exts or set(ALLOWED_EXTENSIONS.keys())
    if ext not in ALLOWED_EXTENSIONS or ext not in permitted:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Unsupported file extension '{ext}'. Allowed: {', '.join(sorted(permitted))}",
        )

    content_type = (file.content_type or "").lower().split(";")[0].strip()
    if content_type and content_type not in ALLOWED_MIME_BY_EXT[ext]:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"MIME type '{content_type}' does not match file extension '{ext}'.",
        )

    max_bytes = settings.MAX_UPLOAD_SIZE_MB * 1024 * 1024
    raw = await file.read(max_bytes + 1)
    if len(raw) == 0:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Uploaded file is empty.",
        )
    if len(raw) > max_bytes:
        raise HTTPException(
            status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
            detail=f"File exceeds maximum size limit of {settings.MAX_UPLOAD_SIZE_MB} MB.",
        )

    if not _check_magic_bytes(ext, raw):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="File content signature does not match declared file format.",
        )

    file_uuid = str(uuid.uuid4())
    stored_name = f"{file_uuid}{ext}"
    dest_dir = settings.upload_path
    dest_path = (dest_dir / stored_name).resolve()
    # Guard against path traversal
    if dest_dir not in dest_path.parents:
        raise HTTPException(status_code=400, detail="Invalid upload path.")

    dest_path.write_bytes(raw)
    canonical_mime = ALLOWED_EXTENSIONS[ext]
    return file_uuid, original_name, canonical_mime, len(raw), stored_name
