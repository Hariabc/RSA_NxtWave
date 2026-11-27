"""Groq / OpenAI-compatible audio transcription and structured RSA report generation service."""

import json
import logging
from pathlib import Path
import re
from typing import Any, Protocol, runtime_checkable
from fastapi import HTTPException, status
from openai import (
    APIConnectionError,
    APIError,
    APITimeoutError,
    AuthenticationError,
    BadRequestError,
    OpenAI,
    RateLimitError,
)
from pydantic import BaseModel, ValidationError

from app.config import Settings
from app.schemas import (
    DEFAULT_RATING_DISCLAIMER,
    REPORT_TITLE,
    FinalAssessmentSection,
    ImprovementAreaRow,
    InterviewProcessRow,
    RSAReport,
    StudentInformation,
    TechnicalQuestionAssessment,
)

logger = logging.getLogger("rsa_studio")


class _AIStudentInformation(BaseModel):
    student_name: str
    company: str
    role: str
    interview_round: str
    final_status: str
    interview_focus: str


class _AIInterviewProcessRow(BaseModel):
    round_name: str
    experience: str
    status: str


class _AITechnicalQuestionAssessment(BaseModel):
    question: str
    candidate_response: list[str]
    expected_understanding: list[str]
    rating: str


class _AIImprovementAreaRow(BaseModel):
    technical_area: str
    areas_for_improvement: str


class _AIFinalAssessmentSection(BaseModel):
    status_badge: str
    summary: str


class AIReportSchema(BaseModel):
    """Strict schema without defaults for structured JSON output."""

    student_info: _AIStudentInformation
    interview_overview: str
    interview_process: list[_AIInterviewProcessRow]
    technical_questions: list[_AITechnicalQuestionAssessment]
    interviewer_feedback: list[str]
    improvement_areas: list[_AIImprovementAreaRow]
    company_expectations: list[str]
    final_assessment: _AIFinalAssessmentSection
    overall_rating: str
    rating_explanation: str
    rating_disclaimer: str
    final_remark: str


COMPACT_JSON_TEMPLATE = """{
  "student_info": {
    "student_name": "string",
    "company": "string",
    "role": "string or Not specified",
    "interview_round": "string or Not specified",
    "final_status": "Selected | Rejected | On Hold | Waiting for Update | Not specified",
    "interview_focus": "comma-separated technical/non-technical areas assessed"
  },
  "interview_overview": "Professional summary covering company, role, round, topics, performance, strengths/weaknesses, and reported outcome.",
  "interview_process": [
    {"round_name": "string", "experience": "Brief explanation of candidate's experience", "status": "Completed | Selected | Rejected | Pending"}
  ],
  "technical_questions": [
    {
      "question": "Interview question",
      "candidate_response": ["What the candidate actually answered; gaps/incomplete/incorrect parts; never add unstated answers"],
      "expected_understanding": ["Technically correct answer, key concepts, practical applications, accurate terminology"],
      "rating": "X/5 (5/5..0/5) or Provisional"
    }
  ],
  "interviewer_feedback": ["5-8 concise bullets covering knowledge, concepts, practical skills, problem-solving, communication, follow-ups, strengths/weaknesses; distinguish direct interviewer feedback from RSA analysis"],
  "improvement_areas": [
    {"technical_area": "string", "areas_for_improvement": "Specific concepts and preparation topics to improve"}
  ],
  "company_expectations": ["5-7 bullet points of technical/professional competencies appearing important for the role (not claimed as official unless stated)"],
  "final_assessment": {
    "status_badge": "Selected | Rejected | On Hold | Waiting for Update",
    "summary": "Concise assessment covering round completed, technical performance, strengths, supported rejection reasons, and pending rounds."
  },
  "overall_rating": "X/5 or Provisional",
  "rating_explanation": "Short explanation of how the overall assessment was derived (not automatically an arithmetic average).",
  "rating_disclaimer": "The rating is an indicative assessment based solely on the candidate's reported responses and does not represent the company's official evaluation.",
  "final_remark": "One balanced professional paragraph summarizing overall technical performance, strong areas, weak areas, communication quality, and key improvements."
}"""


