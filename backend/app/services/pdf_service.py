import io
from pathlib import Path
from typing import Any, Dict, List, Optional

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import (
    Image,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)

NAVY = colors.HexColor("#0F2544")
NAVY_LIGHT = colors.HexColor("#1E3A5F")
TEAL = colors.HexColor("#0D9488")
TEAL_BG = colors.HexColor("#F0FDFA")
SLATE_BG = colors.HexColor("#F8FAFC")
BORDER = colors.HexColor("#CBD5E1")
TEXT_DARK = colors.HexColor("#0F172A")
TEXT_MUTED = colors.HexColor("#475569")

LOGO_PATH = Path(__file__).resolve().parent.parent / "assets" / "taqwa-logo.jpg"


def compute_grade(percentage: float, board: str = "SSC") -> str:
    b = board.upper()
    if b == "CBSE":
        if percentage >= 91:
            return "A1"
        if percentage >= 81:
            return "A2"
        if percentage >= 71:
            return "B1"
        if percentage >= 61:
            return "B2"
        if percentage >= 51:
            return "C1"
        if percentage >= 41:
            return "C2"
        if percentage >= 33:
            return "D"
        return "E (Needs Improvement)"
    if b == "ICSE":
        if percentage >= 90:
            return "1 (Distinction)"
        if percentage >= 80:
            return "2 (Very Good)"
        if percentage >= 70:
            return "3 (Good)"
        if percentage >= 60:
            return "4 (Above Average)"
        if percentage >= 50:
            return "5 (Average)"
        if percentage >= 35:
            return "6 (Pass)"
        return "7 (Needs Improvement)"
    # SSC / HSC
    if percentage >= 75:
        return "Distinction (A+)"
    if percentage >= 60:
        return "First Class (A)"
    if percentage >= 50:
        return "Second Class (B)"
    if percentage >= 35:
        return "Pass (C)"
    return "Needs Improvement"


