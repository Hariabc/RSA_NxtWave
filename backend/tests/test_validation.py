"""Tests for Pydantic report schemas, file upload helpers, and AAC conversion."""

import io
import subprocess
import imageio_ffmpeg
import pytest
from fastapi import HTTPException, UploadFile
from starlette.datastructures import Headers

from app.schemas import RSAReport, StudentInformation, TechnicalQuestionAssessment
from app.utils.file_utils import (
    cleanup_temp_file,
    prepare_audio_for_transcription,
    sanitize_filename_part,
    save_upload_to_temp,
)


def test_rsa_report_defaults_and_rating_normalization():
    report = RSAReport(
        student_info=StudentInformation(
            student_name="  Hariprasad  ",
            company="  Nextware  ",
            role="",
            interview_round=None,
            final_status="Rejected",
            interview_focus=["Python", "RAG", "LangGraph"],
        ),
        overall_rating="2.5",
    )
    assert report.student_info.student_name == "Hariprasad"
    assert report.student_info.company == "Nextware"
    assert report.student_info.role == "Not specified"
    assert report.student_info.interview_round == "Not specified"
    assert report.student_info.final_status == "Rejected"
    assert report.student_info.interview_focus == "Python, RAG, LangGraph"
    assert report.overall_rating == "2.5/5"

    provisional = RSAReport(
        student_info=StudentInformation(student_name="Sohil", company="Nextware"),
        overall_rating="N/A",
    )
    assert provisional.overall_rating == "Provisional"

    q = TechnicalQuestionAssessment(question="Explain RAG pipelines.", rating="3")
    assert q.rating == "3/5"
    q_prov = TechnicalQuestionAssessment(question="Explain LangGraph.", rating="N/A")
    assert q_prov.rating == "Provisional"


def test_sanitize_filename_part():
    assert sanitize_filename_part("Nextware Technologies!") == "Nextware_Technologies"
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
