"""Future Traditional Life Analysis Engine (30d, 3m, 6m, 12m, 2y, 5y, Long-Term Dasha)."""

from datetime import UTC, date, datetime, time, timedelta
from typing import Any
from zoneinfo import ZoneInfo

from app.core.enums import AstrologySystem
from app.engines.astronomy import AstroBirthInput, AyanamsaMode, astronomy_engine
from app.engines.astronomy.schemas import AstronomyChartResult
from app.engines.life_analysis.kundli_extractor import norm_lang, p_label, r_label
from app.modules.vedic.engine import compute_gochar, compute_vimshottari_dasha, scan_transit_events
from app.utils.calendar import add_months_exact

FUTURE_HORIZONS: tuple[tuple[str, int, str, str], ...] = (
    ("next_30_days", 30, "अगले 30 दिन (Next 30 Days)", "Next 30 Days"),
    ("next_3_months", 90, "अगले 3 माह (Next 3 Months)", "Next 3 Months"),
    ("next_6_months", 180, "अगले 6 माह (Next 6 Months)", "Next 6 Months"),
    ("next_1_year", 365, "अगला 1 वर्ष (Next 12 Months)", "Next 12 Months"),
    ("next_2_years", 730, "अगले 2 वर्ष (Next 2 Years)", "Next 2 Years"),
    ("next_5_years", 1826, "अगले 5 वर्ष (Next 5 Years)", "Next 5 Years"),
    ("next_10_years", 3652, "अगले 10 वर्ष", "Next 10 Years"),
)

_CALENDAR_MONTHS = {
    "next_3_months": 3, "next_6_months": 6, "next_1_year": 12,
    "next_2_years": 24, "next_5_years": 60, "next_10_years": 120,
}


def _dasha_snapshot_at(dasha_result: dict[str, Any], target_dt: datetime) -> dict[str, Any]:
    return {
        "mahadasha": (dasha_result.get("current_mahadasha") or {}).get("lord"),
        "mahadasha_end": str((dasha_result.get("current_mahadasha") or {}).get("end_date", ""))[:10],
        "antardasha": (dasha_result.get("current_antardasha") or {}).get("lord"),
        "antardasha_end": str((dasha_result.get("current_antardasha") or {}).get("end_date", ""))[:10],
        "pratyantardasha": (dasha_result.get("current_pratyantardasha") or {}).get("lord"),
        "checked_at_utc": target_dt.date().isoformat(),
    }


def _transit_highlights(gochar: dict[str, Any], lang: str) -> list[dict[str, Any]]:
    planets = gochar.get("planets") or {}
    out: list[dict[str, Any]] = []
    for p_name in ("Jupiter", "Saturn", "Rahu", "Ketu"):
        gp = planets.get(p_name)
        if not isinstance(gp, dict):
            continue
        out.append(
            {
                "planet": p_name,
                "planet_display": p_label(p_name, lang),
                "transit_rashi": gp.get("transit_rashi"),
                "transit_rashi_display": r_label(gp.get("transit_rashi"), lang),
                "house_from_natal_moon": gp.get("house_from_natal_moon"),
                "house_from_natal_lagna": gp.get("house_from_natal_lagna"),
                "is_retrograde": gp.get("is_retrograde", False),
            }
        )
    return out


