"""FastAPI integration tests using a mock AI client."""

from io import BytesIO
from pathlib import Path
import tempfile
from fastapi.testclient import TestClient
import httpx
from openai import BadRequestError

from app.main import app, get_openai_client_dep
from app.schemas import DEFAULT_RATING_DISCLAIMER
from app.services.openai_service import (
    AIReportSchema,
    _AIFinalAssessmentSection,
    _AIImprovementAreaRow,
    _AIInterviewProcessRow,
    _AIStudentInformation,
    _AITechnicalQuestionAssessment,
    _coerce_raw_report_to_rsa,
    generate_rsa_report,
)


def _build_fake_ai_schema(student_name: str = "Sohil", company: str = "Nextware") -> AIReportSchema:
    return AIReportSchema(
        student_info=_AIStudentInformation(
            student_name=student_name,
            company=company,
            role="Full Stack Developer",
            interview_round="Technical Round 1",
            final_status="Waiting for Update",
            interview_focus="React, Context API, Node.js",
        ),
        interview_overview=f"{student_name} attended Technical Round 1 at {company} for Full Stack Developer.",
        interview_process=[
            _AIInterviewProcessRow(round_name="Technical Round 1", experience="Projects & React", status="Completed"),
        ],
        technical_questions=[
            _AITechnicalQuestionAssessment(
                question="What is Context API in React?",
                candidate_response=["Mentioned createContext, Provider, and useContext."],
                expected_understanding=["Share state across components without prop drilling using Context API."],
                rating="4/5",
            )
        ],
        interviewer_feedback=[
            "Good understanding of React fundamentals.",
            "Explained Context API components clearly.",
            "RSA analysis notes limited hands-on cloud depth.",
            "Clear communication during follow-up.",
            "Needs practical deployment examples.",
        ],
        improvement_areas=[
            _AIImprovementAreaRow(
                technical_area="Cloud & DevOps",
                areas_for_improvement="Docker containerization and cloud deployment pipelines",
            )
        ],
        company_expectations=[
            "Strong React and MERN stack fundamentals.",
            "Practical project ownership.",
            "Ability to explain state management choices.",
            "Basic deployment familiarity.",
            "Clear technical communication.",
        ],
        final_assessment=_AIFinalAssessmentSection(
            status_badge="Waiting for Update",
            summary=f"{student_name} completed Technical Round 1 and is awaiting final evaluation.",
        ),
        overall_rating="4/5",
        rating_explanation="Based on solid React answers balanced against limited DevOps exposure.",
        rating_disclaimer=DEFAULT_RATING_DISCLAIMER,
        final_remark=f"{student_name} showed solid React fundamentals and clear communication while needing deeper DevOps hands-on practice.",
    )


class _FakeTranscriptions:
    def __init__(self, should_fail: bool = False):
        self.should_fail = should_fail

    def create(self, model: str, file, response_format: str = "text"):
        if self.should_fail:
            raise RuntimeError("Simulated transcription failure")
        return "Candidate Sohil explained Context API at Nextware. Result is pending."


class _FakeAudio:
    def __init__(self, should_fail: bool = False):
        self.transcriptions = _FakeTranscriptions(should_fail=should_fail)


class _FakeMessage:
    def __init__(self, parsed):
        self.parsed = parsed
        self.refusal = None
        self.content = None


class _FakeChoice:
    def __init__(self, parsed):
        self.message = _FakeMessage(parsed)


class _FakeCompletions:
    def parse(self, model: str, temperature: float, messages: list, response_format, **kwargs):
        parsed = _build_fake_ai_schema()
        return type("Completion", (), {"choices": [_FakeChoice(parsed)]})()


class _FakeBetaChat:
    def __init__(self):
        self.completions = _FakeCompletions()


class _FakeBeta:
    def __init__(self):
        self.chat = _FakeBetaChat()


class FakeOpenAIClient:
    def __init__(self, fail_transcription: bool = False):
        self.audio = _FakeAudio(should_fail=fail_transcription)
        self.beta = _FakeBeta()
        self.chat = None


def test_health_endpoint():
    client = TestClient(app)
    resp = client.get("/health")
    assert resp.status_code == 200
    data = resp.json()
    assert data["status"] == "ok"
    assert data["ai_provider"] in {"groq", "openai"}
    assert data["stateless"] is True


