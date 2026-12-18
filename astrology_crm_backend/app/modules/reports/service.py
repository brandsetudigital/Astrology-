"""WeasyPrint PDF Consultation Report generator from Astrologer-approved data only."""

import hashlib
import uuid
from datetime import UTC, date, datetime
from html import escape
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession
from starlette.concurrency import run_in_threadpool

from app.core.enums import ReviewStatus, UserRole
from app.core.exceptions import AuthorizationError, NotFoundError, ValidationError
from app.engines.combined_analysis.models import CombinedAnalysis
from app.engines.life_analysis.kundli_extractor import nak_label
from app.integrations.storage.service import object_storage
from app.modules.consultation.models import ConsultationNote
from app.modules.customers.models import Customer
from app.modules.life_analysis.models import LifeAnalysisRun
from app.modules.remedies.models import CustomerRemedy
from app.modules.reports.models import CustomerReport, ReportVersion
from app.modules.reports.pdf_generator import render_pdf_document
from app.modules.users.models import User
from app.utils.access import ensure_case_access, ensure_customer_access
from app.utils.audit import record_audit_log

_LABELS: dict[str, dict[str, str]] = {
    "en": {
        "title": "Vedic & Multi-System Astrology Consultation Report",
        "customer": "Customer & Birth Details",
        "questions": "Customer Questions & Reported Facts",
        "kundli": "Janam Kundli & Planetary Positions",
        "dasha": "Vimshottari Dasha & Gochar",
        "systems": "Individual Astrology System Findings",
        "timeline": "Past, Present & Future Traditional Analysis",
        "yogas": "Detected Yogas & Doshas",
        "numerology": "Numerology Summary",
        "combined": "Combined Astrological Synthesis",
        "remedies": "Astrologer-Approved Remedies",
        "notes": "Consultation Notes",
        "sources": "Sources & Limitations",
    },
    "hinglish": {
        "title": "Jyotish & Multi-System Consultation Report",
        "customer": "Customer aur Janam Vivaran",
        "questions": "Customer ke Sawal aur Bataye Gaye Facts",
        "kundli": "Janam Kundli aur Grah Sthiti",
        "dasha": "Mahadasha, Antardasha aur Gochar",
        "systems": "Alag-Alag Astrology Systems ke Results",
        "timeline": "Past, Present aur Future Traditional Analysis",
        "yogas": "Yog aur Dosh Vivaran",
        "numerology": "Numerology Sankshipt Vivaran",
        "combined": "Combined Astrologer Summary",
        "remedies": "Astrologer-Approved Upay (Remedies)",
        "notes": "Consultation Notes",
        "sources": "Sources aur Limitations",
    },
    "hi": {
        "title": "ज्योतिष एवं बहु-पद्धति परामर्श रिपोर्ट",
        "customer": "ग्राहक एवं जन्म विवरण",
        "questions": "ग्राहक के प्रश्न एवं तथ्य",
        "kundli": "जन्म कुंडली एवं ग्रह स्थिति",
        "dasha": "दशा एवं गोचर",
        "systems": "विभिन्न ज्योतिष पद्धतियों के परिणाम",
        "timeline": "भूत, वर्तमान एवं भविष्य पारंपरिक विश्लेषण",
        "yogas": "योग एवं दोष",
        "numerology": "अंक ज्योतिष सारांश",
        "combined": "संयुक्त विश्लेषण सारांश",
        "remedies": "ज्योतिषी द्वारा अनुमोदित उपाय",
        "notes": "परामर्श टिप्पणी",
        "sources": "स्रोत एवं सीमाएँ",
    },
}


