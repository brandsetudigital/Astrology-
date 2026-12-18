"""Pandit-ji style Human Consultation Synthesis over verified Vedic Kundali, Dasha, Gochar & Remedies."""

from datetime import UTC, datetime, timedelta
from typing import Any
from zoneinfo import ZoneInfo

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from starlette.concurrency import run_in_threadpool

from app.core.enums import BirthTimeAccuracy
from app.core.exceptions import ValidationError
from app.engines.astronomy import AstroBirthInput
from app.engines.life_analysis.future_engine import run_future_period_engine
from app.engines.life_analysis.kundli_extractor import (
    HI_PLANETS,
    HI_RASHIS,
    norm_lang,
    p_label,
    r_label,
)
from app.engines.life_analysis.past_engine import run_past_period_engine
from app.modules.customer_problems.models import CustomerProblem
from app.modules.remedies.service import SEED_REMEDIES
from app.modules.users.models import User
from app.modules.vedic.charts import sample_birth_day
from app.modules.vedic.engine import compute_gochar
from app.modules.vedic.schemas import DirectAstrologyRequest
from app.modules.vedic.service import resolve_birth_input, run_vedic_with_provider

RASHI_PROFILES: dict[str, dict[str, Any]] = {
    "Aries": {
        "lord": "Mars",
        "element": {"hi": "अग्नि तत्व", "hinglish": "Agni Tatva (Fire)", "en": "Fire Element"},
        "hi": "साहसी, ऊर्जावान, स्पष्टवादी और पहल करने वाला स्वभाव। आप किसी काम को ठान लें तो पूरी गति से आगे बढ़ते हैं; बस जल्दबाज़ी और क्रोध पर नियंत्रण रखना सफलता की कुंजी है।",
        "hinglish": "Sahasi, energetic aur seedha bolne wala swabhav. Aap kisi kaam ko thaan lein to tezi se aage badhte hain; bas jaldbaazi aur gusse par control rakhna aapki sabse badi strength banegi.",
        "en": "Courageous, energetic, direct, and action-oriented nature. You move swiftly once committed; channeling impatience into steady patience brings strong progress.",
    },
    "Taurus": {
        "lord": "Venus",
        "element": {"hi": "पृथ्वी तत्व", "hinglish": "Prithvi Tatva (Earth)", "en": "Earth Element"},
        "hi": "धैर्यवान, व्यावहारिक, विश्वसनीय और कला/सुख-सुविधाओं से जुड़ाव रखने वाला स्वभाव। आप स्थिरता और परिवार को महत्व देते हैं; जिद छोड़कर लचीलापन अपनाने से लाभ बढ़ता है।",
        "hinglish": "Dhairya-van, practical aur bharosemand swabhav. Aap parivar, stability aur sukh-suvidhaon ko mahatva dete hain; zidd chhodkar flexible rehne se labh badhta hai.",
        "en": "Patient, grounded, reliable, and appreciative of stability and family comfort. Balancing steadfastness with adaptability opens steady prosperity.",
    },
    "Gemini": {
        "lord": "Mercury",
        "element": {"hi": "वायु तत्व", "hinglish": "Vayu Tatva (Air)", "en": "Air Element"},
        "hi": "बुद्धिमान, संवाद-कुशल, जिज्ञासु और बहुमुखी प्रतिभा वाला स्वभाव। आप नई बातें जल्दी सीखते हैं; एक साथ कई काम शुरू करने के बजाय मुख्य लक्ष्य पर टिके रहना विशेष फल देता है।",
        "hinglish": "Tez dimaag, bolchaal mein nipun aur multi-talented swabhav. Aap nayi cheezein jaldi seekhte hain; ek saath kai kaam ke bajay ek focus rakhna zyada phal deta hai.",
        "en": "Intelligent, communicative, curious, and versatile. You learn rapidly; prioritizing one core goal over scattered multitasking multiplies results.",
    },
    "Cancer": {
        "lord": "Moon",
        "element": {"hi": "जल तत्व", "hinglish": "Jal Tatva (Water)", "en": "Water Element"},
        "hi": "भावुक, संवेदनशील, देखभाल करने वाला और पारिवारिक स्नेह से भरा स्वभाव। आपकी अंतर्दृष्टि गहरी होती है; छोटी बातों को मन से लगाने के बजाय भावनात्मक संतुलन बनाए रखें।",
        "hinglish": "Bhavuk, caring aur parivar se gehra lagav rakhne wala swabhav. Aapki intuition bahut tez hoti hai; chhoti baaton ka tension lene se bachkar man shant rakhein.",
        "en": "Nurturing, intuitive, deeply empathetic, and family-oriented. Protecting emotional boundaries helps turn sensitivity into quiet strength.",
    },
    "Leo": {
        "lord": "Sun",
        "element": {"hi": "अग्नि तत्व", "hinglish": "Agni Tatva (Fire)", "en": "Fire Element"},
        "hi": "नेतृत्व क्षमता, आत्मसम्मान, उदार हृदय और प्रभावशाली व्यक्तित्व। आप ज़िम्मेदारी लेने से नहीं कतराते; विनम्रता के साथ नेतृत्व करने से हर क्षेत्र में मान-सम्मान मिलता है।",
        "hinglish": "Leadership quality, aatmasamman aur bade dil wala swabhav. Aap zimmedari lene se nahi ghabrate; vinamrata rakhne se samaj aur kaam mein pratishtha badhti hai.",
        "en": "Natural leadership, dignity, generosity, and warm authority. Pairing confidence with humility earns lasting respect across work and family.",
    },
    "Virgo": {
        "lord": "Mercury",
        "element": {"hi": "पृथ्वी तत्व", "hinglish": "Prithvi Tatva (Earth)", "en": "Earth Element"},
        "hi": "विश्लेषणात्मक, अनुशासित, सूक्ष्म दृष्टि रखने वाला और सेवा-भावी स्वभाव। आप हर कार्य को सटीकता से करते हैं; अत्यधिक चिंता या खुद की आलोचना से बचना मन को शांत रखता है।",
        "hinglish": "Vishleshak, systematic aur har kaam ko safai se karne wala swabhav. Aap detail par dhyaan dete hain; zyada overthinking ya chinta se bachna zaroori hai.",
        "en": "Analytical, detail-oriented, disciplined, and service-minded. Stepping back from over-analysis keeps mental energy clear and productive.",
    },
    "Libra": {
        "lord": "Venus",
        "element": {"hi": "वायु तत्व", "hinglish": "Vayu Tatva (Air)", "en": "Air Element"},
        "hi": "संतुलन-प्रिय, न्यायसंगत, मधुरभाषी और सौंदर्यबोध से युक्त स्वभाव। आप रिश्तों में सामंजस्य चाहते हैं; निर्णय लेते समय अनावश्यक दुविधा से बचना प्रगति को तेज करता है।",
        "hinglish": "Santulan-priya, madhur bolne wala aur rishton ko jodkar rakhne wala swabhav. Faisle lete waqt confusion chhodkar clear stand lena aage badhata hai.",
        "en": "Diplomatic, fair-minded, harmonious, and relationship-oriented. Decisive follow-through complements your natural grace and fairness.",
    },
    "Scorpio": {
        "lord": "Mars",
        "element": {"hi": "जल तत्व", "hinglish": "Jal Tatva (Water)", "en": "Water Element"},
        "hi": "गंभीर, निडर, गहन शोध प्रवृत्ति और प्रबल इच्छाशक्ति वाला स्वभाव। आप कठिन परिस्थितियों से भी उबर जाते हैं; मन की कड़वाहट छोड़ने और विश्वास रखने से मार्ग खुलते हैं।",
        "hinglish": "Gehri soch, nidar aur strong willpower wala swabhav. Aap mushkil waqt se bhi nikal aate hain; purani baaton ko dil mein rakhne ke bajay aage badhna shubh hai.",
        "en": "Determined, fearless, deeply perceptive, and resilient. Letting go of lingering resentment unlocks powerful inner transformation.",
    },
    "Sagittarius": {
        "lord": "Jupiter",
        "element": {"hi": "अग्नि तत्व", "hinglish": "Agni Tatva (Fire)", "en": "Fire Element"},
        "hi": "आशावादी, ज्ञान-पिपासु, धर्म-कर्म में रुचि रखने वाला और सत्यनिष्ठ स्वभाव। आप बड़े दृष्टिकोण से सोचते हैं; वादों को समय पर पूरा करने की आदत प्रतिष्ठा बढ़ाती है।",
        "hinglish": "Positive soch, gyaan-premi aur sachai par chalne wala swabhav. Aap door ki sochte hain; discipline aur regularity rakhne se bhagya saath deta hai.",
        "en": "Optimistic, philosophical, principled, and truth-seeking. Grounding grand ideas in consistent daily execution fulfills long-term ambitions.",
    },
    "Capricorn": {
        "lord": "Saturn",
        "element": {"hi": "पृथ्वी तत्व", "hinglish": "Prithvi Tatva (Earth)", "en": "Earth Element"},
        "hi": "कर्मठ, महत्वाकांक्षी, धैर्यशील और यथार्थवादी स्वभाव। जीवन में सफलता निरंतर मेहनत के साथ धीरे-धीरे पर स्थायी रूप से आती है; काम के साथ विश्राम को भी समय दें।",
        "hinglish": "Mehanti, zimmedar aur thos irade wala swabhav. Aapko safalta mehnat se dheere-dheere par mazboot milti hai; kaam ke saath health aur rest par bhi dhyaan dein.",
        "en": "Industrious, patient, ambitious, and pragmatic. Success arrives steadily through perseverance; balance responsibility with restorative rest.",
    },
    "Aquarius": {
        "lord": "Saturn",
        "element": {"hi": "वायु तत्व", "hinglish": "Vayu Tatva (Air)", "en": "Air Element"},
        "hi": "स्वतंत्र विचारक, मानवीय दृष्टिकोण, दूरदर्शी और नवीन प्रयोग करने वाला स्वभाव। आप समाज व मित्रों के लिए सोचते हैं; व्यावहारिक योजनाओं पर अमल करना लाभदायक रहता है।",
        "hinglish": "Alag aur aage ki soch rakhne wala, helpful aur independent swabhav. Naye ideas ko practical step-by-step plan mein badalne se bada labh hota hai.",
        "en": "Independent, humanitarian, inventive, and forward-looking. Pairing original thinking with structured execution produces lasting impact.",
    },
    "Pisces": {
        "lord": "Jupiter",
        "element": {"hi": "जल तत्व", "hinglish": "Jal Tatva (Water)", "en": "Water Element"},
        "hi": "दयालु, कल्पनाशील, आध्यात्मिक और विनम्र स्वभाव। आप दूसरों की पीड़ा समझते हैं; स्पष्ट सीमाएँ तय करने और अनुशासित दिनचर्या रखने से मानसिक शांति व प्रगति मिलती है।",
        "hinglish": "Dayalu, spiritual, creative aur vinamra swabhav. Aap dusron ki bhavna samajhte hain; practical boundaries aur subah ka routine aapki taqat badhata hai.",
        "en": "Compassionate, spiritual, imaginative, and gentle. Clear daily structure protects your sensitivity and brings steady clarity.",
    },
}

