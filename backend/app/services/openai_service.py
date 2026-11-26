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
    REPORT_TITLE,
    InterviewFocusRow,
    InterviewProcessRow,
    PracticalRoundAssessment,
    RSAReport,
    SelectionStatusDetails,
    StudentInformation,
    TechnicalQuestionAssessment,
)

logger = logging.getLogger("rsa_studio")


class _AIStudentInformation(BaseModel):
    student_name: str
    company: str
    role: str
    interview_rounds: str
    final_status: str
    status_summary: str


class _AIInterviewProcessRow(BaseModel):
    round_name: str
    experience: str
    status: str


class _AITechnicalQuestionAssessment(BaseModel):
    question: str
    candidate_answer: list[str]
    expected_answer: list[str]
    rating: str


class _AIPracticalRoundAssessment(BaseModel):
    title: str
    candidate_explanation: list[str]
    assessment: str


class _AIInterviewFocusRow(BaseModel):
    area: str
    important_topics: str


class _AISelectionStatusDetails(BaseModel):
    headline: str
    details: list[str]


class AIReportSchema(BaseModel):
    """Strict schema without defaults for structured JSON output."""

    student_info: _AIStudentInformation
    interview_process: list[_AIInterviewProcessRow]
    technical_questions: list[_AITechnicalQuestionAssessment]
    practical_round_assessments: list[_AIPracticalRoundAssessment]
    interviewer_feedback: list[str]
    interview_focus: list[_AIInterviewFocusRow]
    company_expectations: list[str]
    selection_status_details: _AISelectionStatusDetails
    overall_rating: str
    rating_disclaimer: str
    final_remark: str


COMPACT_JSON_TEMPLATE = """{
  "student_info": {
    "student_name": "string",
    "company": "string",
    "role": "string (e.g., Full Stack Developer (MERN-focused, based on candidate's stated domain) or Not specified)",
    "interview_rounds": "string (comma-separated rounds)",
    "final_status": "Selected | Rejected | Awaiting Update | Unclear",
    "status_summary": "2-3 sentence summary of rounds attended and current status"
  },
  "interview_process": [
    {"round_name": "string", "experience": "string", "status": "Cleared | Completed | Rejected | Awaiting update | Unclear"}
  ],
  "technical_questions": [
    {
      "question": "Exact question asked",
      "candidate_answer": ["Bullet points of ONLY what the candidate actually mentioned"],
      "expected_answer": ["Bullet points of ideal technical answer"],
      "rating": "X/5 or Not Independently Assessed"
    }
  ],
  "practical_round_assessments": [
    {
      "title": "Live Coding Round Assessment (include only if a practical/live coding/machine round happened, else [])",
      "candidate_explanation": ["Bullet points of task, repo/tools, duration, outcome"],
      "assessment": "1-2 sentence assessment of what the round tested"
    }
  ],
  "interviewer_feedback": ["Bullet points of explicit feedback / observed strengths & gaps"],
  "interview_focus": [
    {"area": "string", "important_topics": "comma-separated topics"}
  ],
  "company_expectations": ["Bullet points of what the company appeared to look for"],
  "selection_status_details": {
    "headline": "e.g., Selected / Rejected / Awaiting Managerial Round Update / Evaluation Pending",
    "details": ["Bullet points summarizing round status and what is pending"]
  },
  "overall_rating": "X.X/5 (out of 5) or Not rated",
  "rating_disclaimer": "Based on the technical answers and project explanations shared during this call; this is not an official company score.",
  "final_remark": "2-4 sentence summary covering strengths, practical performance, and improvement areas."
}"""