def render_report_html(
    *,
    customer: Customer,
    analysis_payload: dict[str, Any],
    approved_remedies: list[CustomerRemedy],
    notes: list[ConsultationNote],
    language: str,
    report_number: str,
) -> str:
    """Render clean multi-language HTML for WeasyPrint PDF conversion."""
    lang_key = language if language in _LABELS else ("hi" if language == "hindi" else "en")
    lbl = _LABELS[lang_key]

    kundli = analysis_payload.get("kundli") or {}
    charts = kundli.get("chart_layouts") or {}
    north_svg = charts.get("north_indian_svg") or ""
    south_svg = charts.get("south_indian_svg") or ""

    planets_rows = "".join(
        f"<tr><td>{escape(str(p.get('planet', '')))}</td>"
        f"<td>{escape(str(p.get('rashi_name', '')))}</td>"
        f"<td>{escape(str(p.get('degree_in_rashi', '')))}</td>"
        f"<td>{escape(str(p.get('nakshatra_name', '')))} ({escape(str(p.get('pada', '')))})</td>"
        f"<td>{escape(str(p.get('house', '-')))}</td>"
        f"<td>{'R' if p.get('is_retrograde') else 'Direct'}</td></tr>"
        for p in analysis_payload.get("planetary_positions", [])
    )

    problems_html = "".join(
        f"<li><strong>{escape(str(pr.get('category', '')))}:</strong> {escape(str(pr.get('question', pr.get('description', ''))))}</li>"
        for pr in analysis_payload.get("customer_reported_problems", [])
    )

    systems_html = "".join(
        f"<li><strong>{escape(str(ir.get('system', '')).upper())}</strong> [{escape(str(ir.get('status', '')))}]: "
        f"{escape(str(ir.get('traditional_interpretation') or (ir.get('limitations') or [''])[0]))}</li>"
        for ir in analysis_payload.get("individual_results", [])
    )

    remedies_html = "".join(
        f"<div class='remedy'><h4>{escape(r.remedy_name)} ({escape(r.remedy_type)})</h4>"
        f"<p><strong>Planet/Rule:</strong> {escape(r.related_planet_or_rule)} | "
        f"<strong>Purpose:</strong> {escape(r.traditional_purpose)}</p>"
        f"<p><strong>Instructions:</strong> {escape(r.instructions)}</p>"
        f"<p><strong>Day/Time:</strong> {escape(r.day_and_time or 'Flexible')} | "
        f"<strong>Duration:</strong> {escape(r.duration or 'As advised')}</p>"
        f"<p><strong>Precautions:</strong> {escape(r.precautions)}</p>"
        f"<p><strong>Source:</strong> {escape(r.source_reference)}</p></div>"
        for r in approved_remedies
    ) or "<p>No remedies approved for this report.</p>"

    notes_html = "".join(
        f"<li>{escape(n.summary_notes)}</li>" for n in notes
    ) or "<li>No additional consultation notes recorded.</li>"

    maha = analysis_payload.get("current_mahadasha") or {}
    antar = analysis_payload.get("current_antardasha") or {}

    return f"""<!DOCTYPE html>
<html lang="{escape(lang_key)}">
<head>
<meta charset="utf-8"/>
<title>{escape(lbl['title'])}</title>
<style>
  body {{ font-family: DejaVu Sans, Arial, sans-serif; color: #1f2937; margin: 24px; font-size: 11px; line-height: 1.45; }}
  h1 {{ color: #7c2d12; border-bottom: 2px solid #9a5b13; padding-bottom: 6px; font-size: 18px; }}
  h2 {{ color: #9a5b13; margin-top: 16px; font-size: 13px; border-bottom: 1px solid #e5e7eb; padding-bottom: 3px; }}
  table {{ width: 100%; border-collapse: collapse; margin-top: 6px; font-size: 10px; }}
  th, td {{ border: 1px solid #d1d5db; padding: 4px 6px; text-align: left; }}
  th {{ background: #fef3c7; }}
  .charts {{ display: flex; gap: 16px; margin-top: 8px; }}
  .remedy {{ border: 1px solid #f3e8d2; background: #fffdf7; padding: 8px; margin-bottom: 8px; }}
  .meta {{ color: #6b7280; font-size: 10px; }}
</style>
</head>
<body>
  <h1>{escape(lbl['title'])}</h1>
  <p class="meta">Report ID: {escape(report_number)} | Generated: {datetime.now(UTC).strftime('%Y-%m-%d %H:%M UTC')} | Status: Approved</p>

  <h2>{escape(lbl['customer'])}</h2>
  <p><strong>Name:</strong> {escape(customer.full_name)} | <strong>DOB:</strong> {escape(str(customer.date_of_birth))} |
     <strong>Time:</strong> {escape(str(customer.birth_time or 'Unknown'))} ({escape(customer.birth_time_accuracy.value)}) |
     <strong>Place:</strong> {escape(customer.birth_place or 'N/A')} ({escape(customer.iana_timezone or 'UTC')})</p>

  <h2>{escape(lbl['questions'])}</h2>
  <p><strong>Primary Question:</strong> {escape(str(analysis_payload.get('question', '')))}</p>
  <ul>{problems_html}</ul>

  <h2>{escape(lbl['kundli'])}</h2>
  <p><strong>Lagna:</strong> {escape(str(kundli.get('lagna') or 'Omitted (Unknown birth time)'))} |
     <strong>Janam Rashi:</strong> {escape(str(kundli.get('janam_rashi') or 'N/A'))} |
     <strong>Sun Sign:</strong> {escape(str(kundli.get('sun_sign') or 'N/A'))} |
     <strong>Nakshatra:</strong> {escape(str(kundli.get('janam_nakshatra') or 'N/A'))} (Pada {escape(str(kundli.get('nakshatra_pada') or '-'))})</p>
  <div class="charts">{north_svg}{south_svg}</div>
  <table>
    <thead><tr><th>Graha</th><th>Rashi</th><th>Degree</th><th>Nakshatra (Pada)</th><th>House</th><th>Motion</th></tr></thead>
    <tbody>{planets_rows}</tbody>
  </table>

  <h2>{escape(lbl['dasha'])}</h2>
  <p><strong>Current Mahadasha:</strong> {escape(str(maha.get('lord', 'N/A')))} ({escape(str(maha.get('start_date', ''))[:10])} - {escape(str(maha.get('end_date', ''))[:10])}) |
     <strong>Current Antardasha:</strong> {escape(str(antar.get('lord', 'N/A')))}</p>

  <h2>{escape(lbl['systems'])}</h2>
  <ul>{systems_html}</ul>

  <h2>{escape(lbl['timeline'])}</h2>
  <p><strong>Past:</strong> {escape('; '.join(analysis_payload.get('past_period_analysis', [])))}</p>
  <p><strong>Present:</strong> {escape('; '.join(analysis_payload.get('present_period_analysis', [])))}</p>
  <p><strong>Future Traditional Themes:</strong> {escape('; '.join(analysis_payload.get('future_traditional_themes', [])))}</p>

  <h2>{escape(lbl['yogas'])}</h2>
  <p><strong>Yogas:</strong> {escape(', '.join(y.get('name', '') for y in analysis_payload.get('detected_yogas', [])) or 'None highlighted')}</p>
  <p><strong>Doshas:</strong> {escape(', '.join(d.get('name', '') for d in analysis_payload.get('detected_doshas', []) if d.get('present')) or 'None active')}</p>

  <h2>{escape(lbl['combined'])}</h2>
  <p>{escape(str(analysis_payload.get('combined_summary') or ''))}</p>

  <h2>{escape(lbl['remedies'])}</h2>
  {remedies_html}

  <h2>{escape(lbl['notes'])}</h2>
  <ul>{notes_html}</ul>

  <h2>{escape(lbl['sources'])}</h2>
  <p>Traditional astrology interpretations and remedies are cultural/spiritual guidance reviewed by the assigned Astrologer. No predictive certainty or guaranteed material outcome is implied.</p>
</body>
</html>"""


_HI_PLANETS: dict[str, str] = {
    "Sun": "सूर्य (Sun)", "Moon": "चंद्र (Moon)", "Mars": "मंगल (Mars)",
    "Mercury": "बुध (Mercury)", "Jupiter": "गुरु (Jupiter)", "Venus": "शुक्र (Venus)",
    "Saturn": "शनि (Saturn)", "Rahu": "राहु (Rahu)", "Ketu": "केतु (Ketu)",
}

_HI_RASHIS: dict[str, str] = {
    "Aries": "मेष (Aries)", "Taurus": "वृषभ (Taurus)", "Gemini": "मिथुन (Gemini)",
    "Cancer": "कर्क (Cancer)", "Leo": "सिंह (Leo)", "Virgo": "कन्या (Virgo)",
    "Libra": "तुला (Libra)", "Scorpio": "वृश्चिक (Scorpio)", "Sagittarius": "धनु (Sagittarius)",
    "Capricorn": "मकर (Capricorn)", "Aquarius": "कुंभ (Aquarius)", "Pisces": "मीन (Pisces)",
}


def _draw_north_indian_chart_fpdf(
    pdf: Any, x: float, y: float, size: float, north_houses: dict[str, Any]
) -> None:
    """Draw a vector North Indian diamond Kundli chart directly onto the FPDF canvas."""
    pdf.set_draw_color(154, 91, 19)
    pdf.set_fill_color(255, 253, 247)
    pdf.rect(x, y, size, size, style="FD")
    pdf.line(x, y, x + size, y + size)
    pdf.line(x + size, y, x, y + size)
    half = size / 2.0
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
    rashi_nums = [
        "Aries", "Taurus", "Gemini", "Cancer", "Leo", "Virgo",
        "Libra", "Scorpio", "Sagittarius", "Capricorn", "Aquarius", "Pisces",
    ]
    for h_key, (fx, fy) in centers.items():
        h_info = north_houses.get(h_key) or {}
        r_name = h_info.get("rashi", "")
        r_num = str(rashi_nums.index(r_name) + 1) if r_name in rashi_nums else h_key
        planets_txt = " ".join(h_info.get("planets") or [])
        cx = x + fx * size
        cy = y + fy * size
        pdf.set_text_color(139, 69, 19)
        pdf.set_font(size=7)
        pdf.set_xy(cx - 12, cy - 5)
        pdf.cell(24, 4, r_num, align="C")
        if planets_txt:
            pdf.set_text_color(31, 41, 55)
            pdf.set_font(size=7.5)
            pdf.set_xy(cx - 16, cy - 1)
            pdf.cell(32, 4, planets_txt[:18], align="C")


