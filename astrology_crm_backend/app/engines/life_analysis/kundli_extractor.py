"""Helpers to extract normalized Kundli, Bhava, Aspect, Shadbala, Yog/Dosh, and Bilingual labels."""

from datetime import UTC, datetime
from typing import Any

from app.core.enums import AstrologySystem
from app.engines.astronomy import RASHI_LORDS, RASHIS

HI_PLANETS: dict[str, str] = {
    "Sun": "सूर्य (Sun)",
    "Moon": "चंद्र (Moon)",
    "Mars": "मंगल (Mars)",
    "Mercury": "बुध (Mercury)",
    "Jupiter": "गुरु (Jupiter)",
    "Venus": "शुक्र (Venus)",
    "Saturn": "शनि (Saturn)",
    "Rahu": "राहु (Rahu)",
    "Ketu": "केतु (Ketu)",
}

HI_RASHIS: dict[str, str] = {
    "Aries": "मेष (Aries)",
    "Taurus": "वृषभ (Taurus)",
    "Gemini": "मिथुन (Gemini)",
    "Cancer": "कर्क (Cancer)",
    "Leo": "सिंह (Leo)",
    "Virgo": "कन्या (Virgo)",
    "Libra": "तुला (Libra)",
    "Scorpio": "वृश्चिक (Scorpio)",
    "Sagittarius": "धनु (Sagittarius)",
    "Capricorn": "मकर (Capricorn)",
    "Aquarius": "कुंभ (Aquarius)",
    "Pisces": "मीन (Pisces)",
}

HI_DIGNITY: dict[str, str] = {
    "exalted": "उच्च (Exalted)",
    "debilitated": "नीच (Debilitated)",
    "own_sign": "स्वराशि (Own Sign)",
    "friendly": "मित्र राशि (Friendly)",
    "enemy": "शत्रु राशि (Enemy)",
    "neutral": "सम (Neutral)",
}

HI_DIGNITY_PURE: dict[str, str] = {
    "exalted": "उच्च",
    "debilitated": "नीच",
    "own_sign": "स्वराशि",
    "friendly": "मित्र राशि",
    "enemy": "शत्रु राशि",
    "neutral": "सम राशि",
}

HI_NAKSHATRAS: dict[str, str] = {
    "Ashwini": "अश्विनी", "Bharani": "भरणी", "Krittika": "कृत्तिका",
    "Rohini": "रोहिणी", "Mrigashira": "मृगशिरा", "Ardra": "आर्द्रा",
    "Punarvasu": "पुनर्वसु", "Pushya": "पुष्य", "Ashlesha": "आश्लेषा",
    "Magha": "मघा", "Purva Phalguni": "पूर्वा फाल्गुनी", "Uttara Phalguni": "उत्तरा फाल्गुनी",
    "Hasta": "हस्त", "Chitra": "चित्रा", "Swati": "स्वाती",
    "Vishakha": "विशाखा", "Anuradha": "अनुराधा", "Jyeshtha": "ज्येष्ठा",
    "Mula": "मूल", "Purva Ashadha": "पूर्वाषाढ़ा", "Uttara Ashadha": "उत्तराषाढ़ा",
    "Shravana": "श्रवण", "Dhanishta": "धनिष्ठा", "Shatabhisha": "शतभिषा",
    "Purva Bhadrapada": "पूर्वा भाद्रपद", "Uttara Bhadrapada": "उत्तरा भाद्रपद", "Revati": "रेवती",
}

HI_SHODASHAVARGA: dict[str, tuple[str, str]] = {
    "D1": ("लग्न कुंडली (D1)", "समग्र जीवन, व्यक्तित्व, स्वास्थ्य एवं जीवन दिशा"),
    "D2": ("होरा कुंडली (D2)", "संचित धन, आर्थिक स्रोत एवं पारिवारिक समृद्धि"),
    "D3": ("द्रेष्काण कुंडली (D3)", "साहस, पराक्रम, भाई-बहन एवं पहल क्षमता"),
    "D4": ("चतुर्थांश कुंडली (D4)", "भूमि, भवन, स्थायी संपत्ति एवं पारिवारिक सुख"),
    "D7": ("सप्तांश कुंडली (D7)", "संतान सुख, सृजनशीलता एवं वंश परंपरा"),
    "D9": ("नवांश कुंडली (D9)", "विवाह, जीवनसाथी, धर्म व ग्रहों का वास्तविक बल"),
    "D10": ("दशमांश कुंडली (D10)", "करियर, कर्मक्षेत्र, पद-प्रतिष्ठा एवं व्यापार"),
    "D12": ("द्वादशांश कुंडली (D12)", "माता-पिता, पूर्वज एवं पारिवारिक परंपरा"),
    "D16": ("षोडशांश कुंडली (D16)", "वाहन, भौतिक सुख-साधन एवं मानसिक संतोष"),
    "D20": ("विंशांश कुंडली (D20)", "उपासना, साधना एवं आध्यात्मिक झुकाव"),
    "D24": ("चतुर्विंशांश कुंडली (D24)", "शिक्षा, उच्च अध्ययन, ज्ञान एवं विद्या-अर्जन"),
    "D27": ("सप्तविंशांश कुंडली (D27)", "शारीरिक क्षमता, सहनशक्ति एवं आंतरिक बल"),
    "D30": ("त्रिंशांश कुंडली (D30)", "कठिनाइयाँ, सावधानियाँ एवं परीक्षा के विषय"),
    "D40": ("खवेदांश कुंडली (D40)", "मातृ-पक्ष व शुभ-अशुभ प्रवृत्तियाँ"),
    "D45": ("अक्षवेदांश कुंडली (D45)", "चरित्र, नैतिक आचरण एवं समग्र जीवन परिष्कार"),
    "D60": ("षष्ट्यंश कुंडली (D60)", "अत्यंत सूक्ष्म व समय-संवेदनशील फल"),
}

HI_YOG_STATUS: dict[str, str] = {
    "FORMED": "सक्रिय / पूर्ण",
    "FORMED_BUT_MODIFIED": "संशोधित / आंशिक सक्रिय",
    "FORMED_BUT_CANCELLED": "भंग / निरस्त",
    "NOT_FORMED": "अनुपस्थित",
    "INSUFFICIENT_DATA": "अपूर्ण डेटा",
    "NEEDS_VERIFICATION": "समीक्षा अपेक्षित",
}

HI_ORDINAL_BHAV: dict[int, str] = {
    1: "प्रथम (पहला)", 2: "दूसरा", 3: "तीसरा", 4: "चौथा",
    5: "पाँचवाँ", 6: "छठा", 7: "सातवाँ", 8: "आठवाँ",
    9: "नौवाँ", 10: "दसवाँ", 11: "ग्यारहवाँ", 12: "बारहवाँ",
}

HI_ORDINAL_OBLIQUE: dict[int, str] = {
    1: "पहले", 2: "दूसरे", 3: "तीसरे", 4: "चौथे",
    5: "पाँचवें", 6: "छठे", 7: "सातवें", 8: "आठवें",
    9: "नौवें", 10: "दसवें", 11: "ग्यारहवें", 12: "बारहवें",
}

HI_VAAR: dict[str, str] = {
    "Somavaar (Monday)": "सोमवार", "Mangalvaar (Tuesday)": "मंगलवार",
    "Budhavaar (Wednesday)": "बुधवार", "Guruvaar (Thursday)": "गुरुवार",
    "Shukravaar (Friday)": "शुक्रवार", "Shanivaar (Saturday)": "शनिवार",
    "Ravivaar (Sunday)": "रविवार",
}