RSA_SYSTEM_PROMPT = """Act as a professional Rejection Selection Analysis (RSA) and interview performance evaluator.
Analyze the provided interview transcript, RSA follow-up call transcript, or interview feedback notes and produce a structured RSA – Student Interview Performance & Feedback Report.

1. GENERAL INSTRUCTIONS
- Use professional, formal, grammatically correct English and fix spoken-transcript typos without changing original meaning.
- Preserve all relevant technical details from the transcript and convert informal speech into clear, professional statements.
- Identify clearly what the candidate actually answered, what they could not answer, and where explanations were incomplete.
- Do NOT invent interview questions, candidate responses, company expectations, or interview outcomes.
- Where information is unavailable, write "Not specified" rather than making assumptions.
- Distinguish between the candidate's reported experience and independently verified information, and distinguish direct interviewer feedback from RSA analysis.
- Do not exaggerate strengths or weaknesses, and avoid unnecessary repetition across sections.
- Use the candidate's name consistently throughout the report.

2. REPORT SECTIONS & ASSESSMENT RULES
- `student_info`: Use the verified Candidate Name and Company; populate `role`, `interview_round`, `final_status` (Selected / Rejected / On Hold / Waiting for Update), and `interview_focus`.
- `interview_overview` (Section 1): Cover company & role, round completed, major areas discussed, overall performance, key strengths/weaknesses, and reported outcome if available.
- `interview_process` (Section 2): Include ONLY rounds supported by the transcript (`round_name`, `experience`, `status` = Completed / Selected / Rejected / Pending). Do not assume completing a round means clearing it.
- `technical_questions` (Section 3): Include ALL meaningful technical/project/scenario questions from the transcript rather than capping at seven. If the candidate has NOT attended the interview, return `[]` and do not generate a technical assessment.
  - `candidate_response`: Summarize ONLY what the candidate actually answered; note incomplete/incorrect answers or inability to answer follow-ups. NEVER add answers the candidate did not provide.
  - `expected_understanding`: Explain the technically correct answer, key concepts, and practical applications using accurate terminology.
  - `rating` (0/5–5/5 based strictly on actual response, NOT expected understanding):
    - 5/5 – Excellent understanding with detailed, technically accurate explanation
    - 4/5 – Good understanding with minor gaps
    - 3/5 – Average understanding; basic concepts clear, limited depth
    - 2/5 – Below-average understanding; incomplete or partially incorrect
    - 1/5 – Very poor understanding or inability to answer
    - 0/5 – No response or completely irrelevant answer, where clearly supported
- `interviewer_feedback` (Section 4): 5–8 concise bullets covering technical knowledge, conceptual understanding, practical implementation, problem-solving, communication, follow-ups, and major strengths/weaknesses. Clearly distinguish direct interviewer feedback from RSA analysis.
- `improvement_areas` (Section 5): Table rows (`technical_area`, `areas_for_improvement`) identifying actual knowledge gaps and preparation topics.
- `company_expectations` (Section 6): 5–7 concise bullets on competencies appearing important for the role based on reported experience (do not claim as official unless explicitly stated).
- `final_assessment` (Section 7): Clear `status_badge` (Selected / Rejected / On Hold / Waiting for Update) + concise summary covering round completed, technical performance, strengths, supported rejection reasons (never invented), and pending steps.
- `overall_rating` (Section 8): Format as `X/5` (or `"Provisional"` if insufficient information exists). Provide `rating_explanation` describing how the overall assessment was derived (not automatically an arithmetic average) and set `rating_disclaimer` to:
  "The rating is an indicative assessment based solely on the candidate's reported responses and does not represent the company's official evaluation."
- `final_remark` (Section 9): One balanced, objective professional paragraph summarizing overall technical performance, strong areas, weak areas, communication/explanation quality where assessable, and main improvements required for future interviews.
"""