def _render_fpdf_report(
    *,
    customer: Customer,
    analysis_payload: dict[str, Any],
    approved_remedies: list[CustomerRemedy],
    notes: list[ConsultationNote],
    language: str,
    report_number: str,
) -> bytes:
    """Render a full multi-section Unicode PDF (with Hindi Devanagari shaping & North Chart) via fpdf2."""
    from pathlib import Path

    from fpdf import FPDF  # type: ignore[import-not-found]

    lang_key = language if language in _LABELS else ("hi" if language == "hindi" else "en")
    lbl = _LABELS[lang_key]
    is_hi = lang_key == "hi"

    pdf = FPDF(orientation="P", unit="mm", format="A4")
    pdf.set_auto_page_break(auto=True, margin=14)
    pdf.add_page()

    # Load Unicode font supporting Devanagari (Windows Nirmala UI) or fallback
    font_name = "Helvetica"
    win_regular = Path("C:/Windows/Fonts/Nirmala.ttf")
    win_bold = Path("C:/Windows/Fonts/NirmalaB.ttf")
    if win_regular.exists():
        pdf.add_font("Nirmala", "", str(win_regular))
        if win_bold.exists():
            pdf.add_font("Nirmala", "B", str(win_bold))
        else:
            pdf.add_font("Nirmala", "B", str(win_regular))
        font_name = "Nirmala"
        try:
            pdf.set_text_shaping(True)
        except Exception:
            pass

    def h2(text: str) -> None:
        pdf.ln(3)
        pdf.set_fill_color(254, 243, 199)
        pdf.set_text_color(124, 45, 18)
        pdf.set_font(font_name, "B" if font_name != "Helvetica" else "", 11.5)
        pdf.cell(0, 7, text, fill=True, new_x="LMARGIN", new_y="NEXT")
        pdf.set_text_color(31, 41, 55)
        pdf.set_font(font_name, "", 9.5)
        pdf.ln(1)

    def para(text: str) -> None:
        pdf.set_font(font_name, "", 9.5)
        pdf.multi_cell(0, 5.2, text, new_x="LMARGIN", new_y="NEXT")

    # Header Banner
    pdf.set_fill_color(124, 45, 18)
    pdf.set_text_color(255, 255, 255)
    pdf.set_font(font_name, "B" if font_name != "Helvetica" else "", 14)
    pdf.cell(0, 10, lbl["title"], fill=True, align="C", new_x="LMARGIN", new_y="NEXT")
    pdf.set_text_color(100, 116, 139)
    pdf.set_font(font_name, "", 8.5)
    meta_txt = (
        f"रिपोर्ट संख्या: {report_number}  |  तिथि: {datetime.now(UTC).strftime('%Y-%m-%d %H:%M UTC')}  |  स्थिति: अनुमोदित (Approved)"
        if is_hi
        else f"Report ID: {report_number}  |  Generated: {datetime.now(UTC).strftime('%Y-%m-%d %H:%M UTC')}  |  Status: Approved"
    )
    pdf.cell(0, 6, meta_txt, align="C", new_x="LMARGIN", new_y="NEXT")
    pdf.set_text_color(31, 41, 55)

    # 1. Customer & Birth Details
    h2(lbl["customer"])
    if is_hi:
        para(
            f"नाम: {customer.full_name}  |  जन्म तिथि: {customer.date_of_birth}  |  "
            f"जन्म समय: {customer.birth_time or 'अज्ञात'} ({customer.birth_time_accuracy.value})\n"
            f"जन्म स्थान: {customer.birth_place or 'N/A'}  |  टाइमज़ोन: {customer.iana_timezone or 'UTC'}"
        )
    else:
        para(
            f"Name: {customer.full_name}  |  DOB: {customer.date_of_birth}  |  "
            f"Time: {customer.birth_time or 'Unknown'} ({customer.birth_time_accuracy.value})\n"
            f"Place: {customer.birth_place or 'N/A'}  |  Timezone: {customer.iana_timezone or 'UTC'}"
        )

    # 2. Questions
    h2(lbl["questions"])
    q_label = "मुख्य प्रश्न:" if is_hi else "Primary Question:"
    para(f"{q_label} {analysis_payload.get('question', '')}")
    for pr in analysis_payload.get("customer_reported_problems", []):
        para(f"• [{pr.get('category', '')}] {pr.get('question', pr.get('description', ''))}")

    # 3. Kundli & Planetary Positions + North Chart
    h2(lbl["kundli"])
    kundli = analysis_payload.get("kundli") or {}
    lagna_raw = str(kundli.get("lagna") or "Unknown")
    rashi_raw = str(kundli.get("janam_rashi") or "N/A")
    sun_raw = str(kundli.get("sun_sign") or "N/A")
    nak_raw = str(kundli.get("janam_nakshatra") or "N/A")
    pada_raw = str(kundli.get("nakshatra_pada") or "-")
    if is_hi:
        para(
            f"लग्न: {_HI_RASHIS.get(lagna_raw, lagna_raw)}  |  जन्म राशि: {_HI_RASHIS.get(rashi_raw, rashi_raw)}  |  "
            f"सूर्य राशि: {_HI_RASHIS.get(sun_raw, sun_raw)}  |  नक्षत्र: {nak_label(nak_raw, 'hi')} (चरण {pada_raw})"
        )
    else:
        para(f"Lagna: {lagna_raw}  |  Janam Rashi: {rashi_raw}  |  Sun Sign: {sun_raw}  |  Nakshatra: {nak_raw} (Pada {pada_raw})")

    north_houses = (kundli.get("chart_layouts") or {}).get("north_indian_houses") or {}
    if north_houses:
        if pdf.get_y() > 215:
            pdf.add_page()
        y_chart = pdf.get_y() + 2
        _draw_north_indian_chart_fpdf(pdf, 75, y_chart, 60, north_houses)
        pdf.set_y(y_chart + 64)
        pdf.set_text_color(31, 41, 55)

    # Planets table
    pdf.set_font(font_name, "B" if font_name != "Helvetica" else "", 8.5)
    pdf.set_fill_color(241, 245, 249)
    col_w = [30, 38, 22, 42, 16, 26]
    headers = ["ग्रह", "राशि", "अंश", "नक्षत्र (चरण)", "भाव", "गति"] if is_hi else ["Graha", "Rashi", "Degree", "Nakshatra", "House", "Motion"]
    for w, h_txt in zip(col_w, headers):
        pdf.cell(w, 6, h_txt, border=1, fill=True)
    pdf.ln()
    pdf.set_font(font_name, "", 8.5)
    for p in analysis_payload.get("planetary_positions", []):
        p_name = str(p.get("planet", ""))
        r_name = str(p.get("rashi_name", ""))
        if is_hi:
            p_name = _HI_PLANETS.get(p_name, p_name)
            r_name = _HI_RASHIS.get(r_name, r_name)
            motion = "वक्री (R)" if p.get("is_retrograde") else "मार्गी"
        else:
            motion = "Retro (R)" if p.get("is_retrograde") else "Direct"
        vals = [
            p_name,
            r_name,
            f"{float(p.get('degree_in_rashi', 0)):.2f}°",
            f"{p.get('nakshatra_name', '')} ({p.get('pada', '')})",
            str(p.get("house", "-")),
            motion,
        ]
        for w, v_txt in zip(col_w, vals):
            pdf.cell(w, 5.5, v_txt[:24], border=1)
        pdf.ln()

    # 4. Dasha & Gochar
    h2(lbl["dasha"])
    maha = analysis_payload.get("current_mahadasha") or {}
    antar = analysis_payload.get("current_antardasha") or {}
    m_lord = _HI_PLANETS.get(str(maha.get("lord", "")), str(maha.get("lord", "N/A"))) if is_hi else str(maha.get("lord", "N/A"))
    a_lord = _HI_PLANETS.get(str(antar.get("lord", "")), str(antar.get("lord", "N/A"))) if is_hi else str(antar.get("lord", "N/A"))
    if is_hi:
        para(
            f"वर्तमान महादशा: {m_lord} ({str(maha.get('start_date', ''))[:10]} से {str(maha.get('end_date', ''))[:10]})\n"
            f"वर्तमान अंतरदशा: {a_lord} ({str(antar.get('start_date', ''))[:10]} से {str(antar.get('end_date', ''))[:10]})"
        )
    else:
        para(
            f"Current Mahadasha: {m_lord} ({str(maha.get('start_date', ''))[:10]} to {str(maha.get('end_date', ''))[:10]}) | "
            f"Current Antardasha: {a_lord} ({str(antar.get('start_date', ''))[:10]} to {str(antar.get('end_date', ''))[:10]})"
        )

    # 5. Yogas & Doshas
    h2(lbl["yogas"])
    yogas_txt = ", ".join(y.get("name", "") for y in analysis_payload.get("detected_yogas", [])) or ("कोई विशेष योग नहीं" if is_hi else "None highlighted")
    doshas_txt = ", ".join(d.get("name", "") for d in analysis_payload.get("detected_doshas", []) if d.get("present")) or ("कोई सक्रिय दोष नहीं" if is_hi else "None active")
    para(f"{'योग:' if is_hi else 'Yogas:'} {yogas_txt}\n{'दोष:' if is_hi else 'Doshas:'} {doshas_txt}")

    # 6. Numerology
    num_dob = (analysis_payload.get("numerology") or {}).get("dob_numbers") or {}
    if num_dob:
        h2(lbl["numerology"])
        if is_hi:
            para(
                f"मूलांक: {num_dob.get('mulank')} ({num_dob.get('birth_number_planet')})  |  "
                f"भाग्यांक: {num_dob.get('bhagyank')} / लाइफ पाथ: {num_dob.get('life_path_number')} ({num_dob.get('life_path_planet')})  |  "
                f"व्यक्तिगत वर्ष: {num_dob.get('personal_year')}, माह: {num_dob.get('personal_month')}, दिन: {num_dob.get('personal_day')}"
            )
        else:
            para(
                f"Mulank: {num_dob.get('mulank')} ({num_dob.get('birth_number_planet')}) | "
                f"Bhagyank: {num_dob.get('bhagyank')} / Life Path: {num_dob.get('life_path_number')} | "
                f"Personal Year: {num_dob.get('personal_year')}, Month: {num_dob.get('personal_month')}, Day: {num_dob.get('personal_day')}"
            )

    # 7. Past, Present & Future
    h2(lbl["timeline"])
    past_t = "; ".join(analysis_payload.get("past_period_analysis", []))
    pres_t = "; ".join(analysis_payload.get("present_period_analysis", []))
    fut_t = "; ".join(analysis_payload.get("future_traditional_themes", []))
    if is_hi:
        para(f"भूतकाल (Past): {past_t}\nवर्तमान (Present): {pres_t}\nभविष्य पारंपरिक संकेत (Future Themes): {fut_t}")
    else:
        para(f"Past: {past_t}\nPresent: {pres_t}\nFuture Traditional Themes: {fut_t}")

    # 8. Combined Analysis
    h2(lbl["combined"])
    para(str(analysis_payload.get("combined_summary") or ""))

    # 9. Approved Remedies
    h2(lbl["remedies"])
    if not approved_remedies:
        para("कोई अनुमोदित उपाय संलग्न नहीं है।" if is_hi else "No approved remedies attached.")
    for idx, r in enumerate(approved_remedies, start=1):
        pdf.set_font(font_name, "B" if font_name != "Helvetica" else "", 9.5)
        para(f"{idx}. {r.remedy_name} [{r.remedy_type}] ({r.related_planet_or_rule})")
        pdf.set_font(font_name, "", 9)
        if is_hi:
            para(
                f"उद्देश्य: {r.traditional_purpose}\n"
                f"विधि (Instructions): {r.instructions}\n"
                f"दिन व समय: {r.day_and_time or 'लचीला'} | अवधि: {r.duration or 'परामर्श अनुसार'}\n"
                f"सावधानियाँ: {r.precautions}\n"
                f"वैकल्पिक उपाय: {r.alternative_remedy or '-'}\n"
                f"स्रोत: {r.source_reference}"
            )
        else:
            para(
                f"Purpose: {r.traditional_purpose}\n"
                f"Instructions: {r.instructions}\n"
                f"Day/Time: {r.day_and_time or 'Flexible'} | Duration: {r.duration or 'As advised'}\n"
                f"Precautions: {r.precautions}\n"
                f"Source: {r.source_reference}"
            )
        pdf.ln(1)

    # 10. Consultation Notes & Sources
    h2(lbl["notes"])
    if notes:
        for n in notes:
            para(f"• {n.summary_notes}")
    else:
        para("कोई अतिरिक्त परामर्श टिप्पणी दर्ज नहीं है।" if is_hi else "No additional consultation notes recorded.")

    h2(lbl["sources"])
    if is_hi:
        para(
            "नोट एवं सीमाएँ: यह रिपोर्ट परिकलित ज्योतिषीय तथ्यों और ज्योतिषी द्वारा समीक्षित पारंपरिक सिद्धांतों पर आधारित है। "
            "ज्योतिष एवं अंकशास्त्र सांस्कृतिक और पारंपरिक मार्गदर्शन हैं; कोई भी भविष्य की घटना शत-प्रतिशत निश्चित नहीं मानी जाती।"
        )
    else:
        para(
            "Traditional astrology interpretations and remedies are cultural/spiritual guidance reviewed by the assigned Astrologer. "
            "No predictive certainty or guaranteed material outcome is implied."
        )

    return bytes(pdf.output())