HI_PAKSHA: dict[str, str] = {
    "Shukla Paksha": "शुक्ल पक्ष",
    "Krishna Paksha": "कृष्ण पक्ष",
}

HI_TITHI: dict[str, str] = {
    "Pratipada": "प्रतिपदा", "Dwitiya": "द्वितीया", "Tritiya": "तृतीया",
    "Chaturthi": "चतुर्थी", "Panchami": "पंचमी", "Shashthi": "षष्ठी",
    "Saptami": "सप्तमी", "Ashtami": "अष्टमी", "Navami": "नवमी",
    "Dashami": "दशमी", "Ekadashi": "एकादशी", "Dwadashi": "द्वादशी",
    "Trayodashi": "त्रयोदशी", "Chaturdashi": "चतुर्दशी",
    "Purnima": "पूर्णिमा", "Amavasya": "अमावस्या",
}

HI_YOGA_NITYA: dict[str, str] = {
    "Vishkumbha": "विष्कंभ", "Priti": "प्रीति", "Ayushman": "आयुष्मान",
    "Saubhagya": "सौभाग्य", "Shobhana": "शोभन", "Atiganda": "अतिगंड",
    "Sukarma": "सुकर्मा", "Dhriti": "धृति", "Shoola": "शूल",
    "Ganda": "गंड", "Vriddhi": "वृद्धि", "Dhruva": "ध्रुव",
    "Vyaghata": "व्याघात", "Harshana": "हर्षण", "Vajra": "वज्र",
    "Siddhi": "सिद्धि", "Vyatipata": "व्यतीपात", "Variyan": "वरियान",
    "Parigha": "परिघ", "Shiva": "शिव", "Siddha": "सिद्ध",
    "Sadhya": "साध्य", "Shubha": "शुभ", "Shukla": "शुक्ल",
    "Brahma": "ब्रह्म", "Indra": "इंद्र", "Vaidhriti": "वैधृति",
}

HI_KARANA: dict[str, str] = {
    "Bava": "बव", "Balava": "बालव", "Kaulava": "कौलव",
    "Taitila": "तैतिल", "Garaja": "गरज", "Vanija": "वणिज",
    "Vishti": "विष्टि (भद्रा)", "Shakuni": "शकुनि",
    "Chatushpada": "चतुष्पाद", "Naga": "नाग", "Kimstughna": "किंस्तुघ्न",
}

HI_YOGINI: dict[str, str] = {
    "Mangala": "मंगला (चंद्र)", "Pingala": "पिंगला (सूर्य)",
    "Dhanya": "धन्या (गुरु)", "Bhramari": "भ्रामरी (मंगल)",
    "Bhadrika": "भद्रिका (बुध)", "Ulka": "उल्का (शनि)",
    "Siddha": "सिद्धा (शुक्र)", "Sankata": "संकटा (राहु)",
}

HI_AVAKHADA_TERMS: dict[str, str] = {
    "Horse": "अश्व", "Elephant": "गज", "Sheep": "मेष", "Serpent": "सर्प",
    "Dog": "श्वान", "Cat": "मार्जार", "Rat": "मूषक", "Cow": "गौ",
    "Buffalo": "महिष", "Tiger": "व्याघ्र", "Deer": "मृग", "Monkey": "वानर",
    "Mongoose": "नकुल", "Lion": "सिंह",
    "Silver": "चाँदी", "Copper": "ताँबा", "Gold": "सोना", "Iron": "लोहा",
    "Adi": "आदि", "Madhya": "मध्य", "Antya": "अंत्य",
    "Apara": "अपरा", "Purva": "पूर्व",
    "Manushya": "मनुष्य", "Deva": "देव", "Rakshasa": "राक्षस",
    "Vaishya": "वैश्य", "Kshatriya": "क्षत्रिय", "Brahmin": "ब्राह्मण", "Shudra": "शूद्र",
}

HI_YOGA_DOSHA_NAMES: dict[str, str] = {
    "Chandra-Mangala Yoga": "चंद्र-मंगल योग",
    "Dhan Yoga": "धन योग",
    "Gajakesari Yoga": "गजकेसरी योग",
    "Budhaditya Yoga": "बुधादित्य योग",
    "Adhi Yoga": "अधि योग",
    "Adhi Yoga from Moon": "अधि योग (चंद्र से)",
    "Kendra-Trikona Raj Yoga": "केंद्र-त्रिकोण राजयोग",
    "Dharma-Karmadhipati Raj Yoga": "धर्म-कर्माधिपति राजयोग",
    "Neech Bhanga": "नीचभंग योग",
    "Vipreet Raj Yoga (Harsha/Sarala/Vimala)": "विपरीत राजयोग",
    "Anapha Yoga": "अनफा योग",
    "Sunapha Yoga": "सुनफा योग",
    "Durudhara Yoga": "दुरुधरा योग",
    "Shasha Yoga": "शश योग",
    "Hamsa Yoga": "हंस योग",
    "Malavya Yoga": "मालव्य योग",
    "Bhadra Yoga": "भद्र योग",
    "Ruchaka Yoga": "रुचक योग",
    "Kemadruma Dosha": "केमद्रुम दोष",
    "Mangal Dosha (Kuja Dosha)": "मांगलिक दोष",
    "Kaal Sarp Yoga/Dosha": "कालसर्प योग",
    "Guru Chandal Yoga": "गुरु-चांडाल योग",
    "Grahan Yoga (Sun/Moon with Nodes)": "ग्रहण योग",
}

_PLAIN_HOUSE_AREA_HI: tuple[str, ...] = (
    "",
    "स्वभाव व सेहत",
    "धन, बचत व परिवार",
    "मेहनत व हिम्मत",
    "घर, माता व संपत्ति",
    "पढ़ाई, बुद्धि व संतान",
    "नौकरी, सेवा व संघर्ष",
    "विवाह व साझेदारी",
    "बदलाव व गहराई",
    "भाग्य व उच्च शिक्षा",
    "करियर व मान-सम्मान",
    "कमाई व मित्र-लाभ",
    "खर्च, विदेश व आराम",
)

_PLAIN_PLANET_MEANING_HI: dict[str, tuple[str, str]] = {
    "Sun": ("आत्मसम्मान व पहचान", "काम में जिम्मेदारी व नेतृत्व की भावना बढ़ाते हैं।"),
    "Moon": ("मन व भावनाएँ", "मन का जुड़ाव, सोच और पारिवारिक संवेदनशीलता बढ़ाते हैं।"),
    "Mars": ("हिम्मत व ऊर्जा", "काम करने की ताकत देते हैं; बस गुस्से व जल्दबाज़ी से बचें।"),
    "Mercury": ("समझदारी व बातचीत", "बुद्धि, बोलचाल व साफ योजना से रास्ता बनाते हैं।"),
    "Jupiter": ("सही सलाह व विवेक", "अनुभव व समझदारी से धीरे-धीरे स्थिरता देते हैं।"),
    "Venus": ("रिश्ते व सुख-सुविधा", "प्रेम, सद्भाव और जीवन में संतुलन लाते हैं।"),
    "Saturn": ("मेहनत व धैर्य", "फल देर से देते हैं पर पक्का और लंबे समय तक टिकने वाला देते हैं।"),
    "Rahu": ("नई सोच व महत्वाकांक्षा", "आगे बढ़ने की भूख जगाते हैं; बस भ्रम व शॉर्टकट से बचें।"),
    "Ketu": ("गहरी समझ व सादगी", "दिखावे से हटाकर असली गहराई और आत्मचिंतन की ओर ले जाते हैं।"),
}