@runtime_checkable
class AIClientProtocol(Protocol):
    """Minimal protocol enabling clean unit-testing without live API calls."""

    audio: object
    chat: object


def build_ai_client(settings: Settings) -> OpenAI:
    """Create a Groq (or OpenAI fallback) client using backend environment credentials."""
    if not settings.ai_configured:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Groq API key is not configured on the backend. Set GROQ_API_KEY in backend environment variables.",
        )

    if settings.active_provider == "openai":
        return OpenAI(api_key=settings.openai_api_key, timeout=180.0, max_retries=1)

    return OpenAI(
        api_key=settings.groq_api_key,
        base_url=settings.groq_base_url,
        timeout=180.0,
        max_retries=1,
    )


build_openai_client = build_ai_client


def transcribe_audio_file(
    client: OpenAI,
    audio_path: Path,
    model: str,
) -> str:
    """Transcribe a temporary audio file via Groq Whisper / OpenAI transcription API."""
    try:
        with audio_path.open("rb") as audio_file:
            transcription = client.audio.transcriptions.create(
                model=model,
                file=audio_file,
                response_format="text",
            )
    except AuthenticationError as exc:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="AI service authentication failed. Please verify the backend GROQ_API_KEY.",
        ) from exc
    except RateLimitError as exc:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="AI transcription service is currently rate-limited. Please try again shortly.",
        ) from exc
    except (APITimeoutError, APIConnectionError) as exc:
        raise HTTPException(
            status_code=status.HTTP_504_GATEWAY_TIMEOUT,
            detail="Timed out or lost connection while transcribing audio. Please retry.",
        ) from exc
    except APIError as exc:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=f"Audio transcription failed: {exc.message}",
        ) from exc
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Unexpected error occurred while transcribing the audio recording.",
        ) from exc

    transcript_text = transcription if isinstance(transcription, str) else getattr(transcription, "text", "")
    cleaned_transcript = (transcript_text or "").strip()
    if not cleaned_transcript:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="No speech could be transcribed from the uploaded audio recording.",
        )
    return cleaned_transcript


def _as_str(value: Any, fallback: str = "Not specified") -> str:
    if value is None:
        return fallback
    if isinstance(value, list):
        joined = " ".join(str(item).strip() for item in value if item is not None and str(item).strip())
        return joined or fallback
    if isinstance(value, dict):
        return json.dumps(value, ensure_ascii=False)
    cleaned = str(value).strip()
    return cleaned if cleaned else fallback


def _as_str_list(value: Any) -> list[str]:
    if value is None:
        return []
    if isinstance(value, str):
        return [p.strip(" -•\t") for p in re.split(r"[\r\n]+", value) if p.strip(" -•\t")]
    if isinstance(value, list):
        out: list[str] = []
        for item in value:
            if item is None:
                continue
            if isinstance(item, dict):
                text = " – ".join(str(v).strip() for v in item.values() if v is not None and str(v).strip())
                if text:
                    out.append(text)
            else:
                text = str(item).strip()
                if text:
                    out.append(text)
        return out
    return [str(value).strip()] if str(value).strip() else []