def _build_minimal_pdf_fallback(title: str, lines: list[str]) -> bytes:
    """Generate a valid minimal PDF binary if WeasyPrint native OS libraries (Pango/Cairo) are absent."""
    content_lines = [f"BT /F1 12 Tf 40 760 Td ({title[:80]}) Tj"]
    y = 740
    for line in lines[:35]:
        safe = line.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")[:95]
        content_lines.append(f"1 0 0 1 40 {y} Tm ({safe}) Tj")
        y -= 18
    content_lines.append("ET")
    stream_bytes = "\n".join(content_lines).encode("latin-1", errors="replace")

    objs = [
        b"1 0 obj << /Type /Catalog /Pages 2 0 R >> endobj\n",
        b"2 0 obj << /Type /Pages /Kids [3 0 R] /Count 1 >> endobj\n",
        b"3 0 obj << /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Contents 4 0 R /Resources << /Font << /F1 5 0 R >> >> >> endobj\n",
        f"4 0 obj << /Length {len(stream_bytes)} >> stream\n".encode("ascii") + stream_bytes + b"\nendstream endobj\n",
        b"5 0 obj << /Type /Font /Subtype /Type1 /BaseFont /Helvetica >> endobj\n",
    ]
    out = bytearray(b"%PDF-1.4\n")
    offsets = [0]
    for obj in objs:
        offsets.append(len(out))
        out.extend(obj)
    xref_pos = len(out)
    out.extend(f"xref\n0 {len(objs) + 1}\n0000000000 65535 f \n".encode("ascii"))
    for off in offsets[1:]:
        out.extend(f"{off:010d} 00000 n \n".encode("ascii"))
    out.extend(f"trailer << /Size {len(objs) + 1} /Root 1 0 R >>\nstartxref\n{xref_pos}\n%%EOF\n".encode("ascii"))
    return bytes(out)


