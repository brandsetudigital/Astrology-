"""A5 consultation book built from an approved, versioned life-analysis snapshot."""

from datetime import date
from io import BytesIO
from pathlib import Path
from typing import Any

from jinja2 import Environment, FileSystemLoader, select_autoescape

from app.engines.life_analysis.kundli_extractor import (
    HI_AVAKHADA_TERMS,
    HI_DIGNITY,
    HI_KARANA,
    HI_PAKSHA,
    HI_SHODASHAVARGA,
    HI_TITHI,
    HI_VAAR,
    HI_YOGA_DOSHA_NAMES,
    HI_YOGA_NITYA,
    HI_YOGINI,
    hi_term,
    nak_label,
    p_label,
    plain_bhava_sentence_hi,
    plain_planet_sentence_hi,
    r_label,
    status_label,
)
from app.modules.reports.pdf_generator import _FONT_BOLD_CANDIDATES, _FONT_REGULAR_CANDIDATES, _safe


def _fmt_time(value: Any) -> str:
    txt = str(value or "").strip()
    return txt[:5] if len(txt) >= 5 and ":" in txt else (txt or "—")


def _book_sections(payload: dict[str, Any], start: date, end: date, is_hi: bool) -> list[dict[str, Any]]:
    missing = "उपलब्ध नहीं" if is_hi else "Unavailable"
    lang = "hi" if is_hi else "en"

    def title(hi: str, en: str) -> str:
        return hi if is_hi else en

    def section(hi: str, en: str, lines: list[str], charts: list[dict[str, str]] | None = None) -> dict[str, Any]:
        clean = [line for line in lines if line and str(line).strip()]
        return {"title": title(hi, en), "lines": clean or ([] if charts else [missing]), "charts": charts or []}

    def period_line(period: dict[str, Any]) -> str:
        lord = p_label(period.get("lord"), lang) if period.get("lord") else missing
        return f"{lord} · {period.get('local_start_date') or str(period.get('start_date', ''))[:10] or missing} – {period.get('local_end_date') or str(period.get('end_date', ''))[:10] or missing}"

    summary = payload["kundli_summary"]
    profile = payload["customer_details"]
    edition_meta = payload.get("edition_meta") or {}
    time_known = profile.get("birth_time") is not None

    charts = []
    if time_known:
        for key in ("D1", "D9", "D10"):
            svg = (payload.get("kundli", {}).get("charts_svg", {}).get(key) or {}).get("north_indian_svg")
            if svg:
                v_title, v_purpose = HI_SHODASHAVARGA.get(key, (key, "")) if is_hi else (key, "")
                charts.append({"name": v_title, "caption": v_purpose, "svg": svg})

    lat = profile.get("latitude")
    lon = profile.get("longitude")
    coords = f"{lat:.4f}°, {lon:.4f}°" if isinstance(lat, (int, float)) and isinstance(lon, (int, float)) else missing
    aya = profile.get("ayanamsa") or (payload.get("calculation_settings") or {}).get("ayanamsa") or "lahiri"
    aya_val = profile.get("ayanamsa_value") or (payload.get("calculation_settings") or {}).get("ayanamsa_value")
    aya_disp = f"{'लाहिड़ी' if is_hi and str(aya).lower() == 'lahiri' else aya}{f' ({aya_val:.4f}°)' if isinstance(aya_val, (int, float)) else ''}"

    lines = [
        f"{title('ग्राहक का नाम', 'Customer name')} · {profile.get('name') or missing}",
        f"{title('संस्थान ब्रांड', 'Published by')} · {edition_meta.get('company_name') or 'ideologyby_osho'}",
        f"{title('समीक्षक ज्योतिषी', 'Reviewed by Astrologer')} · {edition_meta.get('astrologer_name') or title('पंजीकृत ज्योतिषी', 'Assigned Astrologer')}",
        f"{title('जन्म तारीख', 'Birth date')} · {profile.get('date_of_birth') or missing}",
        f"{title('जन्म समय व सटीकता', 'Birth time & accuracy')} · {_fmt_time(profile.get('birth_time'))} ({profile.get('birth_time_accuracy') or missing})",
        f"{title('जन्म स्थान', 'Birthplace')} · {profile.get('birth_place') or missing}",
        f"{title('अक्षांश / देशांतर व समय-क्षेत्र', 'Coordinates & Timezone')} · {coords} | {profile.get('timezone') or 'Asia/Kolkata'}",
        f"{title('अयनांश', 'Ayanamsa')} · {aya_disp}",
        f"{title('जन्म चंद्र राशि', 'Moon sign')} · {r_label(summary.get('moon_sign'), lang) if summary.get('moon_sign') else missing}",
        f"{title('लग्न', 'Ascendant')} · {r_label(summary.get('ascendant'), lang) if summary.get('ascendant') else missing}",
        f"{title('नक्षत्र व चरण', 'Nakshatra & Pada')} · {nak_label(summary.get('nakshatra'), lang)} / {summary.get('nakshatra_pada') or missing}",
        f"{title('सूर्य राशि', 'Sun sign')} · {r_label(summary.get('sun_sign'), lang) if summary.get('sun_sign') else missing}",
    ]
    asc = summary.get("ascendant_longitude")
    if asc is not None:
        deg = asc % 30
        d_int = int(deg)
        m_int = int((deg - d_int) * 60)
        s_int = int(round(((deg - d_int) * 60 - m_int) * 60)) % 60
        lines.append(
            f"{title('सटीक लग्न अंश', 'Exact Ascendant degree')} · {deg:.4f}° ({d_int}° {m_int}′ {s_int}″) · "
            f"{nak_label(summary.get('ascendant_nakshatra'), lang)} / {summary.get('ascendant_pada') or '—'}"
        )
        for code in ("D9", "D10"):
            varga = (payload.get("divisional_charts") or {}).get(code, {})
            r_name = varga.get("ascendant_rashi")
            lines.append(f"{code} {title('लग्न', 'Ascendant')} · {r_label(r_name, lang) if r_name else missing}")

    facts = [
        f"{fact['type'].replace('_', ' ').title()} · {fact['value']}"
        for fact in payload.get("customer_reported_facts", [])
        if fact.get("value") and fact["type"] != "problems"
    ]
    facts.extend(p.get("title") or p.get("description") or "" for p in payload.get("customer_reported_problems", []))
    facts.extend(f"{event['occurred_on']} · {event['description']}" for event in payload.get("confirmed_past_events", []))

    active = [f"{title(lbl_hi, lbl_en)}: {period_line(summary[key])}"
              for key, lbl_hi, lbl_en in (
                  ("mahadasha", "सक्रिय महादशा", "Mahadasha"),
                  ("antardasha", "सक्रिय अंतरदशा", "Antardasha"),
                  ("pratyantardasha", "सक्रिय प्रत्यंतरदशा", "Pratyantardasha"),
              ) if summary.get(key)]
    active.extend(
        f"{p_label(p['planet'], lang)} · {r_label(p.get('transit_rashi'), lang) if p.get('transit_rashi') else missing} "
        f"({title('चंद्र से भाव', 'Moon H')} {p.get('house_from_natal_moon', '—')})"
        for p in payload.get("present_life_analysis", {}).get("transits", [])
    )

    edition_periods = [
        f"{p_label(period.get('mahadasha'), lang)} / {p_label(period.get('lord'), lang)} · "
        f"{max(start, date.fromisoformat(period['local_start_date']))} – {min(end, date.fromisoformat(period['local_end_date']))}"
        for period in payload.get("antardasha_timeline", [])
        if period.get("local_start_date") and period.get("local_end_date")
        and date.fromisoformat(period["local_start_date"]) < end and date.fromisoformat(period["local_end_date"]) >= start
    ]

    full_birth_dasha = [
        f"{p_label(m.get('lord'), lang)} {title('महादशा', 'Mahadasha')} · "
        f"{m.get('local_start_date') or str(m.get('start_date', ''))[:10]} – {m.get('local_end_date') or str(m.get('end_date', ''))[:10]}"
        for m in payload.get("mahadasha_timeline", [])
    ]

    planet_rows = [
        f"{p_label(p['planet'], lang)} · {r_label(p.get('rashi_name'), lang)} · {p.get('degree_in_rashi', missing)}° · "
        f"{title('भाव', 'House')} {p.get('house') or missing} | "
        f"λ {format(p['longitude'], '.5f') if p.get('longitude') is not None else missing}° · "
        f"{nak_label(p.get('nakshatra_name'), lang)} / {p.get('pada') or missing} · "
        f"{title('वक्री' if p.get('is_retrograde') else 'मार्गी', 'Retrograde' if p.get('is_retrograde') else 'Direct')} · "
        f"{HI_DIGNITY.get(p.get('dignity') or '', p.get('dignity') or missing) if is_hi else (p.get('dignity') or missing)}"
        for p in payload.get("planetary_positions", [])
    ] if time_known else []

    combinations = [
        f"{hi_term(r['name'], HI_YOGA_DOSHA_NAMES) if is_hi else r['name']} · {status_label(r.get('status'), lang)} · {r.get('rule_id') or ''} v{r.get('rule_version') or '1.0'}"
        + (f"\n{title('शर्त', 'Condition')}: {' · '.join(r['matched_conditions'])}" if r.get("matched_conditions") else "")
        + (f"\n{title('अपवाद/निरसन', 'Exceptions/Cancellation')}: {' · '.join(r['exceptions'])}" if r.get("exceptions") else "")
        + (f"\n{r['traditional_interpretation']}" if r.get("traditional_interpretation") else "")
        for r in payload.get("yogas", []) + payload.get("doshas", [])
    ]
    saturn = payload.get("sade_sati_analysis", {})
    if saturn.get("saturn_house_from_moon") is not None:
        combinations.append(f"{title('जन्म चंद्र से वर्तमान शनि स्थान', 'Transit Saturn from natal Moon')}: {title('भाव', 'House')} {saturn['saturn_house_from_moon']}")

    references = [
        " · ".join(str(value) for value in (
            r["rule_code"], r.get("reference_book"), r.get("edition"), r.get("reference_location"),
            r.get("verification_status"),
        ) if value)
        for r in payload.get("knowledge_references", [])
    ]

    def stage_lines(key: str) -> list[str]:
        return [
            f"{r['stage_start']} – {r['stage_end']} · {p_label(r.get('lord'), lang)} · "
            f"{r_label((r.get('natal_lord') or {}).get('rashi_name'), lang)}"
            for r in (payload.get("historical_life_stages") or {}).get(key, [])
        ]

    def area_lines(key: str) -> list[str]:
        area = (payload.get("life_area_analysis") or {}).get(key) or {}
        return [area.get("summary", ""), *(area.get("traditional_themes") or []), *(area.get("practical_guidance") or [])]

    def horizon_lines(key: str) -> list[str]:
        out = []
        for window in (payload.get("future_life_analysis") or {}).get(key, []):
            dasha = window.get("applicable_dasha") or {}
            out.append(
                f"{window['start_date']} – {window['end_date']} · "
                + " / ".join(p_label(dasha.get(k), lang) if dasha.get(k) else missing for k in ("mahadasha", "antardasha", "pratyantardasha"))
            )
            out.extend(window.get("traditional_opportunities") or [])
            out.extend(
                f"{p_label(p['planet'], lang)} · {r_label(p.get('transit_rashi'), lang)} ({title('चंद्र से भाव', 'Moon H')} {p.get('house_from_natal_moon', '—')})"
                for p in window.get("applicable_transits", [])
            )
            out.extend(
                f"{t['start_date']} · {p_label(t.get('mahadasha'), lang)} / {p_label(t.get('lord'), lang)}"
                for t in (window.get("calculation_evidence") or {}).get("antardasha_transitions", [])
            )
            out.extend(window.get("traditional_challenges") or [])
            out.extend(window.get("practical_guidance") or [])
        return out

    monthly_forecasts = edition_meta.get("monthly_forecasts") or []
    monthly_lines = [m["summary"] for m in monthly_forecasts if m.get("summary")]

    numbers = [f"{title('मूलांक', 'Mulank')} · {summary.get('mulank') or missing}",
               f"{title('भाग्यांक', 'Bhagyank')} · {summary.get('bhagyank') or missing}"]
    lucky = (payload.get("numerology") or {}).get("traditional_lucky_preferences") or {}
    if lucky.get("lucky_numbers"):
        numbers.append(f"{title('शुभ अंक', 'Lucky numbers')} · {', '.join(map(str, lucky['lucky_numbers']))}")
    if lucky.get("lucky_colors"):
        colors = lucky.get("lucky_colors_hi") or lucky["lucky_colors"] if is_hi else lucky["lucky_colors"]
        numbers.append(f"{title('शुभ रंग', 'Lucky colors')} · {', '.join(colors)}")

    return [
        section("संपूर्ण कुंडली एवं जन्म विवरण", "Complete Kundli overview", lines + planet_rows, charts),
        section("व्यक्तित्व और जीवन के मुख्य विषय", "Personality and life themes", [
            *[r.get("interpretation") or "" for r in payload.get("personality_themes", [])],
            (payload.get("general_life_analysis") or {}).get("general_life_themes", ""),
        ]),
        section("बचपन एवं प्रारंभिक शिक्षा (जन्म से दशा)", "Childhood & education periods", stage_lines("childhood") + stage_lines("education_years")),
        section("जन्म से संपूर्ण विंशोत्तरी दशा क्रम", "Complete birth-to-life Dasha history", [
            *full_birth_dasha,
            *[p.get("traditional_interpretation") or "" for p in payload.get("past_analysis", [])
              if p.get("period_type") in {"past_mahadasha", "past_antardasha"}],
        ]),
        section("वर्तमान दशा, प्रत्यंतरदशा और तात्कालिक गोचर", "Present Dasha and Gochar", active),
        section("ग्राहक द्वारा बताई समस्याएँ एवं घटनाएँ", "Customer-reported concerns & milestones", facts),
        section(f"संस्करण अवधि ({len(monthly_forecasts) or edition_meta.get('duration_months', '')} माह) — माह-वार गोचर व दशा",
                "Edition month-by-month Gochar & Dasha", monthly_lines or edition_periods),
        section("आगामी 30 दिन, 3 माह एवं 6 माह", "Next 30 days, 3 months & 6 months",
                horizon_lines("next_30_days") + horizon_lines("next_3_months") + horizon_lines("next_6_months")),
        section("आगामी 1 वर्ष से 5 वर्ष का गोचर विश्लेषण", "Next 1 to 5 years future Gochar",
                horizon_lines("next_1_year") + horizon_lines("next_2_years") + horizon_lines("next_5_years")),
        section("करियर और नौकरी विश्लेषण", "Career and job", area_lines("career")),
        section("व्यापार एवं उद्यम विश्लेषण", "Business & entrepreneurship", area_lines("business")),
        section("धन और आर्थिक स्थिति", "Money & finances", area_lines("finance")),
        section("विवाह, जीवनसाथी और संबंध", "Marriage and relationships", area_lines("marriage") + area_lines("relationship")),
        section("परिवार, शिक्षा एवं भूमि-संपत्ति", "Family, education & property", area_lines("family") + area_lines("education") + area_lines("property")),
        section("योग, दोष एवं अपवाद-निरसन विश्लेषण", "Yogas, Doshas & exceptions", combinations),
        section("अंक ज्योतिष विवरण", "Numerology overview", numbers),
        section("व्यावहारिक एवं आध्यात्मिक कार्ययोजना", "Practical roadmap", [
            step for block in payload.get("practical_success_roadmap", []) for step in block.get("practical_steps", [])
        ]),
        section("ग्राहक के प्रश्नों के उत्तर", "Customer questions and answers", [
            item for answer in payload.get("customer_question_answers", [])
            for item in [answer.get("original_question") or "",
                         answer.get("direct_answer") or answer.get("traditional_interpretation") or "",
                         *(answer.get("practical_action_plan") or [])]
        ]),
        section("विभिन्न ज्योतिष पद्धतियों के परिणाम", "Individual astrology module results", [
            f"{r['system']} · {status_label(r.get('status'), lang)} · {r.get('traditional_interpretation') or missing}"
            for r in payload.get("individual_astrology_results", [])
        ]),
        section("संयुक्त ज्योतिष निष्कर्ष", "Combined astrology synthesis", [
            payload.get("combined_summary", ""), *payload.get("common_findings", []),
            *payload.get("conflicting_findings", []), *edition_periods,
        ]),
        section("गणना प्रमाण, शास्त्रीय संदर्भ एवं अनुमोदन", "Calculation evidence, references & approval", [
            f"{title('प्रकाशन संस्थान', 'Publisher')}: {edition_meta.get('company_name') or 'ideologyby_osho'} | "
            f"{title('अनुमोदनकर्ता ज्योतिषी', 'Approved by Astrologer')}: {edition_meta.get('astrologer_name') or 'Assigned Astrologer'}"
            + (f" ({edition_meta['approval_date']})" if edition_meta.get("approval_date") else ""),
            *[f"Run {ref.get('calculation_run_id')} · {ref.get('engine')} {ref.get('engine_version')}\n"
              f"{ref.get('birth_datetime_utc')} · {ref.get('settings', {}).get('ayanamsa')} · "
              f"{ref.get('settings', {}).get('house_system')} · {ref.get('settings', {}).get('node_type')} node · "
              f"{ref.get('settings', {}).get('dasha_year_days')} days/year"
              for ref in payload.get("calculation_references", [])],
            *references, *payload.get("validation", {}).get("warnings", []),
        ]),
    ]