_CORE_NEEDS: dict[str, dict[str, str]] = {
    "Fire": {
        "hi": "आपको जीवन में स्वतंत्र निर्णय, सम्मान, और ऐसा काम चाहिए जहाँ आपकी ऊर्जा व मेहनत साफ दिखे।",
        "hinglish": "Aapko zindagi mein khud ke faisle lene ki azaadi, izzat aur aisa kaam chahiye jahan aapki mehnat ka seedha result dikhe.",
        "en": "You thrive when you have autonomy, visible purpose, and respect for your initiative.",
    },
    "Earth": {
        "hi": "आपको जीवन में आर्थिक सुरक्षा, भरोसेमंद परिवार, और एक स्थिर टिकाऊ करियर की चाह सबसे अधिक रहती है।",
        "hinglish": "Aapko jeevan mein paison ki suraksha, bharosemand rishte aur ek stable career ki sabse zyada zaroorat hoti hai.",
        "en": "You thrive on tangible stability, financial security, and trustworthy long-term relationships.",
    },
    "Air": {
        "hi": "आपको जीवन में दिमागी स्पष्टता, अच्छे लोगों से बातचीत, सीखने के अवसर और उलझनों से दूर एक शांत लक्ष्य चाहिए।",
        "hinglish": "Aapko jeevan mein dimaag ki shanti, achhi baat-cheet, nayi cheezein seekhna aur ek clear direction chahiye (ek saath 10 tension nahi).",
        "en": "You thrive on mental clarity, meaningful dialogue, continuous learning, and focused priorities.",
    },
    "Water": {
        "hi": "आपको जीवन में भावनात्मक अपनापन, सच्चे रिश्ते, मानसिक सुकून और घर-परिवार का भरोसेमंद साथ सबसे जरूरी लगता है।",
        "hinglish": "Aapko jeevan mein sachcha pyar, emotional bharosa, ghar ka sukoon aur dimaagi shanti sabse zyada chahiye.",
        "en": "You thrive on emotional trust, sincere bonds, peaceful home surroundings, and creative purpose.",
    },
}

