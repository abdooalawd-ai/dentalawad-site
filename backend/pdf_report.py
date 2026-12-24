"""Professional Arabic PDF report generator (ReportLab + arabic_reshaper + python-bidi)."""
from __future__ import annotations

import html
import io
import os
from datetime import date

import arabic_reshaper
from bidi.algorithm import get_display
from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_LEFT, TA_RIGHT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfgen import canvas
from reportlab.platypus import (
    BaseDocTemplate,
    Frame,
    KeepTogether,
    NextPageTemplate,
    PageTemplate,
    Paragraph,
    Spacer,
    Table,
    TableStyle,
)
from reportlab.platypus import Image as ReportLabImage

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
FONT_DIR = os.path.join(BASE_DIR, "fonts")
LOGO_PATH = os.path.join(BASE_DIR, "static", "logo.png")
STAMP_PATH = os.path.join(BASE_DIR, "static", "stamp.png")

CLINIC_PHONE = "+963 932 480 595"
CLINIC_EMAIL = "info@dentalawad.com"
CLINIC_LOCATION = "الحسينية، ريف دمشق، سوريا"
CLINIC_SPECIALTY = "أخصائي في طب الأسنان وجراحتها"

# Brand palette
TEAL_DARK = colors.HexColor("#0C5B53")
TEAL = colors.HexColor("#0F7C6F")
TEAL_DEEP = colors.HexColor("#082523")
INK = colors.HexColor("#0A2927")
TEXT = colors.HexColor("#243C3A")
MUTED = colors.HexColor("#5E7572")
GOLD = colors.HexColor("#D6A551")
GOLD_SOFT = colors.HexColor("#E7BE73")
MINT_50 = colors.HexColor("#F2F9F7")
MINT_100 = colors.HexColor("#E3F4EF")
MINT_200 = colors.HexColor("#C5E9E1")
LINE = colors.HexColor("#DDE9E5")
WHITE = colors.white
HEADER_RULE_Y = 33 * mm
FOOTER_LINE_Y = 15 * mm

FONT_REGULAR = "PlexArabic"
FONT_SEMIBOLD = "PlexArabic-SemiBold"
FONT_BOLD = "PlexArabic-Bold"

AR_MONTHS = [
    "كانون الثاني", "شباط", "آذار", "نيسان", "أيار", "حزيران",
    "تموز", "آب", "أيلول", "تشرين الأول", "تشرين الثاني", "كانون الأول",
]

_fonts_registered = False
_reshaper = arabic_reshaper.ArabicReshaper(configuration={"delete_harakat": False, "support_ligatures": True})


def _register_fonts() -> None:
    global _fonts_registered
    if _fonts_registered:
        return
    pdfmetrics.registerFont(TTFont(FONT_REGULAR, os.path.join(FONT_DIR, "IBMPlexSansArabic-Regular.ttf")))
    pdfmetrics.registerFont(TTFont(FONT_SEMIBOLD, os.path.join(FONT_DIR, "IBMPlexSansArabic-SemiBold.ttf")))
    pdfmetrics.registerFont(TTFont(FONT_BOLD, os.path.join(FONT_DIR, "IBMPlexSansArabic-Bold.ttf")))
    pdfmetrics.registerFontFamily(
        FONT_REGULAR, normal=FONT_REGULAR, bold=FONT_BOLD, italic=FONT_REGULAR, boldItalic=FONT_BOLD
    )
    _fonts_registered = True


def vis(text: str) -> str:
    """Shape Arabic letters and reorder for RTL visual rendering."""
    text = str(text or "")
    if not text:
        return ""
    # Force an RTL base direction so lines that start with a Latin drug name
    # (e.g. "Amoxicillin 500mg — ...") keep the medication name first when read RTL.
    return get_display(_reshaper.reshape(text), base_dir="R")


def esc_vis(text: str) -> str:
    """Visual RTL string escaped for ReportLab Paragraph markup (per line)."""
    return html.escape(vis(text), quote=False)


