"""Month-by-month real astronomical Dasha & Gochar chapter generator."""

from datetime import UTC, date, datetime, timedelta
from typing import Any

from app.engines.astronomy import AstroBirthInput, astronomy_engine
from app.engines.life_analysis.kundli_extractor import HI_PLANETS, HI_RASHIS, norm_lang
from app.modules.vedic.engine import compute_gochar, compute_vimshottari_dasha
from app.utils.calendar import add_months_exact as add_months_exact


def _month_window(start: date, offset_months: int) -> tuple[date, date]:
    w_start = add_months_exact(start, offset_months)
    next_start = add_months_exact(start, offset_months + 1)
    w_end = max(w_start, next_start - timedelta(days=1))
    return w_start, w_end


def _planet_disp(name: str, is_hi: bool) -> str:
    return HI_PLANETS.get(name, name) if is_hi else name


def _rashi_disp(name: str, is_hi: bool) -> str:
    return HI_RASHIS.get(name, name) if is_hi else name


def generate_monthly_chapters_data(
    *,
    birth_input: AstroBirthInput,
    start_date: date,
    duration_months: int,
    language: str,
    selected_topics: list[str] | None = None,
) -> list[dict[str, Any]]:
    """Compute distinct month-by-month chapters strictly from real Dasha & Gochar."""
    lang = norm_lang(language)
    is_hi = lang == "hi"
    natal_chart = astronomy_engine.calculate_chart(birth_input)
    moon_lon = natal_chart.planets["Moon"].longitude
    topics_str = ", ".join(selected_topics or ["Career", "Finance", "Marriage", "Wellness"])

    chapters: list[dict[str, Any]] = []
    for idx in range(duration_months):
        m_start, m_end = _month_window(start_date, idx)
        mid_days = max(0, (m_end - m_start).days // 2)
        mid_date = m_start + timedelta(days=mid_days)
        mid_utc = datetime(mid_date.year, mid_date.month, mid_date.day, 12, 0, tzinfo=UTC)
        start_utc = datetime(m_start.year, m_start.month, m_start.day, 6, 0, tzinfo=UTC)
        end_utc = datetime(m_end.year, m_end.month, m_end.day, 18, 0, tzinfo=UTC)

        dasha_mid = compute_vimshottari_dasha(moon_lon, natal_chart.utc_datetime, mid_utc, year_days=birth_input.dasha_year_days)
        maha = (dasha_mid.get("current_mahadasha") or {}).get("lord", "Saturn")
        antar = (dasha_mid.get("current_antardasha") or {}).get("lord", "Moon")
        praty = (dasha_mid.get("current_pratyantardasha") or {}).get("lord", "-")

        gochar_mid = compute_gochar(natal_chart, mid_utc)
        gochar_start = compute_gochar(natal_chart, start_utc)
        gochar_end = compute_gochar(natal_chart, end_utc)

        transits_mid: dict[str, Any] = gochar_mid.get("transits") or {}
        sun_tr = transits_mid.get("Sun") or {}
        jup_tr = transits_mid.get("Jupiter") or {}
        sat_tr = transits_mid.get("Saturn") or {}
        mars_tr = transits_mid.get("Mars") or {}
        ven_tr = transits_mid.get("Venus") or {}
        merc_tr = transits_mid.get("Mercury") or {}

        # Detect planetary sign changes inside this exact month
        sig_dates: list[dict[str, Any]] = []
        tr_start = gochar_start.get("transits") or {}
        tr_end = gochar_end.get("transits") or {}
        for pl in ("Sun", "Mars", "Mercury", "Venus", "Jupiter", "Saturn"):
            r1 = (tr_start.get(pl) or {}).get("rashi_name")
            r2 = (tr_end.get(pl) or {}).get("rashi_name")
            if r1 and r2 and r1 != r2:
                sig_dates.append(
                    {
                        "window": f"{m_start.isoformat()} to {m_end.isoformat()}",
                        "event": f"{pl} Rashi transit shift: {r1} -> {r2}",
                    }
                )
        if not sig_dates:
            sig_dates.append(
                {
                    "window": mid_date.isoformat(),
                    "event": f"Moon & Sun midpoint evaluation under {maha}/{antar}",
                }
            )

        highlights = [
            {
                "planet": pl,
                "rashi": (transits_mid.get(pl) or {}).get("rashi_name", "-"),
                "house_from_moon": (transits_mid.get(pl) or {}).get("house_from_moon"),
                "house_from_lagna": (transits_mid.get(pl) or {}).get("house_from_lagna"),
            }
            for pl in ("Sun", "Moon", "Mars", "Mercury", "Jupiter", "Venus", "Saturn")
        ]

        month_label = f"Month {idx + 1}: {m_start.strftime('%b %Y')}"
        m_hi, a_hi, p_hi = _planet_disp(maha, is_hi), _planet_disp(antar, is_hi), _planet_disp(praty, is_hi)
        jup_r = _rashi_disp(str(jup_tr.get("rashi_name", "-")), is_hi)
        sat_r = _rashi_disp(str(sat_tr.get("rashi_name", "-")), is_hi)
        sun_r = _rashi_disp(str(sun_tr.get("rashi_name", "-")), is_hi)
        ven_r = _rashi_disp(str(ven_tr.get("rashi_name", "-")), is_hi)
        mars_r = _rashi_disp(str(mars_tr.get("rashi_name", "-")), is_hi)
        merc_r = _rashi_disp(str(merc_tr.get("rashi_name", "-")), is_hi)

        if is_hi:
            overview = (
                f"अवधि {m_start.isoformat()} से {m_end.isoformat()} के मध्य {m_hi} महादशा, {a_hi} अंतरदशा एवं {p_hi} प्रत्यंतरदशा सक्रिय रहेगी। "
                f"इस माह गुरु गोचर {jup_r} (चंद्र से भाव {jup_tr.get('house_from_moon', '-')}) तथा शनि गोचर {sat_r} (चंद्र से भाव {sat_tr.get('house_from_moon', '-')}) में संचरण कर रहे हैं।"
            )
            career = (
                f"करियर व कार्यक्षेत्र: सूर्य {sun_r} (भाव {sun_tr.get('house_from_moon', '-')}) एवं मंगल {mars_r} के प्रभाव से इस माह ({m_start.strftime('%B %Y')}) "
                f"अनुशासन और समयबद्ध लक्ष्य पूर्ति प्रमुख रहेंगे। प्रमुख विषय: {topics_str}।"
            )
            finance = (
                f"धन एवं आर्थिक स्थिति: गुरु {jup_r} और बुध {merc_r} (भाव {merc_tr.get('house_from_moon', '-')}) के गोचर के अनुसार "
                f"बजट नियंत्रण, लिखित वित्तीय रिकॉर्ड और अनावश्यक जोखिम से बचाव लाभदायक रहेगा।"
            )
            relationships = (
                f"संबंध एवं विवाह: शुक्र गोचर {ven_r} (चंद्र से भाव {ven_tr.get('house_from_moon', '-')}) संवाद में सौम्यता और स्पष्टता बनाए रखने का संकेत देता है।"
            )
            family = (
                f"पारिवारिक जीवन: शनि {sat_r} व {a_hi} अंतरदशा के अंतर्गत बड़ों के सम्मान और पारिवारिक दायित्वों का संतुलन महत्वपूर्ण रहेगा।"
            )
            wellness = (
                "स्वास्थ्य एवं दिनचर्या: नियमित नींद, हल्का योग/प्राणायाम और तनाव प्रबंधन अपनाएँ; यह मार्गदर्शन चिकित्सा परामर्श का विकल्प नहीं है।"
            )
            remedies = (
                f"मासिक उपाय ({m_hi}/{a_hi}): संबंधित ग्रह के शांत मंत्र जप, शनिवार सेवा या गुरुवार ज्ञान-दान को अपनी क्षमता व श्रद्धा अनुसार अपनाएँ।"
            )
            action_plan = (
                f"{m_start.isoformat()} से {m_end.isoformat()} कार्ययोजना: 1) साप्ताहिक प्राथमिक कार्य तय करें, 2) वित्तीय समीक्षा करें, 3) दशा-संबंधित शांत नियम निभाएँ।"
            )
        else:
            overview = (
                f"For {m_start.isoformat()} to {m_end.isoformat()}, active Vimshottari periods are {maha} Mahadasha, {antar} Antardasha, and {praty} Pratyantardasha. "
                f"Jupiter transits {jup_tr.get('rashi_name', '-')} (House {jup_tr.get('house_from_moon', '-')} from Moon) and Saturn transits {sat_tr.get('rashi_name', '-')} (House {sat_tr.get('house_from_moon', '-')} from Moon)."
            )
            career = (
                f"Career & Business ({m_start.strftime('%b %Y')}): With Sun in {sun_tr.get('rashi_name', '-')} (H{sun_tr.get('house_from_moon', '-')}) and Mars in {mars_tr.get('rashi_name', '-')}, "
                f"steady execution, documentation, and priority alignment around ({topics_str}) are advised."
            )
            finance = (
                f"Finance & Wealth: Mercury in {merc_tr.get('rashi_name', '-')} (H{merc_tr.get('house_from_moon', '-')}) and Jupiter's aspect favor disciplined budgeting and avoiding speculative commitments."
            )
            relationships = (
                f"Relationships: Venus in {ven_tr.get('rashi_name', '-')} (H{ven_tr.get('house_from_moon', '-')}) emphasizes calm communication and patience."
            )
            family = (
                f"Family Life: Under {maha}/{antar} and Saturn in {sat_tr.get('rashi_name', '-')}, prioritize domestic harmony and elders' counsel."
            )
            wellness = (
                "Wellness Reflections: Maintain regular sleep, hydration, and light mindfulness; traditional wellness guidance is non-medical."
            )
            remedies = (
                f"Monthly Traditional Remedy ({maha}/{antar}): Simple peaceful mantra reflection and voluntary charity aligned with {antar}."
            )
            action_plan = (
                f"Action Plan ({m_start.isoformat()}–{m_end.isoformat()}): Review weekly milestones, control discretionary expenses, and track calm habits."
            )

        chapters.append(
            {
                "month_index": idx + 1,
                "month_label": month_label,
                "start_date": m_start,
                "end_date": m_end,
                "active_mahadasha": maha,
                "active_antardasha": antar,
                "transit_highlights": highlights,
                "overview_text": overview,
                "career_text": career,
                "finance_text": finance,
                "relationships_text": relationships,
                "family_text": family,
                "wellness_text": wellness,
                "remedies_text": remedies,
                "action_plan_text": action_plan,
                "significant_dates": sig_dates,
            }
        )
    return chapters
