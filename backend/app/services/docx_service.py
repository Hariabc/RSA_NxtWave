"""Word (.docx) generation matching the 9-section RSA Master Prompt format."""

from io import BytesIO
from docx import Document
from docx.enum.table import WD_TABLE_ALIGNMENT, WD_ALIGN_VERTICAL
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement, parse_xml
from docx.oxml.ns import nsdecls, qn
from docx.shared import Inches, Pt, RGBColor
from fastapi import HTTPException, status

from app.schemas import DEFAULT_RATING_DISCLAIMER, REPORT_TITLE, RSAReport

NAVY_HEX = "303E6C"
LIGHT_BG_HEX = "F6F7FB"
BORDER_HEX = "D8DEE9"

BLACK_RGB = RGBColor(0x11, 0x18, 0x27)
NAVY_RGB = RGBColor(0x30, 0x3E, 0x6C)
MUTED_RGB = RGBColor(0x4B, 0x55, 0x63)


def _set_cell_shading(cell, fill_hex: str) -> None:
    shading = parse_xml(f'<w:shd {nsdecls("w")} w:fill="{fill_hex}"/>')
    cell._tc.get_or_add_tcPr().append(shading)


def _set_cell_margins(cell, top: int = 80, bottom: int = 80, left: int = 120, right: int = 120) -> None:
    tc_pr = cell._tc.get_or_add_tcPr()
    tc_mar = OxmlElement("w:tcMar")
    for side, val in (("top", top), ("bottom", bottom), ("left", left), ("right", right)):
        node = OxmlElement(f"w:{side}")
        node.set(qn("w:w"), str(val))
        node.set(qn("w:type"), "dxa")
        tc_mar.append(node)
    tc_pr.append(tc_mar)


def _set_table_borders(table, border_hex: str = BORDER_HEX) -> None:
    tbl_pr = table._tbl.tblPr
    borders = parse_xml(
        f'<w:tblBorders {nsdecls("w")}>'
        f'<w:top w:val="single" w:sz="4" w:space="0" w:color="{border_hex}"/>'
        f'<w:bottom w:val="single" w:sz="4" w:space="0" w:color="{border_hex}"/>'
        f'<w:left w:val="single" w:sz="4" w:space="0" w:color="{border_hex}"/>'
        f'<w:right w:val="single" w:sz="4" w:space="0" w:color="{border_hex}"/>'
        f'<w:insideH w:val="single" w:sz="4" w:space="0" w:color="{border_hex}"/>'
        f'<w:insideV w:val="single" w:sz="4" w:space="0" w:color="{border_hex}"/>'
        f"</w:tblBorders>"
    )
    tbl_pr.append(borders)


def _status_colors(status_text: str) -> tuple[str, RGBColor]:
    lower = (status_text or "").lower()
    if "selected" in lower or "cleared" in lower or "offer" in lower:
        return "ECFDF5", RGBColor(0x06, 0x5F, 0x46)
    if "rejected" in lower:
        return "FFF1F2", RGBColor(0x9F, 0x12, 0x39)
    if "hold" in lower or "waiting" in lower or "pending" in lower:
        return "FFFBEB", RGBColor(0x92, 0x40, 0x0E)
    return LIGHT_BG_HEX, NAVY_RGB


def _configure_document() -> Document:
    doc = Document()
    for section in doc.sections:
        section.top_margin = Inches(0.8)
        section.bottom_margin = Inches(0.8)
        section.left_margin = Inches(0.85)
        section.right_margin = Inches(0.85)

        footer_para = section.footer.paragraphs[0]
        footer_para.alignment = WD_ALIGN_PARAGRAPH.CENTER
        footer_run = footer_para.add_run("RSA Studio – Student Interview Performance & Feedback Report")
        footer_run.font.name = "Arial"
        footer_run.font.size = Pt(8.5)
        footer_run.font.color.rgb = MUTED_RGB

    normal_style = doc.styles["Normal"]
    normal_style.font.name = "Arial"
    normal_style.font.size = Pt(10.5)
    normal_style.font.color.rgb = BLACK_RGB
    return doc


