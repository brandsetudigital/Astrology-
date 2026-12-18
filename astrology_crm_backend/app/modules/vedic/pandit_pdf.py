"""Clean, ordinary-reader-friendly A4 PDF builder for Pandit-ji Samagra Kundali Darpan."""

from pathlib import Path
from typing import Any

from app.engines.life_analysis.kundli_extractor import norm_lang
from app.modules.reports.pdf_generator import (
    _FONT_BOLD_CANDIDATES,
    _FONT_REGULAR_CANDIDATES,
    _draw_cover_mandala,
    _draw_north_indian_chart,
    _draw_south_indian_chart,
    _safe,
)


def render_pandit_pdf_bytes(reading: dict[str, Any]) -> bytes:
    """Render an easy-to-read Customer Vedic Astrology PDF from `generate_pandit_reading_svc` output."""
    from fpdf import FPDF  # type: ignore[import-not-found]

    lang = norm_lang(reading.get("language"))
    is_hi = lang == "hi"
    prof = reading.get("person_profile") or {}
    about = reading.get("about_person") or {}
    cur = reading.get("current_life") or {}
    fut = reading.get("future_outlook") or {}
    issues = reading.get("issues_and_remedies") or {}

    reg_font = next((p for p in _FONT_REGULAR_CANDIDATES if Path(p).exists()), None)
    bold_font = next((p for p in _FONT_BOLD_CANDIDATES if Path(p).exists()), reg_font)

    class CustomerPdf(FPDF):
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
            self.set_fill_color(255, 253, 247)
            self.rect(0, 0, 210, 297, style="F")
            self.set_draw_color(11, 16, 38)
            self.set_line_width(0.8)
            self.rect(7, 7, 196, 283, style="D")
            self.set_draw_color(212, 175, 55)
            self.set_line_width(0.35)
            self.rect(9.5, 9.5, 191, 278, style="D")
            if self.page_no() > 1:
                self.set_y(11)
                self.set_font(self.font_key, "", 8)
                self.set_text_color(100, 116, 139)
                self.cell(0, 5, _safe(f"ideologyby_osho | {prof.get('full_name', '')} — Janam Rashi: {prof.get('janam_rashi', '')}"), align="C")
                self.set_y(18)

        def footer(self) -> None:
            if self.page_no() > 1:
                self.set_y(-15)
                self.set_font(self.font_key, "", 8)
                self.set_text_color(100, 116, 139)
                self.cell(0, 5, f"ideologyby_osho  |  Page {self.page_no()}", align="C")

    pdf = CustomerPdf()
    fn = pdf.font_key
    pdf.set_auto_page_break(auto=True, margin=18)

    def section(title: str) -> None:
        if pdf.will_page_break(24):
            pdf.add_page()
        pdf.ln(3)
        pdf.set_fill_color(11, 16, 38)
        pdf.set_text_color(248, 231, 176)
        pdf.set_font(fn, "B", 11)
        pdf.multi_cell(184, 8, f"  {_safe(title)}", fill=True, new_x="LMARGIN", new_y="NEXT")
        pdf.set_text_color(30, 41, 59)
        pdf.ln(1.5)

    def box(title: str, lines: list[str]) -> None:
        lines = [line for line in lines if line]
        if not lines:
            return
        if pdf.will_page_break(22):
            pdf.add_page()
        pdf.set_fill_color(250, 244, 230)
        pdf.set_draw_color(212, 175, 55)
        pdf.set_font(fn, "B", 9.6)
        pdf.set_text_color(50, 27, 105)
        pdf.multi_cell(184, 6.5, f"  {_safe(title)}", border="LTR", fill=True, new_x="LMARGIN", new_y="NEXT")
        pdf.set_font(fn, "", 10.5)
        pdf.set_text_color(30, 41, 59)
        body = "\n".join(_safe(line) for line in lines if line)
        pdf.multi_cell(184, 6.2, body, border="LBR", fill=True, new_x="LMARGIN", new_y="NEXT")
        pdf.ln(2)

    # Cover Page
    pdf.add_page()
    pdf.set_fill_color(11, 16, 38)
    pdf.rect(10, 10, 190, 96, style="F")
    _draw_cover_mandala(pdf, 105, 54, 24)
    pdf.set_xy(15, 22)
    pdf.set_font(fn, "B", 11)
    pdf.set_text_color(212, 175, 55)
    pdf.cell(180, 6, "ideologyby_osho", align="C", new_x="LMARGIN", new_y="NEXT")
    pdf.set_y(82)
    pdf.set_font(fn, "B", 18)
    pdf.set_text_color(255, 255, 255)
    pdf.cell(180, 9, _safe("कुंडली और जीवन दर्पण" if is_hi else "Kundali & Jeevan Darpan"), align="C", new_x="LMARGIN", new_y="NEXT")

    pdf.set_y(115)
    box(
        prof.get("full_name") or ("जन्म विवरण" if is_hi else "Birth details"),
        [
            f"{'जन्म तारीख' if is_hi else 'Birth date'}  {prof.get('date_of_birth', '-')}",
            f"{'जन्म स्थान' if is_hi else 'Birthplace'}  {prof.get('birth_place') or '-'}",
            f"{'जन्म समय' if is_hi else 'Birth time'}  {prof.get('birth_time') or ('अज्ञात' if is_hi else 'Unknown')}",
            prof.get("uncertainty_note") or "",
        ],
    )
    section("एक नज़र में" if is_hi else "At a glance")
    box("अभी किस पर ध्यान दें" if is_hi else "What to pay attention to now", [cur.get("summary", "")])
    box("इस हफ्ते का पहला कदम" if is_hi else "One step this week", (issues.get("daily_habits") or [])[:1])

    pdf.add_page()
    section("जन्म कुंडली के संकेत" if is_hi else "What the birth chart shows")
    labels = (("janam_rashi", "चंद्र राशि", "Moon sign"), ("sun_sign", "सूर्य राशि", "Sun sign"),
              ("lagna", "लग्न", "Ascendant"), ("janam_nakshatra", "नक्षत्र", "Nakshatra"))
    box("जन्म संकेत" if is_hi else "Birth indicators", [
        f"{hi if is_hi else en}  {prof[key]}" for key, hi, en in labels if prof.get(key)
    ])
    box("स्वभाव पर विचार" if is_hi else "Reflecting on your nature", [
        about.get("rashi_personality", ""), about.get("core_needs", ""),
    ])

    layouts = prof.get("chart_layouts") or {}
    north_houses = layouts.get("north_indian_houses") or {}
    south_signs_raw = layouts.get("south_indian_signs") or {}
    if north_houses and prof.get("birth_time_accuracy") != "unknown":
        if pdf.will_page_break(86):
            pdf.add_page()
        yc = pdf.get_y() + 2
        _draw_north_indian_chart(pdf, 20, yc, 74, north_houses, "Janam Kundali (North)", fn)
        if south_signs_raw:
            from app.engines.astronomy import RASHIS

            lagna_raw = str(prof.get("lagna") or "")
            asc_idx = next((idx for idx, rn in enumerate(RASHIS) if rn in lagna_raw), None)
            south_signs = {int(k): list(v) for k, v in south_signs_raw.items() if str(k).isdigit()}
            _draw_south_indian_chart(pdf, 114, yc, 74, south_signs, asc_idx, "Janam Kundali (South)", fn)
        pdf.set_y(yc + 80)

    section("अभी जीवन के किन हिस्सों पर ध्यान दें?" if is_hi else "Where to focus right now")
    for lc in (cur.get("life_cards") or []):
        box(lc.get("area", ""), [lc.get("text", "")])

    section("दिक्कत कहाँ आ सकती है और आप क्या कर सकते हैं?" if is_hi else "Possible difficulties and what you can do")
    box("किस बात की समीक्षा करें" if is_hi else "What to review", [issues.get("dosha_summary", "")])
    if issues.get("daily_habits"):
        box("रोज़ाना करने योग्य सरल आदतें" if is_hi else "Simple Daily Habits", [f"• {x}" for x in issues["daily_habits"]])
    for rem in (issues.get("remedies") or []):
        box(
            f"{rem.get('remedy_name', '')} ({rem.get('estimated_cost', 'Free')})",
            [
                f"क्यों उपयोगी: {rem.get('why_suggested', '')}",
                f"मंत्र: {rem.get('mantra_text', '-')} ({rem.get('repetition_count', '')})",
                f"कैसे करें: {rem.get('instructions', '')}",
                f"दिन/समय: {rem.get('day_and_time', '-')} | अवधि: {rem.get('duration', '-')}",
                f"सावधानी: {rem.get('precautions', '')}",
            ],
        )

    section("आगे किन बातों पर नज़र रखें?" if is_hi else "What to watch for ahead")
    horizons = fut.get("horizons") or []
    for h in horizons[:4]:
        box(
            f"{h.get('horizon_label', '')} ({h.get('start_date', '')} - {h.get('end_date', '')})",
            [h.get("plain_summary") or ". ".join(h.get("traditional_opportunities") or []),
             h.get("plain_caution") or ". ".join(h.get("traditional_challenges") or [])],
        )
    if not horizons:
        box("आकलन की सीमा" if is_hi else "What can be assessed", [fut.get("summary", "")])

    pdf.ln(2)
    pdf.set_font(fn, "", 8.2)
    pdf.set_text_color(100, 116, 139)
    pdf.multi_cell(184, 4.5, _safe(reading.get("disclaimer", "")))
    return bytes(pdf.output())
