"""Multi-chapter personalized eBook PDF renderer (`ideologyby_osho`) with optional unpaid watermark."""

from pathlib import Path
from typing import Any

from app.engines.life_analysis.kundli_extractor import HI_PLANETS, HI_RASHIS, norm_lang
from app.modules.customers.models import Customer
from app.modules.ebooks.models import EbookBook, MonthlyChapter
from app.modules.reports.pdf_generator import (
    _FONT_BOLD_CANDIDATES,
    _FONT_REGULAR_CANDIDATES,
    _draw_cover_mandala,
    _draw_north_indian_chart,
    _draw_south_indian_chart,
    _safe,
)

THEME_PALETTES: dict[str, tuple[tuple[int, int, int], tuple[int, int, int]]] = {
    "royal_gold": ((11, 16, 38), (212, 175, 55)),
    "cosmic_purple": ((50, 27, 105), (212, 175, 55)),
    "vedic_classic": ((124, 45, 18), (184, 134, 11)),
    "premium_midnight": ((15, 23, 42), (56, 189, 248)),
    "modern_minimalist": ((30, 41, 59), (148, 163, 184)),
}


def render_ebook_pdf_bytes(
    *,
    ebook: EbookBook,
    customer: Customer,
    vedic_data: dict[str, Any],
    chapters: list[MonthlyChapter],
    remedies: list[dict[str, Any]],
    is_watermarked_preview: bool = False,
) -> bytes:
    """Render an A4 multi-chapter Devanagari/Latin Unicode PDF eBook for `ideologyby_osho`."""
    from fpdf import FPDF  # type: ignore[import-not-found]
    from fpdf.fonts import FontFace  # type: ignore[import-not-found]

    lang = norm_lang(ebook.language)
    is_hi = lang == "hi"
    primary_rgb, gold_rgb = THEME_PALETTES.get(ebook.design_theme, THEME_PALETTES["royal_gold"])
    reg_font = next((p for p in _FONT_REGULAR_CANDIDATES if Path(p).exists()), None)
    bold_font = next((p for p in _FONT_BOLD_CANDIDATES if Path(p).exists()), reg_font)

    class BookPDF(FPDF):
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
            self.set_draw_color(*primary_rgb)
            self.set_line_width(0.8)
            self.rect(7, 7, 196, 283, style="D")
            self.set_draw_color(*gold_rgb)
            self.set_line_width(0.35)
            self.rect(9, 9, 192, 279, style="D")
            self.set_line_width(0.2)
            if self.page_no() == 1:
                return
            self.set_y(11.5)
            self.set_font(self.font_key, "B" if self.font_key != "Helvetica" else "", 8.0)
            self.set_text_color(*primary_rgb)
            self.set_x(13)
            self.cell(125, 5, f"{customer.full_name}  |  {ebook.title}", align="L")
            self.set_text_color(154, 91, 19)
            badge = "PREVIEW SAMPLE (UNPAID)" if is_watermarked_preview else ebook.ebook_code
            self.cell(59, 5, badge, align="R")
            self.set_draw_color(*gold_rgb)
            self.line(13, 18, 197, 18)
            if is_watermarked_preview:
                self.set_fill_color(254, 226, 226)
                self.set_text_color(153, 27, 27)
                self.set_xy(13, 19.5)
                self.cell(184, 5.5, "WATERMARKED PREVIEW ONLY — FULL EBOOK UNLOCKS AFTER VERIFIED PAYMENT", fill=True, align="C")
                self.set_y(27)
            else:
                self.set_y(21)

        def footer(self) -> None:
            self.set_draw_color(*gold_rgb)
            self.line(13, 280, 197, 280)
            self.set_y(281.5)
            self.set_x(13)
            self.set_font(self.font_key, "", 7.5)
            self.set_text_color(71, 85, 105)
            pg = f"पृष्ठ {self.page_no()} / {{nb}}" if is_hi else f"Page {self.page_no()} of {{nb}}"
            self.cell(135, 4.5, f"ideologyby_osho  |  {ebook.astrologer_name}  |  {ebook.start_date} to {ebook.end_date}", align="L")
            self.set_text_color(*primary_rgb)
            self.cell(49, 4.5, pg, align="R")

    pdf = BookPDF()
    pdf.alias_nb_pages()
    pdf.set_margins(left=14, top=22, right=14)
    pdf.set_auto_page_break(auto=True, margin=20)
    fn = pdf.font_key
    bold_style = "B" if fn != "Helvetica" else ""
    head_style = FontFace(emphasis="BOLD", color=(255, 248, 220), fill_color=primary_rgb)

    def sec_banner(title: str) -> None:
        if pdf.get_y() > 245:
            pdf.add_page()
        pdf.ln(2)
        pdf.set_fill_color(*primary_rgb)
        pdf.set_text_color(254, 243, 199)
        pdf.set_font(fn, bold_style, 10.5)
        pdf.set_x(14)
        pdf.cell(182, 7.5, f"  {title}", fill=True, new_x="LMARGIN", new_y="NEXT")
        pdf.set_fill_color(*gold_rgb)
        pdf.rect(14, pdf.get_y() - 7.5, 2.2, 7.5, style="F")
        pdf.set_text_color(30, 41, 59)
        pdf.ln(2)

    def card(title: str, lines: list[str]) -> None:
        est_h = 10 + sum(max(1, len(ln) // 75) * 5.0 for ln in lines)
        if pdf.get_y() + min(est_h, 52) > 270:
            pdf.add_page()
        y0 = pdf.get_y()
        pdf.set_fill_color(254, 249, 238)
        pdf.set_draw_color(*gold_rgb)
        pdf.set_x(14)
        pdf.set_font(fn, bold_style, 9.2)
        pdf.set_text_color(*primary_rgb)
        pdf.multi_cell(182, 5.5, f" {title}", border="LTR", fill=True, new_x="LMARGIN", new_y="NEXT")
        pdf.set_font(fn, "", 8.6)
        pdf.set_text_color(30, 41, 59)
        pdf.multi_cell(182, 4.9, _safe("\n".join(x for x in lines if x)), border="LBR", fill=True, new_x="LMARGIN", new_y="NEXT")
        pdf.set_fill_color(*primary_rgb)
        y1 = pdf.get_y()
        if y1 > y0:
            pdf.rect(14, y0, 1.5, y1 - y0, style="F")
        pdf.ln(2)

    # Cover Page
    pdf.add_page()
    pdf.set_y(16)
    pdf.set_fill_color(*primary_rgb)
    pdf.set_text_color(248, 231, 176)
    pdf.set_font(fn, bold_style, 11)
    pdf.cell(182, 8.5, "ideologyby_osho — Vedic Astrology AI eBook", fill=True, align="C", new_x="LMARGIN", new_y="NEXT")
    pdf.ln(10)
    _draw_cover_mandala(pdf, 105, 58, 23)
    pdf.set_y(88)
    pdf.set_text_color(*primary_rgb)
    pdf.set_font(fn, bold_style, 18)
    pdf.multi_cell(182, 9, ebook.title, align="C", new_x="LMARGIN", new_y="NEXT")
    pdf.ln(2)
    pdf.set_font(fn, "", 10.5)
    pdf.set_text_color(139, 90, 20)
    pdf.multi_cell(182, 6, f"{customer.full_name}  |  {ebook.duration_months}-Month Personalized eBook ({ebook.start_date} to {ebook.end_date})", align="C", new_x="LMARGIN", new_y="NEXT")

    lagna = str(vedic_data.get("lagna") or "Omitted")
    rashi = str(vedic_data.get("janam_rashi") or "-")
    dasha = vedic_data.get("vimshottari_dasha") or {}
    maha = (dasha.get("current_mahadasha") or {}).get("lord", "-")
    antar = (dasha.get("current_antardasha") or {}).get("lord", "-")

    pdf.set_y(118)
    rows = [
        ["Customer", customer.full_name, "eBook Code", ebook.ebook_code],
        ["Date of Birth", str(customer.date_of_birth), "Birth Time", f"{customer.birth_time or 'Unknown'} ({customer.birth_time_accuracy.value})"],
        ["Birth Place", _safe(customer.birth_place), "Timezone", _safe(customer.iana_timezone)],
        ["Lagna", HI_RASHIS.get(lagna, lagna) if is_hi else lagna, "Janam Rashi", HI_RASHIS.get(rashi, rashi) if is_hi else rashi],
        ["Active Dasha", f"{HI_PLANETS.get(maha, maha) if is_hi else maha} / {HI_PLANETS.get(antar, antar) if is_hi else antar}", "Theme", ebook.design_theme],
    ]
    with pdf.table(col_widths=[32, 59, 32, 59], headings_style=head_style, line_height=5.0, width=182, borders_layout="ALL") as tbl:
        hdr = tbl.row()
        for h in ("Field", "Value", "Field", "Value"):
            hdr.cell(h)
        for r in rows:
            tr = tbl.row()
            for v in r:
                tr.cell(_safe(v))

    if is_watermarked_preview:
        pdf.set_y(210)
        card("WATERMARKED PREVIEW SAMPLE", ["This sample includes Cover, Kundli Charts & Month 1 preview. Full monthly chapters unlock automatically upon verified Razorpay / Admin payment."])

    # Page 2: Kundali D1 Charts & Planets
    pdf.add_page()
    sec_banner("Janam Kundali (D1 Charts & Planetary Positions)")
    d1_houses = (vedic_data.get("chart_layouts") or {}).get("north_indian_houses") or {}
    if d1_houses:
        y_c = pdf.get_y()
        _draw_north_indian_chart(pdf, 16, y_c, 82, d1_houses, "D1 North Indian", fn)
        _draw_south_indian_chart(
            pdf,
            110,
            y_c,
            82,
            (vedic_data.get("chart_layouts") or {}).get("south_indian_signs") or {},
            lagna,
            "D1 South Indian",
            fn,
        )
        pdf.set_y(y_c + 90)

    # Monthly Chapters (watermarked preview renders Month 1 only; full renders ALL 3/6/12 chapters!)
    visible_chapters = chapters[:1] if is_watermarked_preview else chapters
    for ch in visible_chapters:
        pdf.add_page()
        sec_banner(f"{ch.month_label} ({ch.start_date} to {ch.end_date}) | {ch.active_mahadasha} / {ch.active_antardasha}")
        card(
            "Monthly Astronomical Overview & Transits",
            [
                ch.overview_text,
                ch.career_text,
                ch.finance_text,
                ch.relationships_text,
                ch.family_text,
                ch.wellness_text,
                ch.remedies_text,
                ch.action_plan_text,
            ],
        )

    if not is_watermarked_preview and remedies:
        sec_banner("Traditional Remedies & Disclaimer")
        for idx, r in enumerate(remedies[:6], 1):
            card(f"{idx}. {r.get('remedy_name')}", [str(r.get("traditional_purpose", "")), str(r.get("instructions", "")), str(r.get("precautions", ""))])

    if is_watermarked_preview and len(chapters) > 1:
        sec_banner(f"Remaining {len(chapters) - 1} Monthly Chapters Locked")
        card("Complete Payment to Unlock Full eBook", [f"Months 2 to {len(chapters)} are ready and unlock immediately after payment verification."])

    return bytes(pdf.output())