def _advanced_sections(payload: dict[str, Any], is_hi: bool) -> list[dict[str, Any]]:
    """Project approved detailed Jyotish technical chapters with full localization."""
    kundli = payload.get("kundli") or {}
    phal = payload.get("traditional_phaladesh") or {}
    lang = "hi" if is_hi else "en"

    def prose(hi: str, en: str) -> str:
        return hi if is_hi else en

    unavailable = prose("इस गणना में उपलब्ध नहीं।", "Unavailable in this calculation.")

    def chapter(hi: str, en: str, lines=None, charts=None) -> dict[str, Any]:
        return {"title": prose(hi, en), "lines": lines or ([] if charts else [unavailable]), "charts": charts or []}

    def reading_lines(items):
        out = []
        for item in items:
            if not item:
                continue
            out.append(f"{item['title']}\n{item['reading_hi']}")
            breakdown = item.get("twelve_point_breakdown")
            if is_hi and isinstance(item.get("evidence"), dict):
                ev = item["evidence"]
                if ev.get("planet"):
                    out.append("आसान शब्दों में अर्थ: " + plain_planet_sentence_hi(
                        ev["planet"], ev.get("house"), ev.get("sign"), ev.get("dignity"),
                        bool(ev.get("is_retrograde")), ev.get("owns_houses") or [],
                    ))
                elif ev.get("house") and ev.get("lord"):
                    b_rashi = next((b.get("rashi") for b in (kundli.get("bhavas") or []) if b.get("house_number") == ev["house"]), None)
                    out.append("आसान शब्दों में अर्थ: " + plain_bhava_sentence_hi(
                        ev["house"], b_rashi, ev.get("lord"), ev.get("lord_house"),
                        ev.get("occupants") or [], ((kundli.get("ashtakavarga") or {}).get("sarvashtakavarga") or {}).get(b_rashi or ""),
                    ))
            if isinstance(breakdown, dict):
                pts = " | ".join(f"{k.split('_', 1)[-1]}: {v}" for k, v in breakdown.items() if v)
                if pts:
                    out.append(pts)
            out.extend(
                f"{prose('शास्त्रीय आधार', 'Basis')}: {reference['book']} · {reference['chapter']}"
                for reference in item.get("traditional_basis", [])
            )
            out.extend(
                f"{rule['interpretation']} · {rule.get('reference_book')} · {rule.get('reference_location')}"
                for rule in item.get("approved_rules", [])
            )
        return out

    avakhada = kundli.get("avakhada") or {}
    panchang = kundli.get("birth_panchang") or {}
    positions = kundli.get("planetary_degrees") or {}

    def label(value):
        if isinstance(value, dict):
            return next((value[key] for key in ("name", "label", "value") if value.get(key)), unavailable)
        return value or unavailable

    basic = []
    if avakhada.get("available"):
        av_pairs = (
            ("varna_hi" if is_hi else "varna", "वर्ण", "Varna"),
            ("vashya_hi" if is_hi else "vashya", "वश्य", "Vashya"),
            ("yoni", "योनि", "Yoni"),
            ("gana_hi" if is_hi else "gana", "गण", "Gana"),
            ("nadi_hi" if is_hi else "nadi", "नाड़ी", "Nadi"),
            ("tatva_hi" if is_hi else "tatva", "तत्त्व", "Tatva"),
            ("yunja", "युंजा", "Yunja"),
            ("naming_syllable", "नामाक्षर", "Naming syllable"),
        )
        for key, hi, en in av_pairs:
            raw_av = avakhada.get(key) or avakhada.get(key.removesuffix("_hi")) or unavailable
            disp_av = hi_term(str(raw_av), HI_AVAKHADA_TERMS) if is_hi else raw_av
            basic.append(f"{prose(hi, en)} · {disp_av}")
        paya = avakhada.get("paya") or {}
        pmh = hi_term(paya.get("moon_house"), HI_AVAKHADA_TERMS) if is_hi else paya.get("moon_house", "—")
        pbn = hi_term(paya.get("birth_nakshatra"), HI_AVAKHADA_TERMS) if is_hi else paya.get("birth_nakshatra", "—")
        basic.append(f"{prose('पाया', 'Paya')} · {pmh} / {pbn} ({prose('चंद्र भाव / नक्षत्र', 'Moon house / Nakshatra')})")
    if panchang:
        panch_map = (
            ("tithi", "तिथि", "Tithi"), ("vaar", "वार", "Vaar"), ("nakshatra", "नक्षत्र", "Nakshatra"),
            ("yoga", "नित्य योग", "Yoga"), ("karana", "करण", "Karana"),
            ("sunrise_local", "स्थानीय सूर्योदय", "Local Sunrise"), ("sunset_local", "स्थानीय सूर्यास्त", "Local Sunset"),
        )
        for key, hi, en in panch_map:
            if panchang.get(key):
                raw_v = panchang[key]
                if key.endswith("_local") and len(str(raw_v)) >= 16:
                    val_txt = str(raw_v)[11:16]
                elif key == "tithi" and isinstance(raw_v, dict) and is_hi:
                    val_txt = f"{hi_term(raw_v.get('name'), HI_TITHI)} ({hi_term(raw_v.get('paksha'), HI_PAKSHA)})"
                elif key == "vaar" and isinstance(raw_v, dict) and is_hi:
                    val_txt = hi_term(raw_v.get("name"), HI_VAAR)
                elif key == "nakshatra" and isinstance(raw_v, dict) and is_hi:
                    val_txt = f"{nak_label(raw_v.get('name'), 'hi')} (चरण {raw_v.get('pada', '—')})"
                elif key == "yoga" and isinstance(raw_v, dict) and is_hi:
                    val_txt = hi_term(raw_v.get("name"), HI_YOGA_NITYA)
                elif key == "karana" and is_hi:
                    val_txt = hi_term(str(raw_v), HI_KARANA)
                else:
                    val_txt = label(raw_v)
                basic.append(f"{prose(hi, en)} · {val_txt}")
    for planet, degree in positions.items():
        dms = degree["degree_in_rashi_dms"]
        basic.append(f"{p_label(planet, lang)} · {degree['degree_in_rashi']:.4f}° ({dms['degrees']}° {dms['minutes']}′ {dms['seconds']}″)")

    chart_bundle = kundli.get("charts_svg") or {}
    divisional_charts = []
    special_views = []
    for code, value in chart_bundle.items():
        if code == "D1" or not value.get("north_indian_svg"):
            continue
        if code.startswith("D") and code[1:].isdigit():
            c_title, c_purpose = HI_SHODASHAVARGA.get(code, (f"{code} · {value.get('name', '')}", "")) if is_hi else (
                f"{code} · {value.get('name', '')}", value.get("traditional_purpose") or "",
            )
            divisional_charts.append({"name": c_title, "caption": c_purpose, "svg": value["north_indian_svg"]})
        else:
            special_views.append({"name": str(value.get("name") or code), "caption": str(value.get("method") or ""), "svg": value["north_indian_svg"]})

    strengths = kundli.get("shadbala") or {}
    bala = [prose("षड्बल के छह घटक (स्थान, दिग, काल, चेष्टा, नैसर्गिक, दृष्टि) पारंपरिक मॉडल के अनुसार:",
                  "Six-fold Shadbala components (Virupas & Rupas):")] if strengths.get("available") else []
    comp_labels = (
        ("sthana_bala", "स्थान"), ("dig_bala", "दिग्"), ("kala_bala", "काल"),
        ("chesta_bala", "चेष्टा"), ("naisargika_bala", "नैसर्गिक"), ("drik_bala", "दृष्टि"),
    )
    for planet, row in strengths.get("planets", {}).items():
        comps = " · ".join(
            f"{hi_lbl if is_hi else k.removesuffix('_bala').title()} {row.get(k, '—')}"
            for k, hi_lbl in comp_labels
        )
        bala.append(
            f"{p_label(planet, lang)} · {row['total_rupas']} / {row['minimum_required_rupas']} {prose('रूप', 'rupas')} · "
            f"{prose('अनुपात', 'ratio')} {row.get('strength_ratio', unavailable)} · "
            f"{prose('रैंक', 'rank')} {row.get('rank_by_ratio', unavailable)}\n"
            f"{comps}\n{prose('इष्ट/कष्ट फल अनुमान', 'Ishta/Kashta estimate')}: {row.get('ishta_phala_estimate', unavailable)} / {row.get('kashta_phala_estimate', unavailable)}"
        )

    bhava = kundli.get("bhava_bala") or {}
    bhava_lines = [
        prose(
            f"{row['house']}वाँ भाव ({r_label(row['rashi'], 'hi')} · स्वामी {p_label(row['lord'], 'hi')}) — {row.get('total_rupas', row.get('lord_plus_one_rupa_estimate'))} रूप "
            f"(भावाधिपति {row.get('bhavadhipati_bala', '—')}, दिग्बल {row.get('bhava_dig_bala', '—')}, दृष्टिबल {row.get('bhava_drik_bala', '—')}, रैंक {row.get('rank', '—')})",
            f"House {row['house']} ({row['rashi']} · {row['lord']}) — {row.get('total_rupas', row.get('lord_plus_one_rupa_estimate'))} rupas (rank {row.get('rank', '—')})",
        )
        for row in bhava.get("houses", [])
    ]

    akv = kundli.get("ashtakavarga") or {}
    sav_text = []
    if akv.get("available"):
        sav_text.append(f"SAV {prose('कुल बिंदु', 'total bindus')} · {akv['total_sav_bindus']} | {prose('लग्न BAV', 'Lagna BAV')} · {akv.get('lagna_bav_total', '—')}")
        sav_scores = akv.get("sarvashtakavarga") or {}
        if sav_scores:
            sav_text.append(", ".join(f"{r_label(s_name, lang)}: {pts}" for s_name, pts in sav_scores.items()))
    akv_charts = [{"name": name, "svg": svg} for name, svg in (akv.get("charts") or {}).items()]

    kp = next((row.get("calculated_data") or {} for row in payload.get("individual_astrology_results", [])
               if row.get("system") == "kp"), {})
    kp_chart = (kp.get("bhav_chalit") or {}).get("north_indian_svg")
    kp_lines = []
    if kp.get("cusp_method"):
        kp_lines.append(f"KP · {kp['cusp_method']['system']} · {kp['cusp_method']['verification_status']}")
        kp_lines.extend(
            f"{p_label(title, lang) if title in ('Sun','Moon','Mars','Mercury','Jupiter','Venus','Saturn','Rahu','Ketu') else title} · "
            f"{p_label(row.get('sign_lord'), lang)} / {p_label(row.get('star_lord'), lang)} / {p_label(row.get('sub_lord'), lang)}"
            for title, row in [*kp.get("planets", {}).items(),
                               *((f"{prose('भाव कस्प', 'Cusp')} {c['house']}", c) for c in kp.get("cuspal_sub_lords", []))]
        )
        kp_lines.extend(f"{key.replace('_', ' ')} · {p_label(val, lang)}" for key, val in kp.get("ruling_planets", {}).items() if val)
        kp_lines.extend(f"H{h} · {', '.join(p_label(x, lang) for x in row['all_significators'])}" for h, row in kp.get("house_significators", {}).items())

    dasha = kundli.get("yogini_dasha") or {}
    yogini = [
        f"{hi_term(row.get('lord'), HI_YOGINI) if is_hi else row.get('lord')} · {row['start_date'][:10]} – {row['end_date'][:10]}"
        for row in dasha.get("mahadashas", [])
    ]
    timing = [row for rows in (phal.get("dasha") or {}).values() for row in rows]
    timing_lines = []
    for item in timing:
        evidence = item["evidence"]
        timing_lines.extend([f"{evidence['start_utc'][:10]} – {evidence['end_utc'][:10]}", *reading_lines([item])])

    purchase = payload.get("remedy_purchase_review") or {}
    gem_lines = []
    for row in purchase.get("gemstone_review", []):
        g_name = row.get("gemstone_name_hi") if is_hi else row.get("gemstone_name")
        g_cat = row.get("category_hi") if is_hi else row.get("category")
        if g_name:
            gem_lines.append(
                f"{g_cat} · {g_name} ({p_label(row['planet'], lang)}, {prose('भाव', 'H')} {row['lordship_house']}) — "
                f"{prose('व्यक्तिगत ज्योतिषी अनुमोदन अपेक्षित', 'Astrologer approval required prior to wearing')}"
            )

    graha_lines = [line for item in phal.get("grahas", []) for line in reading_lines([item])]
    bhava_phal_lines = [line for item in phal.get("bhavas", []) for line in reading_lines([item])]

    return [
        chapter("जन्म विवरण, पंचांग, अवखड़ा एवं ग्रह अंश", "Birth details, Panchang, Avakhada & degrees", basic),
        chapter("षोडशवर्ग कुंडलियाँ (D2 से D60)", "All Shodashavarga Charts (D2–D60)", charts=divisional_charts),
        chapter("भाव चलित, सूर्य, चंद्र एवं गोचर चक्र", "Bhav Chalit, Surya, Chandra & Gochar charts", charts=special_views),
        chapter("ग्रह बल एवं इष्ट-कष्ट फल (षड्बल)", "Component-wise Shadbala analysis", bala),
        chapter("द्वादश भाव बल (भावबल)", "Twelve Bhava Bala analysis", bhava_lines),
        chapter("भिन्न एवं सर्वाष्टकवर्ग (BAV & SAV)", "Ashtakavarga strength & charts", sav_text, akv_charts),
        chapter("कृष्णमूर्ति पद्धति (KP भाव, नक्षत्र व उपस्वामी)", "KP cusps, ruling planets & significators", kp_lines,
                [{"name": "KP Bhav Chalit", "svg": kp_chart}] if kp_chart else []),
        chapter("लग्न, राशि एवं नक्षत्र फल", "Lagna, Rashi & Nakshatra Phal", reading_lines([phal.get(k) for k in ("lagna", "rashi", "nakshatra")])),
        chapter("नवग्रह फल (सूर्य से केतु विस्तृत फलित)", "Nine Graha Phal", graha_lines),
        chapter("द्वादश भाव फल (प्रथम से द्वादश भाव)", "Twelve Bhava Phal", bhava_phal_lines),
        chapter("विंशोत्तरी दशा एवं प्रत्यंतरदशा फल", "Vimshottari Dasha Phal", timing_lines),
        chapter("योगिनी दशा विवरण", "Yogini Dasha timeline", yogini),
        chapter("रुद्राक्ष संदर्भ (1–21 मुखी)", "Rudraksha review & approval",
                [f"{purchase.get('rudraksha_catalogue_coverage', 0)} / 21 · {prose('स्रोत अनुमोदित प्रविष्टियाँ', 'source-approved entries')}",
                 *[f"{r['mukhi']} मुखी ({p_label(r.get('related_graha'), lang)}) — {r['traditional_purpose_hi']} · {r['mantra']} ({prose('ज्योतिषी अनुमोदन अपेक्षित', 'Approval required')})"
                   for r in (purchase.get("rudraksha_recommended") or [])]]),
        chapter("रत्न समीक्षा (जीवन, शुभ, भाग्य रत्न)", "Gemstone review & approval", gem_lines),
    ]


