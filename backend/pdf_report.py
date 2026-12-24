"""Professional Arabic PDF report generator (ReportLab + arabic_reshaper + python-bidi)."""
from __future__ import annotations

import html
import io
import os
from datetime import date

import arabic_reshaper
from bidi.algorithm import get_display
from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_RIGHT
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

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
FONT_DIR = os.path.join(BASE_DIR, "fonts")
LOGO_PATH = os.path.join(BASE_DIR, "static", "logo.png")

# Brand palette
TEAL_DARK = colors.HexColor("#0C5B53")
TEAL = colors.HexColor("#0F7C6F")
INK = colors.HexColor("#0A2927")
TEXT = colors.HexColor("#243C3A")
MUTED = colors.HexColor("#5E7572")
GOLD = colors.HexColor("#D6A551")
MINT_50 = colors.HexColor("#F2F9F7")
MINT_100 = colors.HexColor("#E3F4EF")
MINT_200 = colors.HexColor("#C5E9E1")
LINE = colors.HexColor("#DDE9E5")
WHITE = colors.white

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
        self.saveState()
        self.setFont(FONT_SEMIBOLD, 8)
        self.setFillColor(MUTED)
        self.drawCentredString(A4[0] / 2, 8.6 * mm, vis(f"صفحة {page_no} من {total}"))
        self.restoreState()


def _draw_common(c: canvas.Canvas, doc: BaseDocTemplate) -> None:
    """Header (logo + contact) and footer drawn on every page."""
    width, height = A4
    ml, mr = 15 * mm, 15 * mm

    # Logo at the right side
    if os.path.exists(LOGO_PATH):
        logo_w = 52 * mm
        logo_h = logo_w * (656 / 2610)
        c.drawImage(LOGO_PATH, width - mr - logo_w, height - 11 * mm - logo_h, width=logo_w, height=logo_h,
                    preserveAspectRatio=True, mask="auto")

    # Contact details at the left side
    c.setFillColor(TEAL_DARK)
    c.setFont(FONT_SEMIBOLD, 9.2)
    c.drawString(ml, height - 15.2 * mm, "+963 932 480 595")
    c.setFillColor(MUTED)
    c.setFont(FONT_REGULAR, 8.2)
    c.drawString(ml, height - 20.8 * mm, vis("الحسينية، ريف دمشق، سوريا"))
    c.setFont(FONT_REGULAR, 8.2)
    c.drawString(ml, height - 25.4 * mm, vis("أخصائي في طب الأسنان وجراحتها"))

    # Header rule
    c.setStrokeColor(LINE)
    c.setLineWidth(0.8)
    c.line(ml, height - 31 * mm, width - mr, height - 31 * mm)
    c.setStrokeColor(GOLD)
    c.setLineWidth(1.8)
    c.line(width - mr - 22 * mm, height - 31 * mm, width - mr, height - 31 * mm)

    # Footer
    c.setStrokeColor(LINE)
    c.setLineWidth(0.6)
    c.line(ml, 14 * mm, width - mr, 14 * mm)
    c.setFillColor(MUTED)
    c.setFont(FONT_REGULAR, 7.6)
    c.drawString(ml, 8.6 * mm, "+963 932 480 595")
    c.drawRightString(width - mr, 8.6 * mm, vis("عيادة الدكتور عبدالله العوض — تقرير طبي"))
    c.setTitle(f"تقرير طبي - {doc.report_patient_name}") if hasattr(doc, "report_patient_name") else None
    c.setAuthor("عيادة الدكتور عبدالله العوض")
    c.setSubject("تقرير طبي")