def generate_report_card_pdf(
    *,
    institute: Dict[str, Any],
    student: Dict[str, Any],
    exam: Dict[str, Any],
    subject_rows: List[Dict[str, Any]],
    summary: Dict[str, Any],
    attendance_percent: float,
    teacher_remarks: str,
    principal_remarks: str,
    student_photo_path: Optional[Path] = None,
) -> bytes:
    buffer = io.BytesIO()
    doc = SimpleDocTemplate(
        buffer,
        pagesize=A4,
        leftMargin=16 * mm,
        rightMargin=16 * mm,
        topMargin=14 * mm,
        bottomMargin=14 * mm,
    )
    styles = getSampleStyleSheet()
    title_style = ParagraphStyle(
        "TaqwaTitle", parent=styles["Heading1"], fontSize=16, textColor=colors.white, leading=20
    )
    sub_style = ParagraphStyle(
        "TaqwaSub", parent=styles["Normal"], fontSize=8.5, textColor=colors.HexColor("#CBD5E1"), leading=12
    )
    section_style = ParagraphStyle(
        "SectionHead", parent=styles["Heading3"], fontSize=10.5, textColor=NAVY, spaceBefore=8, spaceAfter=4
    )
    body_style = ParagraphStyle("Body", parent=styles["Normal"], fontSize=9, textColor=TEXT_DARK, leading=13)

    elements = []

    # Header banner with logo
    logo_cell: Any = ""
    if LOGO_PATH.exists():
        logo_cell = Image(str(LOGO_PATH), width=18 * mm, height=18 * mm)

    board_tpl = exam.get("board_template", "SSC").upper()
    tpl_cfg = (institute.get("report_card_templates") or {}).get(board_tpl, {})
    report_title = tpl_cfg.get("title") or f"{board_tpl} Academic Progress Report"

    header_text = [
        Paragraph(f"<b>{institute['institute_name'].upper()}</b>", title_style),
        Paragraph(institute["address"], sub_style),
        Paragraph(f"Contact: {institute['contact_phone']} | {report_title}", sub_style),
    ]
    header_table = Table([[logo_cell, header_text]], colWidths=[24 * mm, 154 * mm])
    header_table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, -1), NAVY),
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                ("LEFTPADDING", (0, 0), (-1, -1), 10),
                ("RIGHTPADDING", (0, 0), (-1, -1), 10),
                ("TOPPADDING", (0, 0), (-1, -1), 8),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 8),
            ]
        )
    )
    elements.append(header_table)

    # Teal accent bar
    accent = Table([[f"{exam['name']}  •  {exam['category']}  •  Board Format: {board_tpl}"]], colWidths=[178 * mm])
    accent.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, -1), TEAL),
                ("TEXTCOLOR", (0, 0), (-1, -1), colors.white),
                ("FONTNAME", (0, 0), (-1, -1), "Helvetica-Bold"),
                ("FONTSIZE", (0, 0), (-1, -1), 9.5),
                ("ALIGN", (0, 0), (-1, -1), "CENTER"),
                ("TOPPADDING", (0, 0), (-1, -1), 5),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
            ]
        )
    )
    elements.append(accent)
    elements.append(Spacer(1, 5 * mm))

    # Student info block + optional student photo
    info_data = [
        ["Student Name:", student["full_name"], "Student ID:", student["student_code"]],
        ["Class / Division:", student["class_name"], "Board:", student["board"]],
        ["Batch:", student.get("batch_name") or "General", "Attendance:", f"{attendance_percent:.1f}%"],
        ["Guardian:", student["guardian_name"], "Academic Year:", exam.get("academic_year", "")],
    ]
    if student_photo_path and student_photo_path.exists():
        photo_img = Image(str(student_photo_path), width=22 * mm, height=26 * mm)
        info_tbl = Table(info_data, colWidths=[28 * mm, 48 * mm, 28 * mm, 46 * mm])
        info_tbl.setStyle(
            TableStyle(
                [
                    ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),
                    ("FONTNAME", (2, 0), (2, -1), "Helvetica-Bold"),
                    ("FONTSIZE", (0, 0), (-1, -1), 8.5),
                    ("TEXTCOLOR", (0, 0), (-1, -1), TEXT_DARK),
                    ("BACKGROUND", (0, 0), (-1, -1), SLATE_BG),
                    ("GRID", (0, 0), (-1, -1), 0.5, BORDER),
                    ("PADDING", (0, 0), (-1, -1), 5),
                ]
            )
        )
        outer = Table([[info_tbl, photo_img]], colWidths=[152 * mm, 26 * mm])
        outer.setStyle(TableStyle([("VALIGN", (0, 0), (-1, -1), "MIDDLE")]))
        elements.append(outer)
    else:
        info_tbl = Table(info_data, colWidths=[32 * mm, 57 * mm, 32 * mm, 57 * mm])
        info_tbl.setStyle(
            TableStyle(
                [
                    ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),
                    ("FONTNAME", (2, 0), (2, -1), "Helvetica-Bold"),
                    ("FONTSIZE", (0, 0), (-1, -1), 8.5),
                    ("TEXTCOLOR", (0, 0), (-1, -1), TEXT_DARK),
                    ("BACKGROUND", (0, 0), (-1, -1), SLATE_BG),
                    ("GRID", (0, 0), (-1, -1), 0.5, BORDER),
                    ("PADDING", (0, 0), (-1, -1), 5),
                ]
            )
        )
        elements.append(info_tbl)

    elements.append(Spacer(1, 5 * mm))
    elements.append(Paragraph("Scholastic Performance", section_style))

    # Subject marks table
    marks_header = ["Subject", "Max Marks", "Pass Marks", "Marks Obtained", "Percentage", "Grade", "Status"]
    table_rows = [marks_header]
    for r in subject_rows:
        obt = "AB" if r["is_absent"] else f"{r['marks_obtained']:.1f}"
        pct = "0.0%" if r["is_absent"] else f"{r['percentage']:.1f}%"
        table_rows.append(
            [
                r["subject_name"],
                f"{r['max_marks']:.0f}",
                f"{r['passing_marks']:.0f}",
                obt,
                pct,
                r["grade"],
                r["status"],
            ]
        )

    table_rows.append(
        [
            "GRAND TOTAL",
            f"{summary['total_max']:.0f}",
            "-",
            f"{summary['total_obtained']:.1f}",
            f"{summary['percentage']:.2f}%",
            summary["grade"],
            summary["result_status"],
        ]
    )

    marks_tbl = Table(
        table_rows, colWidths=[52 * mm, 19 * mm, 19 * mm, 24 * mm, 22 * mm, 22 * mm, 20 * mm]
    )
    marks_tbl.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), NAVY),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                ("FONTSIZE", (0, 0), (-1, -1), 8.5),
                ("ALIGN", (1, 0), (-1, -1), "CENTER"),
                ("ALIGN", (0, 0), (0, -1), "LEFT"),
                ("ROWBACKGROUNDS", (0, 1), (-1, -2), [colors.white, SLATE_BG]),
                ("BACKGROUND", (0, -1), (-1, -1), TEAL_BG),
                ("FONTNAME", (0, -1), (-1, -1), "Helvetica-Bold"),
                ("TEXTCOLOR", (0, -1), (-1, -1), NAVY),
                ("GRID", (0, 0), (-1, -1), 0.5, BORDER),
                ("PADDING", (0, 0), (-1, -1), 5.5),
            ]
        )
    )
    elements.append(marks_tbl)
    elements.append(Spacer(1, 5 * mm))

    # Summary KPIs
    rank_text = f"#{summary['rank']} / {summary['class_strength']}" if summary.get("show_rank") and summary.get("rank") else "N/A"
    summary_tbl = Table(
        [
            [
                f"Overall Percentage: {summary['percentage']:.2f}%",
                f"Overall Grade: {summary['grade']}",
                f"Class Rank: {rank_text}",
                f"Result: {summary['result_status']}",
            ]
        ],
        colWidths=[46 * mm, 46 * mm, 42 * mm, 44 * mm],
    )
    summary_tbl.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, -1), SLATE_BG),
                ("FONTNAME", (0, 0), (-1, -1), "Helvetica-Bold"),
                ("FONTSIZE", (0, 0), (-1, -1), 8.5),
                ("TEXTCOLOR", (0, 0), (-1, -1), NAVY),
                ("BOX", (0, 0), (-1, -1), 0.75, NAVY),
                ("INNERGRID", (0, 0), (-1, -1), 0.5, BORDER),
                ("PADDING", (0, 0), (-1, -1), 6),
                ("ALIGN", (0, 0), (-1, -1), "CENTER"),
            ]
        )
    )
    elements.append(summary_tbl)
    elements.append(Spacer(1, 5 * mm))

    # Remarks
    elements.append(Paragraph("Remarks & Guidance", section_style))
    remarks_tbl = Table(
        [
            [Paragraph(f"<b>Class Teacher Remarks:</b> {teacher_remarks or 'Consistent effort observed.'}", body_style)],
            [Paragraph(f"<b>Principal Remarks:</b> {principal_remarks or 'Keep striving for academic excellence.'}", body_style)],
        ],
        colWidths=[178 * mm],
    )
    remarks_tbl.setStyle(
        TableStyle(
            [
                ("BOX", (0, 0), (-1, -1), 0.5, BORDER),
                ("INNERGRID", (0, 0), (-1, -1), 0.5, BORDER),
                ("PADDING", (0, 0), (-1, -1), 7),
            ]
        )
    )
    elements.append(remarks_tbl)
    elements.append(Spacer(1, 14 * mm))

    # Signature areas
    sig_tbl = Table(
        [
            ["_________________________", "_________________________", "_________________________"],
            ["Class Teacher Signature", "Parent / Guardian Signature", institute.get("principal_name", "Principal Signature")],
        ],
        colWidths=[59 * mm, 60 * mm, 59 * mm],
    )
    sig_tbl.setStyle(
        TableStyle(
            [
                ("ALIGN", (0, 0), (-1, -1), "CENTER"),
                ("FONTSIZE", (0, 0), (-1, -1), 8.5),
                ("TEXTCOLOR", (0, 1), (-1, 1), TEXT_MUTED),
                ("FONTNAME", (0, 1), (-1, 1), "Helvetica-Bold"),
                ("TOPPADDING", (0, 1), (-1, 1), 4),
            ]
        )
    )
    elements.append(sig_tbl)

    doc.build(elements)
    return buffer.getvalue()