def test_process_endpoint_and_temp_cleanup():
    app.dependency_overrides[get_openai_client_dep] = lambda: FakeOpenAIClient()
    client = TestClient(app)

    tmp_dir = Path(tempfile.gettempdir())
    before_files = set(tmp_dir.glob("rsa_audio_*"))

    try:
        resp = client.post(
            "/api/process",
            data={"company_name": "Nextware", "student_name": "Sohil"},
            files={"audio": ("sohil_call.mp3", BytesIO(b"ID3dummy-audio-content"), "audio/mpeg")},
        )
        assert resp.status_code == 200
        body = resp.json()
        assert "Nextware" in body["transcript"]
        assert body["report"]["student_info"]["student_name"] == "Sohil"
        assert body["report"]["student_info"]["final_status"] == "Waiting for Update"
        assert body["report"]["overall_rating"] == "4/5"

        after_files = set(tmp_dir.glob("rsa_audio_*"))
        assert after_files == before_files
    finally:
        app.dependency_overrides.clear()


def test_process_endpoint_cleans_temp_file_on_error():
    app.dependency_overrides[get_openai_client_dep] = lambda: FakeOpenAIClient(fail_transcription=True)
    client = TestClient(app)

    tmp_dir = Path(tempfile.gettempdir())
    before_files = set(tmp_dir.glob("rsa_audio_*"))

    try:
        resp = client.post(
            "/api/process",
            data={"company_name": "Nextware", "student_name": "Sohil"},
            files={"audio": ("sohil_call.wav", BytesIO(b"RIFFdummy"), "audio/wav")},
        )
        assert resp.status_code == 500
        after_files = set(tmp_dir.glob("rsa_audio_*"))
        assert after_files == before_files
    finally:
        app.dependency_overrides.clear()


def test_export_student_and_master_endpoints():
    app.dependency_overrides[get_openai_client_dep] = lambda: FakeOpenAIClient()
    client = TestClient(app)

    try:
        proc = client.post(
            "/api/process",
            data={"company_name": "Nextware", "student_name": "Sohil"},
            files={"audio": ("sohil.ogg", BytesIO(b"OggSdummy"), "audio/ogg")},
        )
        report = proc.json()["report"]

        student_docx = client.post(
            "/api/export/student",
            json={"company_name": "Nextware", "report": report},
        )
        assert student_docx.status_code == 200
        assert "Nextware_Sohil_RSA.docx" in student_docx.headers["content-disposition"]
        assert student_docx.content[:2] == b"PK"

        master_docx = client.post(
            "/api/export/master",
            json={"company_name": "Nextware", "reports": [report]},
        )
        assert master_docx.status_code == 200
        assert "Nextware_RSA_Master_Report.docx" in master_docx.headers["content-disposition"]
        assert master_docx.content[:2] == b"PK"
    finally:
        app.dependency_overrides.clear()


def test_process_rejects_invalid_audio_format():
    app.dependency_overrides[get_openai_client_dep] = lambda: FakeOpenAIClient()
    client = TestClient(app)

    try:
        resp = client.post(
            "/api/process",
            data={"company_name": "Nextware", "student_name": "Sohil"},
            files={"audio": ("resume.pdf", BytesIO(b"%PDF-1.4"), "application/pdf")},
        )
        assert resp.status_code == 400
        assert "Unsupported audio format" in resp.json()["detail"]
    finally:
        app.dependency_overrides.clear()


def test_export_master_requires_at_least_one_report():
    client = TestClient(app)
    resp = client.post(
        "/api/export/master",
        json={"company_name": "Nextware", "reports": []},
    )
    assert resp.status_code == 422


def test_process_returns_503_when_ai_key_missing(monkeypatch):
    from app.config import get_settings

    monkeypatch.setenv("GROQ_API_KEY", "")
    monkeypatch.setenv("OPENAI_API_KEY", "")
    get_settings.cache_clear()
    client = TestClient(app)

    try:
        resp = client.post(
            "/api/process",
            data={"company_name": "Nextware", "student_name": "Sohil"},
            files={"audio": ("call.mp3", BytesIO(b"ID3audio"), "audio/mpeg")},
        )
        assert resp.status_code == 503
        assert "GROQ_API_KEY" in resp.json()["detail"]
    finally:
        get_settings.cache_clear()


