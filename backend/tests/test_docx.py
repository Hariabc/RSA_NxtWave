"""Tests for individual and master Word (.docx) generation."""

from io import BytesIO
from docx import Document

from app.schemas import (
    InterviewFocusRow,
    InterviewProcessRow,
    PracticalRoundAssessment,
    RSAReport,
    SelectionStatusDetails,
    StudentInformation,
    TechnicalQuestionAssessment,
)
from app.services.docx_service import build_individual_docx, build_master_docx


def _sample_report(student_name: str, status: str, rating: str) -> RSAReport:
    return RSAReport(
        student_info=StudentInformation(
            student_name=student_name,
            company="Brainwave World",
            role="Full Stack Developer (MERN-focused, based on candidate's stated domain)",
            interview_rounds="Screening Round, Technical Round 1, Live Coding Round",
            final_status=status,
            status_summary="Cleared screening and TR1; completed live coding round and awaiting managerial round.",
        ),
        interview_process=[
            InterviewProcessRow(round_name="Initial Screening", experience="Resume and profile screening", status="Cleared"),
            InterviewProcessRow(round_name="Technical Round 1", experience="Resume, projects, and technical skills", status="Cleared"),
            InterviewProcessRow(round_name="Live Coding Round", experience="GitHub repo CSS modifications", status="Completed"),
        ],
        technical_questions=[
            TechnicalQuestionAssessment(
                question="What is Context API in React?",
                candidate_answer=[
                    "Explained Context API as a way to share common data across multiple React components.",
                    "Mentioned createContext, Provider, and useContext.",
                ],
                expected_answer=[
                    "Share data across components without prop drilling.",
                    "createContext(), Provider, and useContext() workflow.",
                ],
                rating="4.5/5",
            )
        ],
        practical_round_assessments=[
            PracticalRoundAssessment(
                title="Live Coding Round Assessment",
                candidate_explanation=[
                    "Company shared a GitHub repository.",
                    "Edited CSS backgrounds and obtained expected output.",
                ],
                assessment="Focused on practical repository setup and frontend CSS modifications.",
            )
        ],
        interviewer_feedback=[
            "Good understanding of MERN stack development and React concepts.",
            "Cloud and DevOps knowledge is mostly theoretical.",
        ],
        interview_focus=[
            InterviewFocusRow(area="MERN Stack", important_topics="React, Node.js, Express.js, MongoDB"),
            InterviewFocusRow(area="React", important_topics="Context API, useContext, prop drilling"),
        ],
        company_expectations=[
            "Strong understanding of resume projects and individual contributions.",
            "Practical ability to work with an existing GitHub repository.",
        ],
        selection_status_details=SelectionStatusDetails(
            headline="Awaiting Managerial Round Update",
            details=["Cleared screening and TR1.", "Completed live coding round."],
        ),
        overall_rating=rating,
        rating_disclaimer="Based on the technical answers and project explanation available in this analysis call, not an official company score.",
        final_remark="Demonstrated good MERN stack knowledge and clear React Context API understanding.",
        human_remarks=["Good Communication", "Project explained very well"],
    )


def _extract_all_text(doc: Document) -> str:
    parts = [p.text for p in doc.paragraphs if p.text]
    for table in doc.tables:
        for row in table.rows:
            for cell in row.cells:
                parts.append(cell.text)
    return "\n".join(parts)


def test_individual_docx_contains_reframed_sections():
    report = _sample_report("Sohil", "Awaiting Update", "4.0/5")
    docx_bytes = build_individual_docx("Brainwave World", report)
    doc = Document(BytesIO(docx_bytes))
    full_text = _extract_all_text(doc)

    expected_markers = [
        "Candidate Name: Sohil",
        "Company: Brainwave World",
        "Interview Role: Full Stack Developer",
        "Interview Rounds: Screening Round, Technical Round 1, Live Coding Round",
        "Selection Status: Awaiting Update",
        "Interview Process",
        "Technical Questions and Candidate Assessment",
        'Q1: "What is Context API in React?"',
        "Candidate Answer:",
        "Expected Answer:",
        "Rating: 4.5/5",
        "Live Coding Round Assessment",
        "Interviewer Feedback",
        "Interview Focus",
        "Company Expectations",
        "Selection Status",
        "Final Rating",
        "4.0/5",
        "Final Remark",
        "Human Remarks",
        "Good Communication",
    ]
    for marker in expected_markers:
        assert marker in full_text


def test_master_docx_contains_toc_page_breaks_and_all_students():
    reports = [
        _sample_report("Akash", "Rejected", "3.0/5"),
        _sample_report("Sohil", "Awaiting Update", "4.0/5"),
        _sample_report("Yuvaraj", "Selected", "4.5/5"),
    ]
    docx_bytes = build_master_docx("Brainwave World", reports)
    doc = Document(BytesIO(docx_bytes))
    full_text = _extract_all_text(doc)

    assert "RSA – Company-wise Student Interview Performance & Feedback Report" in full_text
    assert "Table of Contents" in full_text
    assert "Akash" in full_text
    assert "Sohil" in full_text
    assert "Yuvaraj" in full_text
    assert "Awaiting Update" in full_text

    xml_str = doc.element.xml
    assert xml_str.count('w:type="page"') == 3