_PLANET_PLAIN: dict[str, dict[str, dict[str, str]]] = {
    "Sun": {
        "hi": {"energy": "आत्मविश्वास, सरकारी/प्रशासनिक कार्य व मान-सम्मान", "advice": "अहंकार छोड़कर बड़ों का सम्मान करें और सुबह नियम से उठें।"},
        "hinglish": {"energy": "Aatmvishwas, leadership, izzat aur pita/senior support", "advice": "Ego se bachein, subah jaldi uthein aur elders ka samman karein."},
        "en": {"energy": "Confidence, authority, recognition, and clarity of purpose", "advice": "Pair leadership with humility and a disciplined morning routine."},
    },
    "Moon": {
        "hi": {"energy": "मन, भावनाएं, घर-परिवार और सोच-विचार की गहराई", "advice": "ओवरथिंकिंग व मूड बदलाव से बचने के लिए नींद और पानी पर्याप्त लें।"},
        "hinglish": {"energy": "Man ki sthiti, emotions, ghar-parivar aur zyada soch-vichar", "advice": "Overthinking kam karne ke liye neend poori lein aur dil ki baat bharosemand logon se share karein."},
        "en": {"energy": "Emotional depth, family sensitivity, and inner reflection", "advice": "Maintain steady sleep and calm habits to prevent overthinking."},
    },
    "Mars": {
        "hi": {"energy": "तेज ऊर्जा, हिम्मत, नौकरी/व्यापार में एक्शन और भूमि-संपत्ति", "advice": "गुस्से में बड़ा फैसला न लें; ऊर्जा को फिटनेस और लक्ष्य में लगाएं।"},
        "hinglish": {"energy": "Tez energy, himmat, kaam mein action aur rukawaton se ladne ki taqat", "advice": "Gusse ya jaldbaazi mein faisla na lein; energy ko kaam aur exercise mein lagayein."},
        "en": {"energy": "Action, courage, competitive drive, and career momentum", "advice": "Avoid impulsive anger; channel drive into structured goals and fitness."},
    },
    "Mercury": {
        "hi": {"energy": "बुद्धि, व्यापार, बातचीत, लिखा-पढ़ी, करियर स्किल्स व समझदारी", "advice": "पैसों व कागजात का हिसाब साफ रखें; एक समय में एक ही काम पक्का करें।"},
        "hinglish": {"energy": "Dimaag, business, communication, naye skills aur calculation", "advice": "Paison aur paperwork mein safai rakhein; ek saath kai cheezon ke bajay ek par focus karein."},
        "en": {"energy": "Intellect, business, communication, learning, and smart planning", "advice": "Keep agreements documented and avoid scattered attention."},
    },
    "Jupiter": {
        "hi": {"energy": "ज्ञान, सही सलाह, भाग्य का साथ, पढ़ाई, विवाह व बच्चों से जुड़ा सुख", "advice": "बड़ों/गुरु की सलाह मानें और किसी का बुरा न सोचते हुए ईमानदारी से आगे बढ़ें।"},
        "hinglish": {"energy": "Gyaan, achhi salah, padhai, shaadi-parivar aur bhagya ka dheema par pakka saath", "advice": "Imandari aur sahi mentor/bado ki salah se kaam karein."},
        "en": {"energy": "Wisdom, mentorship, growth, ethics, and supportive life expansion", "advice": "Invest in learning, sound advice, and ethical long-term decisions."},
    },
    "Venus": {
        "hi": {"energy": "प्यार, विवाह, घर की सुख-सुविधा, कला, कपड़ा/लग्ज़री व आर्थिक प्रवाह", "advice": "दिखावे व अनावश्यक खर्च पर काबू रखें; रिश्तों में सम्मान व साफ बात रखें।"},
        "hinglish": {"energy": "Pyaar, shaadi, aaram, lifestyle, creative kaam aur kharch", "advice": "Shauk ya dikhawe par zyada kharch na karein; rishton mein clarity aur respect rakhein."},
        "en": {"energy": "Relationships, marriage harmony, comfort, creativity, and spending", "advice": "Balance lifestyle spending with savings and honest relationship dialogue."},
    },
    "Saturn": {
        "hi": {"energy": "मेहनत, धैर्य, जिम्मेदारी, नौकरी में मजबूती व देरी के बाद पक्का फल", "advice": "आलस्य व शॉर्टकट छोड़ें — शनि मेहनत करने वाले को देर से पर बड़ा देते हैं।"},
        "hinglish": {"energy": "Mehnat, patience, zimmedari aur dheere-dheere par mazboot safalta", "advice": "Shortcut na dhoondhein; mehnat aur waqt ki pabandi rakhne se bada sthayi fal milta hai."},
        "en": {"energy": "Hard work, patience, responsibility, and durable long-term foundations", "advice": "Avoid shortcuts; steady discipline turns delays into lasting strength."},
    },
    "Rahu": {
        "hi": {"energy": "नए प्रयोग, बड़ा लक्ष्य, विदेश/टेक्नोलॉजी व अचानक बदलाव", "advice": "रातों-रात अमीर बनने वाले जोखिम या गलत संगति से दूर रहें।"},
        "hinglish": {"energy": "Naye changes, technology/videsh, bade sapne aur thodi uljhan", "advice": "Jaldi fayde wale risky shortcuts aur galat sangati se door rahein."},
        "en": {"energy": "Unconventional shifts, ambition, technology, and sudden turns", "advice": "Avoid get-rich-quick risks and verify facts before big pivots."},
    },
    "Ketu": {
        "hi": {"energy": "आध्यात्मिक झुकाव, अंदरूनी समझ, काम में बारीकी व पुराना बोझ छोड़ना", "advice": "बेवजह शक या अकेलापन न पालें; ध्यान/प्रार्थना व स्पष्ट बातचीत रखें।"},
        "hinglish": {"energy": "Andaruni shanti ki khoj, research aur purani baaton se alag hona", "advice": "Khud ko akela na karein; bharosemand parivar ya doston se jude rahein."},
        "en": {"energy": "Detachment, introspection, research depth, and letting go of past weight", "advice": "Stay grounded in daily duties and keep open communication with loved ones."},
    },
}


def _fmt_panchang_field(val: Any) -> str:
    if isinstance(val, dict):
        name = str(val.get("name") or "")
        paksha = str(val.get("paksha") or "")
        return f"{name} ({paksha})".strip() if paksha else (name or "-")
    return str(val) if val else "-"


def _match_remedies(
    *,
    doshas: list[dict[str, Any]],
    m_lord: str,
    a_lord: str,
    rashi_lord: str,
    sade_sati: bool,
    lang: str,
) -> list[dict[str, Any]]:
    active_dosha_names = {str(d.get("name", "")).lower() for d in doshas if d.get("present")}
    scored: list[tuple[int, dict[str, Any], str]] = []

    for rem in SEED_REMEDIES:
        score = 10
        reason_hi = "दैनिक मन की शांति और काम में स्थिरता के लिए सरल उपाय।"
        reason_hinglish = "Rozana man shant rakhne aur kaam mein rukawat kam karne ke liye aasaan upay."
        reason_en = "Simple everyday practice for calm focus and planetary balance."
        planet = str(rem.get("related_planet", ""))
        dosha_target = str((rem.get("rule") or {}).get("dosha_name", "")).lower()

        if dosha_target and any(dosha_target in ad or ad in dosha_target for ad in active_dosha_names):
            score += 90
            reason_hi = f"कुंडली में '{dosha_target.title()}' का प्रभाव दिखने के कारण विशेष उपयोगी।"
            reason_hinglish = f"Kundli mein '{dosha_target.title()}' dikhne ki wajah se sabse zaroori upay."
            reason_en = f"Recommended specifically for the '{dosha_target.title()}' chart indicator."
        elif sade_sati and planet == "Saturn":
            score += 85
            reason_hi = "शनि के वर्तमान प्रभाव में काम की रुकावटें और तनाव कम करने के लिए।"
            reason_hinglish = "Abhi Shani ke prabhav mein patience aur kaam ki stability banaye rakhne ke liye."
            reason_en = "Helpful during active Saturn transit / Sade Sati for patience and stability."
        elif m_lord in planet:
            score += 65
            reason_hi = f"आपकी अभी चल रही मुख्य दशा ({HI_PLANETS.get(m_lord, m_lord)}) को अनुकूल बनाने के लिए।"
            reason_hinglish = f"Abhi aapka lamba daur {m_lord} ka chal raha hai — isse kaam aur kismat mein sahyog badhta hai."
            reason_en = f"Aligned with your ongoing {m_lord} major life phase."
        elif a_lord in planet:
            score += 55
            reason_hi = f"अभी चल रहे उप-दौर ({HI_PLANETS.get(a_lord, a_lord)}) में मानसिक सुकून के लिए।"
            reason_hinglish = f"Abhi chhote daur mein {a_lord} ka asar hai — man shant rakhne ke liye upyogi."
            reason_en = f"Supports calm balance during your current {a_lord} sub-phase."
        elif rashi_lord in planet:
            score += 30

        loc = rem.get("hi") if lang == "hi" else None
        reason = reason_hi if lang == "hi" else (reason_hinglish if lang == "hinglish" else reason_en)
        scored.append(
            (
                score,
                {
                    "remedy_code": rem["remedy_code"],
                    "remedy_name": (loc or {}).get("remedy_name") or rem["remedy_name"],
                    "related_planet": p_label(planet.split("/")[0], lang) if "/" not in planet else planet,
                    "why_suggested": reason,
                    "mantra_text": rem.get("mantra_text", ""),
                    "repetition_count": rem.get("repetition_count", ""),
                    "day_and_time": (loc or {}).get("day_and_time") or rem.get("day_and_time", ""),
                    "duration": (loc or {}).get("duration") or rem.get("duration", ""),
                    "instructions": (loc or {}).get("instructions") or rem.get("instructions", ""),
                    "precautions": (loc or {}).get("precautions") or rem.get("precautions", ""),
                    "estimated_cost": rem.get("estimated_cost", "Free / Optional"),
                },
                str(rem["remedy_code"]),
            )
        )

    scored.sort(key=lambda x: (-x[0], x[2]))
    return [item[1] for item in scored[:4]]


