"""Customer Problem-Wise Multi-System Analysis Engine (Section 8)."""

from typing import Any

from app.core.enums import AstrologySystem
from app.engines.life_analysis.kundli_extractor import (
    kp_cusp_for_house,
    norm_lang,
    p_label,
    r_label,
)

_PROBLEM_DOMAIN_CONFIG: dict[str, dict[str, Any]] = {
    "career": {"houses": [2, 6, 10, 11], "planets": ["Saturn", "Sun", "Mercury", "Jupiter"], "varga": "D10"},
    "job": {"houses": [2, 6, 10, 11], "planets": ["Saturn", "Sun", "Mercury", "Jupiter"], "varga": "D10"},
    "promotion": {"houses": [6, 9, 10, 11], "planets": ["Sun", "Jupiter", "Saturn"], "varga": "D10"},
    "business": {"houses": [2, 7, 10, 11], "planets": ["Mercury", "Jupiter", "Venus"], "varga": "D10"},
    "finance": {"houses": [2, 5, 9, 11], "planets": ["Jupiter", "Venus", "Mercury"], "varga": "D2"},
    "marriage": {"houses": [5, 7], "planets": ["Venus", "Jupiter", "Moon"], "varga": "D9"},
    "relationship": {"houses": [5, 7, 11], "planets": ["Venus", "Moon", "Mercury"], "varga": "D9"},
    "education": {"houses": [4, 5, 9], "planets": ["Mercury", "Jupiter", "Moon"], "varga": "D24"},
    "property": {"houses": [4], "planets": ["Mars", "Saturn", "Venus"], "varga": "D4"},
    "foreign_travel": {"houses": [9, 12], "planets": ["Rahu", "Moon", "Jupiter"], "varga": "D1"},
    "family": {"houses": [2, 4, 9], "planets": ["Moon", "Jupiter", "Sun"], "varga": "D12"},
    "health_concerns": {"houses": [1, 6, 8], "planets": ["Sun", "Moon", "Saturn"], "varga": "D1"},
    "general_life_analysis": {"houses": [1, 5, 9, 10], "planets": ["Sun", "Moon", "Jupiter"], "varga": "D1"},
}