def html_to_pdf_bytes(
    html_content: str,
    *,
    fallback_title: str,
    fallback_lines: list[str],
    customer: Customer | None = None,
    analysis_payload: dict[str, Any] | None = None,
    approved_remedies: list[CustomerRemedy] | None = None,
    notes: list[ConsultationNote] | None = None,
    language: str = "en",
    report_number: str = "",
) -> tuple[bytes, str]:
    """Render HTML to PDF using WeasyPrint, falling back to rich fpdf2 Unicode PDF if Pango libs are missing."""
    try:
        from weasyprint import HTML  # type: ignore[import-not-found]

        pdf_bytes = HTML(string=html_content).write_pdf()
        return pdf_bytes, "weasyprint"
    except Exception:
        if customer is not None and analysis_payload is not None:
            try:
                fpdf_bytes = _render_fpdf_report(
                    customer=customer,
                    analysis_payload=analysis_payload,
                    approved_remedies=approved_remedies or [],
                    notes=notes or [],
                    language=language,
                    report_number=report_number,
                )
                return fpdf_bytes, "fpdf2_unicode"
            except Exception:
                pass
        return _build_minimal_pdf_fallback(fallback_title, fallback_lines), "minimal_pdf_fallback"


async def _save_report_with_version(
    db: AsyncSession,
    *,
    case_id: uuid.UUID,
    customer: Customer,
    actor: User,
    combined_analysis_id: uuid.UUID | None,
    life_analysis_run_id: uuid.UUID | None,
    report_type: str,
    template_key: str,
    language: str,
    pdf_bytes: bytes,
    renderer: str,
    is_approved_snapshot: bool,
    existing_report: CustomerReport | None = None,
    ip_address: str | None = None,
) -> CustomerReport:
    checksum = hashlib.sha256(pdf_bytes).hexdigest()
    if existing_report is not None:
        next_ver = int(existing_report.version) + 1
        report_number = f"{existing_report.report_number.split('-V')[0]}-V{next_ver}"
        file_name = f"{report_number}.pdf"
        storage_key = f"reports/{customer.id}/{file_name}"
        object_storage.save_bytes(storage_key, pdf_bytes, content_type="application/pdf")
        existing_report.version = next_ver
        existing_report.file_name = file_name
        existing_report.storage_key = storage_key
        existing_report.sha256_checksum = checksum
        existing_report.file_size_bytes = len(pdf_bytes)
        existing_report.generated_by = actor.id
        existing_report.is_approved_snapshot = is_approved_snapshot
        report = existing_report
        ver_num = next_ver
    else:
        report_number = f"RPT-{datetime.now(UTC).strftime('%Y%m%d')}-{uuid.uuid4().hex[:6].upper()}"
        file_name = f"{report_number}.pdf"
        storage_key = f"reports/{customer.id}/{file_name}"
        object_storage.save_bytes(storage_key, pdf_bytes, content_type="application/pdf")
        max_ver = (
            await db.execute(
                select(func.coalesce(func.max(CustomerReport.version), 0)).where(
                    CustomerReport.case_id == case_id, CustomerReport.report_type == report_type
                )
            )
        ).scalar_one()
        ver_num = int(max_ver) + 1
        report = CustomerReport(
            case_id=case_id,
            customer_id=customer.id,
            combined_analysis_id=combined_analysis_id,
            life_analysis_run_id=life_analysis_run_id,
            report_number=report_number,
            report_type=report_type,
            template_key=template_key,
            version=ver_num,
            language=language,
            file_name=file_name,
            storage_key=storage_key,
            sha256_checksum=checksum,
            file_size_bytes=len(pdf_bytes),
            is_approved_snapshot=is_approved_snapshot,
            generated_by=actor.id,
        )
        db.add(report)
        await db.flush()

    db.add(
        ReportVersion(
            report_id=report.id,
            case_id=case_id,
            version_number=ver_num,
            report_type=report_type,
            template_key=template_key,
            language=language,
            renderer=renderer,
            file_name=report.file_name,
            storage_key=report.storage_key,
            sha256_checksum=checksum,
            file_size_bytes=len(pdf_bytes),
            is_approved_snapshot=is_approved_snapshot,
            generated_by=actor.id,
        )
    )
    await record_audit_log(
        db,
        actor_user_id=actor.id,
        action="report.generated",
        resource_type="customer_report",
        resource_id=report.id,
        ip_address=ip_address,
        details={
            "case_id": str(case_id),
            "report_type": report_type,
            "version": ver_num,
            "renderer": renderer,
            "language": language,
            "is_approved_snapshot": is_approved_snapshot,
        },
    )
    return report