def _add_h1(doc: Document, title: str) -> None:
    para = doc.add_paragraph()
    para.paragraph_format.space_before = Pt(0)
    para.paragraph_format.space_after = Pt(8)
    para.paragraph_format.keep_with_next = True
    run = para.add_run(title)
    run.bold = True
    run.font.name = "Arial"
    run.font.size = Pt(17)
    run.font.color.rgb = NAVY_RGB


def _add_h2(doc: Document, title: str) -> None:
    para = doc.add_paragraph()
    para.paragraph_format.space_before = Pt(12)
    para.paragraph_format.space_after = Pt(5)
    para.paragraph_format.keep_with_next = True
    run = para.add_run(title)
    run.bold = True
    run.font.name = "Arial"
    run.font.size = Pt(13)
    run.font.color.rgb = NAVY_RGB


def _add_h3(doc: Document, title: str) -> None:
    para = doc.add_paragraph()
    para.paragraph_format.space_before = Pt(9)
    para.paragraph_format.space_after = Pt(3)
    para.paragraph_format.keep_with_next = True
    run = para.add_run(title)
    run.bold = True
    run.font.name = "Arial"
    run.font.size = Pt(11)
    run.font.color.rgb = BLACK_RGB


def _add_label_line(doc: Document, label: str, value: str, space_after: float = 3) -> None:
    para = doc.add_paragraph()
    para.paragraph_format.space_before = Pt(0)
    para.paragraph_format.space_after = Pt(space_after)
    para.paragraph_format.line_spacing = 1.15
    r_label = para.add_run(f"{label}: ")
    r_label.bold = True
    r_label.font.name = "Arial"
    r_label.font.size = Pt(10.5)
    r_label.font.color.rgb = BLACK_RGB

    r_val = para.add_run((value or "").strip() or "Not specified")
    r_val.font.name = "Arial"
    r_val.font.size = Pt(10.5)
    r_val.font.color.rgb = BLACK_RGB


def _add_bold_line(
    doc: Document,
    text: str,
    size: float = 10.5,
    color: RGBColor = BLACK_RGB,
    space_before: float = 4,
    space_after: float = 2,
) -> None:
    para = doc.add_paragraph()
    para.paragraph_format.space_before = Pt(space_before)
    para.paragraph_format.space_after = Pt(space_after)
    para.paragraph_format.keep_with_next = True
    run = para.add_run(text)
    run.bold = True
    run.font.name = "Arial"
    run.font.size = Pt(size)
    run.font.color.rgb = color


def _add_body(doc: Document, text: str, space_after: float = 5, italic: bool = False) -> None:
    lines = [line.strip() for line in (text or "").splitlines() if line.strip()]
    if not lines:
        lines = ["Not specified"]
    for idx, line in enumerate(lines):
        para = doc.add_paragraph()
        para.paragraph_format.space_before = Pt(0)
        para.paragraph_format.space_after = Pt(space_after if idx == len(lines) - 1 else 3)
        para.paragraph_format.line_spacing = 1.15
        run = para.add_run(line)
        run.italic = italic
        run.font.name = "Arial"
        run.font.size = Pt(10.5)
        run.font.color.rgb = MUTED_RGB if italic else BLACK_RGB


def _add_bullet_list(doc: Document, items: list[str], empty_fallback: str = "Not specified") -> None:
    cleaned = [item.strip(" -•*\t") for item in items if item and item.strip(" -•*\t")]
    if not cleaned:
        _add_body(doc, empty_fallback)
        return
    for item in cleaned:
        para = doc.add_paragraph(style="List Bullet")
        para.paragraph_format.space_before = Pt(0)
        para.paragraph_format.space_after = Pt(2.5)
        para.paragraph_format.line_spacing = 1.15
        run = para.add_run(item)
        run.font.name = "Arial"
        run.font.size = Pt(10.5)
        run.font.color.rgb = BLACK_RGB


