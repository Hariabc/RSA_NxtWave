"""Pydantic schemas for Round Summary Assessment (RSA) reports and API payloads."""

import re
from typing import Literal
from pydantic import BaseModel, Field, field_validator


REPORT_TITLE = "RSA – Student Interview Performance & Feedback Report"


def _clean_text(value: str | None, fallback: str = "Not specified") -> str:
    if value is None:
        return fallback
    cleaned = str(value).strip()
    return cleaned if cleaned else fallback


def _clean_str_list(values: list[str] | str | None) -> list[str]:
    if not values:
        return []
    if isinstance(values, str):
        return [line.strip(" -•\t") for line in values.splitlines() if line.strip(" -•\t")]
    return [str(item).strip() for item in values if item and str(item).strip()]


class StudentInformation(BaseModel):
    student_name: str = Field(min_length=1, max_length=200)
    company: str = Field(min_length=1, max_length=200)
    role: str = Field(default="Not specified", max_length=250)
    interview_rounds: str = Field(default="Not specified", max_length=250)
    final_status: str = Field(default="Unclear", max_length=150)
    status_summary: str = Field(default="Not specified")

    @field_validator("student_name", "company")
    @classmethod
    def require_non_empty(cls, v: str) -> str:
        cleaned = v.strip()
        if not cleaned:
            raise ValueError("Field cannot be empty.")
        return cleaned

    @field_validator("role", "interview_rounds", "status_summary", mode="before")
    @classmethod
    def fallback_not_specified(cls, v: str | None) -> str:
        return _clean_text(v, "Not specified")

    @field_validator("final_status", mode="before")
    @classmethod
    def fallback_status(cls, v: str | None) -> str:
        return _clean_text(v, "Unclear")


class InterviewProcessRow(BaseModel):
    round_name: str = Field(default="Interview Round", max_length=150)
    experience: str = Field(default="Not specified")
    status: str = Field(default="Unclear", max_length=120)

    @field_validator("round_name", mode="before")
    @classmethod
    def clean_round(cls, v: str | None) -> str:
        return _clean_text(v, "Interview Round")

    @field_validator("experience", mode="before")
    @classmethod
    def clean_exp(cls, v: str | None) -> str:
        return _clean_text(v, "Not specified")

    @field_validator("status", mode="before")
    @classmethod
    def clean_status(cls, v: str | None) -> str:
        return _clean_text(v, "Unclear")


class TechnicalQuestionAssessment(BaseModel):
    question: str = Field(min_length=1)
    candidate_answer: list[str] = Field(default_factory=list)
    expected_answer: list[str] = Field(default_factory=list)
    rating: str = Field(default="Not Independently Assessed", max_length=80)

    @field_validator("question")
    @classmethod
    def clean_question(cls, v: str) -> str:
        cleaned = v.strip()
        if not cleaned:
            raise ValueError("Question text cannot be empty.")
        return cleaned

    @field_validator("candidate_answer", "expected_answer", mode="before")
    @classmethod
    def clean_answer_bullets(cls, v: list[str] | str | None) -> list[str]:
        return _clean_str_list(v)

    @field_validator("rating", mode="before")
    @classmethod
    def normalize_question_rating(cls, v: str | float | int | None) -> str:
        if v is None:
            return "Not Independently Assessed"
        if isinstance(v, (int, float)):
            score = float(v)
            if 0.0 <= score <= 5.0:
                return f"{score:g}/5"
            return "Not Independently Assessed"
        text = str(v).strip()
        if not text or text.lower() in {"not rated", "n/a", "na", "none", "not specified"}:
            return "Not Independently Assessed"
        match = re.fullmatch(r"([0-5](?:\.[0-9])?)\s*(?:/\s*5)?", text)
        if match:
            score = float(match.group(1))
            if 0.0 <= score <= 5.0:
                return f"{score:g}/5"
        return text


class PracticalRoundAssessment(BaseModel):
    title: str = Field(default="Live Coding / Practical Round Assessment", max_length=200)
    candidate_explanation: list[str] = Field(default_factory=list)
    assessment: str = Field(default="Not specified")

    @field_validator("title", mode="before")
    @classmethod
    def clean_title(cls, v: str | None) -> str:
        return _clean_text(v, "Live Coding / Practical Round Assessment")

    @field_validator("candidate_explanation", mode="before")
    @classmethod
    def clean_exp(cls, v: list[str] | str | None) -> list[str]:
        return _clean_str_list(v)

    @field_validator("assessment", mode="before")
    @classmethod
    def clean_assessment(cls, v: str | None) -> str:
        return _clean_text(v, "Not specified")