async def generate_case_pdf_report(
    db: AsyncSession,
    *,
    case_id: uuid.UUID,
    actor: User,
    language: str | None = None,
    report_type: str = "consultation_summary",
    template_key: str | None = None,
    draft_preview: bool = False,
    existing_report: CustomerReport | None = None,
    ip_address: str | None = None,
) -> CustomerReport:
    """Generate and store a PDF report (Basic Kundli, Complete Life Analysis, or Approved Consultation)."""
    case = await ensure_case_access(db, case_id, actor)
    customer = await ensure_customer_access(db, case.customer_id, actor)

    # Locate LifeAnalysisRun and CombinedAnalysis based on approval gate
    life_stmt = select(LifeAnalysisRun).where(LifeAnalysisRun.case_id == case.id)
    comb_stmt = select(CombinedAnalysis).where(CombinedAnalysis.case_id == case.id)
    if not draft_preview:
        life_stmt = life_stmt.where(LifeAnalysisRun.review_status == ReviewStatus.APPROVED)
        comb_stmt = comb_stmt.where(CombinedAnalysis.review_status == ReviewStatus.APPROVED)

    life_run = (await db.execute(life_stmt.order_by(LifeAnalysisRun.version.desc()).limit(1))).scalar_one_or_none()
    comb_run = (await db.execute(comb_stmt.order_by(CombinedAnalysis.analysis_version.desc()).limit(1))).scalar_one_or_none()

    # For Basic Janam Kundli, build complete chart + Pandit-ji Past/Present/Future/Upay synthesis
    if report_type == "basic_kundli" and life_run is None and comb_run is None:
        from app.engines.life_analysis.future_engine import run_future_period_engine
        from app.engines.life_analysis.kundli_extractor import (
            HI_RASHIS,
            build_bhava_analysis,
            build_calculation_settings_summary,
            compute_planetary_aspects,
            enrich_yogas_and_doshas,
            norm_lang,
            p_label,
        )
        from app.engines.life_analysis.past_engine import run_past_period_engine
        from app.engines.life_analysis.present_engine import run_present_period_engine
        from app.modules.reports.charts.svg_charts import build_north_indian_svg, build_varga_houses
        from app.modules.vedic.pandit_service import RASHI_PROFILES
        from app.modules.vedic.service import (
            customer_to_birth_input,
            generate_all_astrology_for_case,
            get_case_astrology_results,
        )

        calc_res = await get_case_astrology_results(db, case_id=case.id, actor=actor)
        if not calc_res.get("calculation_run_id"):
            calc_res = await generate_all_astrology_for_case(db, case_id=case.id, actor=actor, ip_address=ip_address)
        raw_mods = calc_res.get("individual_module_results") or {}
        vedic = (raw_mods.get("vedic") or {}).get("data") or {}
        chart_d = vedic.get("chart") or {}
        dig = vedic.get("planetary_dignities") or {}
        eff_l = norm_lang(language or case.consultation_language or customer.preferred_language)
        yogas, doshas = enrich_yogas_and_doshas(vedic, lang=eff_l)
        d1_lay = vedic.get("chart_layouts") or {}
        shoda = vedic.get("shodashavarga") or {}
        d9_svg = build_north_indian_svg(build_varga_houses(shoda["D9"])[0], "D9 Navamsa") if chart_d.get("birth_time_known") and "D9" in shoda else ""

        rashi_en = str(vedic.get("janam_rashi") or vedic.get("moon_sign") or "")
        r_prof = RASHI_PROFILES.get(rashi_en, {})
        dasha_d = vedic.get("vimshottari_dasha") or {}
        m_lord = (dasha_d.get("current_mahadasha") or {}).get("lord")
        a_lord = (dasha_d.get("current_antardasha") or {}).get("lord")

        past_items = run_past_period_engine(vedic_data=vedic, customer_problems=[], language=eff_l)
        pres_data = run_present_period_engine(vedic_data=vedic, customer_problems=[], yogas=yogas, doshas=doshas, language=eff_l)
        fut_data = run_future_period_engine(birth_input=customer_to_birth_input(customer), language=eff_l)
        rashi_disp = HI_RASHIS.get(rashi_en, rashi_en) if eff_l == "hi" else rashi_en
        lagna_en = vedic.get("lagna")
        lagna_disp = (HI_RASHIS.get(str(lagna_en), str(lagna_en)) if eff_l == "hi" else str(lagna_en)) if lagna_en else "Omitted"
        life_area_themes = pres_data.get("life_area_themes") or {}

        combined_summary = (
            f"{customer.full_name} की जन्म कुंडली में लग्न {lagna_disp}, चंद्र (जन्म) राशि {rashi_disp} तथा वर्तमान में {p_label(m_lord, eff_l)} महादशा / {p_label(a_lord, eff_l)} अंतरदशा सक्रिय है। नीचे व्यक्तित्व, भूत-वर्तमान-भविष्य और पारंपरिक उपायों का समन्वित विवरण प्रस्तुत है।"
            if eff_l == "hi"
            else f"{customer.full_name}'s verified Kundli shows Lagna {lagna_disp}, Janam Rashi {rashi_disp}, and active {p_label(m_lord, eff_l)} Mahadasha / {p_label(a_lord, eff_l)} Antardasha. Below is a unified traditional synthesis across personality, timeline, and recommended Upay."
        )

        analysis_payload: dict[str, Any] = {
            "kundli": {
                "lagna": vedic.get("lagna"),
                "janam_rashi": vedic.get("janam_rashi"),
                "moon_sign": vedic.get("moon_sign"),
                "sun_sign": vedic.get("sun_sign"),
                "janam_nakshatra": vedic.get("janam_nakshatra"),
                "nakshatra_pada": vedic.get("nakshatra_pada"),
                "chart_layouts": d1_lay,
                "charts_svg": {"D1": d1_lay, "D9": {"north_indian_svg": d9_svg}},
                "shodashavarga": shoda,
                "bhavas": build_bhava_analysis(chart_d, dig, eff_l),
                "planetary_aspects": compute_planetary_aspects(chart_d.get("planets") or {}),
                "shadbala": vedic.get("shadbala"),
                "ashtakavarga": vedic.get("ashtakavarga"),
                "birth_panchang": vedic.get("birth_panchang"),
            },
            "planetary_positions": [
                {"planet": k, **(v if isinstance(v, dict) else {}), **(dig.get(k) or {})}
                for k, v in (chart_d.get("planets") or {}).items()
            ],
            "current_dasha": dasha_d,
            "detected_yogas": yogas,
            "detected_doshas": doshas,
            "combined_summary": combined_summary,
            "general_life_analysis": {
                "general_life_themes": r_prof.get(eff_l),
                "career_direction": life_area_themes.get("career"),
                "financial_themes": life_area_themes.get("finance"),
                "relationship_themes": life_area_themes.get("relationship"),
                "family_themes": life_area_themes.get("family"),
            },
            "past_analysis": past_items,
            "present_analysis": pres_data,
            "future_analysis": fut_data.get("future_analysis") or {},
            "remedies": [],
            "calculation_settings": build_calculation_settings_summary(calc_res, vedic),
            "individual_astrology_results": [{"system": "western", "calculated_data": (raw_mods.get("western") or {}).get("data") or {}}],
            "sources": ["Brihat Parashara Hora Shastra", "Surya Siddhanta / Lahiri Ephemeris"],
            "limitations": build_calculation_settings_summary(calc_res, vedic).get("limitations") or [],
        }
        is_approved_snap = not draft_preview
        approved_remedies: list[CustomerRemedy] = []
        notes: list[ConsultationNote] = []
    else:
        source_obj = life_run or comb_run
        if source_obj is None:
            raise ValidationError(
                detail="Cannot generate customer report until an Astrologer approves the analysis",
                error_code="APPROVED_ANALYSIS_REQUIRED",
            )
        if life_run is not None and not draft_preview:
            from app.modules.life_analysis.service import verify_life_run_calculation

            await verify_life_run_calculation(db, run=life_run, actor=actor)
        if report_type == "complete_life_report" and not draft_preview and life_run is None:
            raise ValidationError(detail="An approved complete life analysis is required", error_code="APPROVED_ANALYSIS_REQUIRED")
        analysis_payload = dict(source_obj.response_payload)
        eff_l = (language or source_obj.language or case.consultation_language or "en").lower()
        is_approved_snap = (source_obj.review_status == ReviewStatus.APPROVED) and not draft_preview

        rem_stmt = select(CustomerRemedy).where(CustomerRemedy.case_id == case.id)
        if not draft_preview:
            rem_stmt = rem_stmt.where(CustomerRemedy.approval_status == ReviewStatus.APPROVED)
        else:
            rem_stmt = rem_stmt.where(CustomerRemedy.approval_status != ReviewStatus.REJECTED)
        approved_remedies = list((await db.execute(rem_stmt)).scalars().all())

        notes = list(
            (
                await db.execute(
                    select(ConsultationNote)
                    .where(ConsultationNote.case_id == case.id)
                    .order_by(ConsultationNote.consultation_datetime.desc())
                )
            )
            .scalars()
            .all()
        )

    eff_type = "complete_life_report" if (report_type == "consultation_summary" and life_run is not None) else report_type
    eff_tmpl = template_key or ("basic_kundli" if eff_type == "basic_kundli" else "complete_life_report")
    report_number = f"RPT-{datetime.now(UTC).strftime('%Y%m%d')}-{uuid.uuid4().hex[:6].upper()}"
    approval_dt = (
        life_run.approved_at.strftime("%Y-%m-%d")
        if life_run and life_run.approved_at
        else (comb_run.approved_at.strftime("%Y-%m-%d") if comb_run and comb_run.approved_at else datetime.now(UTC).strftime("%Y-%m-%d"))
    )

    pdf_bytes, renderer = render_pdf_document(
        customer=customer,
        analysis_payload=analysis_payload,
        approved_remedies=approved_remedies,
        notes=notes,
        language=eff_l,
        report_number=report_number,
        report_type="basic_kundli" if eff_type == "basic_kundli" else "complete_life_report",
        astrologer_name=actor.full_name,
        approval_date=approval_dt,
        is_draft=not is_approved_snap,
    )

    report = await _save_report_with_version(
        db,
        case_id=case.id,
        customer=customer,
        actor=actor,
        combined_analysis_id=comb_run.id if comb_run else None,
        life_analysis_run_id=life_run.id if life_run else None,
        report_type=report_type,
        template_key=eff_tmpl,
        language=eff_l,
        pdf_bytes=pdf_bytes,
        renderer=renderer,
        is_approved_snapshot=is_approved_snap,
        existing_report=existing_report,
        ip_address=ip_address,
    )

    if comb_run is not None:
        updated_payload = dict(comb_run.response_payload)
        updated_payload["report_url"] = f"/api/v1/reports/{report.id}/download"
        comb_run.response_payload = updated_payload
    if life_run is not None:
        updated_l = dict(life_run.response_payload)
        updated_l["report_url"] = f"/api/v1/reports/{report.id}/download"
        life_run.response_payload = updated_l

    await db.commit()
    await db.refresh(report)
    return report


