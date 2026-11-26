"""Tests for Pydantic report schemas and file upload helpers."""

import io
import pytest
from fastapi import HTTPException, UploadFile
from starlette.datastructures import Headers

from app.schemas import RSAReport, StudentInformation, TechnicalQuestionAssessment
from app.utils.file_utils import sanitize_filename_part, save_upload_to_temp, cleanup_temp_file


def test_rsa_report_defaults_and_rating_normalization():
    report = RSAReport(
        student_info=StudentInformation(
            student_name="  Sohil  ",
            company="  Brainwave World  ",
            role="",
            interview_rounds=None,
            final_status="Awaiting Update",
            status_summary="",
        ),
        overall_rating="4",
    )
    assert report.student_info.student_name == "Sohil"
    assert report.student_info.company == "Brainwave World"
    assert report.student_info.role == "Not specified"
    assert report.student_info.interview_rounds == "Not specified"
    assert report.student_info.final_status == "Awaiting Update"
    assert report.overall_rating == "4.0/5"

    unrated = RSAReport(
        student_info=StudentInformation(student_name="Sohil", company="Brainwave World"),
        overall_rating="N/A",
    )
    assert unrated.overall_rating == "Not rated"

    q = TechnicalQuestionAssessment(question="Explain Context API.", rating="4.5")
    assert q.rating == "4.5/5"
    q_unassessed = TechnicalQuestionAssessment(question="Explain Redux.", rating="N/A")
    assert q_unassessed.rating == "Not Independently Assessed"


def test_sanitize_filename_part():
    assert sanitize_filename_part("Brainwave World!") == "Brainwave_World"
    assert sanitize_filename_part("../etc/passwd") == "etcpasswd"
    assert sanitize_filename_part("   ") == "Report"


@pytest.mark.anyio
async def test_save_upload_rejects_unsupported_extension():
    upload = UploadFile(
        file=io.BytesIO(b"hello"),
        filename="notes.txt",
        headers=Headers({"content-type": "text/plain"}),
    )
    with pytest.raises(HTTPException) as exc:
        await save_upload_to_temp(upload, max_bytes=1024 * 1024)
    assert exc.value.status_code == 400


@pytest.mark.anyio
async def test_save_upload_rejects_oversized_file_and_cleans_up():
    upload = UploadFile(
        file=io.BytesIO(b"x" * 2048),
        filename="interview.mp3",
        headers=Headers({"content-type": "audio/mpeg"}),
    )
    with pytest.raises(HTTPException) as exc:
        await save_upload_to_temp(upload, max_bytes=1024)
    assert exc.value.status_code == 413


@pytest.mark.anyio
async def test_save_upload_succeeds_and_cleans_up():
    upload = UploadFile(
        file=io.BytesIO(b"ID3fake-audio-data"),
        filename="feedback.m4a",
        headers=Headers({"content-type": "audio/mp4"}),
    )
    temp_path = await save_upload_to_temp(upload, max_bytes=1024 * 1024)
    assert temp_path.exists()
    assert temp_path.suffix == ".m4a"
    cleanup_temp_file(temp_path)
    assert not temp_path.exists()


@pytest.mark.anyio
async def test_save_upload_accepts_aac_and_cleans_up():
    upload = UploadFile(
        file=io.BytesIO(b"\xff\xf1\x50\x80\x02\x1f\xfcfake-aac-data"),
        filename="feedback.aac",
        headers=Headers({"content-type": "audio/aac"}),
    )
    temp_path = await save_upload_to_temp(upload, max_bytes=1024 * 1024)
    assert temp_path.exists()
    assert temp_path.suffix == ".aac"
    cleanup_temp_file(temp_path)
    assert not temp_path.exists()


def test_prepare_audio_converts_real_aac_to_m4a_and_cleans_up(tmp_path):
    import subprocess
    import imageio_ffmpeg
    from app.utils.file_utils import prepare_audio_for_transcription

    aac_file = tmp_path / "sample.aac"
    ffmpeg_exe = imageio_ffmpeg.get_ffmpeg_exe()
    subprocess.run(
        [ffmpeg_exe, "-y", "-f", "lavfi", "-i", "anullsrc=r=16000:cl=mono", "-t", "0.3", "-c:a", "aac", str(aac_file)],
        check=True,
        capture_output=True,
    )

    transcribe_path, converted_path = prepare_audio_for_transcription(aac_file)
    try:
        assert transcribe_path.suffix == ".m4a"
        assert converted_path == transcribe_path
        assert transcribe_path.exists()
        assert transcribe_path.stat().st_size > 0
    finally:
        cleanup_temp_file(converted_path)
    assert not transcribe_path.exists()