def _draw_first(c: canvas.Canvas, doc: BaseDocTemplate) -> None:
    _draw_common(c, doc)
    width, height = A4
    ml, mr = 15 * mm, 15 * mm
    band_x, band_y = ml, height - 46.5 * mm
    band_w, band_h = width - 2 * ml, 13.5 * mm
    c.saveState()
    c.setFillColor(TEAL_DARK)
    c.roundRect(band_x, band_y, band_w, band_h, 2.8 * mm, stroke=0, fill=1)
    # Gold accent inside the band (right edge)
    c.setFillColor(GOLD)
    c.roundRect(width - mr - 4.2 * mm, band_y + 3 * mm, 1.6 * mm, band_h - 6 * mm, 0.8 * mm, stroke=0, fill=1)
    c.setFillColor(WHITE)
    c.setFont(FONT_BOLD, 16.5)
    c.drawRightString(width - mr - 7 * mm, band_y + 4.7 * mm, vis("تقرير طبي"))
    c.setFillColor(colors.HexColor("#CFE5E0"))
    c.setFont(FONT_REGULAR, 8.8)
    c.drawString(ml + 6 * mm, band_y + 5.2 * mm, vis(f"تاريخ الزيارة: {format_date_ar(getattr(doc, 'report_visit_date', ''))}"))
    c.restoreState()


