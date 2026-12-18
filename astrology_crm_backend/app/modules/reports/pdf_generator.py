"""Premium Jinja2 + WeasyPrint & Vector fpdf2 Unicode PDF Generator (Hindi/Hinglish/English)."""

import math
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from jinja2 import Environment, FileSystemLoader, select_autoescape

from app.engines.astronomy.schemas import RASHIS
from app.engines.life_analysis.kundli_extractor import (
    HI_DIGNITY,
    HI_PLANETS,
    HI_RASHIS,
    norm_lang,
)
from app.modules.consultation.models import ConsultationNote
from app.modules.customers.models import Customer
from app.modules.remedies.models import CustomerRemedy
from app.modules.remedies.service import get_remedy_localized_fields
from app.modules.reports.charts.svg_charts import build_varga_houses

_REPORT_DIR = Path(__file__).resolve().parent
_TEMPLATE_DIR = _REPORT_DIR / "templates"
_STATIC_DIR = _REPORT_DIR / "static"

_JINJA_ENV = Environment(
    loader=FileSystemLoader(str(_TEMPLATE_DIR)),
    autoescape=select_autoescape(["html", "xml"]),
)

REPORT_LABELS: dict[str, dict[str, str]] = {
    "hi": {
        "brand_name": "ideologyby_osho — वैदिक ज्योतिष एवं जीवन विश्लेषण",
        "basic_title": "बृहत् जन्म कुंडली एवं ग्रह-दशा विवरण",
        "life_title": "संपूर्ण जीवन विश्लेषण एवं व्यक्तिगत उपाय रिपोर्ट",
        "subtitle": "गहन पारंपरिक ज्योतिष, दशा, गोचर, समस्या-समाधान एवं व्यावहारिक जीवन मार्गदर्शन",
        "customer_name": "जातक का नाम",
        "dob": "जन्म तिथि",
        "time": "जन्म समय",
        "place": "जन्म स्थान",
        "report_id": "रिपोर्ट संख्या",
        "toc": "रिपोर्ट की विषय-सूची (Table of Contents)",
        "customer_sec": "1. जातक का व्यक्तिगत एवं जन्म विवरण",
        "executive": "2. संपूर्ण जीवन विश्लेषण — कार्यकारी सारांश",
        "general_life": "3. सामान्य जीवन के प्रमुख 10 आयाम",
        "kundli_charts": "4. जन्म कुंडली (D1) — उत्तर, दक्षिण, पूर्व भारतीय एवं पाश्चात्य चक्र",
        "div_charts": "5. वर्ग कुंडली विश्लेषण (D9 नवमांश, D10 दशमांश एवं अन्य वर्ग)",
        "planets": "6. नवग्रह स्थिति, अंश, नक्षत्र एवं ग्रह बल विवरण",
        "bhavas": "7. द्वादश भाव (12 Houses) एवं ग्रह दृष्टि विश्लेषण",
        "panchang": "8. जन्म पंचांग एवं नक्षत्र विश्लेषण",
        "dasha": "9. विंशोत्तरी महादशा, अंतरदशा एवं प्रत्यंतरदशा चक्र",
        "shadbala": "10. षड्बल एवं अष्टकवर्ग (Shadbala & SAV)",
        "past": "11. भूतकाल विश्लेषण (पिछली दशाएँ एवं जातक-उल्लिखित अनुभव)",
        "present": "12. वर्तमान जीवन स्थिति, सक्रिय दशा एवं गोचर फल",
        "problems": "13. जातक द्वारा बताई गई समस्याओं का विश्लेषण",
        "future": "14. भविष्य पारंपरिक विश्लेषण (30 दिन, 3 माह, 6 माह, 1 वर्ष, 2 वर्ष, 5 वर्ष एवं दीर्घकालिक)",
        "life_areas": "15. जीवन क्षेत्रों का विस्तृत विश्लेषण (करियर, व्यापार, धन, विवाह, शिक्षा, परिवार, संपत्ति)",
        "yogas": "16. कुंडली में प्रमुख योग एवं दोष (अपवाद सहित)",
        "systems": "17. समस्त 19 ज्योतिष एवं संबद्ध पद्धतियों का परिणाम सारांश",
        "numerology": "18. अंक ज्योतिष (Numerology & Lo Shu Grid) विश्लेषण",
        "palmistry": "19. सामुद्रिक / हस्तरेखा एवं मुख-आकृति संकेतक (सहमति आधारित)",
        "questions_ans": "20. जातक के प्रत्येक प्रश्न का विस्तृत उत्तर",
        "combined_findings": "21. संयुक्त निष्कर्ष, पद्धतिगत अंतर एवं शुभ समयावधि",
        "success": "22. सफलता मार्गदर्शन एवं जीवन सुधार योजना (9 जीवन क्षेत्र)",
        "remedies": "23. ज्योतिषी द्वारा अनुमोदित व्यक्तिगत उपाय एवं सावधानियाँ",
        "action_plan": "24. तत्काल, 30-दिन, 90-दिन, 6-माह एवं दीर्घकालिक कार्ययोजना",
        "notes": "25. ज्योतिषी की अंतिम परामर्श टिप्पणी एवं संवाद रूपरेखा",
        "sources": "26. शास्त्रीय स्रोत, गणना सेटिंग्स एवं वैधानिक सीमाएँ",
        "disclaimer": "यह रिपोर्ट परिकलित खगोलीय आंकड़ों एवं ज्योतिषी द्वारा समीक्षित पारंपरिक सिद्धांतों पर आधारित है। भविष्य की किसी भी घटना, तिथि, लाभ या स्वास्थ्य परिणाम की शत-प्रतिशत गारंटी नहीं दी जाती।",
    },
    "hinglish": {
        "brand_name": "ideologyby_osho | Vedic Astrology & Life Analysis CRM",
        "basic_title": "Janam Kundli & Graha-Dasha Basic Report",
        "life_title": "Sampoorna Jeevan Vishleshan — Complete Life Analysis & Remedies Report",
        "subtitle": "Comprehensive Multi-System Kundli, Past-Present-Future Analysis, Practical Action Plan & Approved Upay",
        "customer_name": "Customer Name",
        "dob": "Date of Birth",
        "time": "Birth Time",
        "place": "Birth Place",
        "report_id": "Report Number",
        "toc": "Table of Contents",
        "customer_sec": "1. Customer Personal & Birth Details",
        "executive": "2. Executive Life Analysis Summary",
        "general_life": "3. General Life Analysis (10 Pillars)",
        "kundli_charts": "4. Janam Kundli D1 — North, South, East & Western Charts",
        "div_charts": "5. Divisional Charts (D9 Navamsa, D10 Dashamsha, D2, D4, D7, D24)",
        "planets": "6. Nine Grahas Planetary Positions & Dignities",
        "bhavas": "7. Twelve Bhavas & Planetary Aspects (Drishti)",
        "panchang": "8. Birth Panchang & Nakshatra Analysis",
        "dasha": "9. Vimshottari Mahadasha, Antardasha & Pratyantardasha",
        "shadbala": "10. Shadbala & Ashtakavarga Strength",
        "past": "11. Past-Period Analysis & Reported History",
        "present": "12. Present Life Situation & Current Gochar",
        "problems": "13. Customer Reported Problems Analysis",
        "future": "14. Future Traditional Analysis (30d, 3m, 6m, 1y, 2y, 5y & Long-Term)",
        "life_areas": "15. Life Areas Deep Dive (Career, Business, Finance, Marriage, Education, Family, Property)",
        "yogas": "16. Traditional Yogas & Doshas (With Exceptions)",
        "systems": "17. All 19 Astrology Systems Matrix",
        "numerology": "18. Numerology & Lo Shu Grid Analysis",
        "palmistry": "19. Samudrik / Palmistry Indicators",
        "questions_ans": "20. Customer Question-Wise Detailed Answers",
        "combined_findings": "21. Combined Findings, System Differences & Timing Windows",
        "success": "22. Success & Life Improvement Guidance",
        "remedies": "23. Approved Personalized Remedies & Precautions",
        "action_plan": "24. Immediate, 30-Day, 90-Day, 6-Month & Long-Term Action Plans",
        "notes": "25. Astrologer Final Consultation Notes & Script",
        "sources": "26. Calculation Settings, Classical Sources & Limitations",
        "disclaimer": "This report reflects calculated astronomical data and Astrologer-reviewed traditional principles. No exact dates, profits, selection, or medical outcomes are guaranteed.",
    },
    "en": {
        "brand_name": "ideologyby_osho | Vedic Astrology & Life Analysis CRM",
        "basic_title": "Janam Kundli & Planetary Calculation Report",
        "life_title": "Sampoorna Jeevan Vishleshan — Complete Life Analysis & Remedies",
        "subtitle": "Multi-System Kundli, Past-Present-Future Analysis, Practical Success Plan & Approved Remedies",
        "customer_name": "Customer Name",
        "dob": "Date of Birth",
        "time": "Birth Time",
        "place": "Birth Place",
        "report_id": "Report ID",
        "toc": "Table of Contents",
        "customer_sec": "1. Customer Personal & Birth Details",
        "executive": "2. Executive Life Analysis Summary",
        "general_life": "3. General Life Analysis (10 Pillars)",
        "kundli_charts": "4. Janam Kundli D1 — North, South, East & Western Charts",
        "div_charts": "5. Divisional Charts (D9 Navamsa, D10 Dashamsha, D2, D4, D7, D24)",
        "planets": "6. Nine Grahas Planetary Positions & Dignities",
        "bhavas": "7. Twelve Bhavas & Planetary Aspects",
        "panchang": "8. Birth Panchang & Nakshatra Analysis",
        "dasha": "9. Vimshottari Mahadasha, Antardasha & Pratyantardasha",
        "shadbala": "10. Shadbala & Ashtakavarga Strength",
        "past": "11. Past-Period Analysis & Reported History",
        "present": "12. Present Life Situation & Current Gochar",
        "problems": "13. Problem-Wise Analysis",
        "future": "14. Future Traditional Analysis (30d, 3m, 6m, 1y, 2y, 5y & Long-Term)",
        "life_areas": "15. Life Area Deep Dive",
        "yogas": "16. Yog & Dosh Analysis",
        "systems": "17. 19 Astrology Systems Matrix",
        "numerology": "18. Numerology & Lo Shu Grid",
        "palmistry": "19. Samudrik & Palmistry",
        "questions_ans": "20. Customer Question-Wise Answers",
        "combined_findings": "21. Combined Findings, Differences & Timing Windows",
        "success": "22. Success & Life Improvement Guidance",
        "remedies": "23. Astrologer-Approved Personalized Remedies",
        "action_plan": "24. 30-Day, 90-Day & Long-Term Action Plans",
        "notes": "25. Astrologer Final Consultation Notes",
        "sources": "26. Calculation Settings, Knowledge Sources & Limitations",
        "disclaimer": "Traditional cultural and spiritual consultation report reviewed by the assigned Astrologer. No predictive guarantee or medical diagnosis is implied.",
    },
}