def _format_remedy_lines(remedies: list[dict[str, Any]], is_hi: bool) -> list[str]:
    if not remedies:
        return ["कोई अनुमोदित उपाय उपलब्ध नहीं है।" if is_hi else "No approved remedies are attached to this analysis."]
    out: list[str] = []
    for idx, r in enumerate(remedies, 1):
        out.append(f"{idx}. {r.get('name', '')} ({r.get('remedy_type', 'upay')})")
        for lbl_hi, lbl_en, key in (
            ("संबंधित ग्रह/आधार", "Basis", "planet_or_rule"),
            ("चयन का कारण", "Reason", "reason"),
            ("पारंपरिक उद्देश्य", "Purpose", "purpose"),
            ("संपूर्ण विधि", "Procedure", "instructions"),
            ("सामग्री", "Materials", "materials"),
            ("दिन व समय", "Day & Time", "day_and_time"),
            ("अवधि", "Duration", "duration"),
            ("मंत्र", "Mantra", "mantra"),
            ("जप/पाठ संख्या", "Count", "count"),
            ("सावधानी", "Precautions", "precautions"),
            ("सरल विकल्प", "Alternative", "alternative"),
            ("शास्त्रीय संदर्भ", "Source", "reference"),
        ):
            val = r.get(key)
            if val:
                out.append(f"  • {lbl_hi if is_hi else lbl_en}: {val}")
    return out