def _draw_later(c: canvas.Canvas, doc: BaseDocTemplate) -> None:
    _draw_common(c, doc)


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
        topMargin=37 * mm,
        bottomMargin=21 * mm,
        title=f"تقرير طبي - {patient_name}",
        author=doctor_name,
        subject="تقرير طبي",
        creator="Dr. Abdullah Al-Awad Dental Clinic",
    )
    doc.report_patient_name = patient_name
    doc.report_visit_date = visit_date

    frame_first = Frame(15 * mm, 21 * mm, A4[0] - 30 * mm, A4[1] - 21 * mm - 54 * mm, id="first", showBoundary=0)
    frame_later = Frame(15 * mm, 21 * mm, A4[0] - 30 * mm, A4[1] - 21 * mm - 38 * mm, id="later", showBoundary=0)
    doc.addPageTemplates([
        PageTemplate(id="first", frames=[frame_first], onPage=_draw_first),
        PageTemplate(id="later", frames=[frame_later], onPage=_draw_later),
    ])

    styles = getSampleStyleSheet()
    base = ParagraphStyle(
        "BaseAr", parent=styles["Normal"], fontName=FONT_REGULAR, fontSize=10.4, leading=18.2,
        textColor=TEXT, alignment=TA_RIGHT,
    )
    label_style = ParagraphStyle(
        "LabelAr", parent=base, fontName=FONT_SEMIBOLD, fontSize=8.2, leading=12, textColor=MUTED,
    )
    value_style = ParagraphStyle(
        "ValueAr", parent=base, fontName=FONT_SEMIBOLD, fontSize=9.6, leading=14, textColor=INK,
    )
    section_head = ParagraphStyle(
        "SectionHeadAr", parent=base, fontName=FONT_BOLD, fontSize=11.4, leading=17, textColor=TEAL_DARK,
        backColor=MINT_50, borderColor=LINE, borderWidth=0.7, borderPadding=(4, 8, 4, 8),
        borderRadius=5, spaceBefore=5, spaceAfter=4.5, keepWithNext=1,
    )
    body_style = ParagraphStyle(
        "BodyAr", parent=base, fontSize=10.3, leading=17.8, spaceAfter=1.5, splitLongWords=1,
    )
    note_style = ParagraphStyle(
        "NoteAr", parent=base, fontName=FONT_REGULAR, fontSize=8, leading=12.5, textColor=MUTED, alignment=TA_CENTER,
        backColor=MINT_50, borderColor=LINE, borderWidth=0.6, borderPadding=(6, 8, 6, 8), borderRadius=5,
    )
    sign_label = ParagraphStyle("SignLabel", parent=base, fontName=FONT_REGULAR, fontSize=8.6, leading=13, textColor=MUTED)
    sign_name = ParagraphStyle("SignName", parent=base, fontName=FONT_BOLD, fontSize=12.5, leading=19, textColor=TEAL_DARK)
    sign_sub = ParagraphStyle("SignSub", parent=base, fontName=FONT_REGULAR, fontSize=8.8, leading=14, textColor=MUTED)
    sign_line = ParagraphStyle("SignLine", parent=base, fontName=FONT_REGULAR, fontSize=9, leading=15, textColor=TEXT)

    story: list = [NextPageTemplate("later")]

    # Patient info card (2 fields per row, RTL order: right pair then left pair)
    fields = [
        ("اسم المريض", patient_name, "رقم الملف", patient.get("code") or "—"),
        ("رقم الهاتف", patient.get("phone") or "—", "تاريخ الزيارة", format_date_ar(visit_date)),
        ("العمر", calc_age(patient.get("birth_date") or ""), "الجنس", gender_ar(patient.get("gender") or "")),
        ("العنوان", patient.get("address") or "—", "التقرير", title),
    ]
    table_data = []
    for right_label, right_value, left_label, left_value in fields:
        table_data.append([
            Paragraph(para_markup(left_value), value_style),
            Paragraph(para_markup(left_label), label_style),
            Paragraph(para_markup(right_value), value_style),
            Paragraph(para_markup(right_label), label_style),
        ])
    available = A4[0] - 30 * mm
    info_table = Table(
        table_data,
        colWidths=[available * 0.31, available * 0.17, available * 0.35, available * 0.17],
        hAlign="RIGHT",
    )
    info_style = [
        ("BACKGROUND", (0, 0), (-1, -1), MINT_50),
        ("BOX", (0, 0), (-1, -1), 0.8, MINT_200),
        ("INNERGRID", (0, 0), (-1, -1), 0.35, colors.HexColor("#E3EFEC")),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("LEFTPADDING", (0, 0), (-1, -1), 6),
        ("RIGHTPADDING", (0, 0), (-1, -1), 6),
        ("TOPPADDING", (0, 0), (-1, -1), 5.5),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 5.5),
    ]
    try:
        info_style.append(("ROUNDEDCORNERS", [8, 8, 8, 8]))
        info_table.setStyle(TableStyle(info_style))
    except Exception:
        info_style.pop()
        info_table.setStyle(TableStyle(info_style))
    story.append(info_table)
    story.append(Spacer(1, 2.5 * mm))

    sections = [
        ("الشكوى الحالية", report.get("complaint") or ""),
        ("التشخيص", report.get("diagnosis") or ""),
        ("الإجراءات والعلاج", report.get("treatment") or ""),
        ("الأدوية والتعليمات", report.get("medications") or ""),
        ("المراجعة القادمة", report.get("follow_up") or ""),
        ("ملاحظات إضافية", report.get("notes") or ""),
    ]
    rendered_any = False
    for heading, content in sections:
        clean = (content or "").strip()
        if not clean:
            continue
        rendered_any = True
        story.append(Paragraph(esc_vis(heading), section_head))
        story.append(Paragraph(para_markup(clean), body_style))
    if not rendered_any:
        story.append(Paragraph(esc_vis("لا توجد تفاصيل مسجلة في هذا التقرير."), body_style))

    # Allergy / important medical note alert if present
    allergies = (patient.get("allergies") or "").strip()
    if allergies:
        alert_style = ParagraphStyle(
            "AlertAr", parent=base, fontName=FONT_SEMIBOLD, fontSize=9.2, leading=15, textColor=colors.HexColor("#8A4B12"),
            backColor=colors.HexColor("#FFF6E8"), borderColor=colors.HexColor("#F0D7B0"), borderWidth=0.7,
            borderPadding=(6, 8, 6, 8), borderRadius=5, spaceBefore=8, spaceAfter=2,
        )
        story.append(Paragraph(esc_vis("تنبيه طبي — الحساسية: " + allergies), alert_style))

    story.append(Spacer(1, 4.5 * mm))
    signature = KeepTogether([
        Paragraph(esc_vis("الطبيب المعالج"), sign_label),
        Paragraph(esc_vis(doctor_name), sign_name),
        Paragraph(esc_vis("أخصائي في طب الأسنان وجراحتها"), sign_sub),
        Spacer(1, 4.5 * mm),
        Paragraph(esc_vis("التوقيع: .............................................."), sign_line),
    ])
    story.append(signature)
    story.append(Spacer(1, 4.5 * mm))
    story.append(Paragraph(
        esc_vis("هذا التقرير صادر عن عيادة الدكتور عبدالله العوض — الحسينية، ريف دمشق، سوريا"),
        note_style,
    ))

    doc.build(story, canvasmaker=NumberedCanvas)
    return buf.getvalue()
