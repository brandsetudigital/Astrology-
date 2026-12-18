"""Customer-facing Hindi life guide built from the approved consultation snapshot."""

import re
from dataclasses import dataclass
from datetime import date, datetime, timedelta
from io import BytesIO
from typing import Any, Literal
from zoneinfo import ZoneInfo

from fpdf import FPDF
from fpdf.enums import MethodReturnValue
from fpdf.errors import FPDFException

from app.engines.astronomy import AstroBirthInput
from app.modules.life_analysis.result import period_for_display
from app.modules.reports.consultation_language import (
    CAREER_COPY,
    HOUSE_COPY,
    PERIOD_COPY,
    RELATIONSHIP_COPY,
    ROMAN_PLANETS,
    ROMAN_SIGNS,
    ConsultationLanguage,
)
from app.modules.reports.pdf_generator import _FONT_BOLD_CANDIDATES, _FONT_REGULAR_CANDIDATES
from app.utils.calendar import add_months_exact


@dataclass(frozen=True)
class Chapter:
    title: str
    intro: str
    blocks: tuple[tuple[str, str], ...]
    action: str
    chart_svg: str | None = None
    planet_rows: tuple[tuple[str, str, str, str], ...] = ()
    layout: str = "story"
    charts_grid: tuple[tuple[str, str, str], ...] = ()
    table_headers: tuple[str, ...] = ()
    table_widths: tuple[float, ...] = ()
    table_rows: tuple[tuple[str, ...], ...] = ()


# Possibilities for reflection from the traditional Moon-sign reading.
_MOON = {
    "Aries": ("मेष", "पहल करना", "जल्दी शुरुआत करने से रास्ता खुल सकता है। फैसला लेने से पहले उसकी कीमत और वापसी का रास्ता देख लें।"),
    "Taurus": ("वृषभ", "स्थिरता बनाना", "नियमित प्रयास आपके लिए उपयोगी हो सकता है। समय लगा चुके हैं, इस एक वजह से किसी काम को जारी रखने की जरूरत नहीं है।"),
    "Gemini": ("मिथुन", "सीखना और बात साफ करना", "विकल्प समझना आपकी ताकत बन सकता है। एक रास्ता चुनकर कुछ समय दें ताकि पता चले कि क्या आगे बढ़ रहा है।"),
    "Cancer": ("कर्क", "भरोसा और सुरक्षा बनाना", "लोगों की जरूरत पहचानने में सहजता हो सकती है। उनकी जिम्मेदारी लेते वक्त अपनी सीमा और समय भी तय करें।"),
    "Leo": ("सिंह", "जिम्मेदारी लेकर सामने आना", "अपने योगदान को साफ दिखाने से असर बढ़ सकता है। प्रतिक्रिया को व्यक्तिगत लेने से पहले उसका उपयोगी हिस्सा देखें।"),
    "Virgo": ("कन्या", "बारीकियों में सुधार करना", "चीजों को व्यवस्थित करने से परिणाम सुधर सकते हैं। समय पर पूरा हुआ अच्छा काम अक्सर देर से किए गए बेहतरीन काम से अधिक उपयोगी होता है।"),
    "Libra": ("तुला", "लोगों के बीच संतुलन बनाना", "दोनों पक्षों को सुनना आपकी ताकत बन सकता है। फैसला टल रहा हो तो एक अंतिम तारीख और दो कसौटियाँ तय करें।"),
    "Scorpio": ("वृश्चिक", "मुश्किल बात की तह तक जाना", "गहराई से देखने से उलझन का कारण समझ आ सकता है। जो बात अभी अनुमान है, उसके लिए शांत तरीके से सीधे जानकारी लें।"),
    "Sagittarius": ("धनु", "नई दिशा और सीख खोजना", "बड़े अवसर देखना उपयोगी हो सकता है। किसी नए रास्ते की उपयोगिता छोटे काम और तय समय में परखें।"),
    "Capricorn": ("मकर", "धैर्य से जिम्मेदारी निभाना", "लंबे काम को छोटे पड़ावों में बाँटने से प्रगति आसान हो सकती है। अपनी सफलता का माप केवल अगली उपलब्धि रखने से थकान बढ़ सकती है।"),
    "Aquarius": ("कुंभ", "नया तरीका आजमाना", "अलग नजरिया कोई रुकी हुई बात खोल सकता है। दूसरों को योजना से जोड़ने के लिए पहले एक सरल उदाहरण दिखाएँ।"),
    "Pisces": ("मीन", "भावना और कल्पना को दिशा देना", "दूसरों की बात समझना और संभावनाएँ देखना मदद कर सकता है। कोई वादा करने से पहले समय और अपनी सीमा साफ करें।"),
}

_PERIOD = {
    "Sun": ("जिम्मेदारी स्पष्ट करना", "किस काम का निर्णय आपके हाथ में है, इसे लिखें और अपना एक ठोस योगदान सामने रखें।"),
    "Moon": ("दिनचर्या और सहयोग मजबूत करना", "काम और घर के लिए समय तय करें। किसी भरोसेमंद व्यक्ति से एक खास मदद माँगें।"),
    "Mars": ("रुके काम को आगे बढ़ाना", "एक ऐसा काम चुनें जिसे इस सप्ताह शुरू किया जा सके। गुस्से या दबाव में बड़ी प्रतिबद्धता पर फैसला अगले दिन देखें।"),
    "Mercury": ("बातचीत, सीख और लिखित समझौता", "एक जरूरी बातचीत की तैयारी करें। उसके बाद जिम्मेदारी और तारीख लिखकर साझा करें।"),
    "Jupiter": ("सही सलाह लेकर आगे बढ़ना", "किसी अनुभवी व्यक्ति से अपना विकल्प परखवाएँ। विस्तार से पहले एक छोटा प्रमाण तैयार करें।"),
    "Venus": ("सहयोग और रिश्तों में संतुलन", "आपसी अपेक्षाओं पर बात करें। काम या रिश्ते में अच्छा महसूस करने के साथ लागत और समय भी देखें।"),
    "Saturn": ("नियमित काम और पुरानी जिम्मेदारियाँ", "सबसे जरूरी लंबित काम तय करें। हर हफ्ते उसी दिन उसकी प्रगति देखें।"),
    "Rahu": ("नया विकल्प छोटे स्तर पर परखना", "नए मौके के दावे और शर्तें जाँचें। पहले छोटा प्रयोग करें, फिर नतीजे से अगला फैसला लें।"),
    "Ketu": ("कम प्राथमिकता वाले काम छोड़ना", "एक ऐसी प्रतिबद्धता पहचानें जिसे घटाकर महत्वपूर्ण काम के लिए समय निकाला जा सके।"),
}