RSA_SYSTEM_PROMPT = """You are an expert Technical Interview Evaluator generating a structured RSA (Round Summary Assessment) report based ONLY on what is actually present in the transcript (whether a direct interview recording or an RSA placement follow-up call).

==================================================
1. CANDIDATE & PROCESS OVERVIEW
==================================================
- Use the verified Company Name and Student Name provided. Never mix multiple candidates.
- Identify `role` (or "Not specified" if unavailable), `interview_rounds` (comma-separated rounds discussed), `final_status` ("Selected", "Rejected", "Awaiting Update", or "Unclear"), and a 2–3 sentence `status_summary` describing the candidate's round progression.
- Populate `interview_process` as a chronological table (`round_name`, `experience`, `status` such as Cleared, Completed, Rejected, Awaiting update, or Unclear).

==================================================
2. EXTRACT INTERVIEW QUESTIONS (EXACT ORDER)
==================================================
- Extract every meaningful question asked in exact order into `technical_questions`: Technical, Project, Coding/DSA, AI/ML/GenAI, RAG, Agent/automation, API/database, System/solution design, Problem-solving scenarios, Behavioral/Availability where relevant.
- Ignore greetings, "Can you hear me?", waiting/conversation management, and connectivity repeats.
- DO NOT INVENT QUESTIONS. Combine clearly related follow-ups under one topic where appropriate.

==================================================
3. CANDIDATE ANSWER — CRITICAL RULE (MOST IMPORTANT)
==================================================
For every question, `candidate_answer` must be concise bullet points stating ONLY what the candidate actually mentioned/said during the interview:
- Preserve the candidate's original meaning and mention ONLY technologies, concepts, examples, and claims explicitly stated by the candidate.
- DO NOT infer knowledge, DO NOT assume knowledge from resume or project title, DO NOT add technically correct information the candidate did not mention.
- DO NOT improve, correct, complete, or convert vague answers into detailed technical answers.
- If partial, report only the partial answer. If incorrect, report what they actually said.
- If they said "I don't know", couldn't answer, or didn't share details during a follow-up call, explicitly state that.
- Never include the interviewer's explanation in `candidate_answer`, and never treat "yes"/"okay" as candidate knowledge.

==================================================
4. EXPECTED ANSWER & 5. RATING (X/5)
==================================================
- `expected_answer`: Concise bullet points giving the ideal answer expected from a strong candidate (architecture, workflow, complexity, edge cases, tools). NEVER mix with `candidate_answer`.
- `rating`: Rate `X/5` (e.g., `4.5/5`, `3/5`, `2.5/5`) strictly comparing the candidate's ACTUAL answer against the EXPECTED answer without giving credit for unmentioned knowledge. Use `"Not Independently Assessed"` if insufficient evidence exists.

==================================================
6. LIVE CODING / PRACTICAL ROUND ASSESSMENT
==================================================
- If the interview included a live coding, GitHub repository task, machine test, or take-home practical round, add an item to `practical_round_assessments` with `title` (e.g. "Live Coding Round Assessment"), `candidate_explanation` bullets (repo/task, duration, tools, output), and `assessment`. Otherwise return `[]`.

==================================================
7. FEEDBACK, FOCUS, EXPECTATIONS & STATUS
==================================================
- `interviewer_feedback`: Bullet points of explicit feedback given by the interviewer plus factual performance observations supported by the transcript.
- `interview_focus`: Table rows (`area`, `important_topics`) listing 3–7 areas primarily evaluated.
- `company_expectations`: Bullet points explaining what the company/interviewer appeared to look for based on the questions asked.
- `selection_status_details`: `headline` (e.g., "Selected", "Rejected", "Awaiting Managerial Round Update", "Evaluation Pending", "Unclear") and `details` bullets summarizing round results and pending steps.

==================================================
8. FINAL RATING (X.X/5) & FINAL REMARK
==================================================
- `overall_rating`: Score out of 5 formatted as `X.X/5` (e.g., `4.0/5`, `3.5/5`) ONLY when sufficient evidence exists; otherwise `"Not rated"`.
- `rating_disclaimer`: Brief note clarifying the rating reflects available transcript evidence rather than an official company score.
- `final_remark`: 2–4 sentence evidence-based summary covering technical strengths, practical performance, communication/project clarity, and areas needing improvement.

==================================================
9. GRAMMAR, SPELLING & PROFESSIONAL LANGUAGE RULE
==================================================
- Write every section in crisp, grammatically correct, typo-free professional English with proper punctuation and capitalization.
- Fix spoken-transcript grammar mistakes, filler words, and transcription typos cleanly without altering factual meaning or adding technical terms the candidate did not say.
- Ensure candidate names, company names, technical terms (e.g., React, Context API, Node.js, MongoDB, Docker, Redis, GitHub), and section statements are spelled accurately and consistently.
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
    student_info = StudentInformation(
        student_name=student_name.strip() or _as_str(raw_info.get("student_name"), "Student"),
        company=company_name.strip() or _as_str(raw_info.get("company"), "Company"),
        role=_as_str(raw_info.get("role") or raw_info.get("interview_role"), "Not specified"),
        interview_rounds=_as_str(
            raw_info.get("interview_rounds") or raw_info.get("interview_round"),
            "Not specified",
        ),
        final_status=_as_str(raw_info.get("final_status") or raw_info.get("selection_status"), "Unclear"),
        status_summary=_as_str(raw_info.get("status_summary"), "Not specified"),
    )

    raw_process = data.get("interview_process") or []
    interview_process: list[InterviewProcessRow] = []
    if isinstance(raw_process, list):
        for r in raw_process:
            if isinstance(r, dict):
                interview_process.append(
                    InterviewProcessRow(
                        round_name=_as_str(r.get("round_name") or r.get("round"), "Interview Round"),
                        experience=_as_str(r.get("experience") or r.get("candidates_experience"), "Not specified"),
                        status=_as_str(r.get("status"), "Unclear"),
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
                        candidate_answer=_as_str_list(q.get("candidate_answer")),
                        expected_answer=_as_str_list(q.get("expected_answer")),
                        rating=_as_str(q.get("rating"), "Not Independently Assessed"),
                    )
                )

    raw_practical = data.get("practical_round_assessments") or []
    practical_round_assessments: list[PracticalRoundAssessment] = []
    if isinstance(raw_practical, dict):
        raw_practical = [raw_practical]
    if isinstance(raw_practical, list):
        for p in raw_practical:
            if isinstance(p, dict):
                expl = _as_str_list(p.get("candidate_explanation"))
                assess = _as_str(p.get("assessment"), "")
                if expl or assess:
                    practical_round_assessments.append(
                        PracticalRoundAssessment(
                            title=_as_str(p.get("title"), "Live Coding / Practical Round Assessment"),
                            candidate_explanation=expl,
                            assessment=assess or "Not specified",
                        )
                    )

    raw_focus = data.get("interview_focus") or []
    interview_focus: list[InterviewFocusRow] = []
    if isinstance(raw_focus, dict):
        for k, v in raw_focus.items():
            interview_focus.append(
                InterviewFocusRow(area=str(k).strip() or "Area", important_topics=_as_str(v, "Not specified"))
            )
    elif isinstance(raw_focus, list):
        for f in raw_focus:
            if isinstance(f, str) and f.strip():
                interview_focus.append(InterviewFocusRow(area=f.strip(), important_topics="Not specified"))
            elif isinstance(f, dict):
                interview_focus.append(
                    InterviewFocusRow(
                        area=_as_str(f.get("area"), "Area"),
                        important_topics=_as_str(f.get("important_topics") or f.get("topics"), "Not specified"),
                    )
                )

    raw_sel = data.get("selection_status_details")
    if isinstance(raw_sel, dict):
        selection_status_details = SelectionStatusDetails(
            headline=_as_str(raw_sel.get("headline") or student_info.final_status, "Unclear"),
            details=_as_str_list(raw_sel.get("details")),
        )
    else:
        selection_status_details = SelectionStatusDetails(
            headline=student_info.final_status,
            details=_as_str_list(raw_sel),
        )

    return RSAReport(
        report_title=REPORT_TITLE,
        student_info=student_info,
        interview_process=interview_process,
        technical_questions=technical_questions,
        practical_round_assessments=practical_round_assessments,
        interviewer_feedback=_as_str_list(data.get("interviewer_feedback")),
        interview_focus=interview_focus,
        company_expectations=_as_str_list(data.get("company_expectations")),
        selection_status_details=selection_status_details,
        overall_rating=_as_str(data.get("overall_rating") or data.get("final_rating"), "Not rated"),
        rating_disclaimer=_as_str(
            data.get("rating_disclaimer"),
            "Based on the technical answers and project explanations shared during this call; this is not an official company score.",
        ),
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
            interview_rounds=ai_payload.student_info.interview_rounds,
            final_status=ai_payload.student_info.final_status,
            status_summary=ai_payload.student_info.status_summary,
        ),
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
                candidate_answer=q.candidate_answer,
                expected_answer=q.expected_answer,
                rating=q.rating,
            )
            for q in ai_payload.technical_questions
        ],
        practical_round_assessments=[
            PracticalRoundAssessment(
                title=p.title,
                candidate_explanation=p.candidate_explanation,
                assessment=p.assessment,
            )
            for p in ai_payload.practical_round_assessments
        ],
        interviewer_feedback=ai_payload.interviewer_feedback,
        interview_focus=[
            InterviewFocusRow(area=f.area, important_topics=f.important_topics)
            for f in ai_payload.interview_focus
        ],
        company_expectations=ai_payload.company_expectations,
        selection_status_details=SelectionStatusDetails(
            headline=ai_payload.selection_status_details.headline,
            details=ai_payload.selection_status_details.details,
        ),
        overall_rating=ai_payload.overall_rating,
        rating_disclaimer=ai_payload.rating_disclaimer,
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
    """Generate a structured RSA report from the interview transcript."""
    user_prompt = (
        f"Company Name (verified): {company_name.strip()}\n"
        f"Student Name (verified): {student_name.strip()}\n\n"
        "Evaluate the following interview transcript and produce the structured RSA report.\n"
        "CRITICAL: Candidate Answer must list ONLY what the candidate actually mentioned—never infer or expand.\n\n"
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