class InterviewFocusRow(BaseModel):
    area: str = Field(default="Area", max_length=150)
    important_topics: str = Field(default="Not specified")

    @field_validator("area", mode="before")
    @classmethod
    def clean_area(cls, v: str | None) -> str:
        return _clean_text(v, "Area")

    @field_validator("important_topics", mode="before")
    @classmethod
    def clean_topics(cls, v: str | list[str] | None) -> str:
        if isinstance(v, list):
            joined = ", ".join(str(x).strip() for x in v if x and str(x).strip())
            return joined or "Not specified"
        return _clean_text(v, "Not specified")


class SelectionStatusDetails(BaseModel):
    headline: str = Field(default="Unclear", max_length=200)
    details: list[str] = Field(default_factory=list)

    @field_validator("headline", mode="before")
    @classmethod
    def clean_headline(cls, v: str | None) -> str:
        return _clean_text(v, "Unclear")

    @field_validator("details", mode="before")
    @classmethod
    def clean_details(cls, v: list[str] | str | None) -> list[str]:
        return _clean_str_list(v)


class RSAReport(BaseModel):
    report_title: str = Field(default=REPORT_TITLE)
    student_info: StudentInformation
    interview_process: list[InterviewProcessRow] = Field(default_factory=list)
    technical_questions: list[TechnicalQuestionAssessment] = Field(default_factory=list)
    practical_round_assessments: list[PracticalRoundAssessment] = Field(default_factory=list)
    interviewer_feedback: list[str] = Field(default_factory=list)
    interview_focus: list[InterviewFocusRow] = Field(default_factory=list)
    company_expectations: list[str] = Field(default_factory=list)
    selection_status_details: SelectionStatusDetails = Field(default_factory=SelectionStatusDetails)
    overall_rating: str = Field(default="Not rated", max_length=50)
    rating_disclaimer: str = Field(
        default="Based on the technical answers and project explanations shared during this call; this is not an official company score."
    )
    final_remark: str = Field(default="Not specified")
    human_remarks: list[str] = Field(default_factory=list)

    @field_validator("report_title", mode="before")
    @classmethod
    def ensure_title(cls, v: str | None) -> str:
        return _clean_text(v, REPORT_TITLE)

    @field_validator("rating_disclaimer", "final_remark", mode="before")
    @classmethod
    def clean_paragraphs(cls, v: str | None) -> str:
        return _clean_text(v, "Not specified")

    @field_validator("interviewer_feedback", "company_expectations", "human_remarks", mode="before")
    @classmethod
    def clean_lists(cls, v: list[str] | str | None) -> list[str]:
        return _clean_str_list(v)

    @field_validator("overall_rating", mode="before")
    @classmethod
    def normalize_rating(cls, v: str | float | int | None) -> str:
        if v is None:
            return "Not rated"
        if isinstance(v, (int, float)):
            score = float(v)
            if 0.0 < score <= 5.0:
                return f"{score:.1f}/5" if score % 1 != 0 or score in {1.0, 2.0, 3.0, 4.0, 5.0} else f"{score:g}/5"
            return "Not rated"
        text = str(v).strip()
        if not text or text.lower() in {"not rated", "n/a", "na", "none", "not specified"}:
            return "Not rated"
        match = re.fullmatch(r"([0-5](?:\.[0-9])?)\s*(?:/\s*5)?", text)
        if match:
            score = float(match.group(1))
            if 0.0 < score <= 5.0:
                return f"{score:.1f}/5"
            return "Not rated"
        return text


class ProcessResponse(BaseModel):
    transcript: str
    report: RSAReport


class ExportStudentRequest(BaseModel):
    company_name: str = Field(min_length=1, max_length=200)
    report: RSAReport

    @field_validator("company_name")
    @classmethod
    def clean_company(cls, v: str) -> str:
        cleaned = v.strip()
        if not cleaned:
            raise ValueError("Company name is required.")
        return cleaned


class ExportMasterRequest(BaseModel):
    company_name: str = Field(min_length=1, max_length=200)
    reports: list[RSAReport] = Field(min_length=1)

    @field_validator("company_name")
    @classmethod
    def clean_company(cls, v: str) -> str:
        cleaned = v.strip()
        if not cleaned:
            raise ValueError("Company name is required.")
        return cleaned


class HealthResponse(BaseModel):
    status: Literal["ok"]
    service: str
    ai_provider: str
    ai_configured: bool
    google_client_id: str = ""
    max_upload_mb: int
    stateless: bool