# Theme, first intervention, response to setbacks, and concrete progress check.
_PLAYBOOK = {
    "work": ("काम में आगे बढ़ना", "अपने काम के दो ऐसे उदाहरण लिखें जिनका असर दिखाया जा सके। जिम्मेदार व्यक्ति से पूछें कि अगला अवसर पाने के लिए किस तरह के नतीजे की जरूरत है।",
             "अगर तारीख तय नहीं होती, तो मौजूदा काम के साथ दूसरे रास्ते भी देखें। जिम्मेदारी, समर्थन और समय की जानकारी मिलने पर ही नई भूमिका का फैसला करें।",
             "दो उदाहरण और समीक्षा की एक तारीख तय करें।"),
    "business": ("व्यापार में अगला कदम", "एक पेशकश चुनें जिसका नतीजा ग्राहक समझ सके। तीन संभावित ग्राहकों से उनकी जरूरत, भुगतान की शर्त और दोबारा खरीदने की वजह पूछें।",
                 "बिक्री बढ़ने पर भी भुगतान देर से आ सकता है। नया खर्च तय करने से पहले देखें कि मौजूदा खर्च कब निकलेंगे और ग्राहक से पैसा कब आएगा।",
                 "तीन बातचीत और एक छोटे भुगतान वाले परीक्षण का नतीजा लिखें।"),
    "money": ("पैसे की स्थिति समझना", "पिछले महीने की आमदनी, जरूरी खर्च और अगली भुगतान तारीखें एक जगह लिखें। परिवार और काम के खर्च अलग दिखाएँ।",
              "किसी भुगतान में कठिनाई है तो देय तारीख से पहले शर्तें और उपलब्ध मदद समझें। अनिश्चित आमदनी के आधार पर आज वादा करने से बचें।",
              "अगले चार हफ्तों की भुगतान सूची तैयार करें।"),
    "relationships": ("रिश्तों में बात साफ करना", "एक घटना चुनें जिस पर बात करनी है। उसका असर और अपनी जरूरत बताकर सामने वाले से उनका अनुभव पूछें।",
                      "हर बात एक बैठक में हल करने की कोशिश से बातचीत बिगड़ सकती है। एक छोटा बदलाव चुनें और फिर बैठकर उसे देखने की तारीख तय करें।",
                      "एक साझा कदम और उसकी समीक्षा की तारीख तय करें।"),
    "learning": ("पढ़ाई और नया कौशल", "दो विकल्पों की तुलना समय, फीस और सीखने के नतीजे से करें। पसंद की दिशा का एक छोटा काम अनुभवी व्यक्ति को दिखाएँ।",
                 "किसी लंबे कोर्स से पहले एक सप्ताह का नमूना अभ्यास करके देखें कि उस विषय पर नियमित समय देना आपको ठीक लगता है या नहीं।",
                 "एक नमूना काम पूरा करें और प्रतिक्रिया लें।"),
    "routine": ("दिनचर्या और काम का दबाव", "एक सप्ताह देखें कि दबाव किस समय और किस काम के बाद बढ़ता है। काम खत्म करने का समय तय करें और एक गैरजरूरी काम अगले दिन के लिए रखें।",
                "बार-बार वही दबाव लौटे तो काम बाँटने या समयसीमा बदलने पर बात करें। परेशानी रोजमर्रा पर असर डाल रही हो तो किसी योग्य पेशेवर से मदद लें।",
                "तीन दिनों में दबाव की वजह और एक आजमाया बदलाव लिखें।"),
    "travel": ("यात्रा या स्थान बदलने की तैयारी", "तारीख, कारण, समय और लागत अलग-अलग लिखें। जहाँ जाना है वहाँ के काम या रहने की व्यवस्था की पुष्टि करें।",
               "योजना रुके तो वैकल्पिक तारीख और खर्च की सीमा तय रखें। जरूरी जानकारी मिलने तक बड़ा खर्च टाल सकते हैं।",
               "एक संभावित तारीख, खर्च की सीमा और एक वैकल्पिक रास्ता लिखें।"),
    "general": ("जन्म कुंडली एवं वर्तमान दशा का समन्वय", "अपनी जन्म राशि और सक्रिय महादशा स्वामी के अनुसार मुख्य विषय पर ध्यान केंद्रित करें और नियमित सार्थक दिनचर्या बनाए रखें।",
                "यदि कोई विषय बार-बार विलंब दिखा रहा हो तो भाव स्वामी व गोचर की स्थिति को समझकर धैर्यपूर्वक कदम आगे बढ़ाएं।",
                "भाव एवं दशा स्वामी के अनुरूप शांत, अनुशासित अभ्यास प्रारंभ करें।"),
}
_CATEGORY = {
    "business": "business", "finance": "money", "debt": "money", "career": "work", "job": "work", "promotion": "work",
    "marriage": "relationships", "relationship": "relationships", "family": "relationships",
    "education": "learning", "health_concerns": "routine", "property": "money", "foreign_travel": "travel",
}
_QUESTION_DOMAINS = {
    "work": {"career", "job", "promotion"},
    "business": {"business"},
    "money": {"finance", "debt", "property"},
    "relationships": {"marriage", "relationship", "family"},
    "learning": {"education"},
    "travel": {"foreign_travel"},
}


def _short(value: Any, limit: int) -> str:
    if not isinstance(value, str):
        return ""
    value = " ".join(value.split())
    if len(value) <= limit:
        return value
    return (value[:limit + 1].rsplit(" ", 1)[0] or value[:limit]) + "…"


def _work_profile(profile: dict[str, Any], categories: set[str]) -> str:
    occupation = (profile.get("occupation") or "").casefold()
    if re.search(r"business|owner|entrepreneur|self.employed|shop|founder|व्यापार|व्यवसाय|दुकान", occupation):
        return "business"
    if re.search(r"student|विद्यार्थी|छात्र", occupation):
        return "learning"
    if re.search(r"homemaker|retired|गृहिणी|सेवानिवृत्त", occupation):
        return "general"
    if "business" in categories:
        return "business"
    return "work" if occupation or "work" in categories else "general"


def _periods(payload: dict[str, Any]) -> list[tuple[date, date, str]]:
    return [
        (date.fromisoformat(row["local_start_date"]), date.fromisoformat(row["local_end_date"]), row["lord"])
        for row in payload.get("antardasha_timeline", [])
        if row.get("local_start_date") and row.get("local_end_date") and row.get("lord") in _PERIOD
    ]


def _theme(periods: list[tuple[date, date, str]], start: date, end: date) -> tuple[str, str]:
    active = [(a, lord) for a, b, lord in periods if a < end and start < b]
    if not active:
        return "छोटे कदम और समीक्षा", "नीचे दिए गए व्यावहारिक कदमों से शुरुआत करें। व्यक्तिगत समय का अनुमान उपलब्ध नहीं है।"
    _, first = active[0]
    day, last = active[-1]
    label, detail = _PERIOD[first]
    if first == last:
        return label, detail
    next_label, next_detail = _PERIOD[last]
    return (f"{label} से {next_label} की ओर",
            f"शुरुआत में {label} पर ध्यान दें। {day.strftime('%d-%m-%Y')} के आसपास योजना की समीक्षा करें। {next_detail}")



_PLANET_NAMES = dict(zip(
    ("Sun", "Moon", "Mercury", "Venus", "Mars", "Jupiter", "Saturn", "Rahu", "Ketu"),
    ("सूर्य", "चंद्र", "बुध", "शुक्र", "मंगल", "गुरु", "शनि", "राहु", "केतु"),
    strict=True,
))
_HOUSE_TOPICS = (
    "", "अपनी पहल और जिम्मेदारी", "बोलचाल और संसाधन", "कौशल और संवाद", "घर और स्थिरता",
    "सीख और रचनात्मक काम", "नियमित मेहनत और समस्या सुलझाना", "साझेदारी और समझौते",
    "बदलाव और गहराई से समझना", "मार्गदर्शन और आगे की सीख", "काम और सार्वजनिक जिम्मेदारी",
    "संपर्क, समूह और परिणाम", "निजी समय और सीमाएँ",
)
_SIGN_LORDS = dict(zip(_MOON, (
    "Mars", "Venus", "Mercury", "Moon", "Sun", "Mercury",
    "Venus", "Mars", "Jupiter", "Saturn", "Saturn", "Jupiter",
), strict=True))
_CAREER_SIGNALS = (
    "", "खुद पहल करने वाली भूमिका", "बोलने, बेचने या संसाधन संभालने वाला काम",
    "लिखने, समझाने या हुनर दिखाने वाला काम", "घर, ज़मीन या सुरक्षित ढाँचे से जुड़ा काम",
    "सीखने, सिखाने या नई चीज़ बनाने वाला काम", "टीम की रोज़ की मुश्किलें सुलझाने वाला काम",
    "ग्राहकों या साझेदारों के साथ सीधा काम", "रिसर्च या मुश्किल बदलाव संभालने वाला काम",
    "सलाह, प्रशिक्षण या नए क्षेत्र में सीखने वाला काम", "साफ ज़िम्मेदारी और दिखने वाला नतीजा",
    "टीम, नेटवर्क या बड़े ग्राहक समूह के साथ काम", "पर्दे के पीछे, दूर से या संस्थाओं के साथ काम",
)
_RELATIONSHIP_SIGNALS = (
    "", "रिश्ते में अपनी जगह और अपनी ज़रूरत खुलकर बताना", "पैसों और परिवार की अपेक्षाओं पर बात करना",
    "अनुमान लगाने से पहले सीधी बात करना", "घर और निजी समय पर साझा फैसला लेना",
    "रिश्ते में साथ बिताने का अच्छा समय तय करना", "रोज़ के काम और ज़िम्मेदारियाँ बाँटना",
    "दोनों के फैसलों में बराबर की जगह रखना", "भरोसे और निजी सीमाओं पर बात करना",
    "लंबी योजनाओं और मूल्यों पर एक-दूसरे को सुनना", "काम और घर की अपेक्षाएँ साफ करना",
    "दोस्तों और साझा योजनाओं के बीच समय बाँटना", "निजी समय और दूरी की ज़रूरत समझना",
)
_PAST_QUESTIONS = (
    "", "क्या इस दौर में कोई फैसला पहली बार आपने खुद लिया?", "क्या कमाई या घर के खर्च की ज़िम्मेदारी बदली थी?",
    "क्या आपने कोई हुनर सीखा, काम का तरीका बदला या कोई अहम बातचीत की?",
    "क्या घर, रहने की जगह या परिवार की ज़िम्मेदारी में बदलाव आया था?",
    "क्या पढ़ाई, किसी परीक्षा या अपने पसंद के काम पर ज़्यादा ध्यान गया था?",
    "क्या रोज़ के काम में दबाव बढ़ा या कोई अटका काम नियमित मेहनत से सुलझा?",
    "क्या किसी रिश्ते, साझेदारी या समझौते की शर्तें बदली थीं?",
    "क्या किसी अचानक बदलाव के बाद आपको अपनी योजना नए सिरे से बनानी पड़ी?",
    "क्या किसी शिक्षक, सलाहकार, सफ़र या नई पढ़ाई ने दिशा बदली थी?",
    "क्या काम में भूमिका, बॉस या आपके ऊपर रखी गई उम्मीदें बदली थीं?",
    "क्या किसी दोस्त, टीम या संपर्क से काम का नया रास्ता खुला था?",
    "क्या दूर रहकर काम, अकेले लिया गया फैसला या बढ़ा खर्च याद आता है?",
)
_HI_MONTHS = ("जनवरी", "फ़रवरी", "मार्च", "अप्रैल", "मई", "जून",
              "जुलाई", "अगस्त", "सितंबर", "अक्टूबर", "नवंबर", "दिसंबर")


