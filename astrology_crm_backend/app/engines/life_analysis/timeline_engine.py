"""Traditional Timing Windows Engine extracting supported Dasha + Transit windows per domain."""

from datetime import UTC, datetime
from typing import Any

from app.engines.life_analysis.kundli_extractor import norm_lang, p_label

_DOMAIN_LORDS: dict[str, tuple[str, ...]] = {
    "career": ("Sun", "Saturn", "Mercury", "Jupiter"),
    "business": ("Mercury", "Jupiter", "Venus", "Rahu"),
    "finance": ("Jupiter", "Venus", "Mercury", "Moon"),
    "marriage": ("Venus", "Jupiter", "Moon", "Mars"),
    "education": ("Mercury", "Jupiter", "Moon", "Ketu"),
    "property": ("Mars", "Moon", "Venus", "Saturn"),
}


def build_traditional_timing_windows(
    *,
    vedic_data: dict[str, Any],
    language: str = "hinglish",
    reference_utc: datetime | None = None,
) -> list[dict[str, Any]]:
    """Derive non-deterministic traditional timing windows from actual Antardashas & active Gochar."""
    lang = norm_lang(language)
    now = reference_utc or datetime.now(UTC)
    now_iso = now.date().isoformat()

    dasha = vedic_data.get("vimshottari_dasha") or {}
    gochar = vedic_data.get("gochar") or {}
    jup_hm = ((gochar.get("planets") or {}).get("Jupiter") or {}).get("house_from_natal_moon")
    sat_hm = ((gochar.get("planets") or {}).get("Saturn") or {}).get("house_from_natal_moon")

    upcoming_antars: list[dict[str, str]] = []
    for maha in dasha.get("mahadashas") or []:
        m_lord = str(maha.get("lord", ""))
        for ant in maha.get("antardashas") or []:
            a_end = str(ant.get("end_date", ""))[:10]
            if a_end >= now_iso:
                upcoming_antars.append(
                    {
                        "maha": m_lord,
                        "antar": str(ant.get("lord", "")),
                        "start": str(ant.get("start_date", ""))[:10],
                        "end": a_end,
                    }
                )
        if len(upcoming_antars) >= 10:
            break

    windows: list[dict[str, Any]] = []
    for domain, fav_lords in _DOMAIN_LORDS.items():
        picked = next((u for u in upcoming_antars[:6] if u["antar"] in fav_lords), None)
        if picked is None and upcoming_antars:
            picked = upcoming_antars[0]
        if picked is None:
            continue

        m_disp = p_label(picked["maha"], lang)
        a_disp = p_label(picked["antar"], lang)
        combo = f"{m_disp} Mahadasha / {a_disp} Antardasha"

        if lang == "hi":
            label = f"{domain.title()} पारंपरिक अनुकूल अवधि — {a_disp} अंतरदशा"
            tr_txt = f"गुरु गोचर (चंद्र से भाव {jup_hm or '-'}) एवं शनि गोचर (भाव {sat_hm or '-'})"
            theme = f"{combo} अवधि में {domain} से जुड़े प्रयासों, सीखने और सार्थक पहल के लिए पारंपरिक रूप से अनुकूल अवसर देखे जा सकते हैं।"
            lim = "यह एक पारंपरिक समयावधि संकेत है; किसी निश्चित घटना या तिथि की शत-प्रतिशत पुष्टि नहीं करता।"
        else:
            label = f"{domain.title()} Traditional Window — {a_disp} Antardasha"
            tr_txt = f"Jupiter transit H{jup_hm or '-'} / Saturn transit H{sat_hm or '-'} from natal Moon"
            theme = f"During {combo}, classical rules associate {picked['antar']} with developments in {domain}."
            lim = "Traditional timing indicator only; exact outcome or date is not guaranteed."

        windows.append(
            {
                "domain": domain,
                "window_label": label,
                "start_date": picked["start"],
                "end_date": picked["end"],
                "dasha_combination": combo,
                "transit_support": tr_txt,
                "traditional_theme": theme,
                "limitations": lim,
            }
        )

    return windows
