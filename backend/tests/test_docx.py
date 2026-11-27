"""Tests for individual and master Word (.docx) generation."""

from io import BytesIO
from docx import Document

from app.schemas import (
    DEFAULT_RATING_DISCLAIMER,
    FinalAssessmentSection,
    ImprovementAreaRow,
    InterviewProcessRow,
    RSAReport,
    StudentInformation,
    TechnicalQuestionAssessment,
)
from app.services.docx_service import build_individual_docx, build_master_docx


def _sample_report(student_name: str, status: str, rating: str) -> RSAReport:
    return RSAReport(
        student_info=StudentInformation(
            student_name=student_name,
            company="Nextware",
            role="AI / Python Developer",
            interview_round="Technical Round 1",
            final_status=status,
            interview_focus="Python, RAG Pipelines, LangGraph, DSA",
        ),
        interview_overview=f"{student_name} attended Technical Round 1 at Nextware for the AI / Python Developer position.",
        interview_process=[
            InterviewProcessRow(round_name="Technical Round 1", experience="AI, RAG, and coding evaluation", status=status),
        ],
        technical_questions=[
            TechnicalQuestionAssessment(
                question="How do you handle RAG data refresh strategies?",
                candidate_response=[
                    "Mentioned re-indexing documents periodically.",
                    "Could not explain incremental chunk updates or metadata versioning.",
                ],
                expected_understanding=[
                    "Use incremental ingestion pipelines triggered by webhooks or change detection.",
                    "Maintain document hashes, chunk IDs, and vector upsert/delete operations.",
                ],
                rating="2/5",
            )
        ],
        interviewer_feedback=[
            "Demonstrated familiarity with Python and LangChain tooling.",
            "Lacked depth on incremental RAG refresh and conditional LangGraph state routing.",
            "RSA analysis notes incomplete coding responses.",
            "Basic conceptual clarity was present, but practical architecture depth was limited.",
            "Needs structured problem-solving explanations during follow-up probing.",
        ],
        improvement_areas=[
            ImprovementAreaRow(
                technical_area="RAG Architecture",
                areas_for_improvement="Incremental indexing, vector deletion/upsert, hybrid retrieval",
            ),
            ImprovementAreaRow(
                technical_area="DSA & Coding",
                areas_for_improvement="Timed array/string problems and complexity analysis",
            ),
        ],
        company_expectations=[
            "Hands-on Python development with LLM orchestration libraries.",
            "Practical understanding of RAG data pipelines and vector databases.",
            "Clear explanation of conditional workflow routing.",
            "Consistent problem-solving speed in live coding.",
            "Strong communication of architectural trade-offs.",
        ],
        final_assessment=FinalAssessmentSection(
            status_badge=status,
            summary=f"{student_name} completed Technical Round 1 with basic familiarity but lacked implementation depth.",
        ),
        overall_rating=rating,
        rating_explanation="Derived from overall depth across RAG architecture, workflow routing, and coding execution.",
        rating_disclaimer=DEFAULT_RATING_DISCLAIMER,
        final_remark=f"{student_name} showed introductory familiarity with AI tooling but must strengthen practical RAG and coding depth.",
    )


def _extract_all_text(doc: Document) -> str:
    parts = [p.text for p in doc.paragraphs if p.text]
    for table in doc.tables:
        for row in table.rows:
            for cell in row.cells:
                parts.append(cell.text)
    return "\n".join(parts)


def test_individual_docx_contains_all_9_sections():
    report = _sample_report("Hariprasad", "Rejected", "2/5")
    docx_bytes = build_individual_docx("Nextware", report)
    doc = Document(BytesIO(docx_bytes))
    full_text = _extract_all_text(doc)

    expected_markers = [
        "RSA – Student Interview Performance & Feedback Report",
        "Candidate Name: Hariprasad",
        "Company: Nextware",
        "Interview Role: AI / Python Developer",
        "Interview Round: Technical Round 1",
        "Final Selection Status: Rejected",
        "Interview Focus: Python, RAG Pipelines, LangGraph, DSA",
        "1. Interview Overview",
        "2. Interview Process",
        "3. Technical Questions and Candidate Assessment",
        "Q1. How do you handle RAG data refresh strategies?",
        "Candidate's Response:",
        "Expected Understanding:",
        "Rating: 2/5",
        "4. Interviewer Feedback",
        "5. Key Areas Requiring Improvement",
        "6. Company Expectations",
        "7. Final Assessment",
        "Selection Status: Rejected",
        "8. Overall Performance Rating",
        "2/5",
        DEFAULT_RATING_DISCLAIMER,
        "9. Final Remark",
    ]
    for marker in expected_markers:
        assert marker in full_text


def test_master_docx_contains_toc_page_breaks_and_all_students():
    reports = [
        _sample_report("Hariprasad", "Rejected", "2/5"),
        _sample_report("Sohil", "Waiting for Update", "Provisional"),
        _sample_report("Yuvaraj", "Selected", "4/5"),
    ]
    docx_bytes = build_master_docx("Nextware", reports)
    doc = Document(BytesIO(docx_bytes))
    full_text = _extract_all_text(doc)

    assert "RSA – Company-wise Student Interview Performance & Feedback Report" in full_text
    assert "Table of Contents" in full_text
    assert "Hariprasad" in full_text
    assert "Sohil" in full_text
    assert "Yuvaraj" in full_text
    assert "Waiting for Update" in full_text

    xml_str = doc.element.xml
    assert xml_str.count('w:type="page"') == 3