def run_future_period_engine(
    *,
    birth_input: AstroBirthInput,
    reference_utc: datetime | None = None,
    language: str = "hinglish",
    natal_chart: AstronomyChartResult | None = None,
) -> dict[str, Any]:
    """Compute real Dasha transitions and planetary Gochar for all future horizons without predicting guaranteed outcomes."""
    lang = norm_lang(language)
    now = reference_utc or datetime.now(UTC)

    vedic_input = birth_input.model_copy(
        update={
            "ayanamsa": (
                AyanamsaMode.LAHIRI
                if birth_input.ayanamsa == AyanamsaMode.TROPICAL
                else birth_input.ayanamsa
            )
        }
    )
    natal_chart = natal_chart or astronomy_engine.calculate_chart(vedic_input)
    if not natal_chart.birth_time_known:
        return {"future_analysis": {}, "all_windows": []}
    moon_lon = natal_chart.planets["Moon"].longitude
    now_dasha = compute_vimshottari_dasha(moon_lon, natal_chart.utc_datetime, now, year_days=birth_input.dasha_year_days)
    local_reference = now.astimezone(ZoneInfo(natal_chart.iana_timezone))

    horizons_map: dict[str, list[dict[str, Any]]] = {}
    all_windows: list[dict[str, Any]] = []
    five_year_events = scan_transit_events(natal_chart, now, 1826)

    for h_key, days, label_hi, label_en in FUTURE_HORIZONS:
        months = _CALENDAR_MONTHS.get(h_key)
        target_local = datetime.combine(add_months_exact(local_reference.date(), months), local_reference.timetz()) if months else local_reference + timedelta(days=days)
        target_dt = target_local.astimezone(UTC)
        target_dasha = compute_vimshottari_dasha(moon_lon, natal_chart.utc_datetime, target_dt, year_days=birth_input.dasha_year_days)
        target_gochar = compute_gochar(natal_chart, target_dt)

        d_snap = _dasha_snapshot_at(target_dasha, target_dt)
        tr_highlights = _transit_highlights(target_gochar, lang)

        transitions = [
            {"mahadasha": major["lord"], **period}
            for major in now_dasha["mahadashas"] for period in major["antardashas"]
            if now < datetime.fromisoformat(period["start_date"]) <= target_dt
        ]
        cutoff = target_dt.date().isoformat()
        transit_events = [ev for ev in five_year_events if ev["date"] <= cutoff]
        timing_lords = [d_snap.get("mahadasha"), d_snap.get("antardasha"), d_snap.get("pratyantardasha")]
        lord_placements = {p: natal_chart.planets[p].model_dump(mode="json") for p in timing_lords if p in natal_chart.planets}
        timing_notes = [
            f"{p_label(p, lang)} (जन्म कुंडली भाव {data['house']}, {r_label(data['rashi_name'], lang)})"
            if lang == "hi"
            else f"{p_label(p, lang)} · H{data['house']} · {r_label(data['rashi_name'], lang)}"
            for p, data in lord_placements.items()
        ]
        transit_event_notes = [
            (
                f"{ev['date']}: {p_label(ev['planet'], lang)} का {r_label(ev['to_rashi'], lang)} में राशि परिवर्तन (चंद्र से भाव {ev.get('house_from_moon')})"
                if ev["event_type"] == "rashi_ingress" and lang == "hi"
                else f"{ev['date']}: {ev['planet']} enters {ev.get('to_rashi')} (Moon H{ev.get('house_from_moon')})"
                if ev["event_type"] == "rashi_ingress"
                else f"{ev['date']}: {p_label(ev['planet'], lang)} {'वक्री' if ev['event_type'] == 'station_retrograde' else 'मार्गी'} ({r_label(ev['rashi'], lang)})"
                if lang == "hi"
                else f"{ev['date']}: {ev['planet']} turns {'retrograde' if ev['event_type'] == 'station_retrograde' else 'direct'} in {ev.get('rashi')}"
            )
            for ev in transit_events[:6]
        ]
        sat_t = next((t for t in tr_highlights if t["planet"] == "Saturn"), None)
        jup_t = next((t for t in tr_highlights if t["planet"] == "Jupiter"), None)
        if lang == "hi":
            maha_hi = p_label(d_snap.get("mahadasha"), "hi")
            antar_hi = p_label(d_snap.get("antardasha"), "hi")
            opps = [
                f"{label_hi} ({local_reference.date().isoformat()} से {target_local.date().isoformat()}): {maha_hi} महादशा और {antar_hi} अंतरदशा के अंतर्गत संबंधित भावों का विषय सक्रिय रहता है।",
                *timing_notes,
                *([f"गुरु गोचर: चंद्र से भाव {jup_t['house_from_natal_moon']} ({jup_t['transit_rashi_display']}) और शनि गोचर: चंद्र से भाव {sat_t['house_from_natal_moon']} ({sat_t['transit_rashi_display']})।"] if jup_t and sat_t else []),
                *transit_event_notes[:3],
            ]
            chals = [
                (
                    f"इस अवधि में {len(transitions)} अंतरदशा परिवर्तन और {len(transit_events)} प्रमुख ग्रह-गोचर परिवर्तन पड़ रहे हैं; प्रत्येक संधि के आसपास बड़े वित्तीय या करियर बदलाव सोच-समझकर करें।"
                    if transitions or transit_events
                    else f"{label_hi} के दौरान {maha_hi}/{antar_hi} दशा निरंतर चल रही है — नियमित अनुशासन और स्वास्थ्य का संतुलन बनाए रखें।"
                ),
            ]
            guidance = [
                f"अवधि {local_reference.date().isoformat()} – {target_local.date().isoformat()} में {antar_hi} से जुड़े कर्म-क्षेत्र पर ध्यान दें और दशा/गोचर की प्रमुख तिथियों पर प्रगति की समीक्षा करें।"
            ]
            limitations = "ये पारंपरिक ज्योतिषीय गणनाएँ (विंशोत्तरी व गोचर) हैं; सटीक निर्णय वास्तविक परिस्थितियों के आधार पर लें।"
        elif lang == "hinglish":
            opps = [f"{label_en}: {d_snap.get('mahadasha')}/{d_snap.get('antardasha')} Dasha & active transits", *timing_notes, *transit_event_notes[:3]]
            chals = [f"{len(transitions)} Antardasha change(s) aur {len(transit_events)} Gochar transitions is window mein aa rahe hain; transition dates par patience rakhein."]
            guidance = [f"{d_snap.get('antardasha')} Dasha aur Jupiter/Saturn Gochar ke hisab se apna work aur finance review karein."]
            limitations = "Traditional jyotish sanket matra; koi pakki future guarantee nahi."
        else:
            opps = [f"{label_en} window under {d_snap.get('mahadasha')}/{d_snap.get('antardasha')} Dasha", *timing_notes, *transit_event_notes[:3]]
            chals = [f"{len(transitions)} Dasha transition(s) and {len(transit_events)} major transit shift(s) occur in this window; evaluate decisions calmly around station/ingress dates."]
            guidance = ["Review priorities around the calculated Dasha and planetary ingress dates listed above."]
            limitations = "Traditional transit/Dasha indicators only; not deterministic predictions."

        entry = {
            "horizon_key": h_key,
            "horizon_label": label_hi if lang == "hi" else label_en,
            "start_date": local_reference.date().isoformat(),
            "end_date": target_local.date().isoformat(),
            "applicable_dasha": d_snap,
            "applicable_transits": tr_highlights,
            "transit_events": transit_events,
            "astrology_system": AstrologySystem.VEDIC.value,
            "matched_rules": [],
            "traditional_opportunities": opps,
            "traditional_challenges": chals,
            "practical_guidance": guidance,
            "source_references": ["Brihat Parashara Hora Shastra", "Phaladeepika (Gochar Adhyaya)"],
            "verification_status": "source_linked_calculation",
            "calculation_evidence": {"chart": "D1", "checkpoint_utc": target_dt.isoformat(),
                                     "natal_dasha_lord_placements": lord_placements,
                                     "antardasha_transitions": transitions,
                                     "transit_events": transit_events},
            "limitations": limitations,
        }
        horizons_map[h_key] = [entry]
        all_windows.append(entry)

    # Long-term Mahadasha roadmap (upcoming periods after current)
    long_term_list: list[dict[str, Any]] = []
    for maha in (now_dasha.get("mahadashas") or []):
        m_start = str(maha.get("start_date", ""))[:10]
        m_end = str(maha.get("end_date", ""))[:10]
        if m_end >= now.date().isoformat():
            mlord = p_label(maha.get("lord"), lang)
            long_term_list.append(
                {
                    "horizon_key": "long_term_dasha",
                    "horizon_label": f"{mlord} महादशा" if lang == "hi" else f"{mlord} Mahadasha",
                    "start_date": m_start,
                    "end_date": m_end,
                    "applicable_dasha": {"mahadasha": maha.get("lord"), "duration_years": maha.get("duration_years")},
                    "applicable_transits": [],
                    "astrology_system": AstrologySystem.VEDIC.value,
                    "matched_rules": [{"rule_code": "LONG_TERM_MAHADASHA", "title": f"Vimshottari Mahadasha of {maha.get('lord')}"}],
                    "traditional_opportunities": [
                        f"{mlord} के नैसर्गिक व भावगत शुभ फलों के अनुरूप दीर्घकालिक विकास का अवसर।" if lang == "hi" else f"Long-term thematic evolution under {mlord} Mahadasha."
                    ],
                    "traditional_challenges": [
                        "गोचर व जन्म कुंडली की दशा-संधि में धैर्य और संतुलित निर्णय आवश्यक।" if lang == "hi" else "Manage transition phases (Dasha Sandhi) with patience and planning."
                    ],
                    "practical_guidance": [
                        "प्रत्येक बड़े दशा परिवर्तन पर जीवन लक्ष्यों की समीक्षा करें।" if lang == "hi" else "Reassess career, finance, and health routines at major Mahadasha transitions."
                    ],
                    "source_references": ["Brihat Parashara Hora Shastra"],
                    "limitations": "Long-term classical Mahadasha framework only; non-deterministic.",
                }
            )
        if len(long_term_list) >= 4:
            break

    horizons_map["long_term_dasha"] = long_term_list
    return {
        "future_analysis": horizons_map,
        "all_windows": all_windows + long_term_list,
    }