def para_markup(text: str) -> str:
    lines = str(text or "").replace("\r\n", "\n").replace("\r", "\n").split("\n")
    out: list[str] = []
    for line in lines:
        clean = line.strip()
        out.append(esc_vis(clean) if clean else "")
    return "<br/>".join(out)


def format_date_ar(value: str) -> str:
    """YYYY-MM-DD -> '24 كانون الأول 2026'."""
    try:
        y, m, d = [int(x) for x in str(value)[:10].split("-")]
        return f"{d} {AR_MONTHS[m - 1]} {y}"
    except Exception:
        return str(value or "")


def calc_age(birth_date: str) -> str:
    try:
        y, m, d = [int(x) for x in str(birth_date)[:10].split("-")]
        born = date(y, m, d)
        today = date.today()
        years = today.year - born.year - ((today.month, today.day) < (born.month, born.day))
        return f"{years} سنة" if 0 <= years < 130 else "—"
    except Exception:
        return "—"


def gender_ar(value: str) -> str:
    return {"male": "ذكر", "female": "أنثى"}.get((value or "").strip().lower(), "—")


class NumberedCanvas(canvas.Canvas):
    """Canvas that records pages so the footer can show 'page X of Y'."""

    def __init__(self, *args, **kwargs):
        canvas.Canvas.__init__(self, *args, **kwargs)
        self._saved_page_states: list[dict] = []

    def showPage(self):
        self._saved_page_states.append(dict(self.__dict__))
        self._startPage()

    def save(self):
        total = len(self._saved_page_states)
        for state in self._saved_page_states:
            self.__dict__.update(state)
            self._draw_page_number(total)
            canvas.Canvas.showPage(self)
        canvas.Canvas.save(self)

    def _draw_page_number(self, total: int) -> None:
        page_no = self._pageNumber
        cx = A4[0] / 2
        self.saveState()
        self.setFillColor(MINT_100)
        self.roundRect(cx - 15 * mm, 6.7 * mm, 30 * mm, 6.4 * mm, 3.2 * mm, stroke=0, fill=1)
        self.setFillColor(TEAL_DARK)
        self.setFont(FONT_SEMIBOLD, 7.9)
        self.drawCentredString(cx, 8.7 * mm, vis(f"صفحة {page_no} من {total}"))
        self.restoreState()


def _draw_common(c: canvas.Canvas, doc: BaseDocTemplate) -> None:
    """Header (logo + contact) and footer drawn on every page."""
    width, height = A4
    ml, mr = 15 * mm, 15 * mm

    # Top accent strip
    c.saveState()
    c.setFillColor(TEAL_DEEP)
    c.rect(0, height - 4.4 * mm, width, 4.4 * mm, stroke=0, fill=1)
    c.setFillColor(GOLD_SOFT)
    c.rect(width - mr - 38 * mm, height - 4.4 * mm, 38 * mm, 4.4 * mm, stroke=0, fill=1)
    c.restoreState()

    # Logo at the right side
    if os.path.exists(LOGO_PATH):
        logo_w = 51 * mm
        logo_h = logo_w * (656 / 2610)
        c.drawImage(LOGO_PATH, width - mr - logo_w, height - 12 * mm - logo_h, width=logo_w, height=logo_h,
                    preserveAspectRatio=True, mask="auto")

    # Contact details at the left side
    c.setFillColor(TEAL_DARK)
    c.setFont(FONT_SEMIBOLD, 9.2)
    c.drawString(ml, height - 15.4 * mm, CLINIC_PHONE)
    c.setFillColor(TEAL)
    c.setFont(FONT_SEMIBOLD, 8.5)
    c.drawString(ml, height - 20.4 * mm, CLINIC_EMAIL)
    c.setFillColor(MUTED)
    c.setFont(FONT_REGULAR, 8.1)
    c.drawString(ml, height - 25.2 * mm, vis(CLINIC_LOCATION))
    c.setFont(FONT_REGULAR, 7.8)
    c.drawString(ml, height - 29.6 * mm, vis(CLINIC_SPECIALTY))

    # Header rule with a gold accent segment
    c.setStrokeColor(LINE)
    c.setLineWidth(0.8)
    c.line(ml, height - HEADER_RULE_Y, width - mr, height - HEADER_RULE_Y)
    c.setStrokeColor(GOLD)
    c.setLineWidth(1.8)
    c.line(width - mr - 24 * mm, height - HEADER_RULE_Y, width - mr, height - HEADER_RULE_Y)

    # Footer
    c.setStrokeColor(LINE)
    c.setLineWidth(0.6)
    c.line(ml, FOOTER_LINE_Y, width - mr, FOOTER_LINE_Y)
    c.setFillColor(TEAL_DARK)
    c.setFont(FONT_SEMIBOLD, 7.8)
    c.drawString(ml, 8.7 * mm, CLINIC_PHONE)
    c.setFillColor(TEAL)
    c.setFont(FONT_REGULAR, 7.6)
    c.drawString(ml + 31 * mm, 8.7 * mm, CLINIC_EMAIL)
    c.setFillColor(MUTED)
    c.setFont(FONT_REGULAR, 7.5)
    c.drawRightString(width - mr, 8.7 * mm, vis("عيادة الدكتور عبدالله العوض — تقرير طبي"))

    if hasattr(doc, "report_patient_name"):
        c.setTitle(f"تقرير طبي - {doc.report_patient_name}")
    c.setAuthor("عيادة الدكتور عبدالله العوض")
    c.setSubject("تقرير طبي")