def _coerce_raw_report_to_rsa(
    raw_json: str,
    company_name: str,
    student_name: str,
) -> RSAReport:
    """Parse raw JSON (handling markdown fences, wrapped objects, nulls, and minor type drifts) into RSAReport."""
    cleaned = raw_json.strip()
    if cleaned.startswith("```"):
        cleaned = re.sub(r"^```(?:json)?\s*", "", cleaned, flags=re.IGNORECASE)
        cleaned = re.sub(r"\s*```$", "", cleaned)

    data = json.loads(cleaned)
    if not isinstance(data, dict):
        raise ValueError("Top-level JSON is not an object.")

    if len(data) == 1:
        only_val = next(iter(data.values()))
        if isinstance(only_val, dict) and ("student_info" in only_val or "technical_questions" in only_val):
            data = only_val

    raw_info = data.get("student_info") if isinstance(data.get("student_info"), dict) else {}
    raw_focus = raw_info.get("interview_focus")
    if isinstance(raw_focus, list):
        focus_text = ", ".join(str(x).strip() for x in raw_focus if x and str(x).strip()) or "Not specified"
    else:
        focus_text = _as_str(raw_focus, "Not specified")

    student_info = StudentInformation(
        student_name=student_name.strip() or _as_str(raw_info.get("student_name"), "Student"),
        company=company_name.strip() or _as_str(raw_info.get("company"), "Company"),
        role=_as_str(raw_info.get("role") or raw_info.get("interview_role"), "Not specified"),
        interview_round=_as_str(
            raw_info.get("interview_round") or raw_info.get("interview_rounds"),
            "Not specified",
        ),
        final_status=_as_str(
            raw_info.get("final_status") or raw_info.get("final_selection_status"),
            "Waiting for Update",
        ),
        interview_focus=focus_text,
    )

    raw_process = data.get("interview_process") or []
    interview_process: list[InterviewProcessRow] = []
    if isinstance(raw_process, list):
        for r in raw_process:
            if isinstance(r, dict):
                interview_process.append(
                    InterviewProcessRow(
                        round_name=_as_str(r.get("round_name") or r.get("round"), "Not specified"),
                        experience=_as_str(r.get("experience") or r.get("candidates_experience"), "Not specified"),
                        status=_as_str(r.get("status"), "Pending"),
                    )
                )

    raw_qs = data.get("technical_questions") or []
    technical_questions: list[TechnicalQuestionAssessment] = []
    if isinstance(raw_qs, list):
        for q in raw_qs:
            if isinstance(q, str) and q.strip():
                technical_questions.append(TechnicalQuestionAssessment(question=q.strip()))
            elif isinstance(q, dict):
                q_text = _as_str(q.get("question"), "")
                if not q_text:
                    continue
                technical_questions.append(
                    TechnicalQuestionAssessment(
                        question=q_text,
                        candidate_response=_as_str_list(
                            q.get("candidate_response") or q.get("candidate_answer")
                        ),
                        expected_understanding=_as_str_list(
                            q.get("expected_understanding") or q.get("expected_answer")
                        ),
                        rating=_as_str(q.get("rating"), "Provisional"),
                    )
                )

    raw_imp = data.get("improvement_areas") or data.get("areas_requiring_improvement") or []
    improvement_areas: list[ImprovementAreaRow] = []
    if isinstance(raw_imp, dict):
        for k, v in raw_imp.items():
            improvement_areas.append(
                ImprovementAreaRow(
                    technical_area=str(k).strip() or "Not specified",
                    areas_for_improvement=_as_str(v, "Not specified"),
                )
            )
    elif isinstance(raw_imp, list):
        for item in raw_imp:
            if isinstance(item, str) and item.strip():
                if ":" in item:
                    area, desc = item.split(":", 1)
                    improvement_areas.append(
                        ImprovementAreaRow(
                            technical_area=area.strip() or "Not specified",
                            areas_for_improvement=desc.strip() or "Not specified",
                        )
                    )
                else:
                    improvement_areas.append(
                        ImprovementAreaRow(technical_area="General", areas_for_improvement=item.strip())
                    )
            elif isinstance(item, dict):
                improvement_areas.append(
                    ImprovementAreaRow(
                        technical_area=_as_str(
                            item.get("technical_area") or item.get("area") or item.get("title"),
                            "Not specified",
                        ),
                        areas_for_improvement=_as_str(
                            item.get("areas_for_improvement") or item.get("description") or item.get("improvement"),
                            "Not specified",
                        ),
                    )
                )

    raw_fa = data.get("final_assessment")
    if isinstance(raw_fa, dict):
        final_assessment = FinalAssessmentSection(
            status_badge=_as_str(raw_fa.get("status_badge") or student_info.final_status, "Waiting for Update"),
            summary=_as_str(raw_fa.get("summary"), "Not specified"),
        )
    else:
        final_assessment = FinalAssessmentSection(
            status_badge=student_info.final_status,
            summary=_as_str(raw_fa, "Not specified"),
        )

    return RSAReport(
        report_title=REPORT_TITLE,
        student_info=student_info,
        interview_overview=_as_str(data.get("interview_overview"), "Not specified"),
        interview_process=interview_process,
        technical_questions=technical_questions,
        interviewer_feedback=_as_str_list(data.get("interviewer_feedback")),
        improvement_areas=improvement_areas,
        company_expectations=_as_str_list(data.get("company_expectations")),
        final_assessment=final_assessment,
        overall_rating=_as_str(data.get("overall_rating") or data.get("final_rating"), "Provisional"),
        rating_explanation=_as_str(data.get("rating_explanation"), "Not specified"),
        rating_disclaimer=_as_str(data.get("rating_disclaimer"), DEFAULT_RATING_DISCLAIMER),
        final_remark=_as_str(data.get("final_remark") or data.get("final_remarks"), "Not specified"),
        human_remarks=_as_str_list(data.get("human_remarks")),
    )