def analyze_customer_problems(
    *,
    customer_problems: list[dict[str, Any]],
    raw_modules: dict[str, dict[str, Any]],
    timing_windows: list[dict[str, Any]],
    language: str = "hinglish",
) -> list[dict[str, Any]]:
    """Analyze every customer-reported problem independently using calculated chart factors."""
    lang = norm_lang(language)
    vedic = (raw_modules.get(AstrologySystem.VEDIC.value) or {}).get("data") or {}
    kp = (raw_modules.get(AstrologySystem.KP.value) or {}).get("data") or {}
    jaimini = (raw_modules.get(AstrologySystem.JAIMINI.value) or {}).get("data") or {}
    lk = (raw_modules.get(AstrologySystem.LAL_KITAB.value) or {}).get("data") or {}
    num = (raw_modules.get(AstrologySystem.NUMEROLOGY.value) or {}).get("data") or {}
    vastu_mod = raw_modules.get(AstrologySystem.VASTU.value) or {}
    milan_mod = raw_modules.get(AstrologySystem.KUNDLI_MILAN.value) or {}

    chart = vedic.get("chart") or {}
    planets = chart.get("planets") or {}
    houses = chart.get("houses") or []
    house_map = {int(h["house_number"]): h for h in houses if isinstance(h, dict) and h.get("house_number")}
    shoda = vedic.get("shodashavarga") or {}
    dasha = vedic.get("vimshottari_dasha") or {}
    cur_maha = (dasha.get("current_mahadasha") or {}).get("lord", "Unknown")
    cur_antar = (dasha.get("current_antardasha") or {}).get("lord", "Unknown")
    gochar = vedic.get("gochar") or {}

    amk = next(
        (c.get("planet") for c in (jaimini.get("chara_karakas") or []) if "Amatyakaraka" in str(c.get("karaka"))),
        None,
    )
    dk = next(
        (c.get("planet") for c in (jaimini.get("chara_karakas") or []) if "Darakaraka" in str(c.get("karaka"))),
        None,
    )

    problems_input = customer_problems or [
        {
            "id": None,
            "category": "general_life_analysis",
            "title": "General Life Direction",
            "description": "Overall consultation review requested.",
            "question": "Overall consultation overview",
            "start_date": None,
        }
    ]

    results: list[dict[str, Any]] = []
    for prob in problems_input:
        cat = str(prob.get("category") or "general_life_analysis").lower()
        cfg = _PROBLEM_DOMAIN_CONFIG.get(cat, _PROBLEM_DOMAIN_CONFIG["general_life_analysis"])

        bhava_factors = []
        for h_num in cfg["houses"]:
            h_info = house_map.get(h_num, {})
            bhava_factors.append(
                {
                    "house": h_num,
                    "rashi": h_info.get("rashi_name"),
                    "lord": h_info.get("rashi_lord"),
                }
            )

        planet_factors = []
        for p_name in cfg["planets"]:
            pi = planets.get(p_name) or {}
            gp = (gochar.get("planets") or {}).get(p_name) or {}
            planet_factors.append(
                {
                    "planet": p_name,
                    "natal_rashi": pi.get("rashi_name"),
                    "natal_house": pi.get("house"),
                    "retrograde": pi.get("is_retrograde", False),
                    "gochar_house_from_moon": gp.get("house_from_natal_moon"),
                }
            )

        varga_code = cfg["varga"]
        varga_data = shoda.get(varga_code) or {}
        extra_factors: dict[str, Any] = {
            "bhavas_evaluated": bhava_factors,
            "planets_evaluated": planet_factors,
            "divisional_chart": {"code": varga_code, "lagna": varga_data.get("ascendant_rashi")},
            "active_dasha": f"{cur_maha} / {cur_antar}",
            "kp_cuspal_sub_lords": {
                str(hn): kp_cusp_for_house(kp.get("cuspal_sub_lords"), hn)
                for hn in cfg["houses"]
                if kp_cusp_for_house(kp.get("cuspal_sub_lords"), hn) is not None
            },
        }
        if cat in ("career", "job", "promotion") and amk:
            extra_factors["jaimini_amatyakaraka"] = amk
        if cat in ("marriage", "relationship"):
            extra_factors["jaimini_darakaraka"] = dk
            extra_factors["upapada_lagna"] = jaimini.get("upapada_lagna")
            extra_factors["kundli_milan_status"] = milan_mod.get("status", "needs_input")
        if cat == "business":
            extra_factors["numerology_dob"] = num.get("dob_numbers")
            extra_factors["lal_kitab_pakka_ghar"] = lk.get("pakka_ghar_summary")
        if cat == "property":
            extra_factors["vastu_status"] = vastu_mod.get("status", "needs_input")

        domain_windows = [w for w in timing_windows if w.get("domain") == cat or (cat == "job" and w.get("domain") == "career")]
        if not domain_windows:
            domain_windows = timing_windows[:2]

        medical_disclaimer: str | None = None
        if cat == "health_concerns":
            medical_disclaimer = (
                "चिकित्सीय चेतावनी: ज्योतिष किसी रोग का निदान, मृत्यु या ठीक होने की भविष्यवाणी नहीं करता। कृपया किसी भी स्वास्थ्य समस्या के लिए योग्य चिकित्सक से परामर्श अवश्य लें।"
                if lang == "hi"
                else "Medical Disclaimer: Astrology does not diagnose illness, predict disease, death, or recovery. Consult a qualified physician for medical care."
            )

        bh_txt = ", ".join(
            f"भाव {b['house']} ({r_label(b['rashi'], lang)})" if lang == "hi" else f"H{b['house']} ({b['rashi']})"
            for b in bhava_factors
        )
        pl_txt = ", ".join(
            f"{p_label(pf['planet'], lang)} (भाव {pf['natal_house'] or '-'})"
            if lang == "hi"
            else f"{pf['planet']} H{pf['natal_house'] or '-'}"
            for pf in planet_factors
        )

        if lang == "hi":
            interp = (
                f"समस्या श्रेणी [{cat}] के लिए {bh_txt}, कारक ग्रह {pl_txt} तथा {varga_code} वर्ग कुंडली "
                f"(लग्न: {r_label(varga_data.get('ascendant_rashi'), 'hi')}) का विश्लेषण किया गया। "
                f"वर्तमान {p_label(cur_maha, 'hi')}/{p_label(cur_antar, 'hi')} दशा व गोचर के अनुसार नियमित प्रयास और सही दिशा में योजना लाभकारी रहेगी।"
            )
            if medical_disclaimer:
                interp = f"{interp} {medical_disclaimer}"
            prac = [
                "ग्राहक द्वारा बताई गई स्थिति के लिए अगले 30–90 दिनों की स्पष्ट कार्ययोजना बनाएं।",
                "दशा परिवर्तन से पहले बड़े वित्तीय या आवेगपूर्ण निर्णय सावधानी से लें।",
            ]
            if cat == "health_concerns":
                prac.insert(0, "तत्काल प्रमाणित डॉक्टर से स्वास्थ्य जांच एवं चिकित्सीय सलाह लें।")
        else:
            interp = (
                f"For problem category [{cat}], evaluated {bh_txt}, key planets {pl_txt}, and {varga_code} chart "
                f"(Lagna: {varga_data.get('ascendant_rashi') or 'Omitted'}) alongside active {cur_maha}/{cur_antar} Dasha."
            )
            if medical_disclaimer:
                interp = f"{interp} {medical_disclaimer}"
            prac = [
                f"Follow a structured 30-to-90 day practical action plan focused on {cat} without expecting guaranteed astrological miracles.",
            ]

        results.append(
            {
                "problem_id": prob.get("id"),
                "problem_category": cat,
                "problem_title": prob.get("title") or cat.replace("_", " ").title(),
                "reported_facts": {
                    "description": prob.get("description"),
                    "question": prob.get("question"),
                    "start_date": prob.get("start_date"),
                },
                "analyzed_factors": extra_factors,
                "traditional_interpretation": interp,
                "opportunity_windows": domain_windows,
                "practical_guidance": prac,
                "medical_disclaimer": medical_disclaimer,
            }
        )

    return results