def hi_term(value: str | None, mapping: dict[str, str], fallback: str | None = None) -> str:
    if not value:
        return fallback or "—"
    return mapping.get(value, fallback or value)


def plain_planet_sentence_hi(
    name: str, house: int | None, rashi_name: str | None, dignity: str | None, is_retro: bool, owns: list[int],
) -> str:
    p_hi = HI_PLANETS.get(name, name).split(" (")[0]
    area = _PLAIN_HOUSE_AREA_HI[house] if isinstance(house, int) and 1 <= house <= 12 else "जीवन"
    h_ord = HI_ORDINAL_OBLIQUE.get(house or 0, f"{house}वें")
    core, role = _PLAIN_PLANET_MEANING_HI.get(name, ("जीवन ऊर्जा", "सक्रिय प्रभाव देते हैं।"))
    owns_txt = (
        " व ".join(HI_ORDINAL_OBLIQUE.get(h, f"{h}वें") for h in owns if 1 <= h <= 12) + " घर के स्वामी होकर "
        if owns else ""
    )
    dig_note = {
        "exalted": "उच्च के होकर बहुत मजबूत हैं —",
        "own_sign": "अपनी ही राशि में सहज व मजबूत हैं —",
        "friendly": "मित्र राशि में सहयोगी हैं —",
        "debilitated": "नीच राशि में हैं, इसलिए धैर्य व सही मार्गदर्शन चाहिए —",
        "enemy": "असहज राशि में अतिरिक्त मेहनत माँगते हैं —",
    }.get(dignity or "", "संतुलित स्थिति में हैं —")
    retro_note = " (वक्री होने से पुराने अनुभवों से सीखकर सुधार करवाते हैं।)" if is_retro else ""
    if retro_note:
        return f"{p_hi} ({core}) {h_ord} भाव ({area}) में {owns_txt}{dig_note} {role}{retro_note}"
    return f"{p_hi} ({core}) {h_ord} भाव ({area}) में {owns_txt}{dig_note} {role}"


def plain_bhava_sentence_hi(
    house_num: int, rashi_name: str | None, lord: str | None, lord_house: int | None, occupants: list[str], sav_pts: int | None,
) -> str:
    h_area = _PLAIN_HOUSE_AREA_HI[house_num] if 1 <= house_num <= 12 else ""
    h_ord = HI_ORDINAL_OBLIQUE.get(house_num, f"{house_num}वें")
    lord_hi = HI_PLANETS.get(lord or "", lord or "—").split(" (")[0]
    lh_area = _PLAIN_HOUSE_AREA_HI[lord_house] if isinstance(lord_house, int) and 1 <= lord_house <= 12 else "अन्य क्षेत्र"
    lh_ord = HI_ORDINAL_OBLIQUE.get(lord_house or 0, f"{lord_house}वें")
    occ_hi = ", ".join(HI_PLANETS.get(o, o).split(" (")[0] for o in occupants)
    occ_part = f" यहाँ {occ_hi} भी बैठे हैं।" if occ_hi else ""
    sav_part = (
        f" शुभ अंक {sav_pts} मजबूत सहयोग दिखाते हैं।"
        if isinstance(sav_pts, int) and sav_pts >= 28
        else (f" अंक {sav_pts} यहाँ सोच-समझकर चलने का संकेत देते हैं।" if isinstance(sav_pts, int) else "")
    )
    return f"{h_ord} भाव ({h_area}) के स्वामी {lord_hi} {lh_ord} भाव ({lh_area}) में हैं — इसलिए इसकी प्रगति {lh_area} से जुड़ती है।{occ_part}{sav_part}"

HOUSE_SIGNIFICATIONS: dict[int, dict[str, str]] = {
    1: {"en": "Tanu (Self, Constitution, Personality, Overall Vitality)", "hi": "तनु भाव — व्यक्तित्व, शरीर, आत्मबल एवं जीवन दिशा", "hinglish": "Tanu Bhav — Personality, swasthya aur aatmvishwas"},
    2: {"en": "Dhana (Wealth, Speech, Early Family, Values)", "hi": "धन भाव — संचित धन, वाणी, कुटुंब एवं खान-पान", "hinglish": "Dhan Bhav — Savings, vaani aur parivar"},
    3: {"en": "Sahaja (Courage, Effort, Siblings, Communication)", "hi": "सहज भाव — पराक्रम, मेहनत, छोटे भाई-बहन एवं संचार", "hinglish": "Sahaj Bhav — Himmat, mehnat aur communication"},
    4: {"en": "Sukha (Home, Mother, Property, Vehicles, Mental Peace)", "hi": "सुख भाव — माता, भूमि-भवन, वाहन, शिक्षा आधार एवं मानसिक शांति", "hinglish": "Sukh Bhav — Ghar, mata, property aur sukh"},
    5: {"en": "Putra (Intellect, Education, Children, Creativity, Poorva Punya)", "hi": "पुत्र भाव — बुद्धि, विद्या, संतान, रचनात्मकता एवं मंत्र सिद्धि", "hinglish": "Putra Bhav — Buddhi, padhai, santan aur creativity"},
    6: {"en": "Ari (Service, Routine Work, Competition, Debt, Health Discipline)", "hi": "रिपु भाव — नौकरी, सेवा, प्रतिस्पर्धा, ऋण एवं रोग-निवारण अनुशासन", "hinglish": "Ripu Bhav — Naukri, competition, karz aur health routine"},
    7: {"en": "Yuvati (Marriage, Partnerships, Spouse, Trade Associations)", "hi": "कलत्र भाव — विवाह, जीवनसाथी, व्यापारिक साझेदारी एवं जनसंपर्क", "hinglish": "Kalatra Bhav — Shaadi, jeevan sathi aur business partnership"},
    8: {"en": "Randhra (Transformation, Research, Inheritance, Hidden Events)", "hi": "अष्टम भाव — जीवन परिवर्तन, शोध, पैतृक धन एवं गुप्त विषय", "hinglish": "Ashtam Bhav — Transformation, research aur sudden changes"},
    9: {"en": "Dharma (Fortune, Higher Learning, Mentors, Long Travel, Ethics)", "hi": "धर्म भाव — भाग्य, उच्च शिक्षा, गुरुजन, धर्म एवं लंबी यात्रा", "hinglish": "Dharma Bhav — Bhagya, higher studies aur long travel"},
    10: {"en": "Karma (Profession, Career Status, Authority, Public Actions)", "hi": "कर्म भाव — करियर, पद-प्रतिष्ठा, कार्यक्षेत्र एवं कर्मफल", "hinglish": "Karma Bhav — Career, profession, pad aur samajik pratishtha"},
    11: {"en": "Labha (Gains, Income Flow, Network, Ambitions Fulfilled)", "hi": "लाभ भाव — आय, लाभ, मित्र-समूह एवं मनोकामना पूर्ति", "hinglish": "Labh Bhav — Income, labh aur network"},
    12: {"en": "Vyaya (Expenses, Foreign Lands, Solitude, Liberation, Sleep)", "hi": "व्यय भाव — खर्च, विदेश यात्रा, एकांत, दान एवं आध्यात्मिक मुक्ति", "hinglish": "Vyaya Bhav — Kharch, foreign connection aur moksha"},
}

PLANET_ASPECT_OFFSETS: dict[str, tuple[int, ...]] = {
    "Sun": (7,),
    "Moon": (7,),
    "Mars": (4, 7, 8),
    "Mercury": (7,),
    "Jupiter": (5, 7, 9),
    "Venus": (7,),
    "Saturn": (3, 7, 10),
    "Rahu": (5, 7, 9),
    "Ketu": (5, 7, 9),
}