def _add_table(
    doc: Document,
    headers: list[str],
    rows: list[list[str]],
    col_widths: list[float],
) -> None:
    table = doc.add_table(rows=len(rows) + 1, cols=len(headers))
    table.alignment = WD_TABLE_ALIGNMENT.CENTER
    table.autofit = False
    _set_table_borders(table)

    header_row = table.rows[0]
    for c_idx, (title, width) in enumerate(zip(headers, col_widths)):
        cell = header_row.cells[c_idx]
        cell.width = Inches(width)
        cell.vertical_alignment = WD_ALIGN_VERTICAL.CENTER
        _set_cell_shading(cell, NAVY_HEX)
        _set_cell_margins(cell, top=90, bottom=90, left=100, right=100)
        p = cell.paragraphs[0]
        p.paragraph_format.space_before = Pt(0)
        p.paragraph_format.space_after = Pt(0)
        r = p.add_run(title)
        r.bold = True
        r.font.name = "Arial"
        r.font.size = Pt(10)
        r.font.color.rgb = RGBColor(0xFF, 0xFF, 0xFF)

    for r_idx, row_vals in enumerate(rows, start=1):
        row = table.rows[r_idx]
        for c_idx, (val, width) in enumerate(zip(row_vals, col_widths)):
            cell = row.cells[c_idx]
            cell.width = Inches(width)
            cell.vertical_alignment = WD_ALIGN_VERTICAL.TOP
            if r_idx % 2 == 0:
                _set_cell_shading(cell, LIGHT_BG_HEX)
            _set_cell_margins(cell, top=80, bottom=80, left=100, right=100)
            p = cell.paragraphs[0]
            p.paragraph_format.space_before = Pt(0)
            p.paragraph_format.space_after = Pt(0)
            p.paragraph_format.line_spacing = 1.15
            r = p.add_run((val or "").strip() or "Not specified")
            r.font.name = "Arial"
            r.font.size = Pt(10)
            r.font.color.rgb = BLACK_RGB


def _add_status_badge_box(doc: Document, status_text: str) -> None:
    fill_hex, text_rgb = _status_colors(status_text)
    table = doc.add_table(rows=1, cols=1)
    table.alignment = WD_TABLE_ALIGNMENT.LEFT
    table.autofit = False
    _set_table_borders(table)
    cell = table.rows[0].cells[0]
    cell.width = Inches(2.6)
    _set_cell_shading(cell, fill_hex)
    _set_cell_margins(cell, top=75, bottom=75, left=130, right=130)
    p = cell.paragraphs[0]
    p.paragraph_format.space_before = Pt(0)
    p.paragraph_format.space_after = Pt(0)
    r = p.add_run(f"Selection Status: {status_text}")
    r.bold = True
    r.font.name = "Arial"
    r.font.size = Pt(10.5)
    r.font.color.rgb = text_rgb

    spacer = doc.add_paragraph()
    spacer.paragraph_format.space_before = Pt(0)
    spacer.paragraph_format.space_after = Pt(4)