def _build_chart_highlights(planets: dict[str, Any], lang: str) -> list[str]:
    """Generate plain, relatable insights directly from planetary placements without heavy jargon."""
    notes: list[str] = []
    if not isinstance(planets, dict) or not planets:
        return notes

    by_house: dict[int, list[str]] = {}
    for pname, pinfo in planets.items():
        if isinstance(pinfo, dict) and pinfo.get("house"):
            by_house.setdefault(int(pinfo["house"]), []).append(pname)

    moon_h = (planets.get("Moon") or {}).get("house")
    sat_h = (planets.get("Saturn") or {}).get("house")
    mars_h = (planets.get("Mars") or {}).get("house")
    ven_h = (planets.get("Venus") or {}).get("house")
    jup_h = (planets.get("Jupiter") or {}).get("house")

    if moon_h in (6, 8, 12):
        notes.append(
            "आप बाहर से शांत और मजबूत दिखते हैं, लेकिन अंदर ही अंदर बातें गहराई से सोचते रहते हैं — कई बार बिना बात की चिंता या ओवरथिंकिंग से मन भारी हो सकता है।"
            if lang == "hi"
            else "Aap bahar se strong aur calm dikhte hain, par andar hi andar baaton ko gehrai se sochte rehte hain — kabhi-kabhi zyada sochne (overthinking) se man bhari ho sakta hai."
            if lang == "hinglish"
            else "You appear calm on the outside, yet process thoughts deeply inside — guarding against late-night overthinking protects your peace of mind."
        )
    if mars_h in (1, 10, 11) or sat_h in (4, 10):
        notes.append(
            "करियर के मामले में आप किसी के सहारे नहीं, बल्कि अपनी खुद की मेहनत से नाम और जिम्मेदारी बनाना पसंद करते हैं — सफलता भले धीरे मिले, पर टिकाऊ मिलती है।"
            if lang == "hi"
            else "Kaam aur career ke mamle mein aap apni mehnat se khud ki pehchan banate hain — ho sakta hai result thoda dheere aaye, par jo milta hai woh pakka aur lamba tikta hai."
            if lang == "hinglish"
            else "Professionally, you prefer earning respect through your own effort rather than favors — growth may be gradual, yet becomes solid and durable."
        )
    if sat_h == 4:
        notes.append(
            "परिवार और घर की जिम्मेदारियां आप पर जल्दी आ सकती हैं; घर-मकान या आराम की चीजें लगातार मेहनत और सब्र के बाद बनती हैं।"
            if lang == "hi"
            else "Ghar aur parivar ki zimmedariyan aapko jaldi samajh aati hain — apna ghar, gaadi ya sukoon bhari zindagi thode sabr aur mehnat ke baad pakki banti hai."
            if lang == "hinglish"
            else "Family duty often comes early in life — building home comfort and property rewards steady patience rather than haste."
        )
    if ven_h in (5, 7, 12):
        notes.append(
            "प्यार और रिश्तों में आप दिल से जुड़ते हैं, पर किसी पर पूरा भरोसा करने से पहले सामने वाले का व्यवहार और ईमानदारी परखना आपके लिए बहुत जरूरी रहता है।"
            if lang == "hi"
            else "Pyaar aur shaadi ke mamle mein aap dil se judte hain, par kisi par bharosa karne se pehle saamne wale ki sachai aur samajhdari dekhna zaroori rehta hai."
            if lang == "hinglish"
            else "In love and partnerships, sincerity matters deeply — take time to build clear mutual trust before serious commitments."
        )
    if jup_h in (1, 5, 9, 12):
        notes.append(
            "सही ज्ञान, अच्छी सलाह या किसी अनुभवी व्यक्ति (मेंटोर) के साथ जुड़कर या ऑनलाइन/दूर शहर से जुड़े काम में आपको अच्छा फायदा मिल सकता है।"
            if lang == "hi"
            else "Achhi padhai, skill seekhne ya kisi bharosemand senior/mentor ki salah se aur bahar/online kaam mein aapko achhe mauke mil sakte hain."
            if lang == "hinglish"
            else "Continuous learning, trusted mentorship, or remote/distant work opportunities naturally open doors for you."
        )

    for h_num, occ in sorted(by_house.items()):
        if len(occ) >= 3:
            notes.append(
                "आपकी कुंडली में कई ग्रह एक साथ जुड़े होने से आपकी आमदनी के साथ-साथ लाइफस्टाइल या अनचाहे खर्च भी बढ़ सकते हैं — इसलिए बचत का नियम बनाना बेहद लाभकारी रहेगा।"
                if lang == "hi"
                else "Aapki kundli mein kai grahon ka ek saath asar dikhata hai ki kamai ya ideas to achhe rehte hain, par shauk ya achanak kharch bhi badh sakte hain — isliye budget aur savings rule banana zaroori hai."
                if lang == "hinglish"
                else "A strong planetary cluster emphasizes lifestyle dreams alongside unexpected expenses — keeping clear savings rules brings real peace."
            )
            break
    return notes[:5]