_PLANET_ABBR: dict[str, str] = {
    "Sun": "Su", "Moon": "Mo", "Mars": "Ma", "Mercury": "Me",
    "Jupiter": "Ju", "Venus": "Ve", "Saturn": "Sa", "Rahu": "Ra", "Ketu": "Ke",
}

_FONT_REGULAR_CANDIDATES = (
    Path("C:/Windows/Fonts/Nirmala.ttf"),
    Path("/usr/share/fonts/truetype/noto/NotoSansDevanagari-Regular.ttf"),
    Path("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"),
)
_FONT_BOLD_CANDIDATES = (
    Path("C:/Windows/Fonts/NirmalaB.ttf"),
    Path("/usr/share/fonts/truetype/noto/NotoSansDevanagari-Bold.ttf"),
    Path("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"),
)


def _safe(val: Any, fallback: str = "-") -> str:
    txt = str(val).strip() if val is not None else ""
    return txt or fallback


def render_jinja_html(
    *,
    template_name: str,
    customer: Customer,
    analysis_payload: dict[str, Any],
    approved_remedies: list[CustomerRemedy],
    notes: list[ConsultationNote],
    language: str,
    report_number: str,
    astrologer_name: str,
    approval_date: str,
    is_draft: bool,
) -> str:
    """Render structured Jinja2 HTML+CSS template for WeasyPrint or HTML archiving."""
    lang = norm_lang(language)
    lbl = REPORT_LABELS[lang]
    css_path = _STATIC_DIR / "report.css"
    css_text = css_path.read_text(encoding="utf-8") if css_path.exists() else ""
    loc_rems = []
    for r in approved_remedies:
        loc = get_remedy_localized_fields(r.remedy_code, lang)
        loc_rems.append(
            {
                "remedy_name": loc.get("remedy_name", r.remedy_name),
                "remedy_type": r.remedy_type,
                "related_planet_or_rule": r.related_planet_or_rule,
                "traditional_purpose": loc.get("traditional_purpose", r.traditional_purpose),
                "mantra_text": loc.get("mantra_text", r.mantra_text),
                "repetition_count": loc.get("repetition_count", r.repetition_count),
                "instructions": loc.get("instructions", r.instructions),
                "day_and_time": loc.get("day_and_time", r.day_and_time),
                "duration": loc.get("duration", r.duration),
                "estimated_cost": loc.get("estimated_cost", r.estimated_cost),
                "precautions": loc.get("precautions", r.precautions),
                "alternative_remedy": loc.get("alternative_remedy", r.alternative_remedy),
                "source_reference": loc.get("source_reference", r.source_reference),
            }
        )

    bc = analysis_payload.get("birth_chart") or analysis_payload.get("kundli") or {}
    c_svg = dict(bc.get("charts_svg") or {})
    if "D1" not in c_svg and bc.get("chart_layouts"):
        c_svg["D1"] = bc["chart_layouts"]
    d1_svg = dict(c_svg.get("D1") or {})
    safe_analysis = {
        **analysis_payload,
        "combined_summary": (
            analysis_payload.get("combined_summary")
            or analysis_payload.get("executive_summary")
            or analysis_payload.get("summary")
            or ""
        ),
        "birth_chart": {
            **bc,
            "charts_svg": {
                **c_svg,
                "D1": {
                    "north_indian_svg": d1_svg.get("north_indian_svg", ""),
                    "south_indian_svg": d1_svg.get("south_indian_svg", ""),
                    "east_indian_svg": d1_svg.get("east_indian_svg", ""),
                    "western_circular_svg": d1_svg.get("western_circular_svg", ""),
                    **d1_svg,
                },
            },
        },
        "planetary_positions": analysis_payload.get("planetary_positions") or [],
        "detected_yogas": analysis_payload.get("detected_yogas") or [],
        "detected_doshas": analysis_payload.get("detected_doshas") or [],
        "past_analysis": analysis_payload.get("past_analysis") or [],
        "present_analysis": {
            "summary": (analysis_payload.get("present_analysis") or {}).get("summary", ""),
            "traditional_themes": (analysis_payload.get("present_analysis") or {}).get("traditional_themes") or [],
            **(analysis_payload.get("present_analysis") or {}),
        },
        "future_analysis": analysis_payload.get("future_analysis") or {},
        "problem_analyses": analysis_payload.get("problem_analyses") or [],
        "question_answers": analysis_payload.get("question_answers") or [],
        "success_guidance": analysis_payload.get("success_guidance") or [],
        "practical_action_plan": analysis_payload.get("practical_action_plan") or [],
    }

    tmpl = _JINJA_ENV.get_template(template_name)
    return tmpl.render(
        lang=lang,
        lbl=lbl,
        css_text=css_text,
        customer=customer,
        analysis=safe_analysis,
        remedies=loc_rems,
        notes=notes,
        report_number=report_number,
        astrologer_name=astrologer_name,
        approval_date=approval_date,
        status_label=("DRAFT PREVIEW" if is_draft else "Approved"),
    )


def _draw_cover_mandala(pdf: Any, cx: float, cy: float, r: float) -> None:
    """Draw a decorative Navy Blue & Antique Gold 8-pointed Vedic Yantra emblem."""
    pdf.set_draw_color(184, 134, 11)
    pdf.set_fill_color(254, 249, 238)
    pdf.set_line_width(0.6)
    pdf.ellipse(cx - r, cy - r, 2 * r, 2 * r, style="FD")
    pdf.set_draw_color(15, 41, 74)
    pdf.set_line_width(0.45)
    r2 = r * 0.82
    pdf.ellipse(cx - r2, cy - r2, 2 * r2, 2 * r2, style="D")
    # Two overlapping squares forming an 8-point Ashtadala star
    s1 = r * 0.68
    pdf.rect(cx - s1, cy - s1, 2 * s1, 2 * s1, style="D")
    pts = []
    for k in range(4):
        ang = math.radians(45 + 90 * k)
        pts.append((cx + r * 0.88 * math.cos(ang), cy + r * 0.88 * math.sin(ang)))
    pdf.set_draw_color(184, 134, 11)
    for k in range(4):
        p1 = pts[k]
        p2 = pts[(k + 1) % 4]
        pdf.line(p1[0], p1[1], p2[0], p2[1])
    pdf.set_fill_color(15, 41, 74)
    pdf.ellipse(cx - 2.5, cy - 2.5, 5, 5, style="F")


def _draw_north_indian_chart(
    pdf: Any, x: float, y: float, size: float, north_houses: dict[str, Any], title: str, font_name: str
) -> None:
    """Draw a vector Navy/Gold North Indian Diamond chart on FPDF canvas."""
    pdf.set_fill_color(255, 253, 247)
    pdf.set_draw_color(15, 41, 74)
    pdf.set_line_width(0.5)
    pdf.rect(x, y, size, size, style="FD")
    pdf.set_draw_color(184, 134, 11)
    pdf.set_line_width(0.3)
    pdf.line(x, y, x + size, y + size)
    pdf.line(x + size, y, x, y + size)
    half = size / 2.0
    pdf.set_draw_color(15, 41, 74)
    pdf.line(x + half, y, x + size, y + half)
    pdf.line(x + size, y + half, x + half, y + size)
    pdf.line(x + half, y + size, x, y + half)
    pdf.line(x, y + half, x + half, y)

    centers = {
        "1": (0.50, 0.25), "2": (0.25, 0.12), "3": (0.12, 0.25),
        "4": (0.25, 0.50), "5": (0.12, 0.75), "6": (0.25, 0.88),
        "7": (0.50, 0.75), "8": (0.75, 0.88), "9": (0.88, 0.75),
        "10": (0.75, 0.50), "11": (0.88, 0.25), "12": (0.75, 0.12),
    }
    for h_key, (fx, fy) in centers.items():
        h_info = north_houses.get(h_key) or {}
        r_name = h_info.get("rashi", "")
        r_num = str(RASHIS.index(r_name) + 1) if r_name in RASHIS else h_key
        planets_txt = " ".join((h_info.get("planets") or [])[:5])
        cx = x + fx * size
        cy = y + fy * size
        pdf.set_text_color(154, 91, 19)
        pdf.set_font(font_name, "", 6.5)
        pdf.set_xy(cx - 10, cy - 4.5)
        pdf.cell(20, 3.5, r_num, align="C")
        if planets_txt:
            pdf.set_text_color(15, 41, 74)
            pdf.set_font(font_name, "B" if font_name != "Helvetica" else "", 6.8)
            pdf.set_xy(cx - 14, cy - 0.5)
            pdf.cell(28, 3.5, planets_txt[:16], align="C")

    pdf.set_text_color(15, 41, 74)
    pdf.set_font(font_name, "B" if font_name != "Helvetica" else "", 7.5)
    pdf.set_xy(x, y + size + 1)
    pdf.cell(size, 4.5, title, align="C")
    pdf.set_line_width(0.2)