def _render_individual_report(
    doc: Document,
    report: RSAReport,
    company_override: str | None = None,
) -> None:
    """Render one candidate's RSA report in the exact 9-section Master Prompt format."""
    company_name = (company_override or report.student_info.company).strip() or report.student_info.company
    info = report.student_info

    _add_h1(doc, report.report_title or REPORT_TITLE)
    _add_label_line(doc, "Candidate Name", info.student_name)
    _add_label_line(doc, "Company", company_name)
    _add_label_line(doc, "Interview Role", info.role)
    _add_label_line(doc, "Interview Round", info.interview_round)
    _add_label_line(doc, "Final Selection Status", info.final_status)
    _add_label_line(doc, "Interview Focus", info.interview_focus, space_after=8)

    # 1. Interview Overview
    _add_h2(doc, "1. Interview Overview")
    _add_body(doc, report.interview_overview)

    # 2. Interview Process
    _add_h2(doc, "2. Interview Process")
    if not report.interview_process:
        _add_body(doc, "No interview rounds were specified.")
    else:
        _add_table(
            doc,
            headers=["Round", "Candidate's Experience", "Status"],
            rows=[[r.round_name, r.experience, r.status] for r in report.interview_process],
            col_widths=[1.8, 3.6, 1.4],
        )

    # 3. Technical Questions and Candidate Assessment
    _add_h2(doc, "3. Technical Questions and Candidate Assessment")
    if not report.technical_questions:
        _add_body(doc, "No technical assessment questions were generated from the provided input.")
    else:
        for idx, qa in enumerate(report.technical_questions, start=1):
            _add_h3(doc, f"Q{idx}. {qa.question.strip()}")
            _add_bold_line(doc, "Candidate's Response:")
            _add_bullet_list(doc, qa.candidate_response, empty_fallback="Not specified.")
            _add_bold_line(doc, "Expected Understanding:")
            _add_bullet_list(doc, qa.expected_understanding)
            _add_label_line(doc, "Rating", qa.rating, space_after=6)

    # 4. Interviewer Feedback
    _add_h2(doc, "4. Interviewer Feedback")
    _add_bullet_list(doc, report.interviewer_feedback)

    # 5. Key Areas Requiring Improvement
    _add_h2(doc, "5. Key Areas Requiring Improvement")
    if not report.improvement_areas:
        _add_body(doc, "Not specified")
    else:
        _add_table(
            doc,
            headers=["Technical Area", "Areas for Improvement"],
            rows=[[row.technical_area, row.areas_for_improvement] for row in report.improvement_areas],
            col_widths=[2.2, 4.6],
        )

    # 6. Company Expectations
    _add_h2(doc, "6. Company Expectations")
    _add_bullet_list(doc, report.company_expectations)

    # 7. Final Assessment
    _add_h2(doc, "7. Final Assessment")
    _add_status_badge_box(doc, report.final_assessment.status_badge or info.final_status)
    _add_body(doc, report.final_assessment.summary)

    # 8. Overall Performance Rating
    _add_h2(doc, "8. Overall Performance Rating")
    _add_bold_line(doc, report.overall_rating or "Provisional", size=13, color=NAVY_RGB, space_before=0, space_after=3)
    _add_body(doc, report.rating_explanation, space_after=4)
    disclaimer = (report.rating_disclaimer or DEFAULT_RATING_DISCLAIMER).strip()
    if disclaimer and disclaimer != "Not specified":
        _add_body(doc, disclaimer, space_after=6, italic=True)

    # 9. Final Remark
    _add_h2(doc, "9. Final Remark")
    _add_body(doc, report.final_remark, space_after=6)

    # Optional Human Remarks
    cleaned_human = [h.strip() for h in (report.human_remarks or []) if h and h.strip()]
    if cleaned_human:
        _add_h2(doc, "Human Remarks")
        _add_bullet_list(doc, cleaned_human)


def build_individual_docx(company_name: str, report: RSAReport) -> bytes:
    """Generate a formatted Word document containing one student's RSA report."""
    try:
        doc = _configure_document()
        _render_individual_report(doc, report, company_override=company_name)
        buffer = BytesIO()
        doc.save(buffer)
        return buffer.getvalue()
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to generate the individual Word document.",
        ) from exc


def build_master_docx(company_name: str, reports: list[RSAReport]) -> bytes:
    """Generate a consolidated company-wise master Word document containing all student reports."""
    if not reports:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="At least one approved student report is required to generate the master report.",
        )

    try:
        doc = _configure_document()

        _add_h1(doc, "RSA – Company-wise Student Interview Performance & Feedback Report")
        _add_label_line(doc, "Company Name", company_name.strip())
        _add_label_line(doc, "Total Students", str(len(reports)), space_after=10)

        _add_h2(doc, "Table of Contents")
        _add_table(
            doc,
            headers=["#", "Candidate Name", "Interview Role", "Interview Round", "Final Selection Status", "Overall Rating"],
            rows=[
                [
                    str(idx),
                    r.student_info.student_name,
                    r.student_info.role,
                    r.student_info.interview_round,
                    r.student_info.final_status,
                    r.overall_rating,
                ]
                for idx, r in enumerate(reports, start=1)
            ],
            col_widths=[0.4, 1.3, 1.4, 1.4, 1.4, 0.9],
        )

        for report in reports:
            doc.add_page_break()
            _render_individual_report(doc, report, company_override=company_name)

        buffer = BytesIO()
        doc.save(buffer)
        return buffer.getvalue()
    except HTTPException:
        raise
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to generate the consolidated master Word document.",
        ) from exc