def _build_plain_life_cards(
    *,
    m_lord: str,
    a_lord: str,
    sat_hm: int | None,
    jup_hm: int | None,
    sade_sati: bool,
    lang: str,
) -> list[dict[str, str]]:
    """Build ordinary-human-readable Present Situation cards for Career, Money, Love, Family & Health."""
    mp = (_PLANET_PLAIN.get(m_lord) or _PLANET_PLAIN["Saturn"]).get(lang, {})
    ap = (_PLANET_PLAIN.get(a_lord) or _PLANET_PLAIN["Moon"]).get(lang, {})

    slow_sat = m_lord == "Saturn" or a_lord == "Saturn" or sade_sati or (sat_hm in (1, 4, 8, 12))
    emo_moon = a_lord in ("Moon", "Rahu", "Ketu")

    if lang == "hi":
        return [
            {
                "area": "💼 काम और करियर (Career & Work)",
                "text": (
                    f"अभी जीवन का मुख्य दौर {mp.get('energy', 'मेहनत व करियर')} से जुड़ा है। "
                    + ("काम का दबाव और मेहनत ज्यादा लग सकती है, पर यही समय आपके करियर की मजबूत नींव रख रहा है। बिना सोचे-समझे नौकरी या काम न बदलें।" if slow_sat else "नए कौशल सीखने और अपनी पहचान बनाने के लिए यह अच्छा सक्रिय समय है — अनुशासन से आगे बढ़ें।")
                ),
            },
            {
                "area": "💰 पैसा और बचत (Money & Expenses)",
                "text": (
                    f"धन के मामले में अभी {ap.get('energy', 'योजनाबद्ध खर्च')} का असर है। "
                    "बड़े जोखिम या बिना जांचे निवेश से बचें, अनावश्यक खर्च रोकें और कम से कम 3–6 महीने का इमरजेंसी फंड अलग बचाकर रखें।"
                ),
            },
            {
                "area": "❤️ प्यार, शादी और रिश्ते (Love & Marriage)",
                "text": (
                    "रिश्तों में अभी आकर्षण और उम्मीदें दोनों रह सकती हैं। "
                    + ("मन की उलझन के कारण छोटी बात पर गलतफहमी या दूरी न बढ़ने दें — साफ और शांत बात करना सबसे बेहतर रहेगा।" if emo_moon else "किसी भी बड़े फैसले या वादे से पहले व्यवहार और पारिवारिक तालमेल को शांत मन से समझें।")
                ),
            },
            {
                "area": "🏠 घर, परिवार और मानसिक शांति (Peace & Health)",
                "text": (
                    ("दिमाग में एक साथ कई चिंताएं चलने से नींद या बेचैनी हो सकती है। " if emo_moon else "काम के साथ परिवार को समय देना संतुलन बनाए रखेगा। ")
                    + f"{ap.get('advice', '')}"
                ),
            },
        ]
    if lang == "hinglish":
        return [
            {
                "area": "💼 Kaam aur Career (Aapka Profession)",
                "text": (
                    f"Abhi aapki zindagi ka main daur {mp.get('energy', 'mehnat')} dikha raha hai. "
                    + ("Aisa lag sakta hai ki mehnat zyada aur result thoda ruk kar aa raha hai — ghabrayein nahi, yeh aapki neev pakki karne ka samay hai. Bina back-up ke job ya kaam change na karein." if slow_sat else "Naye skills aur logon se judne ka achha waqt hai — step-by-step mehnat se progress hogi.")
                ),
            },
            {
                "area": "💰 Paisa aur Kharch (Finance)",
                "text": (
                    f"Abhi {ap.get('energy', 'soch-samajhkar chalne')} ka asar hai. "
                    "Bade risk, udhaar ya dikhawe ke kharch se door rahein aur har mahine thodi fixed bachat zaroor karein."
                ),
            },
            {
                "area": "❤️ Pyaar, Shaadi aur Rishte (Love & Marriage)",
                "text": (
                    ("Abhi man thoda bhavuk ya confused reh sakta hai, isliye chhoti baat par shaq ya narazgi na badhne dein. " if emo_moon else "Rishton mein samajhdari aur sabr ka samay hai. ")
                    + "Kisi bhi serious commitment se pehle khulkar aur shanti se baat karein."
                ),
            },
            {
                "area": "🏠 Ghar, Parivar aur Manasik Shanti",
                "text": (
                    ("Raat ko overthinking ya neend ki kami se bachne ke liye routine fix rakhein aur bharosemand insaan se dil ki baat karein. " if emo_moon else "Gharwalon ke saath shant samvad aur health routine aapko strong rakhega. ")
                    + f"{ap.get('advice', '')}"
                ),
            },
        ]
    return [
        {
            "area": "💼 Work & Career",
            "text": (
                f"Your major cycle emphasizes {mp.get('energy', 'steady effort')}. "
                + ("Progress can feel slower than expected right now, yet consistent skill-building lays a lasting foundation. Avoid impulsive job switches." if slow_sat else "Focused effort and skill upgrades bring steady professional recognition.")
            ),
        },
        {
            "area": "💰 Money & Financial Stability",
            "text": "Control lifestyle impulses, avoid unverified financial bets, and keep a dedicated emergency savings buffer.",
        },
        {
            "area": "❤️ Love, Marriage & Relationships",
            "text": "Keep expectations transparent and prioritize respectful, calm communication over assumptions before major commitments.",
        },
        {
            "area": "🏠 Home, Health & Peace of Mind",
            "text": f"Protect regular sleep, light daily movement, and calm routines. {ap.get('advice', '')}",
        },
    ]


def _build_plain_past_chapters(past_items: list[dict[str, Any]], lang: str) -> list[dict[str, Any]]:
    """Expose calculated Dasha dates without inferring personal history."""
    note = (
        "जन्म के समय चंद्रमा के नक्षत्र पर आधारित दशा अवधि। इससे किसी वास्तविक घटना की पुष्टि नहीं होती।"
        if lang == "hi" else "Dasha window calculated from the Moon's birth nakshatra. These dates cannot verify a life event."
    )
    return [
        {
            "title": item.get("lord_or_cycle"),
            "lord_or_cycle": item.get("lord_or_cycle"),
            "start_date": str(item.get("start_date") or "")[:10],
            "end_date": str(item.get("end_date") or "")[:10],
            "traditional_interpretation": note,
        }
        for item in past_items
        if item.get("start_date") or item.get("end_date")
    ]


def _build_plain_future_horizons(
    horizons: list[dict[str, Any]],
    *,
    cur_maha: str,
    cur_antar: str,
    cur_antar_end: str,
    lang: str,
) -> list[dict[str, Any]]:
    """Make each future horizon crystal-clear and distinct for an everyday reader."""
    out: list[dict[str, Any]] = []
    for idx, h in enumerate(horizons[:4]):
        da = h.get("applicable_dasha") or {}
        next_m = str(da.get("mahadasha") or cur_maha)
        next_a = str(da.get("antardasha") or cur_antar)
        shifted = next_a != cur_antar or next_m != cur_maha
        np = (_PLANET_PLAIN.get(next_a) or _PLANET_PLAIN["Saturn"]).get(lang, {})

        if lang == "hi":
            if idx == 0:
                opp = f"अगले 30 दिन: वर्तमान काम को व्यवस्थित रखें। {np.get('advice', '')}"
                chal = "जल्दबाज़ी में कोई आर्थिक या रिश्ते का बड़ा निर्णय न लें।"
            elif shifted:
                opp = f"{cur_antar_end} के बाद समय में स्पष्ट बदलाव दिखेगा — नया चरण {np.get('energy', 'सक्रिय प्रगति')} लेकर आ सकता है।"
                chal = "नए बदलाव के साथ अपने दैनिक नियम और धैर्य बनाए रखें।"
            else:
                opp = f"इस अवधि में निरंतर प्रयास से {np.get('energy', 'स्थिरता')} में सुधार होने की संभावना है।"
                chal = "फिजूलखर्ची और अनावश्यक तनाव से दूर रहें।"
        elif lang == "hinglish":
            if idx == 0:
                opp = f"Abhi ke 30 dinon mein shanti se apne kaam aur paise ka plan banayein. {np.get('advice', '')}"
                chal = "Gusse ya tension mein job, paisa ya rishte ka koi achanak faisla na lein."
            elif shifted and idx == 1:
                opp = f"Badi Khabar: {cur_antar_end} ke baad daur badlega — pichhli uljhan kam hogi aur {np.get('energy', 'kaam mein nayi tezi')} shuru hogi!"
                chal = "Shuruati badlav ke daur mein jaldbaazi avoid karein aur plan par tike rahein."
            elif shifted:
                opp = f"Is daur mein {np.get('energy', 'kaam aur parivar')} mein naye mauke aur madad milne ke sanket hain."
                chal = "Apni mehnat aur bachat par regular control rakhein."
            else:
                opp = f"Lagatar mehnat se kaam, skill aur bharose mein mazbooti aayegi ({np.get('energy', 'progress')})."
                chal = "Overthinking aur bina soche kharch se bachein."
        else:
            opp = (
                f"After {cur_antar_end}, the sub-phase shifts into {next_a}, bringing {np.get('energy', 'renewed momentum')}."
                if shifted
                else f"Consistent effort steadily strengthens {np.get('energy', 'work and stability')}."
            )
            chal = np.get("advice", "Avoid rushed financial or personal switches.")

        out.append(
            {
                **h,
                "plain_summary": opp,
                "plain_caution": chal,
                "traditional_opportunities": [opp],
                "traditional_challenges": [chal],
            }
        )
    return out