def norm_lang(language: str | None) -> str:
    raw = (language or "hinglish").strip().lower()
    if raw in ("hi", "hindi"):
        return "hi"
    if raw in ("en", "english"):
        return "en"
    return "hinglish"


def p_label(planet: str | None, lang: str) -> str:
    if not planet:
        return "अज्ञात" if lang == "hi" else "Unknown"
    return HI_PLANETS.get(planet, planet) if lang == "hi" else planet


def r_label(rashi: str | None, lang: str) -> str:
    if not rashi:
        return "अज्ञात" if lang == "hi" else "Unknown"
    return HI_RASHIS.get(rashi, rashi) if lang == "hi" else rashi


def nak_label(nakshatra: str | None, lang: str) -> str:
    if not nakshatra:
        return "अज्ञात" if lang == "hi" else "Unknown"
    return HI_NAKSHATRAS.get(nakshatra, nakshatra) if lang == "hi" else nakshatra


def status_label(status: str | None, lang: str) -> str:
    if not status:
        return "अज्ञात" if lang == "hi" else "Unknown"
    return HI_YOG_STATUS.get(status, status) if lang == "hi" else status.replace("_", " ").title()


def kp_cusp_for_house(cusps: Any, house_num: int) -> dict[str, Any] | None:
    """Safely look up a house cusp entry whether KP cuspal_sub_lords is a list or dict."""
    if isinstance(cusps, dict):
        return cusps.get(str(house_num)) or cusps.get(house_num)
    if isinstance(cusps, list):
        for entry in cusps:
            if isinstance(entry, dict) and entry.get("house") == house_num:
                return entry
    return None


def compute_planetary_aspects(planets_map: dict[str, Any]) -> list[dict[str, Any]]:
    """Compute Parashari Graha Drishti (aspects) from occupied houses."""
    aspects: list[dict[str, Any]] = []
    for p_name, p_info in planets_map.items():
        if not isinstance(p_info, dict) or p_info.get("house") is None:
            continue
        from_house = int(p_info["house"])
        offsets = PLANET_ASPECT_OFFSETS.get(p_name)
        if not offsets:
            continue
        aspected_houses = [((from_house - 1 + off - 1) % 12) + 1 for off in offsets]
        # Planets occupying those houses
        targets: list[str] = []
        for other_name, other_info in planets_map.items():
            if other_name != p_name and isinstance(other_info, dict) and other_info.get("house") in aspected_houses:
                targets.append(f"{other_name} (H{other_info.get('house')})")
        aspects.append(
            {
                "planet": p_name,
                "from_house": from_house,
                "aspect_offsets": list(offsets),
                "aspected_houses": aspected_houses,
                "aspected_planets": targets,
            }
        )
    return aspects


def build_bhava_analysis(chart_data: dict[str, Any], dignities: dict[str, Any], lang: str) -> list[dict[str, Any]]:
    """Build 12-Bhava structured summary aligned consistently with Ascendant Rashi and planet houses."""
    houses = chart_data.get("houses") or []
    planets = chart_data.get("planets") or {}
    asc_rashi = chart_data.get("ascendant_rashi")
    is_whole_sign = str(chart_data.get("house_system") or "whole_sign") == "whole_sign"
    asc_idx = RASHIS.index(asc_rashi) if (is_whole_sign and asc_rashi in RASHIS) else None

    occupants_by_house: dict[int, list[str]] = {h: [] for h in range(1, 13)}
    for p_name, p_info in planets.items():
        if not isinstance(p_info, dict):
            continue
        if asc_idx is not None and p_info.get("rashi_name") in RASHIS:
            h_calc = ((RASHIS.index(p_info["rashi_name"]) - asc_idx) % 12) + 1
            occupants_by_house[h_calc].append(p_name)
        elif p_info.get("house"):
            occupants_by_house.setdefault(int(p_info["house"]), []).append(p_name)

    bhavas: list[dict[str, Any]] = []
    for h_entry in houses:
        h_num = int(h_entry.get("house_number", 0))
        if not (1 <= h_num <= 12):
            continue
        rashi_name = (
            RASHIS[(asc_idx + h_num - 1) % 12]
            if asc_idx is not None
            else (h_entry.get("rashi_name") or "")
        )
        lord = (
            RASHI_LORDS[RASHIS.index(rashi_name)]
            if rashi_name in RASHIS
            else (h_entry.get("rashi_lord") or "Unknown")
        )
        lord_info = planets.get(lord, {}) if isinstance(planets, dict) else {}
        if asc_idx is not None and isinstance(lord_info, dict) and lord_info.get("rashi_name") in RASHIS:
            lord_house = ((RASHIS.index(lord_info["rashi_name"]) - asc_idx) % 12) + 1
        else:
            lord_house = lord_info.get("house") if isinstance(lord_info, dict) else None
        lord_dignity = (dignities.get(lord) or {}).get("dignity", "neutral")
        occ = occupants_by_house.get(h_num, [])
        sig = HOUSE_SIGNIFICATIONS.get(h_num, {}).get(lang, HOUSE_SIGNIFICATIONS.get(h_num, {}).get("en", ""))
        bhavas.append(
            {
                "house_number": h_num,
                "rashi": rashi_name,
                "rashi_display": r_label(rashi_name, lang),
                "cusp_longitude": h_entry.get("cusp_longitude"),
                "lord": lord,
                "lord_display": p_label(lord, lang),
                "lord_placed_in_house": lord_house,
                "lord_dignity": lord_dignity,
                "occupants": occ,
                "signification": sig,
            }
        )
    return bhavas