async def generate_personalized_book(
    db: AsyncSession, *, case_id: uuid.UUID, actor: User, start_date: date,
    duration_months: int, language: str | None = None, analysis_id: uuid.UUID | None = None, advanced: bool = False,
) -> CustomerReport:
    from app.engines.astronomy import AstronomyChartResult
    from app.engines.life_analysis.future_engine import build_edition_monthly_forecasts
    from app.engines.life_analysis.kundli_extractor import norm_lang
    from app.modules.life_analysis.service import verify_life_run_calculation
    from app.modules.reports.personalized_book import render_personalized_book
    from app.modules.vedic.service import customer_to_birth_input, get_case_astrology_results
    from app.utils.calendar import add_months_exact

    case = await ensure_case_access(db, case_id, actor)
    customer = await ensure_customer_access(db, case.customer_id, actor)
    stmt = select(LifeAnalysisRun).where(LifeAnalysisRun.case_id == case.id)
    if analysis_id is not None:
        stmt = stmt.where(LifeAnalysisRun.id == analysis_id)
    run = (await db.execute(stmt.order_by(LifeAnalysisRun.version.desc()).limit(1))).scalar_one_or_none()
    if run is None or run.review_status != ReviewStatus.APPROVED or run.approved_by is None:
        raise ValidationError(detail="Astrologer approval is required before generating a book", error_code="APPROVED_ANALYSIS_REQUIRED")
    if "kundli_summary" not in run.response_payload:
        raise ValidationError(detail="Regenerate and review this analysis to create a versioned book", error_code="BOOK_ANALYSIS_UPDATE_REQUIRED")
    if advanced and "traditional_phaladesh" not in run.response_payload:
        raise ValidationError(detail="Generate and approve a current analysis for the advanced book",
                              error_code="ADVANCED_BOOK_ANALYSIS_REQUIRED")
    validation = await verify_life_run_calculation(db, run=run, actor=actor)
    payload = {**run.response_payload, "validation": validation.model_dump()}
    language = norm_lang(language or "hi")
    end_date = add_months_exact(start_date, duration_months)
    birth_input = customer_to_birth_input(customer)
    calc_res = await get_case_astrology_results(db, case_id=case.id, actor=actor)
    vedic_chart_raw = (((calc_res.get("individual_module_results") or {}).get("vedic") or {}).get("data") or {}).get("chart")
    monthly_forecasts: list[dict[str, Any]] = []
    if vedic_chart_raw:
        natal_chart = AstronomyChartResult.model_validate(vedic_chart_raw)
        monthly_forecasts = await run_in_threadpool(
            build_edition_monthly_forecasts,
            natal_chart=natal_chart,
            start_date=start_date,
            duration_months=duration_months,
            language=language,
            dasha_year_days=birth_input.dasha_year_days,
        )
    approver = (await db.execute(select(User).where(User.id == run.approved_by))).scalar_one_or_none()
    payload["edition_meta"] = {
        "duration_months": duration_months,
        "monthly_forecasts": monthly_forecasts,
        "astrologer_name": (approver.full_name if approver else actor.full_name),
        "approval_date": run.approved_at.strftime("%Y-%m-%d") if run.approved_at else None,
        "company_name": "ideologyby_osho",
    }
    remedy_stmt = select(CustomerRemedy).where(
        CustomerRemedy.case_id == case.id,
        CustomerRemedy.combined_analysis_id == run.combined_analysis_id,
        CustomerRemedy.approval_status == ReviewStatus.APPROVED,
    )
    eligible = {remedy.get("remedy_code") for remedy in payload.get("remedies", []) if remedy.get("matched_rule_id")}
    remedy_rows = (await db.execute(remedy_stmt)).scalars().all() if run.combined_analysis_id else []
    approved_rows = [
        r for r in remedy_rows
        if r.remedy_code in eligible and r.reviewed_by and r.source_reference
        and r.verification_status == "expert_verified"
    ]
    payload["approved_customer_remedies"] = [
        {"remedy_name": r.remedy_name, "instructions": r.instructions, "traditional_purpose": r.traditional_purpose,
         "remedy_type": r.remedy_type, "source_reference": r.source_reference}
        for r in approved_rows
    ]
    remedies = [
        {
            "name": r.remedy_name,
            "remedy_type": r.remedy_type,
            "planet_or_rule": r.related_planet_or_rule,
            "reason": r.reason_for_selection,
            "purpose": r.traditional_purpose,
            "instructions": r.instructions,
            "materials": ", ".join(r.materials or []),
            "day_and_time": r.day_and_time,
            "duration": r.duration,
            "mantra": r.mantra_text,
            "count": r.repetition_count,
            "precautions": r.precautions,
            "alternative": r.alternative_remedy,
            "reference": r.source_reference or "",
        }
        for r in approved_rows
    ]
    notes = (await db.execute(
        select(ConsultationNote).where(ConsultationNote.case_id == case.id).order_by(ConsultationNote.consultation_datetime)
    )).scalars().all()
    pdf_bytes, renderer = await run_in_threadpool(
        render_personalized_book, payload, start=start_date, end=end_date, language=language,
        remedies=remedies, notes=[note.summary_notes for note in notes if note.summary_notes], advanced=advanced,
    )
    book = await _save_report_with_version(
        db, case_id=case.id, customer=customer, actor=actor,
        combined_analysis_id=run.combined_analysis_id, life_analysis_run_id=run.id,
        report_type="personalized_book", template_key=f"book_{duration_months}m_{start_date.isoformat()}{'_advanced' if advanced else ''}",
        language=language, pdf_bytes=pdf_bytes, renderer=renderer, is_approved_snapshot=True,
    )
    await db.commit()
    return book