_MOON_TRANSIT_TOPICS = (
    ("अपनी दिनचर्या और ऊर्जा", "your routine and energy"),
    ("पैसा और पारिवारिक जिम्मेदारियाँ", "money and family responsibilities"),
    ("बातचीत और नए कौशल", "communication and new skills"),
    ("घर और निजी समय", "home and personal time"),
    ("सीखना और रचनात्मक काम", "learning and creative work"),
    ("काम का बोझ और रोज़ की आदतें", "workload and daily habits"),
    ("रिश्ते और साझेदारी", "relationships and partnerships"),
    ("बदलाव और साझा जिम्मेदारियाँ", "change and shared responsibilities"),
    ("पढ़ाई और मार्गदर्शन", "study and guidance"),
    ("करियर और काम की प्राथमिकताएँ", "career and work priorities"),
    ("मित्रों का सहयोग और लक्ष्य", "support from friends and long-term goals"),
    ("आराम और समय का उपयोग", "rest and how you spend your time"),
)


def _date_only_reading(
    birth: AstroBirthInput, name: str, place: str, lang: str, when: datetime,
) -> dict[str, Any]:
    """Compare signals across the birth day and use only a stable Moon sign for natal transits."""
    zone = ZoneInfo(birth.iana_timezone)
    samples = sample_birth_day(birth)
    moon_signs = list(dict.fromkeys(chart.planets["Moon"].rashi_name for chart in samples))
    sun_signs = list(dict.fromkeys(chart.planets["Sun"].rashi_name for chart in samples))
    moon_label = " / ".join(r_label(sign, lang) for sign in moon_signs)
    sun_label = " / ".join(r_label(sign, lang) for sign in sun_signs)
    moon_stable = len(moon_signs) == 1
    is_hi = lang == "hi"
    unknown = "जन्म समय के बिना उपलब्ध नहीं" if is_hi else "Requires birth time"
    note = (
        "जन्म समय उपलब्ध नहीं है। यह जन्म तारीख पर आधारित आंशिक कुंडली है। लग्न, भाव, नक्षत्र, दशा और सटीक अंश के लिए जन्म समय चाहिए।"
        if is_hi else "Birth time is unknown. This is a date-based reading. Ascendant, birth houses, nakshatra, dasha and exact natal degrees require birth time."
    )
    if not moon_stable:
        note += (
            " उस दिन चंद्र राशि बदली थी। दोनों संभावित राशियाँ नीचे दी गई हैं।"
            if is_hi else " The Moon changed signs that day. Both possible signs are shown."
        )

    summary = (
        "जीवन की वास्तविक स्थिति समझने के लिए नीचे के सवालों को अपने अनुभव से मिलाएँ।"
        if is_hi else "Use the questions below to compare the reading with your actual circumstances."
    )
    friction = (
        "काम, खर्च और रिश्तों में देखें कि कौन-सी समस्या बार-बार लौटती है और किस परिस्थिति में शुरू होती है।"
        if is_hi else "Notice which difficulty keeps returning and what happens just before it starts."
    )
    horizons = []
    if moon_stable:
        current = compute_gochar(samples[1], when)["planets"]
        saturn = current["Saturn"]
        jupiter = current["Jupiter"]
        saturn_sign = r_label(saturn["transit_rashi"], lang)
        jupiter_sign = r_label(jupiter["transit_rashi"], lang)
        summary = (
            f"पारंपरिक गोचर के अनुसार शनि {saturn_sign} और गुरु {jupiter_sign} में हैं। इन्हें धैर्य और सीखने की दिशा में सोचने के संकेत मानें।"
            if is_hi else f"In the traditional transit reading, Saturn is in {saturn_sign} and Jupiter in {jupiter_sign}. Use these as prompts to consider where patience and learning could help."
        )
        saturn_topic = _MOON_TRANSIT_TOPICS[saturn["house_from_natal_moon"] - 1][0 if is_hi else 1]
        jupiter_topic = _MOON_TRANSIT_TOPICS[jupiter["house_from_natal_moon"] - 1][0 if is_hi else 1]
        friction = (
            f"चंद्र राशि से शनि का गोचर ‘{saturn_topic}’ की समीक्षा का पारंपरिक संकेत देता है। देखें कि देरी किस जगह बार-बार होती है। "
            f"गुरु का गोचर ‘{jupiter_topic}’ में मदद या सीखने के अवसर देखने का संकेत देता है।"
            if is_hi else f"Saturn’s transit from the Moon traditionally draws attention to {saturn_topic}. Check where progress repeatedly slows. "
            f"Jupiter’s transit suggests looking for support or a chance to learn around {jupiter_topic}."
        )
        later_at = when + timedelta(days=90)
        later = compute_gochar(samples[1], later_at)["planets"]
        later_saturn = r_label(later["Saturn"]["transit_rashi"], lang)
        later_jupiter = r_label(later["Jupiter"]["transit_rashi"], lang)
        horizons.append({
            "horizon_label": "लगभग तीन महीने बाद" if is_hi else "About three months ahead",
            "start_date": str(when.astimezone(zone).date()),
            "end_date": str(later_at.astimezone(zone).date()),
            "plain_summary": (
                f"अवधि के अंत में शनि {later_saturn} और गुरु {later_jupiter} में होंगे। एक लक्ष्य चुनें और हर महीने उसकी प्रगति देखें।"
                if is_hi else f"At the end of this window, Saturn is in {later_saturn} and Jupiter is in {later_jupiter}. Pick one goal and review your progress each month."
            ),
            "plain_caution": (
                "बड़े फैसले अपने हालात और उपलब्ध जानकारी देखकर लें।"
                if is_hi else "Base major decisions on your circumstances and the information you have."
            ),
        })

    checks = (
        [("काम", "किस काम में रुकावट आती है? अगला छोटा कदम और उसकी तारीख तय करें।"),
         ("पैसा", "एक हफ्ते के खर्च लिखें और देखें कि किस मद में बदलाव कर सकते हैं।"),
         ("रिश्ते", "कौन-सी बात बार-बार अटकती है? अपनी जरूरत साफ शब्दों में बताने का समय तय करें।")]
        if is_hi else
        [("Work", "Which task keeps getting stuck? Choose the next small step and give it a date."),
         ("Money", "Record a week of expenses and see which category you can change."),
         ("Relationships", "Which conversation keeps getting stuck? Set a time to state what you need clearly.")]
    )
    action = (
        "आज एक ऐसी दिक्कत लिखें जो बार-बार आती है। अगले सात दिन नोट करें कि वह कब आई और आपने क्या किया।"
        if is_hi else "Write down one recurring difficulty today. For seven days, note when it comes up and how you respond."
    )
    return {
        "language": lang,
        "pandit_opening": note,
        "person_profile": {
            "full_name": name,
            "date_of_birth": str(birth.date_of_birth),
            "birth_time": None,
            "birth_time_accuracy": BirthTimeAccuracy.UNKNOWN.value,
            "birth_place": place,
            "janam_rashi": moon_label,
            "sun_sign": sun_label,
            "lagna": unknown,
            "janam_nakshatra": unknown,
            "uncertainty_note": note,
        },
        "about_person": {
            "chart_highlights": (
                [f"चंद्र राशि  {moon_label}", f"सूर्य राशि  {sun_label}"] if is_hi
                else [f"Moon sign  {moon_label}", f"Sun sign  {sun_label}"]
            ),
        },
        "current_life": {"summary": summary, "life_cards": [{"area": area, "text": prompt} for area, prompt in checks]},
        "future_outlook": {
            "horizons": horizons,
            "summary": (
                "चंद्र राशि की पुष्टि के बाद गोचर की तुलना की जा सकती है।" if is_hi
                else "Confirm the Moon sign with a birth time to compare personal transit themes."
            ),
        },
        "issues_and_remedies": {"dosha_summary": friction, "daily_habits": [action]},
        "disclaimer": (
            "ये पारंपरिक ज्योतिष के संकेत और आत्मचिंतन के सवाल हैं। अपने जीवन के तथ्य अपने अनुभव से जाँचें।"
            if is_hi else "These are traditional astrology interpretations and prompts for reflection. Check them against your lived experience."
        ),
    }