def _draw_south_indian_chart(
    pdf: Any,
    x: float,
    y: float,
    size: float,
    signs_planets: dict[int, list[str]],
    asc_idx: int | None,
    title: str,
    font_name: str,
) -> None:
    """Draw a vector Navy/Gold South Indian 4x4 grid chart on FPDF canvas."""
    cells = {
        11: (0, 0), 0: (1, 0), 1: (2, 0), 2: (3, 0),
        3: (3, 1), 4: (3, 2), 5: (3, 3), 6: (2, 3),
        7: (1, 3), 8: (0, 3), 9: (0, 2), 10: (0, 1),
    }
    step = size / 4.0
    pdf.set_draw_color(15, 41, 74)
    pdf.set_line_width(0.35)
    for r_idx, (col, row) in cells.items():
        cx = x + col * step
        cy = y + row * step
        pdf.set_fill_color(255, 253, 247)
        pdf.rect(cx, cy, step, step, style="FD")
        pdf.set_text_color(154, 91, 19)
        pdf.set_font(font_name, "", 6.2)
        pdf.set_xy(cx + 1, cy + 1)
        pdf.cell(step - 2, 3.5, RASHIS[r_idx][:3])
        labels = list(signs_planets.get(r_idx, []))
        if asc_idx == r_idx:
            labels.insert(0, "Asc")
        if labels:
            pdf.set_text_color(15, 41, 74)
            pdf.set_font(font_name, "B" if font_name != "Helvetica" else "", 6.5)
            pdf.set_xy(cx + 0.5, cy + step * 0.45)
            pdf.cell(step - 1, 3.5, " ".join(labels[:3])[:11], align="C")

    pdf.set_fill_color(254, 249, 238)
    pdf.set_draw_color(184, 134, 11)
    pdf.rect(x + step, y + step, 2 * step, 2 * step, style="FD")
    pdf.set_text_color(15, 41, 74)
    pdf.set_font(font_name, "B" if font_name != "Helvetica" else "", 7.2)
    short_inner = title.split("(")[0].strip()[:18]
    pdf.set_xy(x + step, y + size * 0.46)
    pdf.cell(2 * step, 4.5, short_inner, align="C")
    pdf.set_xy(x, y + size + 1)
    pdf.cell(size, 4.5, title, align="C")
    pdf.set_line_width(0.2)


def _draw_east_indian_chart(
    pdf: Any,
    x: float,
    y: float,
    size: float,
    signs_planets: dict[int, list[str]],
    asc_idx: int | None,
    title: str,
    font_name: str,
) -> None:
    """Draw a vector Navy/Gold East Indian fixed-rashi chart on FPDF canvas."""
    pdf.set_fill_color(255, 253, 247)
    pdf.set_draw_color(15, 41, 74)
    pdf.set_line_width(0.45)
    pdf.rect(x, y, size, size, style="FD")
    t1 = size / 3.0
    t2 = 2.0 * t1
    pdf.set_draw_color(184, 134, 11)
    pdf.line(x + t1, y, x + t1, y + size)
    pdf.line(x + t2, y, x + t2, y + size)
    pdf.line(x, y + t1, x + size, y + t1)
    pdf.line(x, y + t2, x + size, y + t2)
    pdf.set_draw_color(15, 41, 74)
    pdf.line(x, y, x + t1, y + t1)
    pdf.line(x + size, y, x + t2, y + t1)
    pdf.line(x, y + size, x + t1, y + t2)
    pdf.line(x + size, y + size, x + t2, y + t2)
    pdf.set_fill_color(254, 249, 238)
    pdf.rect(x + t1, y + t1, t1, t1, style="FD")

    east_pos = {
        0: (0.50, 0.16, "Ar"), 1: (0.22, 0.09, "Ta"), 2: (0.10, 0.23, "Ge"),
        3: (0.16, 0.50, "Ca"), 4: (0.10, 0.77, "Le"), 5: (0.22, 0.91, "Vi"),
        6: (0.50, 0.84, "Li"), 7: (0.78, 0.91, "Sc"), 8: (0.90, 0.77, "Sg"),
        9: (0.84, 0.50, "Cp"), 10: (0.90, 0.23, "Aq"), 11: (0.78, 0.09, "Pi"),
    }
    for r_idx, (fx, fy, sab) in east_pos.items():
        labels = list(signs_planets.get(r_idx, []))
        if asc_idx == r_idx:
            labels.insert(0, "Asc")
        cx, cy = x + fx * size, y + fy * size
        pdf.set_text_color(154, 91, 19)
        pdf.set_font(font_name, "", 5.8)
        pdf.set_xy(cx - 8, cy - 3.5)
        pdf.cell(16, 3, sab, align="C")
        if labels:
            pdf.set_text_color(15, 41, 74)
            pdf.set_font(font_name, "B" if font_name != "Helvetica" else "", 6.0)
            pdf.set_xy(cx - 10, cy - 0.5)
            pdf.cell(20, 3, " ".join(labels[:3])[:10], align="C")

    pdf.set_text_color(15, 41, 74)
    pdf.set_font(font_name, "B" if font_name != "Helvetica" else "", 7.5)
    pdf.set_xy(x, y + size + 1)
    pdf.cell(size, 4.5, title, align="C")
    pdf.set_line_width(0.2)


def _draw_western_circular_chart(
    pdf: Any,
    x: float,
    y: float,
    size: float,
    western_data: dict[str, Any],
    title: str,
    font_name: str,
) -> None:
    """Draw a vector 360-degree Western Tropical Circular wheel on FPDF canvas."""
    cx = x + size / 2.0
    cy = y + size / 2.0
    r_outer = size * 0.48
    r_mid = size * 0.35
    r_inner = size * 0.18
    pdf.set_fill_color(255, 253, 247)
    pdf.set_draw_color(15, 41, 74)
    pdf.set_line_width(0.5)
    pdf.ellipse(cx - r_outer, cy - r_outer, 2 * r_outer, 2 * r_outer, style="FD")
    pdf.set_draw_color(184, 134, 11)
    pdf.ellipse(cx - r_mid, cy - r_mid, 2 * r_mid, 2 * r_mid, style="D")
    pdf.set_fill_color(254, 249, 238)
    pdf.ellipse(cx - r_inner, cy - r_inner, 2 * r_inner, 2 * r_inner, style="FD")

    for idx in range(12):
        ang = math.radians(idx * 30.0)
        pdf.line(
            cx + r_mid * math.cos(ang),
            cy - r_mid * math.sin(ang),
            cx + r_outer * math.cos(ang),
            cy - r_outer * math.sin(ang),
        )
        m_ang = math.radians(idx * 30.0 + 15.0)
        lx = cx + ((r_mid + r_outer) / 2.0) * math.cos(m_ang)
        ly = cy - ((r_mid + r_outer) / 2.0) * math.sin(m_ang)
        pdf.set_text_color(15, 41, 74)
        pdf.set_font(font_name, "", 5.8)
        pdf.set_xy(lx - 5, ly - 1.5)
        pdf.cell(10, 3, RASHIS[idx][:3], align="C")

    chart = western_data.get("natal_chart") or western_data.get("chart") or western_data
    for p_name, p_info in (chart.get("planets") or {}).items():
        if not isinstance(p_info, dict) or p_info.get("longitude") is None:
            continue
        lon = float(p_info["longitude"])
        ang = math.radians(lon)
        px = cx + (r_mid * 0.78) * math.cos(ang)
        py = cy - (r_mid * 0.78) * math.sin(ang)
        pdf.set_text_color(124, 45, 18)
        pdf.set_font(font_name, "B" if font_name != "Helvetica" else "", 6.0)
        pdf.set_xy(px - 4, py - 1.5)
        pdf.cell(8, 3, _PLANET_ABBR.get(p_name, p_name[:2]), align="C")

    pdf.set_text_color(15, 41, 74)
    pdf.set_font(font_name, "B" if font_name != "Helvetica" else "", 7.5)
    pdf.set_xy(x, y + size + 1)
    pdf.cell(size, 4.5, title, align="C")
    pdf.set_line_width(0.2)


def _draw_loshu_grid(
    pdf: Any, x: float, y: float, size: float, counts: dict[str, int], title: str, font_name: str
) -> None:
    """Draw a traditional 3x3 Lo Shu Numerology Grid."""
    grid_nums = ((4, 9, 2), (3, 5, 7), (8, 1, 6))
    cell = size / 3.0
    pdf.set_draw_color(15, 41, 74)
    pdf.set_line_width(0.4)
    for r_i, row in enumerate(grid_nums):
        for c_i, num in enumerate(row):
            cx = x + c_i * cell
            cy = y + r_i * cell
            cnt = int(counts.get(str(num), 0))
            pdf.set_fill_color(254, 243, 199) if cnt > 0 else pdf.set_fill_color(248, 250, 252)
            pdf.rect(cx, cy, cell, cell, style="FD")
            txt = str(num) * min(cnt, 4) if cnt > 0 else "—"
            pdf.set_text_color(15, 41, 74) if cnt > 0 else pdf.set_text_color(148, 163, 184)
            pdf.set_font(font_name, "B" if font_name != "Helvetica" else "", 9.5)
            pdf.set_xy(cx, cy + cell * 0.35)
            pdf.cell(cell, 5, txt, align="C")
    pdf.set_text_color(15, 41, 74)
    pdf.set_font(font_name, "B" if font_name != "Helvetica" else "", 7.5)
    pdf.set_xy(x, y + size + 1)
    pdf.cell(size, 4.5, title, align="C")