def _to_rsa_report(
    ai_payload: AIReportSchema,
    company_name: str,
    student_name: str,
) -> RSAReport:
    """Convert raw AI schema output into a validated RSAReport preserving verified metadata."""
    return RSAReport(
        report_title=REPORT_TITLE,
        student_info=StudentInformation(
            student_name=student_name.strip() or ai_payload.student_info.student_name,
            company=company_name.strip() or ai_payload.student_info.company,
            role=ai_payload.student_info.role,
            interview_round=ai_payload.student_info.interview_round,
            final_status=ai_payload.student_info.final_status,
            interview_focus=ai_payload.student_info.interview_focus,
        ),
        interview_overview=ai_payload.interview_overview,
        interview_process=[
            InterviewProcessRow(
                round_name=r.round_name,
                experience=r.experience,
                status=r.status,
            )
            for r in ai_payload.interview_process
        ],
        technical_questions=[
            TechnicalQuestionAssessment(
                question=q.question,
                candidate_response=q.candidate_response,
                expected_understanding=q.expected_understanding,
                rating=q.rating,
            )
            for q in ai_payload.technical_questions
        ],
        interviewer_feedback=ai_payload.interviewer_feedback,
        improvement_areas=[
            ImprovementAreaRow(
                technical_area=row.technical_area,
                areas_for_improvement=row.areas_for_improvement,
            )
            for row in ai_payload.improvement_areas
        ],
        company_expectations=ai_payload.company_expectations,
        final_assessment=FinalAssessmentSection(
            status_badge=ai_payload.final_assessment.status_badge,
            summary=ai_payload.final_assessment.summary,
        ),
        overall_rating=ai_payload.overall_rating,
        rating_explanation=ai_payload.rating_explanation,
        rating_disclaimer=ai_payload.rating_disclaimer or DEFAULT_RATING_DISCLAIMER,
        final_remark=ai_payload.final_remark,
        human_remarks=[],
    )


def _request_json_object_fallback(
    client: OpenAI,
    model: str,
    user_prompt: str,
    company_name: str,
    student_name: str,
) -> RSAReport:
    """Fallback to compact JSON object mode with resilient coercion."""
    kwargs: dict[str, Any] = {
        "model": model,
        "temperature": 0.1,
        "max_completion_tokens": 8192,
        "response_format": {"type": "json_object"},
        "messages": [
            {
                "role": "system",
                "content": (
                    f"{RSA_SYSTEM_PROMPT}\n\n"
                    "Respond ONLY with a valid JSON object matching this exact structure:\n"
                    f"{COMPACT_JSON_TEMPLATE}"
                ),
            },
            {"role": "user", "content": user_prompt},
        ],
    }
    if "gpt-oss" in model:
        kwargs["reasoning_effort"] = "low"

    completion = client.chat.completions.create(**kwargs)
    if not completion.choices:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="AI model returned an empty response while generating the RSA report.",
        )
    raw_content = getattr(completion.choices[0].message, "content", None)
    if not raw_content:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="AI model returned empty JSON content.",
        )
    return _coerce_raw_report_to_rsa(
        raw_content,
        company_name=company_name,
        student_name=student_name,
    )