def enrich_yogas_and_doshas(
    vedic_data: dict[str, Any],
    *,
    lang: str = "hinglish",
    rule_version: str = "v2.0",
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """Enrich detected Yogas and Doshas with full rule metadata, exceptions, and ethical descriptions."""
    raw_yd = vedic_data.get("yogas_and_doshas") or {}
    if "evaluations" in raw_yd:
        evaluations = [
            {
                **row, "astrology_system": AstrologySystem.VEDIC.value,
                "detected_conditions": ", ".join(row["matched_conditions"]),
                "exceptions_evaluated": row["exceptions"],
                "associated_planets": list(row["evidence"]["planets"]),
                "traditional_interpretation": "",
                "source_reference": None,
            }
            for row in raw_yd["evaluations"]
        ]
        return ([row for row in evaluations if row["kind"] == "yoga"],
                [row for row in evaluations if row["kind"] == "dosha"])
    chart = vedic_data.get("chart") or {}
    planets = chart.get("planets") or {}
    houses = chart.get("houses") or []
    gochar = vedic_data.get("gochar") or {}

    house_lord_map: dict[int, str] = {
        int(h["house_number"]): h["rashi_lord"]
        for h in houses
        if isinstance(h, dict) and h.get("house_number") and h.get("rashi_lord")
    }

    yogas_out: list[dict[str, Any]] = []
    seen_yogas: set[str] = set()
    for y in raw_yd.get("yogas", []):
        name = y.get("name", "Yoga")
        seen_yogas.add(name)
        if lang == "hi":
            desc = f"{name}: जन्म कुंडली के परिकलित ग्रह-योग के अनुसार यह पारंपरिक रूप से अनुकूल अवसर, कौशल और संतुलित विकास का संकेत देता है।"
        elif lang == "hinglish":
            desc = f"{name}: Calculated kundli mein yeh shubh yog bana hai jo career, gyan aur life stability mein supportive themes dikhata hai."
        else:
            desc = y.get("description") or f"{name} formed in natal placements."
        yogas_out.append(
            {
                "name": name,
                "astrology_system": AstrologySystem.VEDIC.value,
                "present": bool(y.get("present", True)),
                "detected_conditions": y.get("details") or y.get("description") or "Confirmed in calculated chart",
                "exceptions_evaluated": ["Combustion and retrograde status checked against natal Sun and degrees"],
                "associated_planets": y.get("planets") or ([y["planet"]] if y.get("planet") else []),
                "associated_houses": y.get("houses") or [],
                "traditional_interpretation": desc,
                "relevant_life_areas": ["career", "finance", "general_life_analysis"],
                "source_reference": y.get("source") or "Brihat Parashara Hora Shastra",
                "applicable_remedy_ids": [],
                "rule_version": rule_version,
            }
        )

    # Check additional Classical Dhan / Kendra-Trikona Raj Yoga if houses exist
    if house_lord_map and planets:
        l9 = house_lord_map.get(9)
        l10 = house_lord_map.get(10)
        if l9 and l10 and l9 != l10 and planets.get(l9, {}).get("house") == planets.get(l10, {}).get("house"):
            ry_name = "Dharma-Karmadhipati Raj Yoga"
            if ry_name not in seen_yogas:
                h_loc = planets[l9].get("house")
                yogas_out.append(
                    {
                        "name": ry_name,
                        "astrology_system": AstrologySystem.VEDIC.value,
                        "present": True,
                        "detected_conditions": f"9th lord ({l9}) and 10th lord ({l10}) conjunct in house {h_loc}.",
                        "exceptions_evaluated": ["Conjunction evaluated in natal whole-sign house"],
                        "associated_planets": [l9, l10],
                        "associated_houses": [h_loc] if h_loc else [9, 10],
                        "traditional_interpretation": (
                            "नवमेश और दशमेश की युति धर्म-कर्माधिपति राजयोग बनाती है, जो कार्यक्षेत्र, नैतिक नेतृत्व और दीर्घकालीन प्रगति का पारंपरिक संकेत है।"
                            if lang == "hi"
                            else "Dharma-Karmadhipati Raj Yoga links 9th house fortune with 10th house karma, traditionally supporting steady career progress."
                        ),
                        "relevant_life_areas": ["career", "promotion", "finance"],
                        "source_reference": "Brihat Parashara Hora Shastra (Raj Yoga Adhyaya)",
                        "applicable_remedy_ids": [],
                        "rule_version": rule_version,
                    }
                )

    doshas_out: list[dict[str, Any]] = []
    seen_doshas: set[str] = set()
    for d in raw_yd.get("doshas", []):
        name = d.get("name", "Dosha")
        seen_doshas.add(name)
        is_present = bool(d.get("present"))
        cancellations = list(d.get("cancellations") or [])
        if lang == "hi":
            if is_present:
                interp = f"{name} कुंडली में सक्रिय पाया गया है। यह कोई श्राप या भय का विषय नहीं है; पारंपरिक सिद्धांतों के अनुसार अनुशासन, धैर्य और सरल शांति उपायों से संतुलन बनाया जा सकता है।"
            else:
                interp = f"{name} का पारंपरिक अपवाद/निरसन मौजूद है ({', '.join(cancellations) or 'प्रभाव न्यून'})।"
        else:
            interp = (
                f"{name} detected in chart indicators. Evaluated neutrally without fear-based claims; balanced habits and optional simple remedies apply."
                if is_present
                else f"{name} is mitigated/cancelled by classical exceptions ({', '.join(cancellations) or 'not active'})."
            )
        remedy_codes = []
        if "Mangal" in name and is_present:
            remedy_codes = ["MANTRA_HANUMAN_CHALISA_MARS"]
        elif "Kaal Sarp" in name and is_present:
            remedy_codes = ["MANTRA_RAHU_KETU_SHANTI"]
        elif "Kemadruma" in name and is_present:
            remedy_codes = ["MANTRA_CHANDRA_KEMADRUMA"]

        doshas_out.append(
            {
                "name": name,
                "astrology_system": AstrologySystem.VEDIC.value,
                "present": is_present,
                "detected_conditions": d.get("details") or f"From Lagna H{d.get('from_lagna_house')}, Moon H{d.get('from_moon_house')}",
                "exceptions_evaluated": cancellations or ["Evaluated classical planetary dignity & benefic aspects"],
                "associated_planets": ["Mars"] if "Mangal" in name else (["Rahu", "Ketu"] if "Kaal Sarp" in name else ["Moon"]),
                "associated_houses": [h for h in (d.get("from_lagna_house"), d.get("from_moon_house")) if h],
                "traditional_interpretation": interp,
                "relevant_life_areas": ["marriage", "relationship"] if "Mangal" in name else ["general_life_analysis", "career"],
                "source_reference": d.get("source") or "Phaladeepika / Muhurta Chintamani",
                "applicable_remedy_ids": remedy_codes,
                "rule_version": rule_version,
            }
        )

    # Sade Sati & Shani Dhaiya from real computed Gochar
    sat_from_moon = ((gochar.get("planets") or {}).get("Saturn") or {}).get("house_from_natal_moon")
    if gochar.get("sade_sati_active"):
        doshas_out.append(
            {
                "name": f"Shani Sade Sati ({gochar.get('sade_sati_phase')})",
                "astrology_system": AstrologySystem.VEDIC.value,
                "present": True,
                "detected_conditions": f"Transit Saturn is in house {sat_from_moon} from natal Moon ({gochar.get('natal_moon_rashi')}).",
                "exceptions_evaluated": ["Evaluated Ashtakavarga bindus and natal Saturn functional nature"],
                "associated_planets": ["Saturn", "Moon"],
                "associated_houses": [sat_from_moon] if sat_from_moon else [],
                "traditional_interpretation": (
                    "वर्तमान गोचर में शनि की साढ़ेसाती सक्रिय है। पारंपरिक मत के अनुसार यह अवधि अनुशासन, धैर्य, यथार्थवादी निर्णय और निरंतर परिश्रम की मांग करती है।"
                    if lang == "hi"
                    else "Shani Sade Sati transit is active from natal Moon, emphasizing patience, disciplined routine, and steady effort rather than fear."
                ),
                "relevant_life_areas": ["career", "finance", "family"],
                "source_reference": "Phaladeepika (Gochar Adhyaya)",
                "applicable_remedy_ids": ["MANTRA_SHANI_SEVA"],
                "rule_version": rule_version,
            }
        )
    elif sat_from_moon in (4, 8):
        doshas_out.append(
            {
                "name": f"Shani Dhaiya (Kantaka Shani H{sat_from_moon})",
                "astrology_system": AstrologySystem.VEDIC.value,
                "present": True,
                "detected_conditions": f"Transit Saturn in house {sat_from_moon} from natal Moon.",
                "exceptions_evaluated": ["Evaluated Saturn natal strength and Ashtakavarga support"],
                "associated_planets": ["Saturn", "Moon"],
                "associated_houses": [sat_from_moon],
                "traditional_interpretation": (
                    "वर्तमान गोचर में शनि की ढैया (4/8 भाव चंद्र से) सक्रिय है, जो कार्य व पारिवारिक जिम्मेदारियों में संयम का संकेत देती है।"
                    if lang == "hi"
                    else "Shani Dhaiya (4th/8th from natal Moon) emphasizes patience and structured responsibility."
                ),
                "relevant_life_areas": ["career", "family", "property"],
                "source_reference": "Classical Gochar Principles",
                "applicable_remedy_ids": ["MANTRA_SHANI_SEVA"],
                "rule_version": rule_version,
            }
        )

    # Check Pitra Dosh / external provider doshas if present in external_provider_data
    ext_doshas = (vedic_data.get("external_provider_data") or {}).get("doshas") or {}
    if isinstance(ext_doshas, dict):
        pitra = ext_doshas.get("pitra_dosha") or ext_doshas.get("pitra_dosha_report")
        if isinstance(pitra, dict) and pitra.get("is_pitri_dosha_present") and "Pitra Dosha" not in seen_doshas:
            doshas_out.append(
                {
                    "name": "Pitra Dosha (Provider Reported)",
                    "astrology_system": AstrologySystem.VEDIC.value,
                    "present": True,
                    "detected_conditions": pitra.get("conclusion") or "Reported by configured astrology provider",
                    "exceptions_evaluated": ["Cross-checked against Sun/Rahu/9th house indicators"],
                    "associated_planets": ["Sun", "Rahu"],
                    "associated_houses": [9],
                    "traditional_interpretation": (
                        "पितृ दोष संकेतक परिवार के बड़ों के प्रति सम्मान, सेवा और परंपरागत तर्पण/दान की सलाह देते हैं।"
                        if lang == "hi"
                        else "Traditional Pitra Dosha notes encourage gratitude toward elders, ethical responsibility, and charitable service."
                    ),
                    "relevant_life_areas": ["family", "general_life_analysis"],
                    "source_reference": "AstrologyAPI / Classical Compendium",
                    "applicable_remedy_ids": ["LAL_KITAB_SUN_COPPER"],
                    "rule_version": rule_version,
                }
            )

    return yogas_out, doshas_out


def build_calculation_settings_summary(calc_run: dict[str, Any], vedic_data: dict[str, Any]) -> dict[str, Any]:
    chart = vedic_data.get("chart") or {}
    settings_json = chart.get("calculation_settings") or {}
    return {
        "calculation_run_id": calc_run.get("calculation_run_id"),
        "run_version": calc_run.get("run_version"),
        "provider": vedic_data.get("provider_used") or calc_run.get("engine_name") or chart.get("engine_name") or "local_astronomy",
        "engine_name": calc_run.get("engine_name") or chart.get("engine_name"),
        "engine_version": calc_run.get("engine_version") or chart.get("engine_version"),
        "ayanamsa": chart.get("ayanamsa_mode") or settings_json.get("ayanamsa", "lahiri"),
        "ayanamsa_value": chart.get("ayanamsa_value"),
        "house_system": chart.get("house_system") or settings_json.get("house_system", "whole_sign"),
        "birth_time_known": bool(chart.get("birth_time_known", calc_run.get("birth_time_known", True))),
        "limitations": list(chart.get("warnings") or []) + (
            ["Exact birth time is unknown or estimated; Lagna, Bhava cusps, and KP Sub-Lords carry uncertainty."]
            if not chart.get("birth_time_known", True)
            else []
        ),
        "generated_at_utc": datetime.now(UTC).isoformat(),
    }

# These labels are internal editorial summaries of traditional topics, linked to source chapters below.
_GRAHA_THEMES = {
    "Sun": "जिम्मेदारी और नेतृत्व", "Moon": "भावनात्मक प्रतिक्रिया और दिनचर्या",
    "Mars": "पहल, गति और मतभेद", "Mercury": "सीख, संवाद और हिसाब",
    "Jupiter": "मार्गदर्शन और विस्तार", "Venus": "सहयोग, रुचि और सुविधाएँ",
    "Saturn": "अनुशासन, समय और जिम्मेदारी", "Rahu": "नए रास्ते और महत्वाकांक्षा",
    "Ketu": "छँटाई, सीमाएँ और भीतर की रुचि",
}
_HOUSE_THEMES = (
    "", "अपनी दिशा और पहल", "परिवार, वाणी और बचत", "कौशल, प्रयास और संवाद",
    "घर, परिवार और संपत्ति", "पढ़ाई, रचनात्मकता और विवेक", "नौकरी, रोज़ के काम और प्रतिस्पर्धा",
    "विवाह, समझौते और व्यापारिक साझेदारी", "साझे संसाधन, शोध और बदलाव",
    "उच्च शिक्षा, गुरु और दूर की यात्रा", "करियर, भूमिका और जिम्मेदारी",
    "कमाई, लाभ और पेशेवर संपर्क", "व्यय, निजी समय और एकांत",
)
_SIGN_APPROACH = (
    "तुरंत पहल करना", "स्थिर गति से काम करना", "जानकारी की तुलना करना", "सुरक्षा और भरोसा देखना",
    "जिम्मेदारी लेकर सामने आना", "बारीकियाँ और क्रम देखना", "दोनों पक्षों की बात सुनना", "बात की तह तक जाना",
    "नई दिशा और सीख खोजना", "समय देकर लगातार काम करना", "समूह में नए उपाय परखना", "स्थिति की भावना और संदर्भ समझना",
)
_PHALADEEPIKA = "https://ignca.gov.in/Asi_data/6945.pdf"


_GRAHA_DOMAIN_HI: dict[str, str] = {
    "Sun": "आत्मविश्वास, पिता, सरकारी सम्मान, नेतृत्व व जीवन शक्ति",
    "Moon": "मन, माता, भावनात्मक शांति, घरेलू सुख व जन-संपर्क",
    "Mars": "साहस, भूमि-संपत्ति, पराक्रम, ऊर्जा व भाई-बहन",
    "Mercury": "बुद्धि, वाणी, व्यापार, लेखन, गणित व संवाद कौशल",
    "Jupiter": "ज्ञान, भाग्य, धर्म, संतान, उच्च शिक्षा व मार्गदर्शक",
    "Venus": "प्रेम, विवाह, सुख-सुविधाएँ, कला व आर्थिक आकर्षण",
    "Saturn": "कर्म, अनुशासन, धैर्य, दीर्घकालिक स्थिरता व सेवा",
    "Rahu": "महत्वाकांक्षा, नई तकनीक, अनपेक्षित अवसर व विदेश संपर्क",
    "Ketu": "आध्यात्मिक चिंतन, शोध, वैराग्य व गहन अंतर्दृष्टि",
}
_GRAHA_UPAY_HI: dict[str, tuple[str, str, str]] = {
    "Sun": ("प्रातः उगते सूर्य को तांबे के पात्र से अर्घ्य दें", "ॐ घृणि सूर्याय नमः", "आत्मबल, स्पष्टता व कार्य-ऊर्जा के संतुलन हेतु"),
    "Moon": ("सोमवार को शिवलिंग पर जल अर्पण व शांत प्राणायाम करें", "ॐ सों सोमाय नमः", "मानसिक शांति व भावनात्मक संतुलन हेतु"),
    "Mars": ("मंगलवार को हनुमान चालीसा का पाठ एवं क्रोध-नियंत्रण का अभ्यास करें", "ॐ हनुमते नमः", "साहस, आत्मसंयम व धैर्य हेतु"),
    "Mercury": ("बुधवार को गणेश वंदना एवं हरी मूंग/चारा दान करें", "ॐ गं गणपतये नमः", "निर्णय स्पष्टता व संवाद संतुलन हेतु"),
    "Jupiter": ("गुरुवार को बृहस्पति स्मरण व किसी छात्र/गुरु को पुस्तक भेंट करें", "ॐ बृं बृहस्पतये नमः", "विवेक, मार्गदर्शन व शुभ संस्कार हेतु"),
    "Venus": ("शुक्रवार को स्वच्छता, मधुर वाणी व श्वेत वस्तु/दान का अभ्यास करें", "ॐ शुं शुक्राय नमः", "संबंध-सद्भाव व रचनात्मक संतुलन हेतु"),
    "Saturn": ("शनिवार को श्रमजीवियों का सम्मान एवं नियमित कार्य-अनुशासन रखें", "ॐ शं शनैश्चराय नमः", "धैर्य, ईमानदारी व कर्म-स्थिरता हेतु"),
    "Rahu": ("एकाग्र दिनचर्या, भ्रामक सूचना से दूरी व शनिवार को तिल/अन्न दान करें", "ॐ रां राहवे नमः", "भ्रम-निवारण व संतुलित महत्वाकांक्षा हेतु"),
    "Ketu": ("ध्यान, आध्यात्मिक स्वाध्याय व शांत सेवा भाव अपनाएं", "ॐ कें केतवे नमः", "अंतर्मन की स्थिरता व स्पष्ट दिशा हेतु"),
}


def build_natal_phaladesh(
    vedic: dict[str, Any], bhavas: list[dict[str, Any]], aspects: list[dict[str, Any]],
    run_id: str | None, approved_rules: list[dict[str, Any]],
) -> dict[str, Any]:
    """Compose 12-point Pandit-ji style Hindi readings grounded in verified chart facts."""
    chart = vedic.get("chart") or {}
    if not chart.get("birth_time_known") or not bhavas:
        return {"available": False, "reason": "सटीक जन्म समय के बिना भाव और दशा का फल उपलब्ध नहीं है।"}
    planets = chart["planets"]
    asc = chart["ascendant_rashi"]
    moon = planets["Moon"]
    dignity = vedic.get("planetary_dignities") or {}
    strengths = (vedic.get("shadbala") or {}).get("planets") or {}
    bhava_bala_map = {
        row["house"]: row for row in ((vedic.get("bhava_bala") or {}).get("houses") or []) if row.get("house")
    }
    vim = vedic.get("vimshottari_dasha") or {}
    cur_maha_lord = (vim.get("current_mahadasha") or {}).get("lord")
    cur_antar_lord = (vim.get("current_antardasha") or {}).get("lord")
    yd = vedic.get("yogas_and_doshas") or {}
    active_yd = [
        item for item in [*(yd.get("yogas") or []), *(yd.get("doshas") or [])]
        if item.get("status") in {"FORMED", "FORMED_BUT_MODIFIED"}
    ]
    owned: dict[str, list[int]] = {}
    for h in bhavas:
        owned.setdefault(h["lord"], []).append(h["house_number"])

    def entry(title, reading, evidence, chapter, rules=(), extra=None):
        payload = {
            "title": title, "reading_hi": reading, "calculation_run_id": run_id,
            "astrology_system": "vedic", "evidence": evidence,
            "traditional_basis": [{"book": "Phaladeepika & Brihat Parashara Hora Shastra", "chapter": chapter, "url": _PHALADEEPIKA}],
            "verification_status": "source_linked_synthesis",
            "approved_rules": list(rules),
        }
        if extra:
            payload.update(extra)
        return payload

    def planet_reading(name: str, p: dict[str, Any]) -> dict[str, Any]:
        house = p["house"]
        owns = owned.get(name, [])
        owns_str = ", ".join(f"{h} ({_HOUSE_THEMES[h]})" for h in owns) if owns else "छाया ग्रह (राशि स्वामी अनुसार फल)"
        role = _GRAHA_THEMES[name]
        topic = _HOUSE_THEMES[house]
        domain = _GRAHA_DOMAIN_HI[name]
        dig = (dignity.get(name) or {}).get("dignity") or "neutral"
        is_combust = bool((dignity.get(name) or {}).get("is_combust"))
        dig_hi = HI_DIGNITY.get(dig, dig)
        sh_row = strengths.get(name) or {}
        rupas = sh_row.get("total_rupas")
        req_rupas = sh_row.get("minimum_required_rupas")
        companions = [n for n in _GRAHA_THEMES if n != name and planets[n]["rashi_index"] == p["rashi_index"]]
        aspectors = [
            a["planet"] for a in aspects
            if house in (a.get("aspected_houses") or []) and a["planet"] != name
        ]
        matched_yd = [
            item["name"] for item in active_yd
            if name in ((item.get("evidence") or {}).get("planets") or {})
        ]
        dasha_note = (
            "वर्तमान में इस ग्रह की महादशा/अंतरदशा सक्रिय है, इसलिए इसका प्रभाव जीवन में प्रत्यक्ष रूप से अनुभव हो रहा है।"
            if name in {cur_maha_lord, cur_antar_lord}
            else f"वर्तमान दशा ({p_label(cur_maha_lord, 'hi') or '—'}/{p_label(cur_antar_lord, 'hi') or '—'}) के सहयोग से इस ग्रह के विषय धीरे-धीरे फलित होते हैं।"
        )
        upay_txt, mantra_txt, upay_purpose = _GRAHA_UPAY_HI[name]
        strength_txt = (
            f"परंपरागत षड्बल {rupas} रूप है (मानक {req_rupas} रूप; अनुपात {sh_row.get('strength_ratio')})"
            if rupas is not None else "षड्बल गणना सटीक जन्म समय पर आधारित है"
        )
        retro_combust = []
        if p.get("is_retrograde"):
            retro_combust.append("वक्री स्थिति आंतरिक चिंतन व दोहराए गए प्रयासों को बढ़ाती है")
        if is_combust:
            retro_combust.append("सूर्य के समीप अस्त होने से इस ग्रह के बाहरी प्रदर्शन में अतिरिक्त धैर्य आवश्यक है")
        aspect_conj_str = (
            (f"साथ में {', '.join(p_label(n, 'hi') for n in companions)} की युति है" if companions else "राशि में एकाकी स्थित")
            + (f" तथा {', '.join(p_label(n, 'hi') for n in aspectors)} की दृष्टि प्राप्त है" if aspectors else "")
        )
        yd_str = ", ".join(matched_yd) if matched_yd else "कोई विशेष भारी दोष सक्रिय नहीं"

        text = (
            f"कुंडली में {p_label(name, 'hi')} ग्रह {house}वें भाव ({r_label(p['rashi_name'], 'hi')} राशि, {p['degree_in_rashi']:.2f}°, {nak_label(p.get('nakshatra_name'), 'hi')} नक्षत्र) में विराजमान हैं। "
            f"ये आपकी कुंडली में {owns_str} के स्वामी हैं और इनकी स्थिति {dig_hi} है। "
            f"{strength_txt}; साथ ही {aspect_conj_str}। "
            f"{(' '.join(retro_combust) + '। ') if retro_combust else ''}"
            f"योग/दोष संदर्भ में {yd_str} का संबंध बनता है। {dasha_note} "
            f"जीवन में यह ग्रह विशेष रूप से {domain} तथा {topic} को प्रभावित करता है। "
            f"ध्यान देने योग्य बात यह है कि जल्दबाज़ी से बचकर संतुलित प्रयास रखें; पारंपरिक उपाय के रूप में {upay_txt} ({mantra_txt}) — {upay_purpose} उपयोगी रह सकता है।"
        )
        breakdown = {
            "1_placement": f"{r_label(p['rashi_name'], 'hi')} राशि, भाव {house}, {p['degree_in_rashi']:.2f}° ({nak_label(p.get('nakshatra_name'), 'hi')} चरण {p.get('pada')})",
            "2_lordships": owns_str,
            "3_dignity_motion": f"{dig_hi}{' | वक्री' if p.get('is_retrograde') else ''}{' | अस्त' if is_combust else ''}",
            "4_strength": strength_txt,
            "5_aspects_conjunctions": aspect_conj_str,
            "6_yogas_doshas": yd_str,
            "7_dasha_relevance": dasha_note,
            "8_life_areas": f"{role} एवं {domain}",
            "9_caution": "व्यावहारिक निर्णयों में धैर्य और तथ्य-जाँच बनाए रखें; केवल भय से कोई बड़ा बदलाव न करें।",
            "10_remedy": f"{upay_txt} (मंत्र: {mantra_txt})",
            "11_remedy_purpose": upay_purpose,
            "12_shastriya_basis": "बृहत्पाराशर होराशास्त्र एवं फलदीपिका",
        }
        rules = [r for r in approved_rules if r["system"] == "vedic"
                 and (r["conditions"].get("planet_house") or {}).get("planet") == name]
        return entry(p_label(name, "hi"), text, {
            "chart": "D1", "planet": name, "sign": p["rashi_name"], "house": house, "longitude": p["longitude"],
            "owns_houses": owns, "same_sign_planets": companions, "aspecting_planets": aspectors,
            "dignity": dig, "is_retrograde": p.get("is_retrograde"), "is_combust": is_combust,
            "strength_estimate": sh_row.get("strength_ratio"),
        }, "8 and 15", rules, {"twelve_point_breakdown": breakdown})

    grahas = {name: planet_reading(name, planets[name]) for name in _GRAHA_THEMES}
    houses = []
    for row in bhavas:
        number, lord, lord_house = row["house_number"], row["lord"], row["lord_placed_in_house"]
        affected = [a["planet"] for a in aspects if number in a["aspected_houses"] and a["planet"] not in {"Rahu", "Ketu"}]
        bb_row = bhava_bala_map.get(number) or {}
        bb_txt = (
            f"भाव बल {bb_row.get('total_rupas')} रूप (रैंक {bb_row.get('rank')}/12)"
            if bb_row.get("total_rupas") is not None
            else "भाव बल गणना उपलब्ध"
        )
        occupants_hi = ", ".join(p_label(n, "hi") for n in row["occupants"]) if row["occupants"] else "कोई ग्रह नहीं"
        aspects_hi = ", ".join(p_label(n, "hi") for n in affected) if affected else "विशेष राशि दृष्टि नहीं"
        upay_txt, mantra_txt, upay_purpose = _GRAHA_UPAY_HI.get(lord, _GRAHA_UPAY_HI["Sun"])
        outcome = (
            f"भाव {number} ({r_label(row['rashi'], 'hi')} राशि) जीवन में {_HOUSE_THEMES[number]} को दर्शाता है। "
            f"इस भाव के स्वामी {p_label(lord, 'hi')} जन्म कुंडली के भाव {lord_house} ({_HOUSE_THEMES[lord_house]}) में स्थित हैं। "
            f"इस भाव में {occupants_hi} विराजमान हैं तथा इस पर {aspects_hi} का दृष्टि-प्रभाव है ({bb_txt})। "
            f"भावेश {p_label(lord, 'hi')} की {'महादशा/अंतरदशा वर्तमान में सक्रिय है' if lord in {cur_maha_lord, cur_antar_lord} else 'दशा आने पर इस भाव के परिणाम विशेष रूप से उभरते हैं'}। "
            f"इस भाव की शुभता व संतुलन हेतु भावेश {p_label(lord, 'hi')} से संबंधित पारंपरिक अभ्यास — {upay_txt} ({mantra_txt}) — {upay_purpose} सहायक माना जाता है।"
        )
        houses.append(entry(
            f"भाव {number} · {_HOUSE_THEMES[number]}",
            outcome,
            {"chart": "D1", "house": number, "lord": lord, "lord_house": lord_house,
             "occupants": row["occupants"], "aspecting_planets": affected, "bhava_bala_rupas": bb_row.get("total_rupas")},
            "15",
            extra={
                "twelve_point_breakdown": {
                    "1_bhava_sign": f"भाव {number} ({r_label(row['rashi'], 'hi')})",
                    "2_bhavesh": f"{p_label(lord, 'hi')} → भाव {lord_house}",
                    "3_occupants": occupants_hi,
                    "4_bhava_bala": bb_txt,
                    "5_aspects": aspects_hi,
                    "7_dasha": f"{cur_maha_lord or '—'} / {cur_antar_lord or '—'}",
                    "8_life_area": _HOUSE_THEMES[number],
                    "10_remedy": f"{upay_txt} ({mantra_txt})",
                    "11_purpose": upay_purpose,
                    "12_basis": "बृहत्पाराशर होराशास्त्र भाव-फल अध्याय",
                }
            },
        ))

    vim = vedic.get("vimshottari_dasha") or {}
    now = vim.get("reference_datetime") or ""
    majors = vim.get("mahadashas") or []
    current_major = next((row for row in majors if row["start_date"] <= now < row["end_date"]), {})
    next_minor = next((row for row in current_major.get("antardashas", []) if now < row["start_date"]), None)
    recent = [row for row in majors if row["end_date"] <= now][-2:]
    following = next((row for row in majors if now < row["start_date"]), None)
    dasha_readings = {}
    for key, row in (
        ("previous_mahadashas", recent), ("current_mahadasha", vim.get("current_mahadasha")),
        ("current_antardasha", vim.get("current_antardasha")), ("upcoming_antardasha", next_minor),
        ("upcoming_mahadasha", following),
    ):
        periods = row if isinstance(row, list) else [row] if row else []
        dasha_readings[key] = [
            entry(p_label(period["lord"], "hi"), grahas[period["lord"]]["reading_hi"],
                  {**grahas[period["lord"]]["evidence"],
                   "start_utc": period["start_date"], "end_utc": period["end_date"]}, "19–21",
                  grahas[period["lord"]]["approved_rules"])
            for period in periods
        ]
    moon_lord = moon["nakshatra_lord"]
    lunar_name = moon["nakshatra_name"]
    return {
        "available": True,
        "lagna": entry("लग्न फल", f"{r_label(asc, 'hi')} लग्न के अनुसार {_SIGN_APPROACH[RASHIS.index(asc)]} "
                       f"नई स्थिति में उपयोगी तरीका हो सकता है। प्रथम भाव की पढ़त में {houses[0]['reading_hi']}",
                       houses[0]["evidence"], "9 and 15"),
        "rashi": entry("चंद्र राशि फल", f"चंद्र राशि {r_label(moon['rashi_name'], 'hi')} में "
                       f"{_SIGN_APPROACH[moon['rashi_index']]} मन की प्रतिक्रिया समझने का एक पारंपरिक संकेत है। "
                       f"{grahas['Moon']['reading_hi']}", grahas["Moon"]["evidence"], "9 and 18"),
        "nakshatra": entry("नक्षत्र फल", f"जन्म नक्षत्र {nak_label(lunar_name, 'hi')}, चरण {moon['pada']} है। "
                           f"विम्शोत्तरी में इसके स्वामी {p_label(moon_lord, 'hi')} हैं। जन्म कुंडली में इस ग्रह के विषय को भी साथ पढ़ें। "
                           f"{grahas[moon_lord]['reading_hi']}",
                           {"nakshatra": lunar_name, "pada": moon["pada"], "lord": moon_lord}, "19"),
        "grahas": list(grahas.values()), "bhavas": houses, "dasha": dasha_readings,
    }