def _day(day: date) -> str:
    return f"{day.day} {_HI_MONTHS[day.month - 1]} {day.year}"


def _divisional_reading(
    payload: dict[str, Any], code: str, target_house: int, language: ConsultationLanguage | None = None,
) -> tuple[str, str] | None:
    charts = payload.get("divisional_charts") or (payload.get("kundli") or {}).get("shodashavarga") or {}
    chart = charts.get(code) or {}
    ascendant = chart.get("ascendant_rashi")
    if ascendant not in _MOON or chart.get("birth_time_sensitivity_warning"):
        return None
    target_sign = list(_MOON)[(list(_MOON).index(ascendant) + target_house - 1) % 12]
    lord = _SIGN_LORDS[target_sign]
    placed_in = (chart.get("planets", {}).get(lord) or {}).get("house")
    if not isinstance(placed_in, int) or not 1 <= placed_in <= 12:
        return None
    signals = _CAREER_SIGNALS if code == "D10" else _RELATIONSHIP_SIGNALS
    label = "काम का चार्ट" if code == "D10" else "रिश्तों का चार्ट"
    if language and language.code != "hi":
        english, hinglish = (CAREER_COPY if code == "D10" else RELATIONSHIP_COPY)[placed_in]
        p = _pdf_planet(lord, language)
        return language(signals[placed_in], english, hinglish), language(
            "", f"{p} is in house {placed_in} of the {code} chart.", f"{code} chart mein {p} bhav {placed_in} mein hain.",
        )
    return signals[placed_in], f"{label} ({code}) में {_PLANET_NAMES[lord]} भाव {placed_in} में है।"


def _calendar_blocks(
    periods: list[tuple[date, date, str]], start: date, end: date, language: ConsultationLanguage | None = None,
) -> tuple[tuple[str, str], ...]:
    t = language or ConsultationLanguage("hi")
    blocks = []
    for first, stop, lord in periods:
        left, right = max(start, first), min(end, stop)
        if left < right:
            label, _ = _period_copy(lord, t)
            planet = _pdf_planet(lord, t)
            begin, finish = _consultation_date(left, t), _consultation_date(right, t)
            blocks.append((t(f"{begin} से {finish}", f"{begin} to {finish}", f"{begin} se {finish}"),
                           t(f"{planet} की अंतरदशा। {label.capitalize()}।", f"{planet} Antardasha. {label}.",
                             f"{planet} ki Antardasha. {label}.")))
    return tuple(blocks[:5])


def _question_checkpoint(answer: dict[str, Any], group: str, start: date, end: date) -> str:
    for window in answer.get("timing_windows") or []:
        if window.get("domain") not in _QUESTION_DOMAINS.get(group, set()):
            continue
        try:
            first, last = date.fromisoformat(window["start_date"]), date.fromisoformat(window["end_date"])
        except (KeyError, ValueError, TypeError):
            continue
        review_day = max(first, start)
        if review_day < min(last, end):
            return f" {_day(review_day)} के आसपास अपनी तैयारी फिर देखें।"
    return ""


def _placement_topic(payload: dict[str, Any], house: int, language: ConsultationLanguage | None = None) -> str | None:
    """Describe the documented sign lord's location without adding a life event."""
    bhavas = (payload.get("kundli") or {}).get("bhavas") or (payload.get("birth_chart") or {}).get("bhavas") or []
    record = next((entry for entry in bhavas if entry.get("house_number") == house), {})
    target = record.get("lord_placed_in_house")
    name = _PLANET_NAMES.get(record.get("lord"))
    if not name or not isinstance(target, int) or not 1 <= target <= 12:
        return None
    if language and language.code != "hi":
        lord = _pdf_planet(record["lord"], language)
        english, hinglish, _, _ = HOUSE_COPY[target]
        return language("", f"Look at {english}. {lord}, the ruler of house {house}, is in natal house {target}.",
                        f"Dhyaan dein {hinglish} par. Bhav {house} ke swami {lord} janm bhav {target} mein hain.")
    return f"यहाँ ध्यान देने वाली बात है «{_HOUSE_TOPICS[target]}»। जन्म कुंडली में इस हिस्से का ग्रह {name} भाव {target} में है।"


def _pdf_planet(name: str, t: ConsultationLanguage) -> str:
    roman = dict(zip(_PLANET_NAMES, ROMAN_PLANETS, strict=True))
    return t(_PLANET_NAMES.get(name, name), name, roman.get(name, name))


def _pdf_sign(name: str, t: ConsultationLanguage) -> str:
    roman = dict(zip(_MOON, ROMAN_SIGNS, strict=True))
    return t(_MOON.get(name, (name,))[0], name, roman.get(name, name))


def _period_copy(lord: str, t: ConsultationLanguage) -> tuple[str, str]:
    hi_theme, hi_action = _PERIOD[lord]
    en_theme, en_action, roman_theme, roman_action = PERIOD_COPY[lord]
    return t(hi_theme, en_theme, roman_theme), t(hi_action, en_action, roman_action)


def _consultation_date(day: date, t: ConsultationLanguage) -> str:
    return _day(day) if t.code == "hi" else day.strftime("%d %b %Y").lstrip("0")


def _kundli_pages(payload: dict[str, Any], language: ConsultationLanguage | None = None) -> list[Chapter]:
    t = language or ConsultationLanguage("hi")
    profile = payload["customer_details"]
    summary = payload.get("kundli_summary") or {}
    if not profile.get("birth_time") or not summary.get("ascendant"):
        return []
    kundli = payload.get("kundli") or payload.get("birth_chart") or {}
    svg = (kundli.get("charts_svg") or {}).get("D1", {}).get("north_indian_svg")
    if not svg:
        svg = (kundli.get("chart_layouts") or {}).get("north_indian_svg")
    if not svg:
        return []
    missing = t("उपलब्ध नहीं", "Unavailable", "Uplabdh nahin")
    lagna = _pdf_sign(summary["ascendant"], t)
    moon = _pdf_sign(summary.get("moon_sign") or missing, t)
    nakshatra = summary.get("nakshatra") or missing
    pada = summary.get("nakshatra_pada")
    if nakshatra == "Uttara Phalguni" and t.code == "hi":
        nakshatra = "उत्तरा फाल्गुनी"
    birth_place_note = profile.get("location_note") or t(
        "जन्म विवरण की जाँच ऊपर दिए गए कवर से करें।", "Check the birth details on the cover.", "Janm ki details cover par mila lein.",
    )
    positions = []
    for planet in payload.get("planetary_positions") or []:
        label = _pdf_planet(planet["planet"], t) if planet.get("planet") in _PLANET_NAMES else None
        sign = _pdf_sign(planet.get("rashi_name") or "—", t)
        degree = planet.get("degree_in_rashi")
        if label and isinstance(degree, (int, float)):
            positions.append((label, sign, str(planet.get("house") or "—"), f"{degree:.2f}°"))

    pages = [Chapter(
        t("आपकी जन्म कुंडली", "Your birth chart", "Aapki janm kundli"),
        t(f"लग्न {lagna} · चंद्र राशि {moon} · नक्षत्र {nakshatra}, चरण {pada or '—'}",
          f"Ascendant {lagna} · Moon sign {moon} · Nakshatra {nakshatra}, pada {pada or '—'}",
          f"Lagna {lagna} · Chandra rashi {moon} · Nakshatra {nakshatra}, charan {pada or '—'}"), (),
        t("लग्न जन्म के समय की उगती राशि है। चंद्र राशि उस समय चंद्रमा की राशि है।",
          "The ascendant is the rising sign. The Moon sign records the Moon's sign at birth.",
          "Lagna janm ke waqt ugti hui rashi hai. Chandra rashi us waqt Chandra ki rashi hai.") + f" {birth_place_note}",
        chart_svg=svg,
    )]
    if positions:
        active = []
        for label, key in ((t("महादशा", "Mahadasha", "Mahadasha"), "mahadasha"), (t("अंतरदशा", "Antardasha", "Antardasha"), "antardasha")):
            row = summary.get(key) or {}
            planet = _pdf_planet(row["lord"], t) if row.get("lord") in _PLANET_NAMES else None
            if planet and row.get("local_start_date") and row.get("local_end_date"):
                first = date.fromisoformat(row["local_start_date"]).strftime("%d-%m-%Y")
                last = date.fromisoformat(row["local_end_date"]).strftime("%d-%m-%Y")
                connector = t("से", "to", "se")
                active.append(f"{planet} {label}  {first} {connector} {last}")
        pages.append(Chapter(
            t("जन्म के समय ग्रह कहाँ थे", "Planetary positions at birth", "Janm ke waqt grahon ki sthiti"),
            t("भाव जीवन के अलग-अलग हिस्सों को समझने के लिए इस्तेमाल किए जाते हैं।",
              "Each house represents a different area of life in this tradition.", "Kundli ka har bhav zindagi ke ek alag hisse se juda hai."),
            (), "\n".join(active) or t("अगले पन्नों पर इन स्थितियों की आसान भाषा में व्याख्या है।",
                                        "Read these positions alongside your consultation.", "In sthitiyon ko apne paramarsh ke saath padhein."),
            planet_rows=tuple(positions),
        ))
    return pages


