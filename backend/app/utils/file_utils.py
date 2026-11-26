"""Upload validation, temporary file lifecycle, AAC conversion, and safe filename helpers."""

import os
from pathlib import Path
import re
import shutil
import subprocess
import tempfile
from fastapi import HTTPException, UploadFile, status
import imageio_ffmpeg


SUPPORTED_AUDIO_EXTENSIONS = {
    ".aac",
    ".mp3",
    ".wav",
    ".m4a",
    ".webm",
    ".ogg",
    ".oga",
    ".opus",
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


def _get_ffmpeg_executable() -> str:
    try:
        exe = imageio_ffmpeg.get_ffmpeg_exe()
        if exe and Path(exe).exists():
            return exe
    except Exception:
        pass
    system_ffmpeg = shutil.which("ffmpeg")
    if system_ffmpeg:
        return system_ffmpeg
    raise HTTPException(
        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        detail="Audio converter is unavailable on the backend for .aac files.",
    )


def prepare_audio_for_transcription(audio_path: Path) -> tuple[Path, Path | None]:
    """Convert .aac files to .m4a container accepted by Groq/OpenAI Whisper."""
    if audio_path.suffix.lower() != ".aac":
        return audio_path, None

    ffmpeg_exe = _get_ffmpeg_executable()
    fd, raw_m4a = tempfile.mkstemp(prefix="rsa_audio_conv_", suffix=".m4a")
    os.close(fd)
    m4a_path = Path(raw_m4a)

    try:
        # Try lossless stream remux first; fall back to AAC re-encode if needed.
        copy_cmd = [
            ffmpeg_exe,
            "-y",
            "-v",
            "error",
            "-i",
            str(audio_path),
            "-vn",
            "-c:a",
            "copy",
            str(m4a_path),
        ]
        result = subprocess.run(copy_cmd, capture_output=True, text=True, timeout=60)
        if result.returncode != 0 or not m4a_path.exists() or m4a_path.stat().st_size == 0:
            encode_cmd = [
                ffmpeg_exe,
                "-y",
                "-v",
                "error",
                "-i",
                str(audio_path),
                "-vn",
                "-c:a",
                "aac",
                "-b:a",
                "128k",
                str(m4a_path),
            ]
            result = subprocess.run(encode_cmd, capture_output=True, text=True, timeout=120)

        if result.returncode != 0 or not m4a_path.exists() or m4a_path.stat().st_size == 0:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Could not process the uploaded .aac audio file. Please verify it is a valid AAC recording.",
            )

        return m4a_path, m4a_path
    except HTTPException:
        cleanup_temp_file(m4a_path)
        raise
    except Exception as exc:
        cleanup_temp_file(m4a_path)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to prepare the .aac audio recording for transcription.",
        ) from exc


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