def _draw_first(c: canvas.Canvas, doc: BaseDocTemplate) -> None:
    _draw_common(c, doc)
    width, height = A4
    ml, mr = 15 * mm, 15 * mm
    band_x, band_y = ml, height - 48.5 * mm
    band_w, band_h = width - 2 * ml, 14.5 * mm
    c.saveState()
    c.setFillColor(TEAL_DARK)
    c.roundRect(band_x, band_y, band_w, band_h, 3.4 * mm, stroke=0, fill=1)
    # Gold accent bar near the right edge
    c.setFillColor(GOLD_SOFT)
    c.roundRect(width - mr - 5.2 * mm, band_y + 3.2 * mm, 1.8 * mm, band_h - 6.4 * mm, 0.9 * mm, stroke=0, fill=1)
    report_title = (getattr(doc, "report_title", "") or "تقرير طبي").strip() or "تقرير طبي"
    title_size = 16.6 if len(report_title) <= 26 else 13.6
    c.setFillColor(WHITE)
    c.setFont(FONT_BOLD, title_size)
    c.drawRightString(width - mr - 8 * mm, band_y + 5.1 * mm, vis(report_title))
    c.setFillColor(colors.HexColor("#CFE5E0"))
    c.setFont(FONT_REGULAR, 8.8)
    c.drawString(ml + 6 * mm, band_y + 5.4 * mm, vis(f"تاريخ الزيارة: {format_date_ar(getattr(doc, 'report_visit_date', ''))}"))
    c.restoreState()


def _draw_later(c: canvas.Canvas, doc: BaseDocTemplate) -> None:
    _draw_common(c, doc)


def _rounded_table_style(style: list, radius: int = 9) -> TableStyle:
    """Apply rounded corners when supported by the installed ReportLab version."""
    try:
        return TableStyle(style + [("ROUNDEDCORNERS", [radius, radius, radius, radius])])
    except Exception:
        return TableStyle(style)