def generate_rsa_report(
    client: OpenAI,
    transcript: str,
    company_name: str,
    student_name: str,
    model: str,
) -> RSAReport:
    """Generate a structured 9-section RSA report from the interview transcript."""
    user_prompt = (
        f"Candidate Name (verified): {student_name.strip()}\n"
        f"Company (verified): {company_name.strip()}\n\n"
        "Analyse the following interview transcript or RSA feedback notes and generate the structured RSA report.\n"
        "CRITICAL: Do not add candidate answers that the candidate did not provide.\n\n"
        f"TRANSCRIPT:\n{transcript}"
    )

    parse_kwargs: dict[str, Any] = {
        "model": model,
        "temperature": 0.1,
        "max_completion_tokens": 8192,
        "messages": [
            {"role": "system", "content": RSA_SYSTEM_PROMPT},
            {"role": "user", "content": user_prompt},
        ],
        "response_format": AIReportSchema,
    }
    if "gpt-oss" in model:
        parse_kwargs["reasoning_effort"] = "low"

    completion = None
    try:
        try:
            completion = client.beta.chat.completions.parse(**parse_kwargs)
        except BadRequestError as exc:
            logger.warning("Structured parse BadRequestError (%s); falling back to json_object.", exc.message)
            return _request_json_object_fallback(
                client=client,
                model=model,
                user_prompt=user_prompt,
                company_name=company_name,
                student_name=student_name,
            )
    except AuthenticationError as exc:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="AI service authentication failed while generating the RSA report.",
        ) from exc
    except RateLimitError as exc:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="AI report generation is currently rate-limited. Please try again shortly.",
        ) from exc
    except (APITimeoutError, APIConnectionError) as exc:
        raise HTTPException(
            status_code=status.HTTP_504_GATEWAY_TIMEOUT,
            detail="Timed out or lost connection while generating the RSA report. Please retry.",
        ) from exc
    except APIError as exc:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=f"RSA report generation failed: {exc.message}",
        ) from exc
    except (ValidationError, ValueError, json.JSONDecodeError) as exc:
        if isinstance(exc, ValidationError):
            logger.warning("Fallback report validation errors: %s", exc.errors(include_input=False))
        else:
            logger.warning("Fallback JSON parse failure: %s", type(exc).__name__)
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="AI model output did not match the required RSA report structure.",
        ) from exc
    except HTTPException:
        raise
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Unexpected error occurred while generating the RSA report.",
        ) from exc

    if not completion or not completion.choices:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="AI model returned an empty response while generating the RSA report.",
        )

    message = completion.choices[0].message
    if getattr(message, "refusal", None):
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="AI model could not generate a report from this recording.",
        )

    parsed = getattr(message, "parsed", None)
    if parsed is not None:
        try:
            return _to_rsa_report(parsed, company_name=company_name, student_name=student_name)
        except ValidationError as exc:
            logger.warning("Parsed report validation errors: %s", exc.errors(include_input=False))
            raise HTTPException(
                status_code=status.HTTP_502_BAD_GATEWAY,
                detail="Generated RSA report failed validation.",
            ) from exc

    raw_content = getattr(message, "content", None)
    if not raw_content:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="AI model returned invalid or empty report JSON.",
        )
    try:
        return _coerce_raw_report_to_rsa(
            raw_content,
            company_name=company_name,
            student_name=student_name,
        )
    except (ValidationError, ValueError, json.JSONDecodeError) as exc:
        if isinstance(exc, ValidationError):
            logger.warning("Coerced report validation errors: %s", exc.errors(include_input=False))
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="AI model output did not match the required RSA report structure.",
        ) from exc
