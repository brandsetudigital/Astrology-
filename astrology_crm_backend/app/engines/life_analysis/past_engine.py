"""Past-Period Life Analysis Engine (Mahadasha/Antardasha history & customer-reported events)."""

from datetime import UTC, datetime
from typing import Any
from zoneinfo import ZoneInfo

from app.engines.life_analysis.kundli_extractor import norm_lang, p_label


def run_past_period_engine(
    *,
    vedic_data: dict[str, Any],
    customer_problems: list[dict[str, Any]],
    customer_notes: str | None = None,
    reference_utc: datetime | None = None,
    language: str = "hinglish",
) -> list[dict[str, Any]]:
    """Build non-fabricated historical period interpretations grounded in Vimshottari dates and reported facts."""
    lang = norm_lang(language)
    ref = reference_utc or datetime.now(UTC)
    dasha = vedic_data.get("vimshottari_dasha") or {}
    mahadashas = dasha.get("mahadashas") or []
    chart = vedic_data.get("chart") or {}
    planets = chart.get("planets") or {}
    zone = ZoneInfo(chart.get("iana_timezone") or "UTC")
    ref_iso = ref.astimezone(zone).date().isoformat()
    birth_time_known = bool(chart.get("birth_time_known", True))

    if not birth_time_known:
        return []
    entries: list[dict[str, Any]] = []

    # 1. Past Mahadashas ending before reference date (or containing active history)
    for maha in mahadashas:
        start = datetime.fromisoformat(maha["start_date"])
        end = datetime.fromisoformat(maha["end_date"])
        m_start = start.astimezone(zone).date().isoformat()
        m_end = end.astimezone(zone).date().isoformat()
        lord = str(maha.get("lord", "Unknown"))
        lord_disp = p_label(lord, lang)
        p_info = planets.get(lord) or {}
        house = p_info.get("house") if birth_time_known else None
        rashi = p_info.get("rashi_name")

        if end <= ref:
            if lang == "hi":
                interp = (
                    f"{lord_disp} महादशा ({m_start} से {m_end}) पूर्व जीवन चरण रहा है। "
                    + (f"जन्म कुंडली में {lord_disp} भाव {house} ({rashi}) में स्थित होने से " if house else f"{rashi or ''} राशि स्थिति के अनुसार ")
                    + "इस अवधि में संबंधित भाव व ग्रह के पारंपरिक विषयों (शिक्षा, पारिवारिक पृष्ठभूमि, प्रारंभिक अनुभव) का प्रभाव देखा जाता है।"
                )
                compare = "ज्योतिषी ग्राहक से इस अवधि की मुख्य घटनाओं (शिक्षा/करियर/परिवार) की पुष्टि करें; अलिखित घटनाओं का अनुमान न लगाएं।"
            elif lang == "hinglish":
                interp = (
                    f"{lord_disp} Mahadasha ({m_start} se {m_end}) pichhla jeevan daur tha. "
                    + (f"Kundli mein {lord_disp} House {house} ({rashi}) mein hone se " if house else "")
                    + "parivar aur seekhne se jude paaramparik vishay par baat ki ja sakti hai."
                )
                compare = "Astrologer customer se is period ki actual events verify karein; koi event fabricate na karein."
            else:
                interp = (
                    f"Completed Mahadasha of {lord_disp} ({m_start} to {m_end}). "
                    + (f"Placed in House {house} ({rashi}), " if house else f"Placed in {rashi or 'natal chart'}, ")
                    + "classically associated with formative themes of its house and lordship."
                )
                compare = "Confirm historical milestones directly with the customer during consultation."

            entries.append(
                {
                    "period_type": "past_mahadasha",
                    "lord_or_cycle": f"{lord} Mahadasha",
                    "start_date": m_start,
                    "end_date": m_end,
                    "traditional_interpretation": interp,
                    "customer_reported_event": None,
                    "comparison_notes": compare,
                }
            )
        elif start <= ref < end:
            # Recent past Antardashas inside the active Mahadasha
            past_antars = [
                a for a in (maha.get("antardashas") or [])
                if datetime.fromisoformat(a["end_date"]) <= ref
            ]
            for a in past_antars[-3:]:
                a_lord = str(a.get("lord", "Unknown"))
                a_disp = p_label(a_lord, lang)
                a_start = datetime.fromisoformat(a["start_date"]).astimezone(zone).date().isoformat()
                a_end = datetime.fromisoformat(a["end_date"]).astimezone(zone).date().isoformat()
                ap_info = planets.get(a_lord) or {}
                ah = ap_info.get("house") if birth_time_known else None
                if lang == "hi":
                    a_interp = (
                        f"वर्तमान {lord_disp} महादशा के अंतर्गत पिछली {a_disp} अंतरदशा ({a_start} से {a_end}) सक्रिय रही। "
                        + (f"कुंडली में {a_disp} भाव {ah} में स्थित होकर " if ah else "")
                        + "ने हाल के वर्षों के परिश्रम, निर्णय और बदलावों की पृष्ठभूमि तैयार की।"
                    )
                    a_comp = "हाल की नौकरी, व्यवसाय या पारिवारिक स्थिति से इस अंतरदशा का मिलान परामर्श में किया जाए।"
                elif lang == "hinglish":
                    a_interp = (
                        f"Active {lord_disp} Mahadasha mein pichhli {a_disp} Antardasha ({a_start} se {a_end}) rahi. "
                        + (f"House {ah} mein {a_disp} ki sthiti ne " if ah else "")
                        + "is period ke liye us house ke topics review kiye ja sakte hain."
                    )
                    a_comp = "Customer ke bataye pichhle 1-2 saal ke changes isse compare karein."
                else:
                    a_interp = (
                        f"Recent Antardasha of {lord_disp} / {a_disp} ({a_start} to {a_end}). "
                        + (f"The Antardasha lord occupies house {ah} in the natal chart." if ah else "Review this interval with the customer.")
                    )
                    a_comp = "Compare with customer-confirmed events from this timeframe."
                entries.append(
                    {
                        "period_type": "past_antardasha",
                        "lord_or_cycle": f"{lord} / {a_lord} Antardasha",
                        "start_date": a_start,
                        "end_date": a_end,
                        "traditional_interpretation": a_interp,
                        "customer_reported_event": None,
                        "comparison_notes": a_comp,
                    }
                )

    # 2. Customer-reported historical problem onset facts (kept strictly separated!)
    for prob in customer_problems:
        if prob.get("start_date") or prob.get("description"):
            reported = f"[{prob.get('category')}] {prob.get('title')}: {prob.get('description')}"
            s_date = prob.get("start_date")
            if lang == "hi":
                p_interp = f"ग्राहक द्वारा स्वयं बताई गई पूर्व स्थिति ({s_date or 'तिथि अज्ञात'} से): ज्योतिषीय समीक्षा में इसे संबंधित दशा व गोचर के साथ तुलनात्मक रूप से देखा जाता है।"
            else:
                p_interp = f"Customer-reported factual problem history (reported start: {s_date or 'unspecified'}), cross-referenced neutrally against Dasha timeline."
            entries.append(
                {
                    "period_type": "customer_reported_event",
                    "lord_or_cycle": f"Reported Issue: {prob.get('category', 'general')}",
                    "start_date": s_date,
                    "end_date": ref_iso,
                    "traditional_interpretation": p_interp,
                    "customer_reported_event": reported,
                    "comparison_notes": customer_notes or "Factual intake record from Telecaller/Customer.",
                }
            )

    return entries