def build_customer_chapters(payload: dict[str, Any], start: date, end: date) -> list[Chapter]:
    profile = payload["customer_details"]
    summary = payload.get("kundli_summary") or {}
    concerns = payload.get("customer_reported_problems") or []
    time_accuracy = profile.get("birth_time_accuracy")
    valid_time = bool(profile.get("birth_time") and time_accuracy != "unknown")
    moon = summary.get("moon_sign") if not summary.get("moon_sign_is_provisional") else None
    possible_moons = summary.get("possible_moon_signs") or []
    if len(possible_moons) == 1:
        moon = possible_moons[0]
    sign, strength, reflection = _MOON.get(moon, (
        None, "अपने व्यवहार के संकेत पहचानना",
        "अपने फैसलों की तीन मिसालें देखें। किस तरह का सहयोग, समय और जानकारी होने पर आपका निर्णय बेहतर हुआ?",
    ))
    categories = [_CATEGORY.get(row.get("category"), "general") for row in concerns]
    rising = _MOON.get(summary.get("ascendant")) if valid_time else None
    first_impression = (
        f"नई जिम्मेदारी या नए माहौल में «{rising[1]}» का तरीका भी आपके काम आ सकता है। {rising[2]}"
        if rising and rising[1] != strength
        else "तनाव में हम अक्सर अपना जाना-पहचाना तरीका और तेजी से अपनाते हैं। अगली मुश्किल में देखें कि आपको ज्यादा कोशिश की जरूरत है, साफ जानकारी की, या किसी की मदद की।"
    )
    work = _work_profile(profile, set(categories))
    main = categories[0] if categories else work
    second = categories[1] if len(categories) > 1 else ("money" if main != "money" else "routine")
    periods = _periods(payload) if valid_time else []
    edition_theme, edition_tip = _theme(periods, start, end)
    occupation = _short(profile.get("occupation"), 75)
    lucky = (payload.get("numerology") or {}).get("traditional_lucky_preferences") or {}
    lucky_numbers = lucky.get("lucky_numbers") or []
    lucky_colors = lucky.get("lucky_colors_hi") or lucky.get("lucky_colors") or []
    guide_note = ("शुभ अंक " + ", ".join(map(str, lucky_numbers)) + "। शुभ रंग " + ", ".join(lucky_colors)
                  + "। ये मूलांक की पारंपरिक पसंद हैं।") if lucky_numbers and lucky_colors else ""

    role = f"आपने अपना काम «{occupation}» बताया है। " if occupation else ""
    kundli_pages = _kundli_pages(payload)
    work_link = _placement_topic(payload, 10) if valid_time else None
    money_link = _placement_topic(payload, 11) if valid_time else None
    relationship_link = _placement_topic(payload, 7) if valid_time else None
    use_divisions = valid_time and time_accuracy in (None, "exact")
    career = _divisional_reading(payload, "D10", 10) if use_divisions else None
    relationship = _divisional_reading(payload, "D9", 7) if use_divisions else None
    calendar = _calendar_blocks(periods, start, end)
    work_titles = {
        "business": "बिज़नेस को आगे कैसे बढ़ाएँ?",
        "learning": "कौन-सी पढ़ाई आपके काम आएगी?",
        "work": "काम में अगला मौका कहाँ है?",
        "general": "किस तरह का काम आपको जमेगा?",
    }

    def concern_page(index: int, key: str, title: str) -> Chapter:
        theme, first, obstacle, metric = _PLAYBOOK[key]
        reported = concerns[index] if index < len(concerns) else {}
        description = "\n".join(filter(None, (
            _short(reported.get("title"), 78), _short(reported.get("description"), 175),
        )))
        intro = "आपकी बताई बात को एक छोटे, साफ कदम में बदलते हैं।" if reported else "इस विषय को अपनी मौजूदा जरूरत के अनुसार इस्तेमाल करें।"
        return Chapter(title, intro, (
            ("बात कहाँ अटकी है", description or theme),
            ("समाधान कहाँ से शुरू करें", first),
            ("रुकावट आए तो", obstacle),
        ), metric)

    chapters = [
        Chapter("पहले ये तीन बातें", f"{role}इस दौर की मुख्य बात है {edition_theme}।", (
            ("अभी कहाँ ध्यान दें", _PLAYBOOK[main][1]),
            ("आपके काम आने वाली ताकत", reflection),
            (("आपके शुभ अंक और रंग", guide_note) if guide_note else
             ("शुरुआत कहाँ से करें", "अपनी मुख्य चिंता वाला पेज खोलें। फिर कैलेंडर में अगली समीक्षा की तारीख देखें।")),
        ), _PLAYBOOK[main][3], layout="highlights"),
        Chapter("आपकी ताकत कब दिखती है?",
                f"{sign} चंद्र राशि में आपकी एक ताकत हो सकती है {strength}।" if sign else "किस परिस्थिति में आपका सबसे अच्छा काम सामने आता है?", (
            ("यह रोजमर्रा में कैसे दिख सकता है", reflection),
            ("नई स्थिति में आपका तरीका", first_impression),
            ("अपने अनुभव से जाँचें", "ऐसा एक दिन याद करें जब काम सहज रहा। आपने कितना समय रखा, किससे बात की और कौन-सा फैसला पहले लिया? उसमें से एक आदत दोहराएँ।"),
        ), "इस सप्ताह अपनी एक ताकत किसी खास काम में इस्तेमाल करें।"),
        Chapter("फैसले कैसे बेहतर लें", "जब जवाब साफ न हो, तो फैसले का छोटा हिस्सा पहले परखना मदद कर सकता है।", (
            ("निर्णय साफ करें", "लिखें कि फैसला क्या है और किस तारीख तक चाहिए। फिर दो विकल्प लिखें। दोनों में समय, पैसा और जिम्मेदारी की तुलना करें।"),
            ("एक प्रमाण जुटाएँ", _PLAYBOOK[work][1]),
            ("फैसला दोबारा कब देखें", "पहले से तय करें कि किस नतीजे पर आगे बढ़ेंगे और किस नतीजे पर रुकेंगे। किसी दबाव में समय बदलना पड़े तो कारण भी लिखें।"),
        ), "एक लंबित फैसले पर दो विकल्प और एक जाँच तय करें।"),
        Chapter("बीते अनुभवों से दिशा समझें", "आपके अपने अनुभव बताते हैं कि कौन-सी सलाह आपके लिए काम करती है।", (
            ("एक अच्छा मोड़", "एक ऐसा समय याद करें जब काम, पढ़ाई या घर की जिम्मेदारी में बदलाव काम आया। उसमें अपना कदम, किसी और का सहयोग और परिस्थितियाँ अलग-अलग लिखें।"),
            ("एक मुश्किल मोड़", "ऐसी स्थिति चुनें जो बार-बार लौटती दिखती हो। शुरुआत में क्या संकेत था? अगले मौके पर उसी संकेत पर एक छोटा काम पहले करें।"),
            ("आपने क्या सीखा", "देखें कि आपके किस स्वभाव या आदत से मुश्किल संभली। जिस आदत का फायदा दिखा, उसे अगली योजना में जानबूझकर जगह दें।"),
        ), "अपने अनुभव से एक आदत जारी रखने और एक आदत बदलने का फैसला करें।"),
        Chapter("इस दौर का कैलेंडर", "ये तारीखें ग्रह-दशा के बदलाव बताती हैं। इन्हें अपनी योजना फिर से देखने के लिए रखें।",
                calendar or (("अपनी समीक्षा की तारीख", "आपकी दशा का भरोसेमंद समय उपलब्ध नहीं है। 30 दिन बाद देखें कि कौन-सी कोशिश आगे बढ़ी।"),),
                "हर बदलाव पर पूछें। क्या जारी रखना है और किस बात पर नया फैसला लेना है?", layout="timeline"),
        concern_page(0, main, "आपकी पहली चिंता का समाधान" if concerns else "सबसे जरूरी काम चुनें"),
        concern_page(1, second, "दूसरी प्राथमिकता पर काम"),
        Chapter(work_titles[work], f"{role}देखें कि किस तरह की भूमिका या कोशिश पर समय लगाना ठीक रहेगा।", (
            ("आपके काम का सुराग", f"आपके लिए एक दिशा है {career[0]}। {career[1]}" if career else
             work_link or _PLAYBOOK[work][1]),
            ("इस बात को कैसे परखें", _PLAYBOOK[work][1] if career or work_link else _PLAYBOOK[work][2]),
            ("बड़ा फैसला लेने से पहले", "अभी के और नए विकल्प में काम, समय और ज़िम्मेदारी की तुलना करें। एक छोटा काम लेकर देखें कि नई दिशा आपको जँचती है या नहीं।"),
        ), _PLAYBOOK[work][3], layout="highlights"),
        Chapter("अवसर की जाँच और जोखिम की सीमा", "अच्छे मौके में शर्तें, समय और आपकी तैयारी तीनों फिट होने चाहिए।", (
            ("मौका कैसे परखें", "पूछें कि असल जिम्मेदारी क्या है, किसके पास फैसला है और नतीजे की पुष्टि कैसे होगी। अनुमान और तय शर्तें लिखकर अलग रखें।"),
            ("छोटा परीक्षण", {"business": "एक प्रस्ताव सीमित ग्राहकों को दें। बिक्री के साथ पैसा मिलने का समय और दोबारा खरीदने की वजह दर्ज करें।",
                              "learning": "लंबी प्रतिबद्धता से पहले एक छोटा अभ्यास पूरा करें और प्रतिक्रिया लें।"}.get(work, "पूरा काम बदलने से पहले नई जिम्मेदारी का एक छोटा हिस्सा लेकर देखें। उसकी अपेक्षाएँ लिखकर रखें।")),
            ("कब रुकें", "अगर शर्तें बदलें, जरूरी जानकारी न मिले या समय और लागत तय सीमा से बाहर जाने लगें, तो अगली प्रतिबद्धता से पहले समीक्षा करें।"),
        ), "परीक्षण शुरू करने से पहले समय और खर्च की सीमा लिखें।"),
        Chapter("पैसे और जिम्मेदारियों का संतुलन", "आज की जिम्मेदारियाँ सामने हों तो भविष्य का फैसला आसान होता है।", (
            ("कुंडली से संसाधनों का संकेत" if money_link else "आज की तस्वीर", money_link or _PLAYBOOK["money"][1]),
            ("अगर दबाव बढ़े", _PLAYBOOK["money"][2]),
            ("हर सप्ताह क्या देखें", "अगली देय तारीख, पिछले सप्ताह का बदला खर्च और आने वाला पैसा तीन अलग जगह लिखें। कमी दिखे तो उसी सप्ताह योजना पर बात करें।"),
        ), _PLAYBOOK["money"][3]),
        Chapter("रिश्तों में कौन-सी बात करें?", "एक छोटी, ईमानदार बातचीत से शुरुआत करें।", (
            ("आपके रिश्तों का सुराग", f"एक विषय जिस पर बात करना काम आ सकता है, वह है {relationship[0]}। {relationship[1]}"
             if relationship else relationship_link or _PLAYBOOK["relationships"][1]),
            ("इस समय किस बात पर ध्यान दें", edition_tip if calendar and relationship else _PLAYBOOK["relationships"][1]),
            ("अगर राय अलग हो", "पूछें, «इसमें तुम्हारे लिए सबसे ज़रूरी बात क्या है?» फिर अपनी एक ज़रूरत बताकर देखें कि किस छोटे बदलाव पर दोनों राज़ी हैं।"),
        ), _PLAYBOOK["relationships"][3], layout="highlights"),
        Chapter("अपनी ऊर्जा और समय संभालें", "बदलाव के साथ ऐसी दिनचर्या चुनें जिसे व्यस्त सप्ताह में भी निभा सकें।", (
            ("पहले पहचानें", _PLAYBOOK["routine"][1]),
            ("मदद कब लें", _PLAYBOOK["routine"][2]),
            ("आसान शुरुआत", "बड़ी योजना के बजाय दिन की एक शुरुआत और समाप्ति तय करें। बीच में एक समय जरूरी काम के लिए रखें और उसे पहले से साझा करें।"),
        ), _PLAYBOOK["routine"][3]),
    ]

    extra_chapters = [
        concern_page(index, categories[index], f"आपकी चिंता {index + 1} पर काम")
        for index in range(2, min(len(concerns), 5 - len(kundli_pages)))
    ]
    chapters[7:7] = extra_chapters
    span = (end - start).days
    middle, final_month = start + timedelta(days=span // 2), max(start, end - timedelta(days=30))
    horizons = (
        ("अगले 30 दिन", start, min(start + timedelta(days=30), end), "एक काम शुरू करें, एक बातचीत तय करें और एक नतीजा लिखें।", "पहले सात दिनों में पहला कदम पूरा करें।"),
        ("पहली कोशिश के बाद क्या देखें?", min(middle, start + timedelta(days=30)), middle, "पहली कोशिश पर प्रतिक्रिया लें। देखें कि बदलाव करने से क्या फर्क पड़ता है।", "एक नतीजा और अगली प्राथमिकता लिखें।"),
        ("अब किस काम को समय दें?", middle, max(middle, final_month), "जिस कोशिश से फर्क दिखा, उस पर समय दें। काम और घर की ज़िम्मेदारियाँ साथ देखकर योजना बनाएँ।", "एक ऐसी कोशिश चुनें जिस पर अगले दो हफ़्ते ध्यान देंगे।"),
        ("आख़िरी महीने में क्या पूरा करें?", final_month, end, "दूसरे काम शुरू करने से पहले देखें कि इस दौर में कौन-सा काम पूरा किया जा सकता है।", "एक ऐसा काम चुनें जिसका पूरा होना आप देख सकें।"),
        ("अगली योजना कैसे बनाएँ?", final_month, end, "इस दौर की एक अच्छी सीख और एक मुश्किल लिखें। आगे का फैसला दोनों को ध्यान में रखकर करें।", "अगले दौर के लिए एक लक्ष्य लिखें।"),
    )
    review_checks = (
        "पहले सप्ताह में समय नहीं मिला तो योजना का पहला कदम आधा करें और उसके लिए एक खास दिन चुनें।",
        "तीन कोशिशों के बाद भी प्रतिक्रिया न मिले तो तरीका बदलें। अगली कोशिश किसके साथ करेंगे, इसे लिखें।",
        "अगर बीच में जिम्मेदारी या आय बदले, तो बाकी अवधि की प्राथमिकता दोबारा तय करें।",
        "हर तिमाही पहला नतीजा देखें। लगातार दो समीक्षाओं में प्रगति न दिखे तो कारण समझकर दूसरा रास्ता परखें।",
        "अगर परिवार, काम या आपकी अपनी रुचि बदलती है, तो नई समय और खर्च सीमा के हिसाब से दीर्घकालीन योजना बदलें।",
    )
    for (title, begin, finish, strategy, action), review in zip(horizons, review_checks, strict=True):
        theme, tip = _theme(periods, begin, finish)
        chapters.append(Chapter(title, f"{_day(begin)} से {_day(finish)}। इस दौरान {theme} पर ध्यान दें।", (
            ("किस तरह का अवसर बन सकता है", tip),
            ("इस समय क्या करना उपयोगी होगा", strategy),
            ("अगर बात आगे न बढ़े", review),
        ), action))

    answer_blocks = []
    for answer in (payload.get("customer_question_answers") or [])[:3]:
        title = _short(answer.get("original_question"), 100)
        if not title:
            continue
        group = _CATEGORY.get(answer.get("question_category"), main)
        reading = career if group in ("work", "business") else relationship if group == "relationships" else None
        hint = f"कुंडली का एक इशारा है {reading[0]}। " if reading else ""
        checkpoint = _question_checkpoint(answer, group, start, end) if valid_time else ""
        answer_blocks.append((title, hint + _PLAYBOOK[group][3] + checkpoint))

    approved_remedies = [
        item for item in (payload.get("approved_customer_remedies") or [])
        if item.get("source_reference")
        and item.get("remedy_type") in {"mantra", "puja", "havan", "daan", "seva", "graha_shanti", "lal_kitab", "yantra"}
    ]
    remedy_blocks = tuple(
        (_short(item.get("remedy_name"), 75),
         f"{_short(item.get('instructions'), 140)}\nकिसलिए। {_short(item.get('traditional_purpose'), 80)}\n"
         f"स्रोत। {_short(item.get('source_reference'), 60)}")
        for item in approved_remedies[:2]
    )
    chapters.extend((
        Chapter("आपने पूछा, जवाब यहाँ है", "आपके सवाल, आपकी स्थिति और पहला कदम।",
                tuple(answer_blocks) or (("इस संस्करण के लिए सवाल", "अलग सवाल दर्ज नहीं हुआ है। लिखें कि किस चिंता पर जवाब, मदद या फैसला चाहिए।"),
                                         ("बात आगे कैसे बढ़े", _PLAYBOOK[main][1])),
                "जिस सवाल का जवाब सबसे पहले चाहिए, उसी से शुरुआत करें।", layout="highlights"),
        Chapter("90 दिनों की कार्ययोजना", f"तीन पड़ावों में अपनी प्राथमिकता पर काम करें। इस समय वह है {_PLAYBOOK[main][0]}।", (
            ("दिन 1 से 30 | स्थिति साफ करें", _PLAYBOOK[main][1]),
            ("दिन 31 से 60 | प्रतिक्रिया लेकर सुधारें", "पहले महीने के नतीजे से एक चीज चुनें जिसे बदलना है। उसी माप से अगली कोशिश जाँचें ताकि आप तुलना कर सकें।"),
            ("दिन 61 से 90 | फैसला लें", "तय करें कि काम जारी रखना है, तरीका बदलना है या रोकना है। कारण लिखें और जिस व्यक्ति पर असर होगा, उससे अगला कदम साझा करें।"),
        ), "पहला कदम और तीनों समीक्षा तारीखें कैलेंडर में रखें।"),
        Chapter("क्या बदला? फिर से देखें", "महीने के आखिर में इस पन्ने पर लौटें।", (
            ("क्या सच में आगे बढ़ा", "ऐसे दो नतीजे लिखें जो आप दिखा या समझा सकें। केवल व्यस्त रहना और काम आगे बढ़ना अलग बातें हैं।"),
            ("क्या अभी अटका है", "देखें कि जानकारी कम है, सहयोग चाहिए, समय कम है या योजना बड़ी है। एक पहचान किए हुए कारण पर अगला छोटा काम तय करें।"),
            ("अगले महीने का वादा", f"अपनी ताकत «{strength}» अगले कदम में इस्तेमाल करें। तय करें कि उसे कब करेंगे, किसके साथ और सफलता का कौन-सा संकेत देखेंगे।"),
        ), "एक पंक्ति लिखें। मेरा अगला कदम ______ है और इसे पूरा करने की तारीख ______ है।"),
    ))
    if remedy_blocks:
        chapters[-1] = Chapter("आपके लिए चुने गए उपाय", "ये आपकी कुंडली के लिए ज्योतिषी से मंज़ूर पारंपरिक उपाय हैं।",
                               remedy_blocks, "आस्था और सुविधा के अनुसार अपनाएँ। इनके नतीजे की गारंटी नहीं है。",
                               layout="highlights")
    if not kundli_pages and payload.get("date_based_planets"):
        source = payload["date_based_planets"]
        blocks = tuple(
            (_PLANET_NAMES[planet], " / ".join(_MOON.get(value, (value,))[0] for value in signs))
            for planet, signs in source.items() if planet in _PLANET_NAMES
        )
        kundli_pages = [Chapter(
            "जन्म तारीख से दिखने वाली राशियाँ", "जन्म समय अज्ञात है। जिन ग्रहों की राशि उस दिन बदली, उनकी दोनों संभावित राशियाँ दी हैं।",
            blocks, "लग्न, भाव और दशा की तारीखों के लिए जन्म समय चाहिए।", layout="date_chart",
        )]
    return kundli_pages + chapters


def render_direct_birth_guide(
    birth: AstroBirthInput, result: dict[str, Any], *, name: str, place: str, topics: list[str],
    reported_event: str = "", current_question: str = "", purchase_review: dict[str, Any] | None = None,
    language: Literal["hi", "en", "hinglish"] = "hi",
    edition_months: int = 12,
    astrologer_name: str | None = None,
    company_name: str = "ideologyby_osho",
) -> bytes:
    """Render a localized direct consultation using computed chart evidence."""
    t = ConsultationLanguage(language)
    details = result.get("details") or {}
    chart = details.get("chart") or {}
    dasha = details.get("vimshottari_dasha") or {}
    moon = (chart.get("planets") or {}).get("Moon") or {}
    zone = ZoneInfo(birth.iana_timezone)
    start = datetime.now(zone).date()
    known = result["birth_time_known"]
    accuracy = result["birth_time_accuracy"]
    asc_deg = chart.get("ascendant_degree")
    if not isinstance(asc_deg, (int, float)) and isinstance(chart.get("ascendant_longitude"), (int, float)):
        asc_deg = float(chart["ascendant_longitude"]) % 30
    asc_deg_str = f"{asc_deg:.2f}°" if isinstance(asc_deg, (int, float)) else "—"
    aya_raw = chart.get("ayanamsa_mode") or birth.ayanamsa.value
    aya_mode = t("लाहिड़ी", str(aya_raw), str(aya_raw)) if str(aya_raw).lower() == "lahiri" else str(aya_raw)
    aya_val = chart.get("ayanamsa_value")
    aya_str = f"{aya_mode} ({aya_val:.2f}°)" if isinstance(aya_val, (int, float)) else aya_mode
    acc_lbl = {
        "exact": t("सटीक समय", "exact", "sateek samay"),
        "estimated": t("अनुमानित समय", "estimated", "anumanit samay"),
        "unknown": t("समय अज्ञात", "unknown", "samay agyaat"),
    }.get(accuracy, accuracy)
    payload = {
        "customer_details": {
            "name": name or t("जन्म विवरण", "Birth details", "Janm ki details"),
            "company_name": company_name or "ideologyby_osho",
            "astrologer_name": astrologer_name or t("पंजीकृत ज्योतिष परामर्शदाता", "Assigned Consultation Astrologer", "Panjikrit Jyotishi"),
            "date_of_birth": birth.date_of_birth.isoformat(),
            "birth_place": place,
            "birth_time": birth.birth_time.isoformat() if known and birth.birth_time else None,
            "birth_time_accuracy": accuracy,
            "birth_time_accuracy_label": acc_lbl,
            "coordinates": f"{birth.latitude:.4f}°N, {birth.longitude:.4f}°E",
            "timezone": birth.iana_timezone,
            "ayanamsa": aya_str,
            "ascendant_degree": asc_deg_str,
            "location_note": t("जन्म समय अनुमानित है। लग्न, भाव और दशा बदल सकते हैं।",
                               "The birth time is estimated. The ascendant, houses and dasha periods may change.",
                               "Janm samay anumanit hai. Lagna, bhav aur dasha badal sakte hain.") if accuracy == "estimated" else "",
        },
        "edition_months": edition_months,
        "kundli_summary": {
            "ascendant": result.get("ascendant"), "possible_moon_signs": result["moon_signs"],
            "moon_sign": moon.get("rashi_name"), "nakshatra": moon.get("nakshatra_name"),
            "nakshatra_pada": moon.get("pada"),
            "mahadasha": period_for_display(dasha.get("current_mahadasha") or {}, zone),
            "antardasha": period_for_display(dasha.get("current_antardasha") or {}, zone),
        },
        "kundli": {"bhavas": details.get("bhavas"), "chart_layouts": {"north_indian_svg": details.get("north_indian_svg")}},
        "planetary_positions": [{"planet": name, **row} for name, row in (chart.get("planets") or {}).items()],
        "date_based_planets": result["planets"] if not known else None,
        "divisional_charts": details.get("shodashavarga"),
        "antardasha_timeline": [{"mahadasha": major["lord"], **period_for_display(minor, zone)} for major in dasha.get("mahadashas", [])
                                for minor in major["antardashas"]],
        "numerology": {"traditional_lucky_preferences": result["numerology"]},
        "topics": topics,
    }
    end = add_months_exact(start, edition_months)
    from app.modules.reports.consultation_reading import build_consultation_chapters

    chapters = build_consultation_chapters(payload, details, start, end, reported_event=reported_event,
                                     current_question=current_question, purchase_review=purchase_review or {}, t=t)
    return render_customer_life_guide(payload, start=start, end=end, consultation_chapters=chapters, language=language)


def render_customer_life_guide(
    payload: dict[str, Any], *, start: date, end: date, consultation_chapters: list[Chapter] | None = None,
    language: Literal["hi", "en", "hinglish"] = "hi",
) -> bytes:
    """Render readable A5 pages with Devanagari shaping and explicit pagination."""
    ink, teal, gold, muted = (30, 33, 56), (41, 34, 76), (161, 94, 45), (85, 80, 102)
    orchid, pale_gold, lilac = (89, 57, 121), (248, 224, 171), (239, 231, 248)
    t = ConsultationLanguage(language)

    class GuidePDF(FPDF):
        def header(self) -> None:
            self.set_fill_color(250, 248, 241)
            self.rect(0, 0, self.w, self.h, "F")

        def footer(self) -> None:
            if self.page_no() == 1:
                return
            self.set_draw_color(215, 206, 183)
            self.line(13, 194, 135, 194)
            self.set_xy(13, 196)
            self.set_font("Guide", size=8)
            self.set_text_color(*muted)
            self.cell(97, 6, t("व्यक्तिगत जीवन मार्गदर्शिका", "Personal Kundli consultation", "Aapki kundli ka paramarsh"))
            self.cell(25, 6, str(self.page_no()), align="R")

    regular = next((path for path in _FONT_REGULAR_CANDIDATES if path.is_file() and "DejaVu" not in path.name), None)
    bold_font = next((path for path in _FONT_BOLD_CANDIDATES if path.is_file() and "DejaVu" not in path.name), regular)
    if regular is None or bold_font is None:
        raise FPDFException("A Devanagari font is required for the Hindi customer edition.")

    pdf = GuidePDF(format=(148, 210))
    pdf.set_margins(13, 14, 13)
    pdf.set_auto_page_break(False)
    pdf.add_font("Guide", "", str(regular))
    pdf.add_font("Guide", "B", str(bold_font))
    pdf.set_text_shaping(True)

    def text(body: str, size: float, *, bold: bool = False, color: tuple[int, int, int] = ink, lead: float = 5.3) -> None:
        pdf.set_font("Guide", "B" if bold else "", size)
        pdf.set_text_color(*color)
        pdf.multi_cell(0, lead, body, align="L", new_x="LMARGIN", new_y="NEXT")

    person = payload["customer_details"]
    chapters = consultation_chapters if consultation_chapters is not None else build_customer_chapters(payload, start, end)
    pdf.set_title(t("आपकी कुंडली का परामर्श", "Your Kundli Consultation", "Aapki Kundli Ka Paramarsh")
                  if consultation_chapters else "आपकी कुंडली, आपकी कहानी")
    pdf.set_lang({"hi": "hi", "en": "en", "hinglish": "hi-Latn"}[language])
    pdf.set_author("ideologyby_osho")
    pdf.add_page()
    pdf.set_fill_color(*teal)
    pdf.rect(0, 0, 148, 136, "F")
    pdf.set_draw_color(116, 88, 150)
    for diameter in (42, 58, 74):
        pdf.ellipse(123 - diameter / 2, 43 - diameter / 2, diameter, diameter)
    pdf.set_fill_color(*pale_gold)
    pdf.rect(13, 32, 19, 0.7, "F")
    pdf.set_y(21)
    text(person.get("company_name") or "ideologyby_osho", 10, color=(237, 211, 158))
    pdf.ln(25)
    cover_title = t("आपकी कुंडली\nका परामर्श", "Your Kundli\nConsultation", "Aapki Kundli\nKa Paramarsh") if consultation_chapters else (
        "आपकी कुंडली,\nआपकी कहानी" if chapters[0].chart_svg else "आपकी ज़िंदगी,\nआपका अगला कदम"
    )
    text(cover_title, 30, bold=True, color=(255, 248, 230), lead=14.0)
    pdf.ln(6)
    text(_short(person.get("name"), 105), 17, color=(237, 211, 158), lead=8.0)
    if person.get("astrologer_name"):
        text(t(f"समीक्षक ज्योतिषी: {person['astrologer_name']}", f"Astrologer: {person['astrologer_name']}",
               f"Jyotishi: {person['astrologer_name']}"), 9.5, color=(225, 210, 245), lead=5.0)
    pdf.set_y(141 if consultation_chapters else 144)
    consulted_on = _consultation_date(start, t)
    ed_mo = payload.get("edition_months")
    ed_suffix = t(f" ({ed_mo} माह)", f" ({ed_mo}-Month Edition)", f" ({ed_mo} Maah)") if consultation_chapters and ed_mo else ""
    edition = t(f"परामर्श की तारीख  |  {consulted_on}{ed_suffix}", f"Consultation date  |  {consulted_on}{ed_suffix}",
                f"Paramarsh ki tareekh  |  {consulted_on}{ed_suffix}") if consultation_chapters else f"संस्करण अवधि  |  {start:%d-%m-%Y} से {end:%d-%m-%Y}"
    text(edition, 11, bold=True, color=teal)
    pdf.ln(4 if consultation_chapters else 5)
    birth_date = person.get("date_of_birth")
    fields = [date.fromisoformat(birth_date).strftime("%d-%m-%Y") if birth_date else None,
              (person.get("birth_time") or "")[:5],
              (person.get("birth_time_accuracy_label") or person.get("birth_time_accuracy")) if consultation_chapters else None,
              _short(person.get("birth_place"), 100)]
    if any(fields):
        text(t("जन्म विवरण  |  ", "Birth details  |  ", "Janm ki details  |  ") + "  ·  ".join(field for field in fields if field), 9.5 if consultation_chapters else 10, color=muted)
    if consultation_chapters and person.get("coordinates"):
        lagna_lbl = t("लग्न अंश", "Lagna", "Lagna")
        meta_line = f"{person['coordinates']}  ·  {person.get('timezone', '')}  ·  {person.get('ayanamsa', '')}  ·  {lagna_lbl} {person.get('ascendant_degree', '—')}"
        text(meta_line, 8.2, color=muted, lead=4.2)
    pdf.ln(3 if consultation_chapters else 4)
    text(t("जन्म कुंडली, भूत-वर्तमान-भविष्य दशा, गोचर एवं प्रमाणित पारंपरिक उपायों का समग्र विवरण।",
           "Work, relationships and the questions on your mind. Start where you need an answer.",
           "Janm kundli, dasha, gochar aur paramparik upayon ka poora vivaran.") if consultation_chapters else
         "काम, रिश्ते और आपके मन के सवाल। शुरुआत वहीं से करें जहाँ जवाब चाहिए।",
         11 if consultation_chapters else 12, bold=True, color=teal, lead=5.4 if consultation_chapters else 6)

    pdf.add_page()
    text(t("आप क्या जानना चाहते हैं?", "What would you like to explore?", "Aap kya jaana chahte hain?"),
         18 if len(chapters) > 22 else (19 if len(chapters) > 20 else 21), bold=True, color=teal, lead=8.5 if len(chapters) > 22 else 11)
    pdf.ln(2.5)
    if len(chapters) > 22:
        half = (len(chapters) + 1) // 2
        row_h = min(5.4, 134.0 / max(1, half))
        top_y = pdf.get_y()
        for idx, chapter in enumerate(chapters):
            col = 0 if idx < half else 1
            row = idx if idx < half else idx - half
            x_col = 13 + col * 63
            y_row = top_y + row * row_h
            pdf.set_xy(x_col, y_row)
            pdf.set_text_color(*ink)
            short_t = _short(chapter.title, 36)
            pdf.set_font("Guide", size=7.1)
            if pdf.get_string_width(short_t) > 52.0:
                pdf.set_font("Guide", size=6.4)
            pdf.cell(53, row_h, short_t)
            pdf.set_text_color(*gold)
            pdf.cell(8, row_h, f"{idx + 3:02}", align="R")
        pdf.set_y(top_y + half * row_h + 2.5)
    else:
        toc_row_h = 5.7
        for page, chapter in enumerate(chapters, 3):
            pdf.set_font("Guide", size=10)
            if pdf.get_string_width(chapter.title) > 103:
                pdf.set_font("Guide", size=9)
            pdf.set_text_color(*ink)
            pdf.cell(107, toc_row_h, chapter.title)
            pdf.set_text_color(*gold)
            pdf.cell(15, toc_row_h, f"{page:02}", align="R", new_x="LMARGIN", new_y="NEXT")
        pdf.ln(3)
    text(t("जन्म विवरण से मिली पारंपरिक पढ़त को अपने अनुभव और वास्तविक जानकारी के साथ इस्तेमाल करें। भविष्य की बातें संभावनाएँ हैं।",
           "Read these traditional interpretations alongside your own experience. Future themes are possibilities.",
           "Is paramparik padhat ko apne tajurbe ke saath dekhein. Aage ki baatein sambhavit vishay hain."),
         8.5 if len(chapters) > 22 else 9, color=muted, lead=4.4)

    detailed = consultation_chapters is not None
    for chapter in chapters:
        pdf.add_page()
        colors = {
            "story": (teal, (255, 248, 230), pale_gold),
            "highlights": (lilac, teal, orchid),
            "timeline": (orchid, (255, 248, 230), pale_gold),
            "date_chart": (teal, (255, 248, 230), pale_gold),
        }
        background, heading_ink, intro_ink = colors[chapter.layout]
        is_special = bool(chapter.chart_svg or chapter.planet_rows or chapter.charts_grid or chapter.table_rows or chapter.layout == "date_chart")
        dense = detailed and not is_special
        banner_h = 28 if chapter.charts_grid else (30 if chapter.table_rows else (34 if dense else 49))
        pdf.set_fill_color(*background)
        pdf.rect(0, 0, 148, banner_h, "F")
        pdf.set_y(6.5 if (dense or chapter.charts_grid or chapter.table_rows) else 12)
        t_sz = 15 if (dense or chapter.charts_grid or chapter.table_rows) else 21
        text(chapter.title, t_sz, bold=True, color=heading_ink, lead=7.0 if t_sz < 20 else 10)
        pdf.ln(1 if t_sz < 20 else 2)
        text(chapter.intro, 8.4 if t_sz < 20 else 10.7, color=intro_ink, lead=3.9 if t_sz < 20 else 5.8)
        pdf.set_y(max((banner_h + 3) if t_sz < 20 else 56, pdf.get_y() + (3 if t_sz < 20 else 8)))

        if chapter.chart_svg:
            pdf.image(BytesIO(chapter.chart_svg.encode("utf-8")), x="C", y=52, w=98)
            pdf.set_y(151)

        if chapter.charts_grid:
            grid_top = max(31.5, pdf.get_y())
            for g_i, (g_title, g_cap, g_svg) in enumerate(chapter.charts_grid[:4]):
                col = g_i % 2
                row = g_i // 2
                cx = 13 + col * 63
                cy = grid_top + row * 61
                pdf.set_xy(cx, cy)
                pdf.set_font("Guide", "B", 7.8)
                pdf.set_text_color(*teal)
                pdf.cell(59, 4.0, _short(g_title, 34), align="C")
                pdf.image(BytesIO(g_svg.encode("utf-8")), x=cx + 5.5, y=cy + 4.3, w=48)
                pdf.set_xy(cx, cy + 53.0)
                pdf.set_font("Guide", size=6.6)
                pdf.set_text_color(*muted)
                pdf.multi_cell(59, 3.1, g_cap, align="C")
            pdf.set_y(grid_top + ((len(chapter.charts_grid) + 1) // 2) * 61 + 1)

        if chapter.table_rows and chapter.table_headers:
            row_h = min(7.2, max(5.6, 108.0 / max(1, len(chapter.table_rows) + 1)))
            pdf.set_fill_color(238, 231, 210)
            pdf.set_font("Guide", "B", 7.8)
            pdf.set_text_color(*teal)
            for lbl_h, w_h in zip(chapter.table_headers, chapter.table_widths, strict=True):
                pdf.cell(w_h, row_h, lbl_h, fill=True)
            pdf.ln()
            pdf.set_font("Guide", size=7.4)
            pdf.set_text_color(*ink)
            for r_idx, r_vals in enumerate(chapter.table_rows):
                pdf.set_fill_color(244, 241, 231)
                for val_r, w_r in zip(r_vals, chapter.table_widths, strict=True):
                    pdf.cell(w_r, row_h, _short(str(val_r), int(w_r * 0.95) + 4), fill=r_idx % 2 == 0)
                pdf.ln()

        if chapter.planet_rows:
            pdf.set_fill_color(238, 231, 210)
            pdf.set_font("Guide", "B", 11)
            pdf.set_text_color(*teal)
            widths = (31, 43, 23, 25)
            labels = (t("ग्रह", "Planet", "Grah"), t("राशि", "Sign", "Rashi"), t("भाव", "House", "Bhav"), t("अंश", "Degree", "Ansh"))
            for label, width in zip(labels, widths, strict=True):
                pdf.cell(width, 8, label, fill=True)
            pdf.ln()
            pdf.set_font("Guide", size=10.5)
            for index, values in enumerate(chapter.planet_rows):
                pdf.set_fill_color(244, 241, 231)
                for value, width in zip(values, widths, strict=True):
                    pdf.cell(width, 8, value, fill=index % 2 == 0)
                pdf.ln()

        for heading, body in chapter.blocks:
            if chapter.layout == "date_chart":
                pdf.set_font("Guide", "B", 11)
                pdf.set_text_color(*teal)
                pdf.cell(35, 8, heading)
                text(body, 11, lead=8)
                continue
            if chapter.layout in {"highlights", "timeline"}:
                pdf.set_fill_color(*pale_gold)
                pdf.rect(13, pdf.get_y() + 0.8, 1.2, 3.6 if dense else 4.1, "F")
                pdf.set_x(17)
            text(heading, 9.8 if dense else 12.1, bold=True, color=teal, lead=4.5 if dense else 5.8)
            text(body, 8.6 if dense else 11, lead=3.95 if dense else 5.6)
            pdf.ln(1.8 if dense else 3.8)
        compact_box = dense or bool(chapter.charts_grid or chapter.table_rows)
        action_sz = 8.4 if compact_box else 10.5
        action_lead = 3.9 if compact_box else 5.6
        pdf.set_font("Guide", size=action_sz)
        action_lines = pdf.multi_cell(114, action_lead, chapter.action, dry_run=True, output=MethodReturnValue.LINES)
        height = (11 if compact_box else 15) + len(action_lines) * action_lead
        floor_y = (160 if chapter.layout != "story" else 162) if compact_box else (152 if chapter.layout != "story" else 156)
        y = max(floor_y, pdf.get_y() + 1.5)
        if y + height > 192:
            raise FPDFException(f"Customer chapter exceeds its layout: {chapter.title}")
        pdf.set_fill_color(*lilac if chapter.layout == "highlights" else (249, 234, 198))
        pdf.rect(13, y, 122, height, "F")
        pdf.set_draw_color(*gold)
        pdf.set_line_width(0.7)
        pdf.line(13, y, 13, y + height)
        pdf.set_xy(17, y + (2.5 if compact_box else 4))
        pdf.set_font("Guide", "B", 8.8 if compact_box else 10)
        pdf.set_text_color(*teal)
        note_label = t("चार्ट कैसे पढ़ें", "How to read the chart", "Chart kaise padhein") if chapter.chart_svg else (
            t("वर्तमान समय", "Current periods", "Abhi ki dasha") if chapter.planet_rows else (
                t("शास्त्रीय सारांश एवं मार्गदर्शन", "Jyotish Summary & Guidance", "Jyotish Saaransh aur Margdarshan")
                if detailed else "आपका अगला कदम"
            )
        )
        pdf.cell(114, 5 if compact_box else 6, note_label)
        pdf.set_xy(17, y + (8 if compact_box else 11.5))
        pdf.set_font("Guide", size=action_sz)
        pdf.set_text_color(*ink)
        pdf.multi_cell(114, action_lead, chapter.action, align="L")
    return bytes(pdf.output())