def test_groq_json_object_fallback_when_json_schema_unsupported():
    sample_json = _build_fake_ai_schema(student_name="Akash", company="Nextware").model_dump_json()

    class _FallbackBetaCompletions:
        def parse(self, **kwargs):
            req = httpx.Request("POST", "https://api.groq.com/openai/v1/chat/completions")
            resp = httpx.Response(400, request=req)
            raise BadRequestError("json_schema not supported for this model", response=resp, body=None)

    class _FallbackChatCompletions:
        def create(self, **kwargs):
            assert kwargs["response_format"] == {"type": "json_object"}
            msg = type("Msg", (), {"content": sample_json})()
            choice = type("Choice", (), {"message": msg})()
            return type("Completion", (), {"choices": [choice]})()

    client = type(
        "Client",
        (),
        {
            "beta": type("Beta", (), {"chat": type("BetaChat", (), {"completions": _FallbackBetaCompletions()})()})(),
            "chat": type("Chat", (), {"completions": _FallbackChatCompletions()})(),
        },
    )()

    report = generate_rsa_report(
        client=client,
        transcript="Akash attended Nextware TR1.",
        company_name="Nextware",
        student_name="Akash",
        model="llama-3.3-70b-versatile",
    )
    assert report.student_info.student_name == "Akash"
    assert report.student_info.final_status == "Waiting for Update"


def test_coercion_handles_markdown_fences_nulls_and_variant_types():
    messy_json = """```json
    {
      "rsa_report": {
        "student_info": {
          "student_name": "Sohil",
          "company": "Nextware",
          "role": null,
          "interview_round": "TR1",
          "final_status": "Waiting for Update",
          "interview_focus": ["React", "Context API"]
        },
        "interview_overview": ["Attended TR1.", "Awaiting update."],
        "interview_process": [
          {"round": "TR1", "experience": "React questions", "status": "Completed"}
        ],
        "technical_questions": [
          {
            "question": "Explain Context API.",
            "candidate_answer": "Mentioned createContext and Provider.",
            "expected_answer": null,
            "rating": 4
          }
        ],
        "interviewer_feedback": "Good React basics",
        "improvement_areas": {"Cloud & DevOps": "Docker basics"},
        "company_expectations": "Strong React skills",
        "final_assessment": "Waiting for final review.",
        "overall_rating": 4,
        "rating_explanation": "Derived from React proficiency.",
        "rating_disclaimer": null,
        "final_remark": "Solid React knowledge."
      }
    }
    ```"""

    report = _coerce_raw_report_to_rsa(messy_json, company_name="Nextware", student_name="Sohil")
    assert report.student_info.role == "Not specified"
    assert report.student_info.interview_focus == "React, Context API"
    assert report.technical_questions[0].rating == "4/5"
    assert report.overall_rating == "4/5"
    assert report.improvement_areas[0].technical_area == "Cloud & DevOps"


def test_spa_static_serving_mode(tmp_path, monkeypatch):
    from app.config import get_settings
    from app.main import create_app

    static_dir = tmp_path / "static"
    assets_dir = static_dir / "assets"
    assets_dir.mkdir(parents=True)
    (static_dir / "index.html").write_text("<html><body>RSA Studio</body></html>", encoding="utf-8")
    (assets_dir / "app.js").write_text("console.log('ok');", encoding="utf-8")

    monkeypatch.setenv("STATIC_DIR", str(static_dir))
    get_settings.cache_clear()
    try:
        spa_app = create_app()
        spa_client = TestClient(spa_app)

        root_resp = spa_client.get("/")
        assert root_resp.status_code == 200
        assert "RSA Studio" in root_resp.text

        asset_resp = spa_client.get("/assets/app.js")
        assert asset_resp.status_code == 200
        assert "console.log('ok')" in asset_resp.text

        health_resp = spa_client.get("/health")
        assert health_resp.status_code == 200
        assert health_resp.json()["status"] == "ok"
    finally:
        get_settings.cache_clear()