def render_personalized_book(
    payload: dict[str, Any], *, start: date, end: date, language: str,
    remedies: list[dict[str, str]], notes: list[str], advanced: bool = False,
) -> tuple[bytes, str]:
    """Use HTML renderer or clean dynamic-pagination Unicode vector fallback."""
    from fpdf import FPDF

    if language == "hi" and not advanced:
        from app.modules.reports.customer_life_guide import render_customer_life_guide

        return render_customer_life_guide(payload, start=start, end=end), "customer_life_guide_a5"

    is_hi = language == "hi"
    edition_meta = payload.get("edition_meta") or {}
    sections = _book_sections(payload, start, end, is_hi)
    remedy_lines = _format_remedy_lines(remedies, is_hi)
    sections.insert(17, {
        "title": "ज्योतिषी द्वारा अनुमोदित व्यक्तिगत उपाय (मंत्र, पूजा, दान, सेवा, यंत्र, लाल किताब)" if is_hi else "Astrologer-Approved Personalized Remedies",
        "lines": remedy_lines,
        "charts": [],
    })
    if advanced:
        sections[1:1] = _advanced_sections(payload, is_hi)
    if notes:
        sections.insert(-1, {"title": "ज्योतिषी परामर्श टिप्पणी" if is_hi else "Astrologer consultation notes", "lines": notes, "charts": []})

    heading = "संपूर्ण वैदिक ज्योतिष परामर्श ग्रंथ" if is_hi else "Sampoorna Vedic Jyotish Granth"
    name = payload["customer_details"]["name"]
    months_num = edition_meta.get("duration_months")
    ed_lbl = f"{months_num} {'माह संस्करण' if is_hi else 'Month Edition'} · {start:%d-%m-%Y} – {end:%d-%m-%Y}" if months_num else f"{start:%d-%m-%Y} – {end:%d-%m-%Y}"
    astrologer = edition_meta.get("astrologer_name") or ("पंजीकृत ज्योतिषी" if is_hi else "Assigned Astrologer")
    company = edition_meta.get("company_name") or "ideologyby_osho"
    contents = "विषय सूची" if is_hi else "Contents"

    env = Environment(loader=FileSystemLoader(Path(__file__).parent / "templates"), autoescape=select_autoescape())
    html = env.get_template("personalized_book.html").render(
        heading=heading, name=name, edition=ed_lbl, contents=contents, sections=sections,
        language=language, astrologer=astrologer, company=company,
    )
    try:
        from weasyprint import HTML
    except (ImportError, OSError):
        pass
    else:
        return HTML(string=html).write_pdf(), "weasyprint_a5"

    class BookPdf(FPDF):
        def header(self) -> None:
            self.set_fill_color(255, 253, 247)
            self.rect(0, 0, self.w, self.h, style="F")
            if self.page_no() > 1:
                self.set_y(6)
                self.set_font(font, "", 7.5)
                self.set_text_color(120, 95, 52)
                self.cell(0, 4.5, _safe(f"{company}  |  {name}  ·  {ed_lbl}"), align="C")
                self.set_y(13)

        def footer(self) -> None:
            if self.page_no() > 1:
                self.set_y(-11.5)
                self.set_font(font, size=7.5)
                self.set_text_color(100, 82, 49)
                self.cell(80, 5, _safe(f"{astrologer}"), align="L")
                self.cell(0, 5, f"पृष्ठ {self.page_no()}" if is_hi else f"Page {self.page_no()}", align="R")

    pdf = BookPdf(format="A5")
    regular = next((p for p in _FONT_REGULAR_CANDIDATES if p.is_file()), None)
    bold = next((p for p in _FONT_BOLD_CANDIDATES if p.is_file()), regular)
    font = "Helvetica"
    if regular and bold:
        font = "Consultation"
        pdf.add_font(font, "", str(regular))
        pdf.add_font(font, "B", str(bold))
        pdf.set_text_shaping(True)
    pdf.set_margins(11, 14, 11)
    pdf.set_auto_page_break(True, 14)

    # Cover page cleanly separating Brand, Customer, Astrologer & Edition
    pdf.add_page()
    pdf.set_fill_color(18, 37, 54)
    pdf.rect(0, 0, 148, 108, style="F")
    pdf.set_draw_color(212, 175, 55)
    pdf.set_line_width(0.8)
    pdf.rect(8, 8, 132, 92, style="D")
    pdf.set_y(20)
    pdf.set_font(font, "B", 10)
    pdf.set_text_color(212, 175, 55)
    pdf.cell(0, 6, _safe(company), align="C", new_x="LMARGIN", new_y="NEXT")
    pdf.ln(5)
    pdf.set_font(font, "B", 20)
    pdf.set_text_color(248, 231, 189)
    pdf.multi_cell(0, 9.5, _safe(heading), align="C", new_x="LMARGIN", new_y="NEXT")
    pdf.ln(4)
    pdf.set_font(font, "B", 14)
    pdf.set_text_color(255, 255, 255)
    pdf.multi_cell(0, 7, _safe(name), align="C", new_x="LMARGIN", new_y="NEXT")
    pdf.set_font(font, "", 9.5)
    pdf.set_text_color(235, 207, 150)
    pdf.multi_cell(0, 5.5, _safe(ed_lbl), align="C", new_x="LMARGIN", new_y="NEXT")

    pdf.set_y(118)
    profile = payload["customer_details"]
    pdf.set_text_color(18, 37, 54)
    pdf.set_font(font, "B", 10)
    pdf.cell(0, 6, _safe("परामर्श एवं जन्म विवरण" if is_hi else "Consultation & Birth Record"), new_x="LMARGIN", new_y="NEXT")
    pdf.set_font(font, "", 9.2)
    for row_txt in (
        f"{'ग्राहक (Customer)' if is_hi else 'Customer'}: {name}",
        f"{'जन्म तिथि व समय' if is_hi else 'Birth Date & Time'}: {profile.get('date_of_birth') or '—'} · {_fmt_time(profile.get('birth_time'))} ({profile.get('birth_time_accuracy') or '—'})",
        f"{'जन्म स्थान' if is_hi else 'Birthplace'}: {profile.get('birth_place') or '—'}",
        f"{'समीक्षक ज्योतिषी' if is_hi else 'Astrologer'}: {astrologer}" + (f" · Approved {edition_meta['approval_date']}" if edition_meta.get("approval_date") else ""),
        f"{'प्रकाशन संस्थान' if is_hi else 'Publisher'}: {company}",
    ):
        pdf.multi_cell(0, 5.2, _safe(row_txt), new_x="LMARGIN", new_y="NEXT")

    # Compact two-column ToC / flowing ToC
    pdf.add_page()
    pdf.set_text_color(18, 37, 54)
    pdf.set_font(font, "B", 12)
    pdf.cell(0, 7, contents, new_x="LMARGIN", new_y="NEXT")
    pdf.set_font(font, "", 8.5)
    for index, sec in enumerate(sections, 1):
        pdf.multi_cell(0, 4.1, _safe(f"{index}. {sec['title']}"), new_x="LMARGIN", new_y="NEXT")

    # Dynamic flow content — zero forced blank pages, 2-column chart grids
    pdf.add_page()
    for index, sec in enumerate(sections, 1):
        if pdf.will_page_break(22):
            pdf.add_page()
        pdf.set_fill_color(18, 37, 54)
        pdf.set_text_color(248, 231, 189)
        pdf.set_font(font, "B", 10.5)
        pdf.multi_cell(0, 6.5, _safe(f"{index}. {sec['title']}"), fill=True, new_x="LMARGIN", new_y="NEXT")
        pdf.ln(1.2)
        pdf.set_text_color(36, 45, 54)
        pdf.set_font(font, "", 9.0)
        for line in sec["lines"]:
            pdf.multi_cell(0, 4.4, _safe(line), new_x="LMARGIN", new_y="NEXT")
            pdf.ln(0.5)

        chart_items = sec.get("charts") or []
        for idx_c in range(0, len(chart_items), 2):
            pair = chart_items[idx_c:idx_c + 2]
            if pdf.will_page_break(70):
                pdf.add_page()
            row_y = pdf.get_y() + 1
            for col_idx, chart in enumerate(pair):
                x_left = 12 + col_idx * 64
                pdf.set_xy(x_left, row_y)
                pdf.set_font(font, "B", 8.2)
                pdf.set_text_color(18, 37, 54)
                pdf.multi_cell(60, 4.0, _safe(chart["name"]), align="C")
                svg_y = max(row_y + 5.5, pdf.get_y())
                pdf.image(BytesIO(chart["svg"].encode()), x=x_left + 1.5, y=svg_y, w=57)
                cap = chart.get("caption")
                if cap:
                    pdf.set_xy(x_left, svg_y + 57.5)
                    pdf.set_font(font, "", 7.2)
                    pdf.set_text_color(90, 82, 68)
                    pdf.multi_cell(60, 3.3, _safe(cap), align="C")
            pdf.set_y(row_y + (71 if any(c.get("caption") for c in pair) else 65))
        pdf.ln(2.5)
    return bytes(pdf.output()), "fpdf2_a5"