def render_premium_fpdf_report(
    *,
    customer: Customer,
    analysis_payload: dict[str, Any],
    approved_remedies: list[CustomerRemedy],
    notes: list[ConsultationNote],
    language: str,
    report_number: str,
    report_type: str = "complete_life_report",
    astrologer_name: str = "Assigned Astrologer",
    approval_date: str = "",
    is_draft: bool = False,
) -> bytes:
    """Render a multi-page (5-10p basic or 22-38p Sampoorna Jeevan Vishleshan) Navy/Gold/Ivory Unicode PDF."""
    from fpdf import FPDF  # type: ignore[import-not-found]
    from fpdf.fonts import FontFace  # type: ignore[import-not-found]

    lang = norm_lang(language)
    is_hi = lang == "hi"
    lbl = REPORT_LABELS[lang]
    is_basic = report_type == "basic_kundli"

    # Load Unicode Devanagari/Latin font
    reg_font = next((p for p in _FONT_REGULAR_CANDIDATES if p.exists()), None)
    bold_font = next((p for p in _FONT_BOLD_CANDIDATES if p.exists()), reg_font)

    class KundliPDF(FPDF):
        def __init__(self) -> None:
            super().__init__(orientation="P", unit="mm", format="A4")
            self.font_key = "Helvetica"
            if reg_font is not None:
                self.add_font("UniFont", "", str(reg_font))
                self.add_font("UniFont", "B", str(bold_font))
                self.font_key = "UniFont"
                try:
                    self.set_text_shaping(True)
                except Exception:
                    pass

        def header(self) -> None:
            # Navy + Antique Gold border frame on every page
            self.set_fill_color(255, 253, 247)
            self.rect(0, 0, 210, 297, style="F")
            self.set_draw_color(15, 41, 74)
            self.set_line_width(0.8)
            self.rect(7, 7, 196, 283, style="D")
            self.set_draw_color(184, 134, 11)
            self.set_line_width(0.35)
            self.rect(9, 9, 192, 279, style="D")
            self.set_line_width(0.2)
            if self.page_no() == 1:
                return
            self.set_y(11.5)
            self.set_font(self.font_key, "B" if self.font_key != "Helvetica" else "", 8.2)
            self.set_text_color(15, 41, 74)
            hdr_title = ("जन्म कुंडली" if is_basic else "संपूर्ण जीवन विश्लेषण") if is_hi else (lbl["basic_title"] if is_basic else "Sampoorna Jeevan Vishleshan")
            st_txt = ("प्रारूप (DRAFT)" if is_hi else "DRAFT PREVIEW") if is_draft else ("अनुमोदित" if is_hi else "Approved")
            self.set_x(13)
            self.cell(125, 5, f"{customer.full_name}  |  {hdr_title}", align="L")
            self.set_text_color(154, 91, 19)
            self.cell(59, 5, f"{report_number} [{st_txt}]", align="R")
            self.set_draw_color(184, 134, 11)
            self.line(13, 18, 197, 18)
            self.set_y(21)

        def footer(self) -> None:
            self.set_draw_color(184, 134, 11)
            self.line(13, 280, 197, 280)
            self.set_y(281.5)
            self.set_x(13)
            self.set_font(self.font_key, "", 7.5)
            self.set_text_color(71, 85, 105)
            pg_txt = f"पृष्ठ {self.page_no()} / {{nb}}" if is_hi else f"Page {self.page_no()} of {{nb}}"
            self.cell(
                135,
                4.5,
                f"ideologyby_osho  |  {astrologer_name}  |  {approval_date or datetime.now(UTC).strftime('%Y-%m-%d')}",
                align="L",
            )
            self.set_text_color(15, 41, 74)
            self.cell(49, 4.5, pg_txt, align="R")

    pdf = KundliPDF()
    pdf.alias_nb_pages()
    pdf.set_margins(left=14, top=22, right=14)
    pdf.set_auto_page_break(auto=True, margin=20)
    fn = pdf.font_key
    bold_style = "B" if fn != "Helvetica" else ""

    head_style = FontFace(emphasis=bold_style, color=(254, 243, 199), fill_color=(15, 41, 74))

    def ensure_space(needed_mm: float) -> None:
        if pdf.get_y() + needed_mm > 274:
            pdf.add_page()

    def sec_banner(title: str) -> None:
        ensure_space(32)
        pdf.ln(2.5)
        pdf.set_fill_color(15, 41, 74)
        pdf.set_text_color(254, 243, 199)
        pdf.set_font(fn, bold_style, 11)
        pdf.set_x(14)
        pdf.cell(182, 7.5, f"  {title}", fill=True, new_x="LMARGIN", new_y="NEXT")
        pdf.set_fill_color(184, 134, 11)
        pdf.rect(14, pdf.get_y() - 7.5, 2.2, 7.5, style="F")
        pdf.set_text_color(30, 41, 59)
        pdf.ln(2)

    def sub_hdr(text: str) -> None:
        ensure_space(12)
        pdf.set_font(fn, bold_style, 9.8)
        pdf.set_text_color(15, 41, 74)
        pdf.multi_cell(182, 5.5, text, new_x="LMARGIN", new_y="NEXT")
        pdf.set_text_color(30, 41, 59)

    def para(text: str, size: float = 9.2) -> None:
        clean = _safe(text)
        pdf.set_font(fn, "", size)
        pdf.set_text_color(30, 41, 59)
        pdf.multi_cell(182, 5.1, clean, new_x="LMARGIN", new_y="NEXT")

    def card(title: str, body_lines: list[str]) -> None:
        est_h = 10 + sum(max(1, len(ln) // 75) * 5.0 for ln in body_lines)
        ensure_space(min(est_h, 55))
        y0 = pdf.get_y()
        pdf.set_fill_color(254, 249, 238)
        pdf.set_draw_color(184, 134, 11)
        pdf.set_x(14)
        pdf.set_font(fn, bold_style, 9.5)
        pdf.set_text_color(15, 41, 74)
        pdf.multi_cell(182, 5.5, f" {title}", border="LTR", fill=True, new_x="LMARGIN", new_y="NEXT")
        pdf.set_font(fn, "", 8.8)
        pdf.set_text_color(30, 41, 59)
        body_txt = "\n".join(ln for ln in body_lines if ln)
        pdf.multi_cell(182, 4.9, _safe(body_txt), border="LBR", fill=True, new_x="LMARGIN", new_y="NEXT")
        pdf.set_fill_color(15, 41, 74)
        y1 = pdf.get_y()
        if y1 > y0:
            pdf.rect(14, y0, 1.5, y1 - y0, style="F")
        pdf.ln(1.8)

    def styled_table(headers: list[str], rows: list[list[str]], col_widths: list[int], font_sz: float = 8.2) -> None:
        if not rows:
            para("डेटा उपलब्ध नहीं है।" if is_hi else "No records available.")
            return
        ensure_space(24)
        pdf.set_font(fn, "", font_sz)
        pdf.set_text_color(30, 41, 59)
        pdf.set_fill_color(255, 253, 247)
        pdf.set_draw_color(203, 213, 225)
        with pdf.table(
            col_widths=col_widths,
            text_align="LEFT",
            line_height=4.8,
            padding=(1.5, 2, 1.5, 2),
            headings_style=head_style,
            cell_fill_color=(250, 246, 235),
            cell_fill_mode="ROWS",
            borders_layout="ALL",
            width=182,
        ) as table:
            hdr = table.row()
            for h in headers:
                hdr.cell(_safe(h))
            for r in rows:
                trow = table.row()
                for val in r:
                    trow.cell(_safe(val))
        pdf.ln(2.5)

    # ==========================================================
    # PAGE 1: PREMIUM COVER PAGE
    # ==========================================================
    pdf.add_page()
    pdf.set_y(16)
    pdf.set_fill_color(15, 41, 74)
    pdf.set_text_color(248, 231, 176)
    pdf.set_font(fn, bold_style, 11)
    pdf.cell(182, 8, lbl["brand_name"], fill=True, align="C", new_x="LMARGIN", new_y="NEXT")
    pdf.set_fill_color(184, 134, 11)
    pdf.rect(14, pdf.get_y(), 182, 1.2, style="F")
    pdf.ln(10)

    _draw_cover_mandala(pdf, 105, 58, 24)
    pdf.set_y(88)
    pdf.set_text_color(15, 41, 74)
    pdf.set_font(fn, bold_style, 19)
    pdf.multi_cell(182, 9.5, lbl["basic_title"] if is_basic else lbl["life_title"], align="C", new_x="LMARGIN", new_y="NEXT")
    pdf.ln(2)
    pdf.set_font(fn, "", 10.5)
    pdf.set_text_color(139, 90, 20)
    pdf.multi_cell(182, 6, lbl["subtitle"], align="C", new_x="LMARGIN", new_y="NEXT")
    pdf.ln(6)

    kundli = analysis_payload.get("kundli") or analysis_payload.get("birth_chart") or {}
    dasha = analysis_payload.get("current_dasha") or {}
    cur_maha = dasha.get("current_mahadasha") or analysis_payload.get("current_mahadasha") or {}
    cur_antar = dasha.get("current_antardasha") or analysis_payload.get("current_antardasha") or {}

    lagna_disp = HI_RASHIS.get(str(kundli.get("lagna")), str(kundli.get("lagna") or "-")) if is_hi else _safe(kundli.get("lagna"))
    rashi_disp = HI_RASHIS.get(str(kundli.get("janam_rashi")), str(kundli.get("janam_rashi") or "-")) if is_hi else _safe(kundli.get("janam_rashi"))
    maha_disp = HI_PLANETS.get(str(cur_maha.get("lord")), str(cur_maha.get("lord") or "-")) if is_hi else _safe(cur_maha.get("lord"))
    antar_disp = HI_PLANETS.get(str(cur_antar.get("lord")), str(cur_antar.get("lord") or "-")) if is_hi else _safe(cur_antar.get("lord"))

    cover_rows = [
        [lbl["customer_name"], customer.full_name, lbl["report_id"], report_number],
        [lbl["dob"], str(customer.date_of_birth), lbl["time"], f"{customer.birth_time or 'Unknown'} ({customer.birth_time_accuracy.value})"],
        [lbl["place"], _safe(customer.birth_place), "Timezone", _safe(customer.iana_timezone, "Asia/Kolkata")],
        ["लग्न (Lagna)" if is_hi else "Lagna", lagna_disp, "जन्म राशि" if is_hi else "Janam Rashi", rashi_disp],
        ["नक्षत्र (Nakshatra)" if is_hi else "Nakshatra", f"{_safe(kundli.get('janam_nakshatra'))} (Pada {_safe(kundli.get('nakshatra_pada'))})", "सक्रिय दशा" if is_hi else "Active Dasha", f"{maha_disp} / {antar_disp}"],
        ["समीक्षक ज्योतिषी" if is_hi else "Astrologer", astrologer_name, "अनुमोदन स्थिति" if is_hi else "Status", ("प्रारूप (DRAFT)" if is_draft else "अनुमोदित (Approved)") if is_hi else ("DRAFT PREVIEW" if is_draft else "Approved")],
    ]
    pdf.set_y(116)
    styled_table(["विवरण" if is_hi else "Field", "मान" if is_hi else "Value", "विवरण" if is_hi else "Field", "मान" if is_hi else "Value"], cover_rows, [32, 59, 32, 59], font_sz=8.8)

    pdf.set_y(210)
    card(
        "गोपनीयता एवं परामर्श सूचना" if is_hi else "Confidentiality & Advisory Notice",
        [
            lbl["disclaimer"],
            f"ideologyby_osho  |  Generated: {datetime.now(UTC).strftime('%Y-%m-%d %H:%M UTC')}",
        ],
    )

    # ==========================================================
    # COMMON HELPER EXTRACTION
    # ==========================================================
    charts_svg = kundli.get("charts_svg") or {}
    d1_houses = (charts_svg.get("D1") or {}).get("north_indian_houses") or (kundli.get("chart_layouts") or {}).get("north_indian_houses") or {}
    shoda = kundli.get("shodashavarga") or {}
    planets_list = analysis_payload.get("planetary_positions") or []
    bhavas = kundli.get("bhavas") or []
    aspects = kundli.get("planetary_aspects") or []
    western_mod = next((r.get("calculated_data") for r in (analysis_payload.get("individual_astrology_results") or []) if r.get("system") == "western"), {}) or {}

    if not d1_houses and planets_list:
        d1_houses = {str(h): {"rashi": "", "planets": []} for h in range(1, 13)}
    d1_varga_signs = {s: [] for s in range(12)}
    d1_asc_idx = None
    if "D1" in shoda:
        _, d1_varga_signs, d1_asc_idx = build_varga_houses(shoda["D1"])
    elif planets_list:
        for p in planets_list:
            rn = p.get("rashi_name")
            if rn in RASHIS:
                d1_varga_signs[RASHIS.index(rn)].append(_PLANET_ABBR.get(str(p.get("planet")), str(p.get("planet"))[:2]))
        if kundli.get("lagna") in RASHIS:
            d1_asc_idx = RASHIS.index(kundli["lagna"])

    # ==========================================================
    # TABLE OF CONTENTS & CUSTOMER PROFILE (Page 2)
    # ==========================================================
    pdf.add_page()
    if not is_basic:
        sec_banner(lbl["toc"])
        toc_keys = [
            "customer_sec", "executive", "general_life", "kundli_charts", "div_charts",
            "planets", "bhavas", "panchang", "dasha", "shadbala", "past", "present",
            "problems", "future", "life_areas", "yogas", "systems", "numerology",
            "questions_ans", "combined_findings", "success", "remedies", "action_plan", "notes", "sources",
        ]
        toc_rows = [[str(idx + 1), lbl[k]] for idx, k in enumerate(toc_keys)]
        styled_table(["क्र." if is_hi else "#", "अध्याय / अनुभाग (Section Title)" if is_hi else "Section"], toc_rows, [14, 168], font_sz=8.2)
        pdf.add_page()

    # 1. Customer Personal & Birth Details
    sec_banner(lbl["customer_sec"])
    calc_set = analysis_payload.get("calculation_settings") or {}
    pers_rows = [
        ["पूरा नाम" if is_hi else "Full Name", customer.full_name, "वर्तमान स्थान" if is_hi else "Current Location", _safe(customer.current_location)],
        ["व्यवसाय" if is_hi else "Occupation", _safe(customer.occupation), "शिक्षा" if is_hi else "Education", _safe(customer.education)],
        ["वैवाहिक स्थिति" if is_hi else "Marital Status", _safe(customer.marital_status), "पसंदीदा भाषा" if is_hi else "Language", lang],
        ["अक्षांश / देशांतर" if is_hi else "Lat / Lon", f"{_safe(customer.latitude)} / {_safe(customer.longitude)}", "अयनांश / भाव पद्धति" if is_hi else "Ayanamsa / House", f"{_safe(calc_set.get('ayanamsa', 'lahiri'))} / {_safe(calc_set.get('house_system', 'whole_sign'))}"],
    ]
    styled_table(["क्षेत्र" if is_hi else "Field", "विवरण" if is_hi else "Detail", "क्षेत्र" if is_hi else "Field", "विवरण" if is_hi else "Detail"], pers_rows, [36, 55, 36, 55], font_sz=8.5)

    # ==========================================================
    # EXECUTIVE SUMMARY + GENERAL LIFE PILLARS (When Available)
    # ==========================================================
    if analysis_payload.get("combined_summary") or analysis_payload.get("general_life_analysis"):
        if analysis_payload.get("combined_summary"):
            sec_banner(lbl["executive"])
            card("संयुक्त परामर्श सारांश" if is_hi else "Executive Consultation Summary", [_safe(analysis_payload.get("combined_summary"))])

        gen = analysis_payload.get("general_life_analysis") or {}
        if gen:
            sec_banner(lbl["general_life"])
            gen_map = [
                ("सामान्य जीवन विषय" if is_hi else "General Life Themes", gen.get("general_life_themes")),
                ("शक्ति एवं अवसर" if is_hi else "Strengths & Opportunities", gen.get("strengths_and_opportunities")),
                ("आवर्ती चुनौतियाँ" if is_hi else "Recurring Challenges", gen.get("recurring_challenges")),
                ("करियर दिशा" if is_hi else "Career Direction", gen.get("career_direction")),
                ("शिक्षा संकेत" if is_hi else "Education Themes", gen.get("education_themes")),
                ("रिश्ते व विवाह" if is_hi else "Relationship Themes", gen.get("relationship_themes")),
                ("वित्तीय स्थिति" if is_hi else "Financial Themes", gen.get("financial_themes")),
                ("पारिवारिक जीवन" if is_hi else "Family Themes", gen.get("family_themes")),
                ("आध्यात्मिक रुचि" if is_hi else "Spiritual Interests", gen.get("spiritual_interests")),
                ("दीर्घकालिक अवसर" if is_hi else "Long-Term Opportunities", gen.get("long_term_opportunities")),
            ]
            styled_table(
                ["जीवन स्तंभ" if is_hi else "Life Pillar", "पारंपरिक विश्लेषण" if is_hi else "Traditional Interpretation"],
                [[k, _safe(v)] for k, v in gen_map if v],
                [46, 136],
                font_sz=8.4,
            )

    # ==========================================================
    # JANAM KUNDLI D1 — 4 CHART FORMATS (North, South, East, Western)
    # ==========================================================
    pdf.add_page()
    sec_banner(lbl["kundli_charts"])
    y_c = pdf.get_y() + 2
    _draw_north_indian_chart(pdf, 18, y_c, 76, d1_houses, "उत्तर भारतीय (North Indian D1)" if is_hi else "D1 North Indian", fn)
    _draw_south_indian_chart(pdf, 114, y_c, 76, d1_varga_signs, d1_asc_idx, "दक्षिण भारतीय (South Indian D1)" if is_hi else "D1 South Indian", fn)
    y_c2 = y_c + 86
    _draw_east_indian_chart(pdf, 18, y_c2, 76, d1_varga_signs, d1_asc_idx, "पूर्व भारतीय (East Indian D1)" if is_hi else "D1 East Indian", fn)
    _draw_western_circular_chart(pdf, 114, y_c2, 76, western_mod, "पाश्चात्य चक्र (Western Tropical)" if is_hi else "Western Circular Chart", fn)
    pdf.set_y(y_c2 + 86)

    # Divisional Charts D9, D10 & Others
    pdf.add_page()
    sec_banner(lbl["div_charts"])
    varga_pairs = [("D9", "D9 नवमांश (Navamsa)" if is_hi else "D9 Navamsa"), ("D10", "D10 दशमांश (Dashamsha)" if is_hi else "D10 Dashamsha")]
    if not is_basic:
        varga_pairs += [("D2", "D2 होरा (Hora - धन)" if is_hi else "D2 Hora"), ("D4", "D4 चतुर्थांश (Property)" if is_hi else "D4 Chaturthamsa"), ("D7", "D7 सप्तांश (Saptamsa)" if is_hi else "D7 Saptamsa"), ("D24", "D24 चतुर्विंशांश (Education)" if is_hi else "D24 Education")]

    for idx_v in range(0, len(varga_pairs), 2):
        ensure_space(82)
        yv = pdf.get_y() + 2
        for col_offset, (vc, vt) in enumerate(varga_pairs[idx_v : idx_v + 2]):
            if vc in shoda:
                vn, _, _ = build_varga_houses(shoda[vc])
                _draw_north_indian_chart(pdf, 20 + col_offset * 96, yv, 70, vn, vt, fn)
        pdf.set_y(yv + 78)

    if not is_basic and shoda:
        div_rows = []
        for vc in ("D1", "D2", "D3", "D4", "D7", "D9", "D10", "D12", "D24", "D60"):
            vd = shoda.get(vc)
            if not vd:
                continue
            pl_str = ", ".join(
                f"{pn[:2]}:{(pv.get('rashi_name') or '')[:3]}"
                for pn, pv in (vd.get("planets") or {}).items()
                if pn in ("Sun", "Moon", "Mars", "Mercury", "Jupiter", "Venus", "Saturn")
            )
            asc_v = vd.get("ascendant_rashi") or "-"
            div_rows.append([f"{vc} ({vd.get('name', '')})", HI_RASHIS.get(asc_v, asc_v) if is_hi else asc_v, pl_str])
        styled_table(["वर्ग" if is_hi else "Varga", "लग्न" if is_hi else "Lagna", "ग्रह राशि स्थिति" if is_hi else "Planetary Signs"], div_rows, [38, 36, 108], font_sz=7.8)

    # ==========================================================
    # PLANETARY POSITIONS, BHAVAS, PANCHANG & DASHA
    # ==========================================================
    sec_banner(lbl["planets"])
    pl_rows = []
    for p in planets_list:
        pname = str(p.get("planet", ""))
        rname = str(p.get("rashi_name", ""))
        dig = str(p.get("dignity") or "neutral")
        mot = ("वक्री (R)" if p.get("is_retrograde") else "मार्गी") if is_hi else ("Retro (R)" if p.get("is_retrograde") else "Direct")
        pl_rows.append([
            HI_PLANETS.get(pname, pname) if is_hi else pname,
            HI_RASHIS.get(rname, rname) if is_hi else rname,
            f"{float(p.get('degree_in_rashi', 0)):.2f}°",
            f"{_safe(p.get('nakshatra_name'))} ({_safe(p.get('pada'))})",
            _safe(p.get("house")),
            mot,
            HI_DIGNITY.get(dig, dig) if is_hi else dig.title(),
        ])
    styled_table(
        ["ग्रह", "राशि", "अंश", "नक्षत्र (चरण)", "भाव", "गति", "अवस्था"] if is_hi else ["Graha", "Rashi", "Deg", "Nakshatra", "H#", "Motion", "Dignity"],
        pl_rows,
        [27, 32, 16, 36, 12, 22, 37],
        font_sz=7.8,
    )

    if bhavas:
        sec_banner(lbl["bhavas"])
        bh_rows = [
            [
                str(b.get("house_number")),
                _safe(b.get("rashi_display")),
                _safe(b.get("lord_display")),
                _safe(b.get("lord_placed_in_house")),
                ", ".join(b.get("occupants") or []) or "-",
                _safe(b.get("signification")),
            ]
            for b in bhavas
        ]
        styled_table(
            ["भाव", "राशि", "भावेश", "स्थित", "ग्रह", "कारकत्व"] if is_hi else ["H#", "Sign", "Lord", "In H#", "Planets", "Signification"],
            bh_rows,
            [11, 28, 26, 13, 28, 76],
            font_sz=7.6,
        )

    if not is_basic and aspects:
        sub_hdr("ग्रह दृष्टि (Planetary Aspects)" if is_hi else "Planetary Aspects (Parashari Drishti)")
        asp_rows = [
            [
                HI_PLANETS.get(a["planet"], a["planet"]) if is_hi else a["planet"],
                str(a.get("from_house")),
                ", ".join(str(x) for x in (a.get("aspected_houses") or [])),
                ", ".join(a.get("aspected_planets") or []) or "-",
            ]
            for a in aspects
        ]
        styled_table(["ग्रह", "भाव से", "दृष्टि भाव", "प्रभावित ग्रह"] if is_hi else ["Planet", "From", "Aspect Houses", "Aspected Planets"], asp_rows, [32, 18, 42, 90], font_sz=7.8)

    # Birth Panchang
    panch = kundli.get("birth_panchang") or {}
    if panch:
        sec_banner(lbl["panchang"])
        tithi = panch.get("tithi") or {}
        vaar = panch.get("vaar") or {}
        pnak = panch.get("nakshatra") or {}
        pyog = panch.get("yoga") or {}
        rk = panch.get("rahu_kaal") or {}
        p_rows = [
            ["तिथि (Tithi)" if is_hi else "Tithi", f"{_safe(tithi.get('name'))} ({_safe(tithi.get('paksha'))})", "वार (Vaar)" if is_hi else "Vaar", _safe(vaar.get("name"))],
            ["नक्षत्र (Nakshatra)" if is_hi else "Nakshatra", f"{_safe(pnak.get('name'))} (चरण {_safe(pnak.get('pada'))}, स्वामी {_safe(pnak.get('lord'))})", "योग / करण" if is_hi else "Yoga / Karana", f"{_safe(pyog.get('name'))} / {_safe(panch.get('karana'))}"],
            ["सूर्योदय / सूर्यास्त" if is_hi else "Sunrise / Sunset", f"{_safe(panch.get('sunrise_utc'))[:19]} / {_safe(panch.get('sunset_utc'))[:19]}", "राहु काल" if is_hi else "Rahu Kaal", f"{_safe(rk.get('start'))[:16]} – {_safe(rk.get('end'))[:16]}"],
        ]
        styled_table(["पंचांग अंग" if is_hi else "Element", "विवरण" if is_hi else "Detail", "पंचांग अंग" if is_hi else "Element", "विवरण" if is_hi else "Detail"], p_rows, [34, 57, 32, 59], font_sz=8.0)

    # Dasha Timeline & Shadbala / Ashtakavarga
    sec_banner(lbl["dasha"])
    prat = dasha.get("current_pratyantardasha") or {}
    para(
        f"{'सक्रिय महादशा' if is_hi else 'Mahadasha'}: {maha_disp} ({_safe(cur_maha.get('start_date'))[:10]} – {_safe(cur_maha.get('end_date'))[:10]})  |  "
        f"{'अंतरदशा' if is_hi else 'Antardasha'}: {antar_disp} ({_safe(cur_antar.get('start_date'))[:10]} – {_safe(cur_antar.get('end_date'))[:10]})  |  "
        f"{'प्रत्यंतर' if is_hi else 'Pratyantardasha'}: {_safe(prat.get('lord'))}"
    )
    m_rows = []
    for mh in (dasha.get("mahadashas") or []):
        ml = str(mh.get("lord", ""))
        ant_summary = ", ".join(f"{a.get('lord')}({str(a.get('end_date', ''))[:4]})" for a in (mh.get("antardashas") or [])[:5])
        m_rows.append([
            HI_PLANETS.get(ml, ml) if is_hi else ml,
            str(mh.get("start_date", ""))[:10],
            str(mh.get("end_date", ""))[:10],
            f"{mh.get('duration_years', '')}",
            ant_summary or "-",
        ])
    styled_table(["महादशा स्वामी", "आरंभ", "समाप्ति", "वर्ष", "प्रमुख अंतरदशा क्रम"] if is_hi else ["Mahadasha", "Start", "End", "Years", "Antardashas"], m_rows, [30, 24, 24, 16, 88], font_sz=7.8)

    shad = kundli.get("shadbala") or {}
    av = kundli.get("ashtakavarga") or {}
    if (shad.get("planets") or av.get("sarvashtakavarga")):
        sec_banner(lbl["shadbala"])
        if shad.get("planets"):
            s_rows = []
            for pl, sd in (shad.get("planets") or {}).items():
                is_ok = bool(sd.get("meets_minimum", sd.get("is_sufficient")))
                req_r = sd.get("minimum_required_rupas", sd.get("required_rupas", "-"))
                s_rows.append([
                    HI_PLANETS.get(pl, pl) if is_hi else pl,
                    f"{sd.get('sthana_bala', '-')}",
                    f"{sd.get('dig_bala', '-')}",
                    f"{sd.get('kala_bala', '-')}",
                    f"{sd.get('chesta_bala', '-')}",
                    f"{sd.get('naisargika_bala', '-')}",
                    f"{sd.get('drik_bala', '-')}",
                    f"{sd.get('total_rupas', '-')} ({req_r})",
                    "सबल" if is_hi and is_ok else ("न्यून" if is_hi else ("Strong" if is_ok else "Low")),
                ])
            styled_table(
                ["ग्रह", "स्थान", "दिग्", "काल", "चेष्टा", "नैस.", "दृक्", "रुप (न्यून.)", "स्थिति"] if is_hi else ["Graha", "Sthana", "Dig", "Kala", "Chesta", "Nais.", "Drik", "Rupas (Req)", "Status"],
                s_rows,
                [28, 17, 15, 17, 17, 15, 15, 32, 26],
                font_sz=7.4,
            )

        if av.get("sarvashtakavarga"):
            sav_rows = [[HI_RASHIS.get(r, r) if is_hi else r, str(pts)] for r, pts in (av.get("sarvashtakavarga") or {}).items()]
            paired_sav = []
            for i in range(0, len(sav_rows), 2):
                left = sav_rows[i]
                right = sav_rows[i + 1] if i + 1 < len(sav_rows) else ["-", "-"]
                paired_sav.append(left + right)
            styled_table(["राशि", "बिंदु (SAV)", "राशि", "बिंदु (SAV)"] if is_hi else ["Sign", "SAV Bindus", "Sign", "SAV Bindus"], paired_sav, [50, 41, 50, 41], font_sz=8.0)

    # ==========================================================
    # PAST, PRESENT, PROBLEMS & FUTURE SECTIONS (Both Basic & Full when present)
    # ==========================================================
    if analysis_payload.get("past_analysis") or analysis_payload.get("present_analysis") or analysis_payload.get("future_analysis"):
        # 11. Past
        if analysis_payload.get("past_analysis"):
            sec_banner(lbl["past"])
            for p_item in (analysis_payload.get("past_analysis") or [])[: (4 if is_basic else 12)]:
                lines = [p_item.get("traditional_interpretation", "")]
                if p_item.get("customer_reported_event"):
                    lines.append(f"{'जातक-उल्लिखित अनुभव' if is_hi else 'Reported Event'}: {p_item['customer_reported_event']}")
                if p_item.get("comparison_notes"):
                    lines.append(f"{'समीक्षा नोट' if is_hi else 'Comparison Note'}: {p_item['comparison_notes']}")
                card(f"{p_item.get('lord_or_cycle')} ({p_item.get('start_date') or ''} – {p_item.get('end_date') or ''})", lines)

        # 12. Present & Current Gochar
        pres = analysis_payload.get("present_analysis") or {}
        if pres:
            sec_banner(lbl["present"])
            card("वर्तमान दशा सारांश" if is_hi else "Current Period Overview", [pres.get("summary", ""), *list(pres.get("traditional_themes") or []), *list(pres.get("practical_priorities") or [])])
            tr_rows = [
                [
                    HI_PLANETS.get(t["planet"], t["planet"]) if is_hi else t["planet"],
                    HI_RASHIS.get(str(t.get("transit_rashi")), _safe(t.get("transit_rashi"))) if is_hi else _safe(t.get("transit_rashi")),
                    _safe(t.get("house_from_natal_moon")),
                    _safe(t.get("house_from_natal_lagna")),
                    _safe(t.get("interpretation")),
                ]
                for t in (pres.get("current_transits") or [])
            ]
            if tr_rows:
                styled_table(["गोचर ग्रह", "वर्तमान राशि", "चंद्र से भाव", "लग्न से भाव", "संकेत"] if is_hi else ["Transit", "Sign", "From Moon", "From Lagna", "Note"], tr_rows, [28, 30, 18, 18, 88], font_sz=7.7)

        # 13. Problems
        probs = analysis_payload.get("problem_analyses") or []
        if probs:
            sec_banner(lbl["problems"])
            for pa in probs:
                plines = [
                    f"{'बताया गया तथ्य' if is_hi else 'Reported'}: {(pa.get('reported_facts') or {}).get('description') or '-'}",
                    pa.get("traditional_interpretation", ""),
                    f"{'व्यावहारिक कदम' if is_hi else 'Practical Guidance'}: {'; '.join(pa.get('practical_guidance') or [])}",
                ]
                if pa.get("medical_disclaimer"):
                    plines.append(pa["medical_disclaimer"])
                card(f"[{pa.get('problem_category')}] {pa.get('problem_title')}", plines)

        # 14. Future Periods
        fut = analysis_payload.get("future_analysis") or {}
        if fut:
            sec_banner(lbl["future"])
            f_keys = ("next_3_months", "next_6_months", "next_1_year", "long_term_dasha") if is_basic else ("next_30_days", "next_3_months", "next_6_months", "next_1_year", "next_2_years", "next_5_years", "long_term_dasha")
            for h_key in f_keys:
                for item in (fut.get(h_key) or [])[: (2 if is_basic else 6)]:
                    da = item.get("applicable_dasha") or {}
                    d_str = f"{da.get('mahadasha', '-')} / {da.get('antardasha', '-')}"
                    card(
                        f"{item.get('horizon_label')} ({item.get('start_date')} – {item.get('end_date')}) | {d_str}",
                        [
                            f"{'अवसर' if is_hi else 'Opportunities'}: {'; '.join(item.get('traditional_opportunities') or [])}",
                            f"{'चुनौतियाँ' if is_hi else 'Challenges'}: {'; '.join(item.get('traditional_challenges') or [])}",
                            f"{'मार्गदर्शन' if is_hi else 'Guidance'}: {'; '.join(item.get('practical_guidance') or [])}",
                            f"{'सीमाएँ' if is_hi else 'Limitations'}: {item.get('limitations', '')}",
                        ],
                    )

        # 15. Life Area Deep Dives (Complete Life)
        if not is_basic and analysis_payload.get("life_area_analysis"):
            sec_banner(lbl["life_areas"])
            for a_key, area in (analysis_payload.get("life_area_analysis") or {}).items():
                card(
                    area.get("area_title") or a_key.title(),
                    [
                        area.get("summary", ""),
                        *list(area.get("traditional_themes") or []),
                        f"{'अवसर' if is_hi else 'Opportunities'}: {'; '.join(area.get('opportunities') or [])}",
                        f"{'सावधानी' if is_hi else 'Challenges'}: {'; '.join(area.get('challenges') or [])}",
                        f"{'व्यावहारिक कदम' if is_hi else 'Guidance'}: {'; '.join(area.get('practical_guidance') or [])}",
                    ],
                )

    # ==========================================================
    # YOGAS & DOSHAS (Both Basic & Full)
    # ==========================================================
    sec_banner(lbl["yogas"])
    for y in (analysis_payload.get("detected_yogas") or []):
        card(
            f"[योग / Yoga] {y.get('name')}",
            [
                y.get("traditional_interpretation", ""),
                f"{'स्थितियाँ' if is_hi else 'Conditions'}: {y.get('detected_conditions')} | {'स्रोत' if is_hi else 'Source'}: {y.get('source_reference')}",
            ],
        )
    for d in (analysis_payload.get("detected_doshas") or []):
        card(
            f"[दोष / Dosha] {d.get('name')} ({'सक्रिय' if d.get('present') else 'निरस्त/अप्रभावी'})" if is_hi else f"[Dosha] {d.get('name')} ({'Active' if d.get('present') else 'Mitigated'})",
            [
                d.get("traditional_interpretation", ""),
                f"{'अपवाद जांच' if is_hi else 'Exceptions Checked'}: {', '.join(d.get('exceptions_evaluated') or [])} | {'स्रोत' if is_hi else 'Source'}: {d.get('source_reference')}",
            ],
        )

    # Recommended Remedies / Upay on Basic Kundli when available
    if is_basic and (analysis_payload.get("remedies") or []):
        sec_banner(lbl["remedies"])
        for drem in (analysis_payload.get("remedies") or []):
            card(
                f"{drem.get('remedy_name')} ({drem.get('related_planet') or drem.get('related_planet_or_rule', '-')})",
                [
                    f"{'क्यों सुझाया गया' if is_hi else 'Why Suggested'}: {drem.get('why_suggested') or drem.get('traditional_purpose') or '-'}",
                    f"{'मंत्र' if is_hi else 'Mantra'}: {drem.get('mantra_text') or '-'} ({drem.get('repetition_count') or ''})",
                    f"{'विधि' if is_hi else 'Instructions'}: {drem.get('instructions')}",
                    f"{'दिन व समय' if is_hi else 'Schedule'}: {drem.get('day_and_time') or '-'} | {'अवधि' if is_hi else 'Duration'}: {drem.get('duration') or '-'}",
                    f"{'सावधानियाँ' if is_hi else 'Precautions'}: {drem.get('precautions')}",
                ],
            )

    # ==========================================================
    # COMPLETE LIFE ONLY: 19 SYSTEMS, NUMEROLOGY + LO SHU, PALMISTRY, Q&A, TIMING, SUCCESS, REMEDIES, NOTES, SOURCES
    # ==========================================================
    if not is_basic:
        # 17. All 19 Astrology Systems Matrix + KP & Jaimini Deep Tables
        sec_banner(lbl["systems"])
        sys_rows = [
            [
                str(ir.get("system", "")).upper(),
                str(ir.get("status", "")),
                _safe(ir.get("provider"), "-"),
                _safe(ir.get("traditional_interpretation") or (ir.get("limitations") or [""])[0]),
            ]
            for ir in (analysis_payload.get("individual_astrology_results") or [])
        ]
        styled_table(["पद्धति" if is_hi else "System", "स्थिति" if is_hi else "Status", "प्रदाता" if is_hi else "Provider", "निष्कर्ष / टिप्पणी" if is_hi else "Findings / Notes"], sys_rows, [32, 26, 28, 96], font_sz=7.6)

        kp_mod = next((r.get("calculated_data") for r in (analysis_payload.get("individual_astrology_results") or []) if r.get("system") == "kp"), {}) or {}
        kp_cusps = kp_mod.get("cuspal_sub_lords") or []
        if isinstance(kp_cusps, list) and kp_cusps:
            sub_hdr("KP (कृष्णमूर्ति पद्धति) 12 भाव उप-स्वामी तालिका" if is_hi else "KP Placidus Cuspal Sub-Lords Table")
            kp_rows = [
                [
                    str(c.get("house", "-")),
                    _safe(c.get("rashi")),
                    f"{float(c.get('degree_in_rashi', 0)):.2f}°",
                    _safe(c.get("nakshatra")),
                    _safe(c.get("sign_lord")),
                    _safe(c.get("star_lord")),
                    _safe(c.get("sub_lord")),
                ]
                for c in kp_cusps
            ]
            styled_table(["भाव", "राशि", "अंश", "नक्षत्र", "राशि स्वामी", "नक्षत्र स्वामी", "उप-स्वामी (SL)"] if is_hi else ["H#", "Rashi", "Deg", "Nakshatra", "Sign L", "Star L", "Sub Lord"], kp_rows, [12, 24, 18, 34, 30, 32, 32], font_sz=7.6)

        jm_mod = next((r.get("calculated_data") for r in (analysis_payload.get("individual_astrology_results") or []) if r.get("system") == "jaimini"), {}) or {}
        if jm_mod.get("chara_karakas"):
            sub_hdr("जैमिनी चर कारक एवं कारकांश विवरण" if is_hi else "Jaimini Chara Karakas & Upapada")
            jm_rows = [
                [_safe(ck.get("karaka")), HI_PLANETS.get(str(ck.get("planet")), _safe(ck.get("planet"))) if is_hi else _safe(ck.get("planet")), _safe(ck.get("rashi")), f"{ck.get('degree_in_rashi', '-')}°"]
                for ck in (jm_mod.get("chara_karakas") or [])
            ]
            styled_table(["चर कारक" if is_hi else "Karaka", "ग्रह" if is_hi else "Planet", "राशि" if is_hi else "Rashi", "अंश" if is_hi else "Deg"], jm_rows, [56, 46, 46, 34], font_sz=7.8)

        # 18. Numerology & Lo Shu Grid
        num = analysis_payload.get("numerology") or {}
        dn = num.get("dob_numbers") or {}
        if dn:
            sec_banner(lbl["numerology"])
            loshu = num.get("lo_shu_grid") or {}
            if loshu.get("digit_counts"):
                ensure_space(60)
                yl = pdf.get_y() + 2
                _draw_loshu_grid(pdf, 140, yl, 48, loshu["digit_counts"], "लो शू ग्रिड (Lo Shu Grid)" if is_hi else "Lo Shu Grid", fn)
                pdf.set_xy(14, yl)
                pdf.set_font(fn, "", 9.0)
                pdf.multi_cell(
                    118,
                    5.5,
                    (
                        f"मूलांक (Mulank): {dn.get('mulank')} ({dn.get('birth_number_planet')})\n"
                        f"भाग्यांक (Bhagyank): {dn.get('bhagyank')} / लाइफ पाथ: {dn.get('life_path_number')}\n"
                        f"व्यक्तिगत वर्ष: {dn.get('personal_year')} | माह: {dn.get('personal_month')} | दिन: {dn.get('personal_day')}\n"
                        f"उपस्थित अंक: {', '.join(str(x) for x in (loshu.get('present_numbers') or []))}\n"
                        f"अनुपस्थित अंक: {', '.join(str(x) for x in (loshu.get('missing_numbers') or []))}"
                    )
                    if is_hi
                    else (
                        f"Mulank: {dn.get('mulank')} ({dn.get('birth_number_planet')})\n"
                        f"Bhagyank: {dn.get('bhagyank')} | Life Path: {dn.get('life_path_number')}\n"
                        f"Personal Year: {dn.get('personal_year')} | Month: {dn.get('personal_month')}\n"
                        f"Present: {loshu.get('present_numbers')} | Missing: {loshu.get('missing_numbers')}"
                    ),
                )
                pdf.set_y(yl + 56)

        # 19. Optional Palmistry (hidden unless actually executed!)
        palm_res = next(
            (ir for ir in (analysis_payload.get("individual_astrology_results") or []) if ir.get("system") == "samudrik" and ir.get("status") in ("completed", "partial")),
            None,
        )
        if palm_res is not None:
            sec_banner(lbl["palmistry"])
            card("सामुद्रिक / हस्तरेखा परिणाम" if is_hi else "Palmistry Analysis", [str(palm_res.get("calculated_data") or palm_res.get("traditional_interpretation"))])

        # 20. Question-Wise Detailed Answers
        qas = analysis_payload.get("question_answers") or []
        if qas:
            sec_banner(lbl["questions_ans"])
            for idx_q, qa in enumerate(qas, start=1):
                card(
                    f"प्रश्न {idx_q}: {qa.get('original_question')}" if is_hi else f"Q{idx_q}: {qa.get('original_question')}",
                    [
                        f"{'श्रेणी' if is_hi else 'Category'}: {qa.get('question_category')}",
                        qa.get("combined_interpretation", ""),
                        f"{'कार्ययोजना' if is_hi else 'Action Plan'}: {'; '.join(qa.get('practical_action_plan') or [])}",
                        f"{'परामर्श व्याख्या' if is_hi else 'Consultation Framing'}: {qa.get('consultation_explanation', '')}",
                    ],
                )

        # 21. Combined Findings, Differences & Timing Windows
        sec_banner(lbl["combined_findings"])
        card(
            "सामान्य निष्कर्ष एवं पद्धतिगत अंतर" if is_hi else "Common & Conflicting Findings",
            [
                f"{'समान निष्कर्ष' if is_hi else 'Common Findings'}: {'; '.join(analysis_payload.get('common_findings') or [])}",
                f"{'पद्धतिगत अंतर' if is_hi else 'Differences'}: {'; '.join(analysis_payload.get('conflicting_findings') or [])}",
            ],
        )
        tw_rows = [
            [tw.get("domain", "").title(), tw.get("window_label", ""), f"{tw.get('start_date')} – {tw.get('end_date')}", tw.get("dasha_combination", ""), tw.get("traditional_theme", "")]
            for tw in (analysis_payload.get("traditional_timing_windows") or [])
        ]
        if tw_rows:
            styled_table(["क्षेत्र", "समयावधि शीर्षक", "तिथि", "दशा", "संकेत"] if is_hi else ["Domain", "Window", "Dates", "Dasha", "Theme"], tw_rows, [22, 40, 28, 36, 56], font_sz=7.6)

        # 22. Success & Life Improvement Guidance
        sec_banner(lbl["success"])
        for sg in (analysis_payload.get("success_guidance") or []):
            card(
                f"{sg.get('category_title')} [{sg.get('priority_level')}]",
                [
                    f"{'व्यावहारिक कदम' if is_hi else 'Practical Steps'}: {'; '.join(sg.get('practical_actions') or [])}",
                    f"{'पारंपरिक सहयोग' if is_hi else 'Traditional Practices'}: {'; '.join(sg.get('traditional_practices') or [])}",
                    f"{'सावधानी' if is_hi else 'Considerations'}: {'; '.join(sg.get('challenges_to_consider') or [])}",
                ],
            )

        # 23. Personalized Remedies
        sec_banner(lbl["remedies"])
        dedup_rems: list[CustomerRemedy] = []
        seen_rem_codes: set[str] = set()
        for r in approved_remedies:
            if r.remedy_code not in seen_rem_codes:
                dedup_rems.append(r)
                seen_rem_codes.add(r.remedy_code)
        rem_items = dedup_rems
        if not rem_items and is_draft:
            # Show draft remedies preview cleanly only when explicitly generating draft preview
            for drem in (analysis_payload.get("remedies") or []):
                card(
                    f"[DRAFT PREVIEW] {drem.get('remedy_name')} ({drem.get('related_planet_or_rule')})",
                    [
                        f"{'उद्देश्य' if is_hi else 'Purpose'}: {drem.get('traditional_purpose')}",
                        f"{'मंत्र' if is_hi else 'Mantra'}: {drem.get('mantra_text') or '-'} ({drem.get('repetition_count') or ''})",
                        f"{'विधि' if is_hi else 'Instructions'}: {drem.get('instructions')}",
                        f"{'सावधानियाँ' if is_hi else 'Precautions'}: {drem.get('precautions')}",
                        f"{'वैकल्पिक उपाय' if is_hi else 'Alternative'}: {drem.get('alternative_remedy') or '-'} | {'स्रोत' if is_hi else 'Source'}: {drem.get('source_reference')}",
                    ],
                )
        elif not rem_items:
            para("कोई अनुमोदित उपाय संलग्न नहीं है।" if is_hi else "No approved remedies attached.")
        else:
            for idx_r, r in enumerate(rem_items, start=1):
                loc = get_remedy_localized_fields(r.remedy_code, lang)
                card(
                    f"{idx_r}. {loc.get('remedy_name', r.remedy_name)} [{r.remedy_type}] ({r.related_planet_or_rule})",
                    [
                        f"{'उद्देश्य' if is_hi else 'Purpose'}: {loc.get('traditional_purpose', r.traditional_purpose)}",
                        f"{'मंत्र एवं संख्या' if is_hi else 'Mantra & Count'}: {loc.get('mantra_text', r.mantra_text) or '-'} ({loc.get('repetition_count', r.repetition_count) or ''})",
                        f"{'चरणबद्ध विधि' if is_hi else 'Instructions'}: {loc.get('instructions', r.instructions)}",
                        f"{'दिन व समय' if is_hi else 'Schedule'}: {loc.get('day_and_time', r.day_and_time) or '-'} | {'अवधि' if is_hi else 'Duration'}: {loc.get('duration', r.duration) or '-'} | {'लागत' if is_hi else 'Cost'}: {loc.get('estimated_cost', r.estimated_cost) or 'Low/Free'}",
                        f"{'सावधानियाँ' if is_hi else 'Precautions'}: {loc.get('precautions', r.precautions)}",
                        f"{'निःशुल्क/सरल विकल्प' if is_hi else 'Alternative'}: {loc.get('alternative_remedy', r.alternative_remedy) or '-'}",
                        f"{'शास्त्रीय स्रोत' if is_hi else 'Source'}: {loc.get('source_reference', r.source_reference)}",
                    ],
                )

        # 24. Action Plans (Immediate, 30d, 90d, 6m, Long-Term)
        sec_banner(lbl["action_plan"])
        ap_rows = [
            [
                ap.get("horizon_label", ""),
                " • ".join(ap.get("practical_steps") or []),
                ap.get("traditional_observance", ""),
            ]
            for ap in (analysis_payload.get("practical_action_plan") or [])
        ]
        styled_table(["अवधि" if is_hi else "Horizon", "व्यावहारिक कार्ययोजना" if is_hi else "Practical Steps", "पारंपरिक अनुशासन" if is_hi else "Observance"], ap_rows, [46, 84, 52], font_sz=8.0)

        # 25. Consultation Notes & Script
        sec_banner(lbl["notes"])
        note_lines = [f"• {n.summary_notes}" for n in notes] or ([analysis_payload["astrologer_consultation_script"]] if analysis_payload.get("astrologer_consultation_script") else ["कोई अतिरिक्त परामर्श टिप्पणी दर्ज नहीं है।" if is_hi else "No consultation notes recorded."])
        card("परामर्श निष्कर्ष" if is_hi else "Astrologer Consultation Notes", note_lines)

    # 26. Sources, Settings & Limitations (Both Basic & Full)
    sec_banner(lbl["sources"])
    card(
        "गणना प्रणाली, स्रोत एवं सीमाएँ" if is_hi else "Settings, Sources & Ethical Limitations",
        [
            f"Engine/Provider: {calc_set.get('provider', 'local_astronomy')} | Ayanamsa: {calc_set.get('ayanamsa', 'lahiri')} | House System: {calc_set.get('house_system', 'whole_sign')}",
            f"{'शास्त्रीय स्रोत' if is_hi else 'Sources'}: {', '.join((analysis_payload.get('sources') or [])[:12])}",
            f"{'सीमाएँ' if is_hi else 'Limitations'}: {'; '.join(analysis_payload.get('limitations') or [])}",
            lbl["disclaimer"],
        ],
    )

    return bytes(pdf.output())


def render_pdf_document(
    *,
    customer: Customer,
    analysis_payload: dict[str, Any],
    approved_remedies: list[CustomerRemedy],
    notes: list[ConsultationNote],
    language: str,
    report_number: str,
    report_type: str = "complete_life_report",
    astrologer_name: str = "Assigned Astrologer",
    approval_date: str = "",
    is_draft: bool = False,
) -> tuple[bytes, str]:
    """Render PDF via Jinja2+WeasyPrint when Pango exists, else full vector fpdf2 Unicode PDF."""
    tmpl = "basic_kundli.html" if report_type == "basic_kundli" else "complete_life_report.html"
    html_str = render_jinja_html(
        template_name=tmpl,
        customer=customer,
        analysis_payload=analysis_payload,
        approved_remedies=approved_remedies,
        notes=notes,
        language=language,
        report_number=report_number,
        astrologer_name=astrologer_name,
        approval_date=approval_date,
        is_draft=is_draft,
    )
    try:
        from weasyprint import HTML  # type: ignore[import-not-found]

        return HTML(string=html_str).write_pdf(), "weasyprint"
    except Exception:
        pdf_bytes = render_premium_fpdf_report(
            customer=customer,
            analysis_payload=analysis_payload,
            approved_remedies=approved_remedies,
            notes=notes,
            language=language,
            report_number=report_number,
            report_type=report_type,
            astrologer_name=astrologer_name,
            approval_date=approval_date,
            is_draft=is_draft,
        )
        return pdf_bytes, "fpdf2_unicode"
