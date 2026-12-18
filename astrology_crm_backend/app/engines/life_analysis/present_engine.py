"""Present Life Analysis Engine (Active Dasha, Gochar, Life Themes, Reported Difficulties)."""

from typing import Any

from app.engines.life_analysis.kundli_extractor import norm_lang, p_label, r_label


def run_present_period_engine(
    *,
    vedic_data: dict[str, Any],
    customer_problems: list[dict[str, Any]],
    yogas: list[dict[str, Any]],
    doshas: list[dict[str, Any]],
    language: str = "hinglish",
) -> dict[str, Any]:
    """Generate structured Present Life Analysis clearly distinguishing facts vs rules."""
    lang = norm_lang(language)
    dasha = vedic_data.get("vimshottari_dasha") or {}
    maha = dasha.get("current_mahadasha") or {}
    antar = dasha.get("current_antardasha") or {}
    prat = dasha.get("current_pratyantardasha") or {}
    gochar = vedic_data.get("gochar") or {}
    gochar_planets = gochar.get("planets") or {}
    chart = vedic_data.get("chart") or {}
    planets = chart.get("planets") or {}

    m_lord = str(maha.get("lord") or "Unknown")
    a_lord = str(antar.get("lord") or "Unknown")
    p_lord = str(prat.get("lord") or "Unknown")

    m_disp = p_label(m_lord, lang)
    a_disp = p_label(a_lord, lang)
    pr_disp = p_label(p_lord, lang)

    m_house = (planets.get(m_lord) or {}).get("house")
    a_house = (planets.get(a_lord) or {}).get("house")

    # Key current transits
    current_transits: list[dict[str, Any]] = []
    for p_name in ("Saturn", "Jupiter", "Rahu", "Ketu", "Sun", "Moon", "Mars", "Mercury", "Venus"):
        gp = gochar_planets.get(p_name)
        if not isinstance(gp, dict):
            continue
        hm = gp.get("house_from_natal_moon")
        hl = gp.get("house_from_natal_lagna")
        tr_r = gp.get("transit_rashi")
        note = (
            f"गोचर {p_label(p_name, 'hi')} {r_label(tr_r, 'hi')} राशि में (चंद्र से भाव {hm}"
            + (f", लग्न से भाव {hl}" if hl else "")
            + ")"
            if lang == "hi"
            else f"Transit {p_name} in {tr_r} (House {hm} from Moon" + (f", House {hl} from Lagna)" if hl else ")")
        )
        current_transits.append(
            {
                "planet": p_name,
                "transit_rashi": tr_r,
                "degree_in_rashi": gp.get("degree_in_rashi"),
                "nakshatra": gp.get("nakshatra"),
                "is_retrograde": gp.get("is_retrograde", False),
                "house_from_natal_moon": hm,
                "house_from_natal_lagna": hl,
                "interpretation": note,
            }
        )

    # Current life themes separated from customer-reported difficulties
    sat_hm = (gochar_planets.get("Saturn") or {}).get("house_from_natal_moon")
    jup_hm = (gochar_planets.get("Jupiter") or {}).get("house_from_natal_moon")
    sade_sati = gochar.get("sade_sati_active", False)

    if lang == "hi":
        career_theme = f"वर्तमान में {m_disp} महादशा व {a_disp} अंतरदशा (प्रत्यंतर: {pr_disp}) सक्रिय है। कार्यक्षेत्र में {f'महादशा स्वामी भाव {m_house} व अंतरदशा स्वामी भाव {a_house}' if m_house and a_house else 'दशा स्वामी'} के अनुसार अनुशासित प्रयास, कौशल उन्नयन और निरंतरता आवश्यक है।"
        business_theme = f"व्यापार एवं व्यावसायिक निर्णय लेते समय {a_disp} अंतरदशा और गोचर गुरु (चंद्र से भाव {jup_hm or '-'}) की स्थिति को ध्यान में रखकर जोखिम नियंत्रण व लिखित योजना अपनाएं।"
        finance_theme = f"आर्थिक प्रबंधन में शनि गोचर (चंद्र से भाव {sat_hm or '-'}) अनावश्यक खर्च पर नियंत्रण, बजट और दीर्घकालीन बचत पर ध्यान केंद्रित करने का संकेत देता है।"
        rel_theme = "रिश्तों और संवाद में धैर्य, स्पष्ट बातचीत और पारस्परिक सम्मान वर्तमान समय को सहज बनाए रखने में सहायक रहते हैं।"
        family_theme = "पारिवारिक विषयों में जिम्मेदारियों का संतुलन और वरिष्ठजनों का मार्गदर्शन महत्वपूर्ण भूमिका निभाता है।"
        if sade_sati:
            career_theme += f" साथ ही शनि की साढ़ेसाती ({gochar.get('sade_sati_phase')}) धैर्य व कठोर परिश्रम की अपेक्षा रखती है।"
        traditional_themes = [career_theme, business_theme, finance_theme, rel_theme, family_theme]
        priorities = [
            f"सक्रिय दशा: {m_disp} ({str(maha.get('start_date', ''))[:10]} – {str(maha.get('end_date', ''))[:10]}) / {a_disp} ({str(antar.get('start_date', ''))[:10]} – {str(antar.get('end_date', ''))[:10]})।",
            "दैनिक कार्यप्रणाली में समयबद्ध अनुशासन और प्राथमिकताएँ तय करें।",
            "ज्योतिषी द्वारा अनुमोदित सरल आध्यात्मिक/नैतिक अभ्यास अपनाएं।",
        ]
        summary = f"वर्तमान समय में {m_disp} महादशा, {a_disp} अंतरदशा एवं {pr_disp} प्रत्यंतर दशा चल रही है। ग्राहक द्वारा बताए गए {len(customer_problems)} मुख्य विषयों पर दशा व गोचर के आधार पर संतुलित विश्लेषण प्रस्तुत है।"
    elif lang == "hinglish":
        traditional_themes = [
            f"Career: Active {m_disp} Mahadasha / {a_disp} Antardasha ({pr_disp} Pratyantardasha) disciplined execution aur structured skill improvement par focus dikhati hai.",
            f"Business & Finance: Jupiter Gochar (Moon se H{jup_hm or '-'}) aur Saturn Gochar (Moon se H{sat_hm or '-'}) conservative budgeting aur steady expansion ki salah dete hain.",
            "Relationship & Family: Communication mein clarity aur patience current dasha period mein sabse madadgar hai.",
        ]
        priorities = [
            "Current problems par practical 30-90 din ke step-by-step action plan follow karein.",
            "Astrologer ke review aur approval ke baad simple non-fear-based upay shuru karein.",
        ]
        summary = f"Abhi {m_disp} Mahadasha, {a_disp} Antardasha aur {pr_disp} Pratyantardasha active hai."
    else:
        traditional_themes = [
            f"Career Direction: Active {m_disp} Mahadasha / {a_disp} Antardasha emphasizes steady effort and accountability.",
            f"Business & Finance: Jupiter transit (H{jup_hm or '-'} from Moon) and Saturn transit (H{sat_hm or '-'} from Moon) favor prudent planning and risk control.",
            "Relationships & Family: Calm communication and patience support stability during active Antardasha transitions.",
        ]
        priorities = [
            f"Align immediate priorities with active {m_disp}/{a_disp}/{pr_disp} period without expecting overnight outcomes.",
            "Combine structured practical steps with Astrologer-approved observances.",
        ]
        summary = f"Current active Vimshottari period is {m_disp} Mahadasha, {a_disp} Antardasha, and {pr_disp} Pratyantardasha."

    active_yogas = [y["name"] for y in yogas if y.get("present")]
    active_doshas = [d["name"] for d in doshas if d.get("present")]

    return {
        "active_mahadasha": maha,
        "active_antardasha": antar,
        "active_pratyantardasha": prat,
        "current_transits": current_transits,
        "reported_problems": customer_problems,
        "traditional_themes": traditional_themes,
        "life_area_themes": {
            "career": traditional_themes[0],
            "business": traditional_themes[1] if len(traditional_themes) > 1 else traditional_themes[0],
            "finance": finance_theme if lang == "hi" else traditional_themes[1],
            "relationship": rel_theme if lang == "hi" else traditional_themes[-1],
            "family": family_theme if lang == "hi" else traditional_themes[-1],
        },
        "active_yogas": active_yogas,
        "active_doshas": active_doshas,
        "sade_sati_active": sade_sati,
        "sade_sati_phase": gochar.get("sade_sati_phase"),
        "practical_priorities": priorities,
        "summary": summary,
    }
