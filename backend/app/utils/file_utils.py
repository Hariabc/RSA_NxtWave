"""Upload validation, temporary file lifecycle, and safe filename helpers."""

import os
import re
import tempfile
from pathlib import Path
from fastapi import HTTPException, UploadFile, status


SUPPORTED_AUDIO_EXTENSIONS = {
    ".aac",
    ".mp3",
    ".wav",
    ".m4a",
    ".webm",
    ".ogg",
    ".oga",
    ".mp4",
    ".mpeg",
    ".mpga",
    ".flac",
}

BLOCKED_MIME_PREFIXES = ("text/", "image/")
BLOCKED_MIME_TYPES = {
    "application/pdf",
    "application/json",
    "application/zip",
    "application/javascript",
    "application/x-msdownload",
}


def validate_audio_metadata(upload: UploadFile) -> str:
    """Validate audio file extension and MIME type, returning the normalized suffix."""
    filename = (upload.filename or "").strip()
    if not filename:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Audio filename is missing. Please select a valid audio recording.",
        )

    suffix = Path(filename).suffix.lower()
    if suffix not in SUPPORTED_AUDIO_EXTENSIONS:
        allowed = ", ".join(sorted(ext.lstrip(".").upper() for ext in SUPPORTED_AUDIO_EXTENSIONS))
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Unsupported audio format '{suffix or 'unknown'}'. Supported formats: {allowed}.",
        )

    content_type = (upload.content_type or "").split(";")[0].strip().lower()
    if content_type:
        if content_type.startswith(BLOCKED_MIME_PREFIXES) or content_type in BLOCKED_MIME_TYPES:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Invalid file content type '{content_type}'. Please upload an audio recording.",
            )

    return suffix


async def save_upload_to_temp(upload: UploadFile, max_bytes: int) -> Path:
    """Stream an uploaded audio file to a temporary path while enforcing size limits."""
    suffix = validate_audio_metadata(upload)
    fd, raw_path = tempfile.mkstemp(prefix="rsa_audio_", suffix=suffix)
    temp_path = Path(raw_path)
    total_bytes = 0
    chunk_size = 1024 * 1024  # 1 MB chunks

    try:
        with os.fdopen(fd, "wb") as tmp_file:
            while True:
                chunk = await upload.read(chunk_size)
                if not chunk:
                    break
                total_bytes += len(chunk)
                if total_bytes > max_bytes:
                    max_mb = max_bytes // (1024 * 1024)
                    raise HTTPException(
                        status_code=status.HTTP_413_CONTENT_TOO_LARGE,
                        detail=f"Audio file exceeds the {max_mb} MB upload limit.",
                    )
                tmp_file.write(chunk)

        if total_bytes == 0:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Uploaded audio file is empty.",
            )

        return temp_path
    except Exception:
        cleanup_temp_file(temp_path)
        raise


def cleanup_temp_file(path: Path | None) -> None:
    """Remove temporary audio file immediately and silently ignore missing files."""
    if path is None:
        return
    try:
        if path.exists():
            path.unlink()
    except OSError:
        pass


def sanitize_filename_part(value: str, fallback: str = "Report") -> str:
    """Sanitize a string for safe inclusion in a downloadable filename."""
    cleaned = re.sub(r"[^\w\s-]", "", value.strip())
    cleaned = re.sub(r"[\s]+", "_", cleaned)
    cleaned = cleaned.strip("_-")
    return cleaned or fallback