def generate_fee_receipt_pdf(
    *,
    institute: Dict[str, Any],
    receipt: Dict[str, Any],
    student: Dict[str, Any],
    payment: Dict[str, Any],
    fee_summary: Dict[str, Any],
) -> bytes:
    buffer = io.BytesIO()
    doc = SimpleDocTemplate(
        buffer,
        pagesize=A4,
        leftMargin=18 * mm,
        rightMargin=18 * mm,
        topMargin=16 * mm,
        bottomMargin=16 * mm,
    )
    styles = getSampleStyleSheet()
    title_style = ParagraphStyle("TitleW", parent=styles["Heading1"], fontSize=15, textColor=colors.white, leading=19)
    sub_style = ParagraphStyle("SubW", parent=styles["Normal"], fontSize=8.5, textColor=colors.HexColor("#CBD5E1"), leading=12)

    elements = []
    logo_cell: Any = Image(str(LOGO_PATH), width=16 * mm, height=16 * mm) if LOGO_PATH.exists() else ""
    header = Table(
        [
            [
                logo_cell,
                [
                    Paragraph(f"<b>{institute['institute_name'].upper()}</b>", title_style),
                    Paragraph(institute["address"], sub_style),
                    Paragraph(f"Phone: {institute['contact_phone']}  |  OFFICIAL FEE RECEIPT", sub_style),
                ],
            ]
        ],
        colWidths=[22 * mm, 152 * mm],
    )
    header.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, -1), NAVY),
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                ("PADDING", (0, 0), (-1, -1), 9),
            ]
        )
    )
    elements.append(header)
    elements.append(Spacer(1, 6 * mm))

    meta_tbl = Table(
        [
            ["Receipt Number:", receipt["receipt_number"], "Payment Date:", str(payment["payment_date"])],
            ["Student Name:", student["full_name"], "Student ID:", student["student_code"]],
            ["Class:", student["class_name"], "Guardian:", student["guardian_name"]],
            ["Payment Mode:", payment["payment_mode"], "Reference No.:", payment.get("reference_number") or "N/A"],
        ],
        colWidths=[32 * mm, 55 * mm, 32 * mm, 55 * mm],
    )
    meta_tbl.setStyle(
        TableStyle(
            [
                ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),
                ("FONTNAME", (2, 0), (2, -1), "Helvetica-Bold"),
                ("FONTSIZE", (0, 0), (-1, -1), 9),
                ("BACKGROUND", (0, 0), (-1, -1), SLATE_BG),
                ("GRID", (0, 0), (-1, -1), 0.5, BORDER),
                ("PADDING", (0, 0), (-1, -1), 6),
            ]
        )
    )
    elements.append(meta_tbl)
    elements.append(Spacer(1, 6 * mm))

    amt_tbl = Table(
        [
            ["Description", "Amount (INR)"],
            ["Total Net Annual / Plan Fee", f"Rs. {fee_summary['net_payable']:,.2f}"],
            ["Total Paid (Including This Receipt)", f"Rs. {fee_summary['total_paid']:,.2f}"],
            ["Current Payment Received", f"Rs. {payment['amount']:,.2f}"],
            ["Remaining Balance", f"Rs. {fee_summary['balance_due']:,.2f}"],
        ],
        colWidths=[124 * mm, 50 * mm],
    )
    amt_tbl.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), NAVY),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                ("BACKGROUND", (0, 3), (-1, 3), TEAL_BG),
                ("FONTNAME", (0, 3), (-1, 3), "Helvetica-Bold"),
                ("TEXTCOLOR", (0, 3), (-1, 3), NAVY),
                ("ALIGN", (1, 0), (1, -1), "RIGHT"),
                ("FONTSIZE", (0, 0), (-1, -1), 9.5),
                ("GRID", (0, 0), (-1, -1), 0.5, BORDER),
                ("PADDING", (0, 0), (-1, -1), 7),
            ]
        )
    )
    elements.append(amt_tbl)
    elements.append(Spacer(1, 14 * mm))

    footer = Table(
        [
            ["Note: This is a computer-generated official receipt issued by Taqwa Education Hub.", "Authorized Signatory"],
        ],
        colWidths=[124 * mm, 50 * mm],
    )
    footer.setStyle(
        TableStyle(
            [
                ("FONTSIZE", (0, 0), (-1, -1), 8.5),
                ("TEXTCOLOR", (0, 0), (0, 0), TEXT_MUTED),
                ("FONTNAME", (1, 0), (1, 0), "Helvetica-Bold"),
                ("ALIGN", (1, 0), (1, 0), "RIGHT"),
            ]
        )
    )
    elements.append(footer)

    doc.build(elements)
    return buffer.getvalue()