async def list_case_reports(
    db: AsyncSession, *, case_id: uuid.UUID, actor: User
) -> list[CustomerReport]:
    case = await ensure_case_access(db, case_id, actor)
    stmt = select(CustomerReport).where(CustomerReport.case_id == case.id)
    if actor.role != UserRole.ASTROLOGER:
        stmt = stmt.where(CustomerReport.is_approved_snapshot.is_(True))
    return list((await db.execute(stmt.order_by(CustomerReport.created_at.desc()))).scalars().all())


async def get_report_by_id_and_versions(
    db: AsyncSession, *, report_id: uuid.UUID, actor: User
) -> tuple[CustomerReport, list[ReportVersion]]:
    report = (
        await db.execute(select(CustomerReport).where(CustomerReport.id == report_id))
    ).scalar_one_or_none()
    if report is None:
        raise NotFoundError(detail="Report not found", error_code="REPORT_NOT_FOUND")
    await ensure_case_access(db, report.case_id, actor)
    if not report.is_approved_snapshot and actor.role != UserRole.ASTROLOGER:
        raise AuthorizationError(
            detail="Telecallers can only access Astrologer-approved customer reports",
            error_code="APPROVED_REPORT_ONLY",
        )
    versions = list(
        (
            await db.execute(
                select(ReportVersion)
                .where(ReportVersion.report_id == report.id)
                .order_by(ReportVersion.version_number.desc())
            )
        )
        .scalars()
        .all()
    )
    return report, versions


async def regenerate_existing_report(
    db: AsyncSession,
    *,
    report_id: uuid.UUID,
    actor: User,
    language: str | None = None,
    draft_preview: bool | None = None,
    ip_address: str | None = None,
) -> CustomerReport:
    report, _ = await get_report_by_id_and_versions(db, report_id=report_id, actor=actor)
    if report.report_type == "personalized_book":
        advanced = report.template_key.endswith("_advanced")
        _, edition, start = report.template_key.removesuffix("_advanced").split("_", maxsplit=2)
        return await generate_personalized_book(
            db, case_id=report.case_id, actor=actor, start_date=date.fromisoformat(start),
            duration_months=int(edition.removesuffix("m")), language=language or report.language,
            analysis_id=report.life_analysis_run_id, advanced=advanced,
        )
    return await generate_case_pdf_report(
        db,
        case_id=report.case_id,
        actor=actor,
        language=language or report.language,
        report_type=report.report_type,
        template_key=report.template_key,
        draft_preview=(not report.is_approved_snapshot) if draft_preview is None else draft_preview,
        existing_report=report,
        ip_address=ip_address,
    )


async def get_latest_case_report(
    db: AsyncSession, *, case_id: uuid.UUID, actor: User
) -> CustomerReport:
    case = await ensure_case_access(db, case_id, actor)
    report = (
        await db.execute(
            select(CustomerReport)
            .where(CustomerReport.case_id == case.id, CustomerReport.is_approved_snapshot.is_(True))
            .order_by(CustomerReport.created_at.desc())
            .limit(1)
        )
    ).scalar_one_or_none()
    if report is None:
        raise NotFoundError(
            detail="No approved consultation report found for this case",
            error_code="REPORT_NOT_FOUND",
        )
    return report