def build_report_pdf(report: dict, patient: dict) -> bytes:
    """Return PDF bytes for a report + patient dict."""
    _register_fonts()

    title = (report.get("title") or "تقرير طبي").strip()
    patient_name = (patient.get("full_name") or report.get("patient_name") or "مريض").strip()
    visit_date = (report.get("visit_date") or "").strip()
    doctor_name = (report.get("doctor_name") or "د. عبدالله عبد الحكيم العوض").strip()

    buf = io.BytesIO()
    doc = BaseDocTemplate(
        buf,
        pagesize=A4,
        leftMargin=15 * mm,
        rightMargin=15 * mm,
        topMargin=40 * mm,
        bottomMargin=20 * mm,
        title=f"تقرير طبي - {patient_name}",
        author=doctor_name,
        subject="تقرير طبي",
        creator="Dr. Abdullah Al-Awad Dental Clinic",
    )
    doc.report_patient_name = patient_name
    doc.report_visit_date = visit_date
    doc.report_title = title

    frame_first = Frame(15 * mm, 20 * mm, A4[0] - 30 * mm, A4[1] - 20 * mm - 54 * mm, id="first", showBoundary=0)
    frame_later = Frame(15 * mm, 20 * mm, A4[0] - 30 * mm, A4[1] - 20 * mm - 40 * mm, id="later", showBoundary=0)
    doc.addPageTemplates([
        PageTemplate(id="first", frames=[frame_first], onPage=_draw_first),
        PageTemplate(id="later", frames=[frame_later], onPage=_draw_later),
    ])

    styles = getSampleStyleSheet()
    base = ParagraphStyle(
        "BaseAr", parent=styles["Normal"], fontName=FONT_REGULAR, fontSize=10.3, leading=18,
        textColor=TEXT, alignment=TA_RIGHT,
    )
    label_style = ParagraphStyle(
        "LabelAr", parent=base, fontName=FONT_SEMIBOLD, fontSize=8.1, leading=12, textColor=MUTED,
    )
    value_style = ParagraphStyle(
        "ValueAr", parent=base, fontName=FONT_SEMIBOLD, fontSize=9.7, leading=14.5, textColor=INK,
    )
    patient_head_style = ParagraphStyle(
        "PatientHead", parent=base, fontName=FONT_BOLD, fontSize=9.6, leading=14, textColor=WHITE,
    )
    patient_code_style = ParagraphStyle(
        "PatientCode", parent=base, fontName=FONT_SEMIBOLD, fontSize=8.8, leading=14, textColor=colors.HexColor("#CFE5E0"),
        alignment=TA_LEFT,
    )
    section_num_style = ParagraphStyle(
        "SectionNum", parent=base, fontName=FONT_BOLD, fontSize=10.5, leading=14, textColor=WHITE, alignment=TA_CENTER,
    )
    section_head = ParagraphStyle(
        "SectionHeadAr", parent=base, fontName=FONT_BOLD, fontSize=11.2, leading=16, textColor=TEAL_DARK,
    )
    body_style = ParagraphStyle(
        "BodyAr", parent=base, fontSize=10.2, leading=18.4, spaceAfter=0, splitLongWords=1,
    )
    note_style = ParagraphStyle(
        "NoteAr", parent=base, fontName=FONT_REGULAR, fontSize=7.9, leading=12.5, textColor=MUTED, alignment=TA_CENTER,
    )
    sign_label = ParagraphStyle("SignLabelR", parent=base, fontName=FONT_REGULAR, fontSize=8.4, leading=13, textColor=MUTED)
    sign_label_left = ParagraphStyle("SignLabelL", parent=sign_label, alignment=TA_LEFT)
    sign_name = ParagraphStyle("SignName", parent=base, fontName=FONT_BOLD, fontSize=12.6, leading=19, textColor=TEAL_DARK)
    sign_sub = ParagraphStyle("SignSub", parent=base, fontName=FONT_REGULAR, fontSize=8.5, leading=14, textColor=MUTED)
    sign_sub_left = ParagraphStyle("SignSubL", parent=sign_sub, alignment=TA_LEFT)
    sign_sub_center = ParagraphStyle("SignSubC", parent=sign_sub, alignment=TA_CENTER)
    sign_line = ParagraphStyle("SignLine", parent=base, fontName=FONT_REGULAR, fontSize=9, leading=15, textColor=TEXT)
    sign_line_left = ParagraphStyle("SignLineL", parent=sign_line, alignment=TA_LEFT)

    story: list = [NextPageTemplate("later")]
    available = A4[0] - 30 * mm

    # Patient info card
    birth_date = (patient.get("birth_date") or "").strip()
    fields = [
        ("اسم المريض", patient_name, "تاريخ الميلاد", format_date_ar(birth_date) if birth_date else "—"),
        ("رقم الهاتف", patient.get("phone") or "—", "تاريخ الزيارة", format_date_ar(visit_date)),
        ("العمر", calc_age(patient.get("birth_date") or ""), "الجنس", gender_ar(patient.get("gender") or "")),
        ("العنوان", patient.get("address") or "—", "التقرير", title),
    ]
    table_data = [[
        Paragraph(html.escape(str(patient.get("code") or "—")) + "  " + esc_vis("رقم الملف"), patient_code_style),
        "",
        Paragraph(esc_vis("بيانات المريض"), patient_head_style),
        "",
    ]]
    for right_label, right_value, left_label, left_value in fields:
        # Phone numbers must be rendered as raw LTR digits (no RTL reshaping/reordering).
        right_markup = html.escape(str(right_value), quote=False) if right_label == "رقم الهاتف" else para_markup(str(right_value))
        table_data.append([
            Paragraph(para_markup(str(left_value)), value_style),
            Paragraph(para_markup(str(left_label)), label_style),
            Paragraph(right_markup, value_style),
            Paragraph(para_markup(str(right_label)), label_style),
        ])
    info_table = Table(
        table_data,
        colWidths=[available * 0.31, available * 0.17, available * 0.35, available * 0.17],
        hAlign="RIGHT",
    )
    info_style = [
        ("SPAN", (0, 0), (1, 0)),
        ("SPAN", (2, 0), (3, 0)),
        ("BACKGROUND", (0, 0), (-1, 0), TEAL_DARK),
        ("BACKGROUND", (0, 1), (0, -1), WHITE),
        ("BACKGROUND", (1, 1), (1, -1), MINT_50),
        ("BACKGROUND", (2, 1), (2, -1), WHITE),
        ("BACKGROUND", (3, 1), (3, -1), MINT_50),
        ("BOX", (0, 0), (-1, -1), 0.8, MINT_200),
        ("LINEBELOW", (0, 0), (-1, -2), 0.45, colors.HexColor("#E3EFEC")),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("LEFTPADDING", (0, 0), (-1, 0), 10),
        ("RIGHTPADDING", (0, 0), (-1, 0), 10),
        ("TOPPADDING", (0, 0), (-1, 0), 5.5),
        ("BOTTOMPADDING", (0, 0), (-1, 0), 5.5),
        ("LEFTPADDING", (0, 1), (-1, -1), 7),
        ("RIGHTPADDING", (0, 1), (-1, -1), 7),
        ("TOPPADDING", (0, 1), (-1, -1), 5),
        ("BOTTOMPADDING", (0, 1), (-1, -1), 5),
    ]
    info_table.setStyle(_rounded_table_style(info_style, 9))
    story.append(info_table)
    story.append(Spacer(1, 4 * mm))

    sections = [
        ("الشكوى الحالية", report.get("complaint") or ""),
        ("التشخيص", report.get("diagnosis") or ""),
        ("الإجراءات والعلاج", report.get("treatment") or ""),
        ("الأدوية والتعليمات", report.get("medications") or ""),
        ("المراجعة القادمة", report.get("follow_up") or ""),
        ("ملاحظات إضافية", report.get("notes") or ""),
    ]
    rendered_any = False
    section_no = 0
    for heading, content in sections:
        clean = (content or "").strip()
        if not clean:
            continue
        rendered_any = True
        section_no += 1
        bar = Table(
            [[
                Paragraph(str(section_no), section_num_style),
                Paragraph(esc_vis(heading), section_head),
            ]],
            colWidths=[11 * mm, available - 11 * mm],
            hAlign="RIGHT",
        )
        bar.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (0, 0), TEAL),
            ("BACKGROUND", (1, 0), (1, 0), MINT_50),
            ("BOX", (0, 0), (-1, -1), 0.6, LINE),
            ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
            ("ALIGN", (0, 0), (0, 0), "CENTER"),
            ("LEFTPADDING", (0, 0), (0, 0), 0),
            ("RIGHTPADDING", (0, 0), (0, 0), 0),
            ("TOPPADDING", (0, 0), (-1, -1), 3.8),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 3.8),
            ("LEFTPADDING", (1, 0), (1, 0), 10),
            ("RIGHTPADDING", (1, 0), (1, 0), 10),
        ]))
        story.append(bar)
        story.append(Spacer(1, 1.8 * mm))
        story.append(Paragraph(para_markup(clean), body_style))
        story.append(Spacer(1, 3.2 * mm))
    if not rendered_any:
        story.append(Paragraph(esc_vis("لا توجد تفاصيل مسجلة في هذا التقرير."), body_style))

    # Allergy / important medical note alert if present
    allergies = (patient.get("allergies") or "").strip()
    if allergies:
        alert_style = ParagraphStyle(
            "AlertAr", parent=base, fontName=FONT_SEMIBOLD, fontSize=9.2, leading=15, textColor=colors.HexColor("#8A4B12"),
            backColor=colors.HexColor("#FFF6E8"), borderColor=colors.HexColor("#F0D7B0"), borderWidth=0.7,
            borderPadding=(6, 8, 6, 8), borderRadius=5, spaceBefore=1, spaceAfter=2,
        )
        story.append(Paragraph(esc_vis("تنبيه طبي — الحساسية: " + allergies), alert_style))

    story.append(Spacer(1, 2.5 * mm))

    # Doctor signature card (with clinic stamp)
    right_cell = [
        Paragraph(esc_vis("الطبيب المعالج"), sign_label),
        Paragraph(esc_vis(doctor_name), sign_name),
        Paragraph(esc_vis(CLINIC_SPECIALTY), sign_sub),
        Spacer(1, 2 * mm),
        Paragraph(esc_vis("التوقيع: ................................"), sign_line),
    ]
    left_cell: list = []
    if os.path.exists(STAMP_PATH):
        stamp_w = 50 * mm
        try:
            from PIL import Image as _PILImage
            with _PILImage.open(STAMP_PATH) as _stamp_img:
                _ratio = _stamp_img.height / _stamp_img.width
        except Exception:
            _ratio = 300 / 800
        stamp_h = stamp_w * _ratio
        left_cell.append(ReportLabImage(STAMP_PATH, width=stamp_w, height=stamp_h, mask="auto"))
        left_cell.append(Spacer(1, 1.6 * mm))
        left_cell.append(Paragraph(esc_vis(f"التاريخ: {format_date_ar(visit_date)}"), sign_sub_center))
    else:
        left_cell.extend([
            Paragraph(esc_vis("التوقيع"), sign_label_left),
            Spacer(1, 5.5 * mm),
            Paragraph(esc_vis("......................................"), sign_line_left),
            Spacer(1, 1.6 * mm),
            Paragraph(esc_vis(f"التاريخ: {format_date_ar(visit_date)}"), sign_sub_left),
        ])
    sign_table = Table([[left_cell, right_cell]], colWidths=[available * 0.46, available * 0.54], hAlign="RIGHT")
    sign_style = [
        ("BACKGROUND", (0, 0), (-1, -1), MINT_50),
        ("BOX", (0, 0), (-1, -1), 0.8, MINT_200),
        ("LINEBEFORE", (1, 0), (1, 0), 0.7, MINT_200),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("ALIGN", (0, 0), (0, 0), "CENTER"),
        ("LEFTPADDING", (0, 0), (0, 0), 10),
        ("RIGHTPADDING", (0, 0), (0, 0), 10),
        ("LEFTPADDING", (1, 0), (1, 0), 12),
        ("RIGHTPADDING", (1, 0), (1, 0), 14),
        ("TOPPADDING", (0, 0), (-1, -1), 7),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 7),
    ]
    sign_table.setStyle(_rounded_table_style(sign_style, 10))
    story.append(KeepTogether([sign_table, Spacer(1, 2 * mm), Paragraph(
        esc_vis("هذا التقرير صادر إلكترونياً عن عيادة الدكتور عبدالله العوض — الحسينية، ريف دمشق، سوريا"),
        note_style,
    )]))

    doc.build(story, canvasmaker=NumberedCanvas)
    return buf.getvalue()
