"""Pydantic schemas for the 9-section RSA Student Interview Performance & Feedback Report."""

import re
from typing import Literal
from pydantic import BaseModel, Field, field_validator


REPORT_TITLE = "RSA – Student Interview Performance & Feedback Report"
DEFAULT_RATING_DISCLAIMER = (
    "The rating is an indicative assessment based solely on the candidate's reported responses "
    "and does not represent the company's official evaluation."
)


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
    interview_round: str = Field(default="Not specified", max_length=250)
    final_status: str = Field(default="Waiting for Update", max_length=150)
    interview_focus: str = Field(default="Not specified")

    @field_validator("student_name", "company")
    @classmethod
    def require_non_empty(cls, v: str) -> str:
        cleaned = v.strip()
        if not cleaned:
            raise ValueError("Field cannot be empty.")
        return cleaned

    @field_validator("role", "interview_round", "interview_focus", mode="before")
    @classmethod
    def fallback_not_specified(cls, v: str | list[str] | None) -> str:
        if isinstance(v, list):
            joined = ", ".join(str(x).strip() for x in v if x and str(x).strip())
            return joined or "Not specified"
        return _clean_text(v, "Not specified")

    @field_validator("final_status", mode="before")
    @classmethod
    def fallback_status(cls, v: str | None) -> str:
        return _clean_text(v, "Waiting for Update")


class InterviewProcessRow(BaseModel):
    round_name: str = Field(default="Not specified", max_length=150)
    experience: str = Field(default="Not specified")
    status: str = Field(default="Pending", max_length=120)

    @field_validator("round_name", "experience", mode="before")
    @classmethod
    def clean_fields(cls, v: str | None) -> str:
        return _clean_text(v, "Not specified")

    @field_validator("status", mode="before")
    @classmethod
    def clean_status(cls, v: str | None) -> str:
        return _clean_text(v, "Pending")


class TechnicalQuestionAssessment(BaseModel):
    question: str = Field(min_length=1)
    candidate_response: list[str] = Field(default_factory=list)
    expected_understanding: list[str] = Field(default_factory=list)
    rating: str = Field(default="Provisional", max_length=80)

    @field_validator("question")
    @classmethod
    def clean_question(cls, v: str) -> str:
        cleaned = v.strip()
        if not cleaned:
            raise ValueError("Question text cannot be empty.")
        return cleaned

    @field_validator("candidate_response", "expected_understanding", mode="before")
    @classmethod
    def clean_answer_bullets(cls, v: list[str] | str | None) -> list[str]:
        return _clean_str_list(v)

    @field_validator("rating", mode="before")
    @classmethod
    def normalize_question_rating(cls, v: str | float | int | None) -> str:
        if v is None:
            return "Provisional"
        if isinstance(v, (int, float)):
            score = float(v)
            if 0.0 <= score <= 5.0:
                return f"{score:g}/5"
            return "Provisional"
        text = str(v).strip()
        if not text or text.lower() in {"not rated", "n/a", "na", "none", "not specified"}:
            return "Provisional"
        match = re.fullmatch(r"([0-5](?:\.[0-9])?)\s*(?:/\s*5)?", text)
        if match:
            score = float(match.group(1))
            if 0.0 <= score <= 5.0:
                return f"{score:g}/5"
        return text


class ImprovementAreaRow(BaseModel):
    technical_area: str = Field(default="Not specified", max_length=200)
    areas_for_improvement: str = Field(default="Not specified")

    @field_validator("technical_area", "areas_for_improvement", mode="before")
    @classmethod
    def clean_fields(cls, v: str | None) -> str:
        return _clean_text(v, "Not specified")


class FinalAssessmentSection(BaseModel):
    status_badge: str = Field(default="Waiting for Update", max_length=120)
    summary: str = Field(default="Not specified")

    @field_validator("status_badge", mode="before")
    @classmethod
    def clean_badge(cls, v: str | None) -> str:
        return _clean_text(v, "Waiting for Update")

    @field_validator("summary", mode="before")
    @classmethod
    def clean_summary(cls, v: str | None) -> str:
        return _clean_text(v, "Not specified")


class RSAReport(BaseModel):
    report_title: str = Field(default=REPORT_TITLE)
    student_info: StudentInformation
    interview_overview: str = Field(default="Not specified")
    interview_process: list[InterviewProcessRow] = Field(default_factory=list)
    technical_questions: list[TechnicalQuestionAssessment] = Field(default_factory=list)
    interviewer_feedback: list[str] = Field(default_factory=list)
    improvement_areas: list[ImprovementAreaRow] = Field(default_factory=list)
    company_expectations: list[str] = Field(default_factory=list)
    final_assessment: FinalAssessmentSection = Field(default_factory=FinalAssessmentSection)
    overall_rating: str = Field(default="Provisional", max_length=80)
    rating_explanation: str = Field(default="Not specified")
    rating_disclaimer: str = Field(default=DEFAULT_RATING_DISCLAIMER)
    final_remark: str = Field(default="Not specified")
    human_remarks: list[str] = Field(default_factory=list)

    @field_validator("report_title", mode="before")
    @classmethod
    def ensure_title(cls, v: str | None) -> str:
        return _clean_text(v, REPORT_TITLE)

    @field_validator("interview_overview", "rating_explanation", "rating_disclaimer", "final_remark", mode="before")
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
            return "Provisional"
        if isinstance(v, (int, float)):
            score = float(v)
            if 0.0 <= score <= 5.0:
                return f"{score:g}/5"
            return "Provisional"
        text = str(v).strip()
        if not text or text.lower() in {"not rated", "n/a", "na", "none", "not specified"}:
            return "Provisional"
        match = re.fullmatch(r"([0-5](?:\.[0-9])?)\s*(?:/\s*5)?", text)
        if match:
            score = float(match.group(1))
            if 0.0 <= score <= 5.0:
                return f"{score:g}/5"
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