def build_edition_monthly_forecasts(
    *,
    natal_chart: AstronomyChartResult,
    start_date: date,
    duration_months: int,
    language: str = "hi",
    dasha_year_days: float = 365.25,
) -> list[dict[str, Any]]:
    """Compute distinct month-by-month Gochar + Dasha snapshots for 3-, 6-, or 12-month editions."""
    if not natal_chart.birth_time_known or duration_months not in (3, 6, 12):
        return []
    lang = norm_lang(language)
    zone = ZoneInfo(natal_chart.iana_timezone)
    moon_lon = natal_chart.planets["Moon"].longitude
    start_utc = datetime.combine(start_date, time(12, 0), tzinfo=zone).astimezone(UTC)
    end_date_total = add_months_exact(start_date, duration_months)
    total_days = max(30, (end_date_total - start_date).days)
    all_events = scan_transit_events(natal_chart, start_utc, total_days)

    months_out: list[dict[str, Any]] = []
    for idx in range(duration_months):
        m_start = add_months_exact(start_date, idx)
        m_end = add_months_exact(start_date, idx + 1)
        mid_day = m_start + timedelta(days=max(1, (m_end - m_start).days // 2))
        mid_utc = datetime.combine(mid_day, time(12, 0), tzinfo=zone).astimezone(UTC)
        dasha_snap = compute_vimshottari_dasha(
            moon_lon, natal_chart.utc_datetime, mid_utc,
            year_days=dasha_year_days, include_pratyantardashas=True,
        )
        gochar_snap = compute_gochar(natal_chart, mid_utc)
        md = (dasha_snap.get("current_mahadasha") or {}).get("lord")
        ad = (dasha_snap.get("current_antardasha") or {}).get("lord")
        pd = (dasha_snap.get("current_pratyantardasha") or {}).get("lord")
        highlights = _transit_highlights(gochar_snap, lang)
        month_events = [
            ev for ev in all_events
            if m_start.isoformat() <= ev["date"] < m_end.isoformat()
        ]
        jup = next((h for h in highlights if h["planet"] == "Jupiter"), {})
        sat = next((h for h in highlights if h["planet"] == "Saturn"), {})
        if lang == "hi":
            summary = (
                f"माह {idx + 1} ({m_start.strftime('%d-%m-%Y')} से {m_end.strftime('%d-%m-%Y')}): "
                f"सक्रिय दशा क्रम {p_label(md, 'hi')} / {p_label(ad, 'hi')} / {p_label(pd, 'hi')} है। "
                f"इस माह गुरु गोचर {jup.get('transit_rashi_display', '—')} (चंद्र से भाव {jup.get('house_from_natal_moon', '—')}) "
                f"और शनि गोचर {sat.get('transit_rashi_display', '—')} (चंद्र से भाव {sat.get('house_from_natal_moon', '—')}) में रहेंगे।"
            )
            if month_events:
                ev_txt = "; ".join(
                    f"{ev['date']} को {p_label(ev['planet'], 'hi')} राशि/गति परिवर्तन"
                    for ev in month_events[:3]
                )
                summary += f" विशेष गोचर संधि: {ev_txt}।"
        else:
            summary = (
                f"Month {idx + 1} ({m_start.isoformat()} to {m_end.isoformat()}): "
                f"Active Dasha {p_label(md, lang)} / {p_label(ad, lang)} / {p_label(pd, lang)}. "
                f"Jupiter transits {jup.get('transit_rashi_display', '—')} (Moon H{jup.get('house_from_natal_moon', '—')}) "
                f"and Saturn transits {sat.get('transit_rashi_display', '—')} (Moon H{sat.get('house_from_natal_moon', '—')})."
            )
            if month_events:
                ev_txt = "; ".join(f"{ev['date']} {ev['planet']} ({ev['event_type']})" for ev in month_events[:3])
                summary += f" Key transit shifts: {ev_txt}."
        months_out.append({
            "month_number": idx + 1,
            "start_date": m_start.isoformat(),
            "end_date": m_end.isoformat(),
            "mahadasha": md,
            "antardasha": ad,
            "pratyantardasha": pd,
            "transits": highlights,
            "transit_events": month_events,
            "sade_sati_active": bool(gochar_snap.get("sade_sati_active")),
            "dhaiya_active": bool(gochar_snap.get("dhaiya_active")),
            "summary": summary,
        })
    return months_out