async def generate_pandit_reading_svc(
    db: AsyncSession,
    *,
    payload: DirectAstrologyRequest,
    language: str = "hi",
    focus_question: str | None = None,
    actor: User,
) -> dict[str, Any]:
    """Generate a complete, everyday-human-readable Kundali & Life Consultation response."""
    lang = norm_lang(language)
    birth_input, customer, case = await resolve_birth_input(db, payload, actor)
    person_name = payload.full_name or (customer.full_name if customer else None) or ("जातक" if lang == "hi" else "Client")
    birth_place = payload.birth_place or (customer.birth_place if customer else "") or ""
    if birth_input.birth_time is None or birth_input.birth_time_accuracy == BirthTimeAccuracy.UNKNOWN:
        when = payload.target_datetime or datetime.now(UTC)
        if when.tzinfo is None:
            when = when.replace(tzinfo=UTC)
        return await run_in_threadpool(_date_only_reading, birth_input, person_name, birth_place, lang, when)
    vedic_mod = await run_vedic_with_provider(
        db,
        birth_input,
        transit_utc=payload.target_datetime,
        customer_id=customer.id if customer else None,
        case_id=case.id if case else None,
        user_id=actor.id,
    )
    vedic = vedic_mod.data or {}

    cust_problems: list[dict[str, Any]] = []
    if customer is not None:
        p_rows = (
            await db.execute(select(CustomerProblem).where(CustomerProblem.customer_id == customer.id))
        ).scalars().all()
        cust_problems = [
            {
                "category": str(pr.category.value if hasattr(pr.category, "value") else pr.category),
                "problem_title": pr.problem_title,
                "description": pr.detailed_description,
            }
            for pr in p_rows
        ]
    if focus_question:
        cust_problems.append({"category": "general_life_analysis", "problem_title": focus_question, "description": focus_question})

    yogas = (vedic.get("yogas_and_doshas") or {}).get("yogas") or []
    doshas = (vedic.get("yogas_and_doshas") or {}).get("doshas") or []

    raw_past = run_past_period_engine(
        vedic_data=vedic,
        customer_problems=cust_problems,
        customer_notes=(customer.general_notes if customer else None),
        language=lang,
    )
    past_items = _build_plain_past_chapters(raw_past, lang)
    future = run_future_period_engine(birth_input=birth_input, language=lang)
    chart_planets = ((vedic.get("chart") or {}).get("planets")) or {}
    chart_highlights = _build_chart_highlights(chart_planets, lang)

    rashi_en = str(vedic.get("janam_rashi") or vedic.get("moon_sign") or "")
    lagna_en = vedic.get("lagna")
    sun_en = str(vedic.get("sun_sign") or "")
    nak = str(vedic.get("janam_nakshatra") or "")
    pada = vedic.get("nakshatra_pada")
    r_prof = RASHI_PROFILES.get(rashi_en)
    if r_prof is None:
        raise ValidationError(detail="Moon sign could not be calculated", error_code="MOON_SIGN_UNAVAILABLE")
    elem_key = "Fire" if r_prof["lord"] in ("Mars", "Sun", "Jupiter") and rashi_en in ("Aries", "Leo", "Sagittarius") else (
        "Earth" if rashi_en in ("Taurus", "Virgo", "Capricorn") else ("Air" if rashi_en in ("Gemini", "Libra", "Aquarius") else "Water")
    )
    core_needs = _CORE_NEEDS[elem_key][lang]

    dasha = vedic.get("vimshottari_dasha") or {}
    m_lord = (dasha.get("current_mahadasha") or {}).get("lord")
    a_lord = (dasha.get("current_antardasha") or {}).get("lord")
    if not m_lord or not a_lord:
        raise ValidationError(detail="Dasha could not be calculated for the selected date", error_code="DASHA_UNAVAILABLE")
    a_end = str((dasha.get("current_antardasha") or {}).get("end_date") or "")[:10]
    m_disp = p_label(m_lord, lang)
    a_disp = p_label(a_lord, lang)
    gochar = vedic.get("gochar") or {}
    gochar_pl = gochar.get("planets") or {}
    sat_hm = (gochar_pl.get("Saturn") or {}).get("house_from_natal_moon")
    jup_hm = (gochar_pl.get("Jupiter") or {}).get("house_from_natal_moon")
    sade_sati = bool(gochar.get("sade_sati_active", False))

    life_cards = _build_plain_life_cards(
        m_lord=m_lord,
        a_lord=a_lord,
        sat_hm=sat_hm,
        jup_hm=jup_hm,
        sade_sati=sade_sati,
        lang=lang,
    )
    future_horizons = _build_plain_future_horizons(
        future.get("all_windows") or [],
        cur_maha=m_lord,
        cur_antar=a_lord,
        cur_antar_end=a_end or "next phase",
        lang=lang,
    )

    panchang = vedic.get("birth_panchang") or {}
    remedies = _match_remedies(
        doshas=doshas,
        m_lord=m_lord,
        a_lord=a_lord,
        rashi_lord=r_prof["lord"],
        sade_sati=sade_sati,
        lang=lang,
    )

    rashi_disp = r_label(rashi_en, lang)
    lagna_disp = HI_RASHIS.get(str(lagna_en), str(lagna_en)) if lagna_en else (
        "अज्ञात (जन्म समय उपलब्ध नहीं)" if lang == "hi" else "Omitted (Birth Time Unknown)"
    )

    active_dosha_count = sum(1 for d in doshas if d.get("present"))
    if lang == "hi":
        pandit_opening = (
            f"नमस्ते {person_name} जी! आपकी जन्म कुंडली के अनुसार आपकी चंद्र (जन्म) राशि {rashi_disp} "
            f"तथा जन्म नक्षत्र {nak} (चरण {pada or '-'}) है। लग्न: {lagna_disp}। "
            f"नीचे आपकी पूरी कुंडली को बहुत सरल भाषा में समझाया गया है ताकि आप बिना किसी की मदद के अपने स्वभाव, काम, पैसे, रिश्तों और उपायों को साफ समझ सकें।"
        )
        dosha_summary = (
            f"कुंडली में {active_dosha_count} विशेष दोष का असर दिखता है — नीचे दिए गए सरल, बिना डराने वाले उपायों से इन्हें आसानी से संतुलित किया जा सकता है।"
            if active_dosha_count
            else "अच्छी खबर: आपकी कुंडली में कोई गंभीर या डराने वाला दोष सक्रिय नहीं है (सभी प्रमुख दोष या तो अनुपस्थित हैं या स्वतः शांत हो चुके हैं)।"
        )
        daily_habits = [
            "प्रतिदिन सुबह 10 मिनट शांत बैठकर गहरी सांस लें — इससे बिना बात की चिंता कम होती है।",
            "अपने काम और खर्च का साप्ताहिक हिसाब डायरी में लिखें — बड़े जोखिम से पहले दो बार सोचें।",
            "परिवार और जीवनसाथी से बात करते समय मन में बात दबाने के बजाय साफ और मधुर संवाद रखें।",
        ]
        disclaimer = "वैदिक ज्योतिष के पारंपरिक सिद्धांतों पर आधारित सरल मार्गदर्शन। यह चिकित्सा सलाह या किसी घटना/आर्थिक लाभ की पक्की गारंटी नहीं है।"
    elif lang == "hinglish":
        pandit_opening = (
            f"Namaste {person_name} ji! Aapki Janam Rashi {rashi_disp} aur Nakshatra {nak} (Pada {pada or '-'}) hai (Lagna: {lagna_disp}). "
            "Neeche aapki poori kundli ko bilkul aasaan aur seedhi bhasha mein samjhaya gaya hai — taaki aap khud padhkar jaan sakein ki aapke jeevan mein abhi kya chal raha hai, aage kya badlega, aur aapko kya karna chahiye."
        )
        dosha_summary = (
            f"Aapki kundli mein {active_dosha_count} dosh ka asar hai — ghabrane ki baat nahi hai, neeche diye gaye bilkul aasaan aur free/low-cost upay se isse santulit kiya ja sakta hai."
            if active_dosha_count
            else "Achhi Khabar: Aapki kundli mein koi darne wala dosh active nahi hai — agar koi chhota sanket tha bhi to woh kundli mein pehle hi cancel/shant ho chuka hai."
        )
        daily_habits = [
            "Roz subah 10 minute mobile se door shant baithein aur gehri saans lein — overthinking kam hogi.",
            "Har mahine ki kamai mein se thodi fixed bachat alag rakhein aur jaldbazi mein bada kharch ya job switch na karein.",
            "Apne gharwalon ya partner se dil ki baat shanti aur pyar se saaf karein.",
        ]
        disclaimer = "Yeh aasaan Vedic Jyotish margdarshan hai — koi medical ilaj ya fix date/paise ki guarantee nahi hai."
    else:
        pandit_opening = (
            f"Namaste {person_name}! Your Moon Sign (Janam Rashi) is {rashi_disp}, Nakshatra is {nak} (Pada {pada or '-'}), and Lagna is {lagna_disp}. "
            "Below is your chart explained in simple, everyday language so you can clearly read your personality, current phase, future shifts, and practical steps on your own."
        )
        dosha_summary = (
            f"{active_dosha_count} active chart challenge detected — manageable calmly through simple daily habits and free observances below."
            if active_dosha_count
            else "Good news: no severe dosha is active in your chart (all major indicators are either absent or naturally mitigated)."
        )
        daily_habits = [
            "Spend 10 quiet minutes every morning away from screens to clear overthinking.",
            "Keep an emergency savings buffer and review major career/money moves patiently.",
            "Communicate expectations openly and gently with family or your partner.",
        ]
        disclaimer = "Traditional Vedic astrology guidance for reflection; not medical advice or a guarantee of future outcomes."

    active_doshas = [
        {
            "name": d.get("name"),
            "present": bool(d.get("present")),
            "severity": d.get("severity") or ("moderate" if d.get("present") else "none"),
            "description": d.get("description") or "",
        }
        for d in doshas
    ]

    await db.commit()
    return {
        "language": lang,
        "pandit_opening": pandit_opening,
        "person_profile": {
            "full_name": person_name,
            "date_of_birth": str(birth_input.date_of_birth),
            "birth_time": str(birth_input.birth_time) if birth_input.birth_time else None,
            "birth_time_accuracy": birth_input.birth_time_accuracy.value,
            "birth_place": birth_place,
            "janam_rashi": rashi_disp,
            "rashi_lord": p_label(r_prof["lord"], lang),
            "rashi_element": r_prof["element"][lang],
            "lagna": lagna_disp,
            "sun_sign": r_label(sun_en, lang) if sun_en else "-",
            "janam_nakshatra": f"{nak} (Pada {pada or '-'})" if nak else "-",
            "panchang_summary": {
                "tithi": _fmt_panchang_field(panchang.get("tithi")),
                "vaar": _fmt_panchang_field(panchang.get("vaar")),
                "yoga": _fmt_panchang_field(panchang.get("yoga")),
                "karana": _fmt_panchang_field(panchang.get("karana")),
            },
            "uncertainty_note": (vedic_mod.warnings[0] if vedic_mod.warnings else None),
            "chart_layouts": vedic.get("chart_layouts") or {},
        },
        "about_person": {
            "rashi_personality": r_prof[lang],
            "core_needs": core_needs,
            "chart_highlights": chart_highlights,
            "positive_yogas": [{"name": y.get("name"), "description": y.get("description")} for y in yogas[:6]],
        },
        "past_life": past_items,
        "current_life": {
            "summary": (
                f"अभी {m_disp} का बड़ा दौर और {a_disp} का उप-दौर ({a_end or ''} तक) चल रहा है।"
                if lang == "hi"
                else f"Abhi {m_disp} ka main daur aur {a_disp} ka chhota daur ({a_end or ''} tak) chal raha hai."
                if lang == "hinglish"
                else f"Active phase: {m_disp} major period with {a_disp} sub-period (until {a_end})."
            ),
            "active_mahadasha": {
                "lord": m_disp,
                "start_date": str((dasha.get("current_mahadasha") or {}).get("start_date", ""))[:10],
                "end_date": str((dasha.get("current_mahadasha") or {}).get("end_date", ""))[:10],
            },
            "active_antardasha": {
                "lord": a_disp,
                "start_date": str((dasha.get("current_antardasha") or {}).get("start_date", ""))[:10],
                "end_date": a_end,
            },
            "sade_sati_active": sade_sati,
            "sade_sati_phase": gochar.get("sade_sati_phase"),
            "life_cards": life_cards,
            "themes": [f"{c['area']}: {c['text']}" for c in life_cards],
            "priorities": daily_habits,
        },
        "future_outlook": {
            "summary": (
                "आने वाले महीनों में ग्रह-स्थिति और समय कैसे बदलेगा:"
                if lang == "hi"
                else "Aane wale mahinon mein aapka samay aur mauke kaise badlenge:"
                if lang == "hinglish"
                else "How your upcoming months and opportunities shift:"
            ),
            "horizons": future_horizons,
        },
        "issues_and_remedies": {
            "dosha_summary": dosha_summary,
            "doshas": active_doshas,
            "daily_habits": daily_habits,
            "remedies": remedies,
        },
        "disclaimer": disclaimer,
    }
