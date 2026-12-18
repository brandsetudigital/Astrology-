"""Shared birth and Ashtakoota attributes from calculated Moon longitude."""

from typing import Any

from app.engines.astronomy.engine import normalize_deg
from app.engines.astronomy.schemas import RASHIS, AstronomyChartResult

_VARNA_HI = ("शूद्र", "वैश्य", "क्षत्रिय", "ब्राह्मण")
_VASHYA_HI = ("चतुष्पद", "मानव", "जलचर", "वनचर", "कीट")
_GANA_HI = ("देव", "मनुष्य", "राक्षस")
_NADI_HI = ("आदि (वात)", "मध्य (पित्त)", "अन्त्य (कफ)")
_TATVA_HI = ("अग्नि", "पृथ्वी", "वायु", "जल")
_RASHI_HI = (
    "मेष", "वृषभ", "मिथुन", "कर्क", "सिंह", "कन्या",
    "तुला", "वृश्चिक", "धनु", "मकर", "कुंभ", "मीन",
)
_NAAM_SYLLABLE_TO_RASHI: tuple[tuple[tuple[str, ...], str], ...] = (
    (("chu", "che", "cho", "la", "a", "ee", "u", "e", "o", "अ", "आ", "इ", "ई", "उ", "ऊ", "ए", "ऐ", "ओ", "औ", "ल", "च"), "Aries"),
    (("i", "va", "vi", "vu", "ve", "vo", "ba", "w", "व", "ब"), "Taurus"),
    (("ka", "ki", "ku", "gha", "chha", "ke", "ko", "ha", "क", "ख", "ग", "घ", "छ", "ह"), "Gemini"),
    (("hi", "hu", "he", "ho", "da", "di", "du", "de", "do", "ड", "ह"), "Cancer"),
    (("ma", "mi", "mu", "me", "mo", "ta", "ti", "tu", "te", "म", "ट"), "Leo"),
    (("to", "pa", "pi", "pu", "sha", "na", "tha", "pe", "po", "प", "ष", "ण", "ठ"), "Virgo"),
    (("ra", "ri", "ru", "re", "ro", "ti", "tu", "te", "र", "त"), "Libra"),
    (("na", "ni", "nu", "ne", "no", "ya", "yi", "yu", "न", "य"), "Scorpio"),
    (("ye", "yo", "bha", "bhi", "bhu", "dha", "pha", "भ", "ध", "फ"), "Sagittarius"),
    (("ja", "ji", "khi", "khu", "khe", "kho", "ga", "gi", "ज", "ख", "ग"), "Capricorn"),
    (("gu", "ge", "go", "sa", "si", "su", "se", "so", "da", "स", "द"), "Aquarius"),
    (("di", "du", "tha", "jha", "cha", "chi", "थ", "झ", "च", "द"), "Pisces"),
)

# Varna per Rashi (0=Aries..11=Pisces): 3=Brahmin, 2=Kshatriya, 1=Vaishya, 0=Shudra
_VARNA = (2, 1, 0, 3, 2, 1, 0, 3, 2, 1, 0, 3)

# Vashya category per Rashi: 0=Chatushpada, 1=Manava, 2=Jalachara, 3=Vanachara, 4=Keeta
_VASHYA = (0, 0, 1, 2, 3, 1, 1, 4, 1, 2, 1, 2)

# Yoni animal index (0..13) per Nakshatra (0..26)
_YONI_BY_NAK = (
    0, 1, 2, 3, 3, 4, 5, 2, 5, 6, 6, 7, 8, 9, 8, 9, 10, 10, 4, 11, 12, 11, 13, 0, 13, 7, 1
)

# Gana per Nakshatra: 0=Deva, 1=Manushya, 2=Rakshasa
_GANA_BY_NAK = (
    0, 1, 2, 1, 0, 1, 0, 0, 2, 2, 1, 1, 0, 2, 0, 2, 0, 2, 2, 1, 1, 0, 2, 2, 1, 1, 0
)

# Nadi per Nakshatra: 0=Adi (Vata), 1=Madhya (Pitta), 2=Antya (Kapha)
_NADI_BY_NAK = (
    0, 1, 2, 2, 1, 0, 0, 1, 2, 2, 1, 0, 0, 1, 2, 2, 1, 0, 0, 1, 2, 2, 1, 0, 0, 1, 2
)


# Pada order follows the Sanskrit Avakahada table, with Uttara Phalguni Te/To/Pa/Pi.
_NAMAKSHARA = tuple(map(str.split, (
    "चु चे चो ला", "ली लू ले लो", "अ ई उ ए", "ओ वा वी वू", "वे वो का की",
    "कु घ ङ छ", "के को हा ही", "हू हे हो डा", "डी डू डे डो", "मा मी मू मे",
    "मो टा टी टू", "टे टो पा पी", "पू ष ण ठ", "पे पो रा री", "रू रे रो ता",
    "ती तू ते तो", "ना नी नू ने", "नो या यी यू", "ये यो भा भी", "भू धा फा ढा",
    "भे भो जा जी", "खी खू खे खो", "गा गी गु गे", "गो सा सी सू", "से सो दा दी",
    "दू थ झ ञ", "दे दो चा ची",
)))

AVAKHADA_REFERENCES = (
    "https://www.venkateswaratemple.org/flyer/2026_27_EnglishPanchangamFinal.pdf#page=73",
    "https://www.drikpanchang.com/tutorials/jyotisha/kundali-match/ashta-kuta/vashya-kuta.html",
    "https://nidarshanavedh.com/calculators/avakhada-chakra-calculator/",
)


def vashya_index(longitude: float) -> int:
    lon = normalize_deg(longitude)
    sign = int(lon / 30)
    if sign == 8 and lon >= 255.0:
        return 0
    if sign == 9 and lon < 285.0:
        return 0
    return _VASHYA[sign]


def degree_dms(degrees: float) -> dict[str, int]:
    """Return DMS for a nonnegative degree quantity, carrying rounded seconds."""
    minutes, seconds = divmod(round(degrees * 3600), 60)
    whole, minutes = divmod(minutes, 60)
    return {"degrees": whole, "minutes": minutes, "seconds": seconds}


def infer_naam_rashi(full_name: str | None) -> str | None:
    """Derive traditional phonetic Naam Rashi from the spoken first syllable, separate from Janma Rashi."""
    if not full_name or not full_name.strip():
        return None
    token = full_name.strip().lower()
    for prefixes, rashi in _NAAM_SYLLABLE_TO_RASHI:
        if any(token.startswith(p) for p in prefixes):
            return rashi
    return None


def avakhada_chakra(chart: AstronomyChartResult, *, full_name: str | None = None) -> dict[str, Any]:
    if not chart.birth_time_known or chart.ascendant_rashi_index is None:
        return {"available": False, "reason": "A verified birth instant is needed for exact lunar attributes."}
    moon = chart.planets["Moon"]
    sign, nak = moon.rashi_index, moon.nakshatra_index
    moon_house = (sign - chart.ascendant_rashi_index) % 12 + 1
    house_paya = ("Gold", "Silver", "Copper", "Iron", "Silver", "Gold",
                  "Copper", "Iron", "Silver", "Copper", "Gold", "Iron")
    star_paya = "Gold" if nak in {26, 0, 1} else "Iron" if nak < 5 else "Silver" if nak < 17 else "Copper"
    yunja = "Purva" if nak == 26 or nak < 5 else "Madhya" if nak < 17 else "Apara"
    varna_idx = _VARNA[sign]
    vashya_idx = vashya_index(moon.longitude)
    gana_idx = _GANA_BY_NAK[nak]
    nadi_idx = _NADI_BY_NAK[nak]
    tatva_idx = sign % 4
    varna_en = ("Shudra", "Vaishya", "Kshatriya", "Brahmin")[varna_idx]
    vashya_en = ("Chatushpada", "Manava", "Jalachara", "Vanachara", "Keeta")[vashya_idx]
    gana_en = ("Deva", "Manushya", "Rakshasa")[gana_idx]
    nadi_en = ("Adi", "Madhya", "Antya")[nadi_idx]
    tatva_en = ("Fire", "Earth", "Air", "Water")[tatva_idx]
    naam_rashi = infer_naam_rashi(full_name)
    return {
        "available": True,
        "rashi": RASHIS[sign],
        "rashi_hi": _RASHI_HI[sign],
        "rashi_lord": moon.rashi_lord,
        "janma_rashi": RASHIS[sign],
        "naam_rashi": naam_rashi,
        "naam_rashi_note": "Naam Rashi is derived from spoken first syllable and kept distinct from astronomical Janma Rashi.",
        "varna": varna_en,
        "varna_hi": _VARNA_HI[varna_idx],
        "vashya": vashya_en,
        "vashya_hi": _VASHYA_HI[vashya_idx],
        "yoni": ("Horse", "Elephant", "Sheep", "Serpent", "Dog", "Cat", "Rat",
                 "Cow", "Buffalo", "Tiger", "Deer", "Monkey", "Mongoose", "Lion")[_YONI_BY_NAK[nak]],
        "gana": gana_en,
        "gana_hi": _GANA_HI[gana_idx],
        "nadi": nadi_en,
        "nadi_hi": _NADI_HI[nadi_idx],
        "tatva": tatva_en,
        "tatva_hi": _TATVA_HI[tatva_idx],
        "paya": {"moon_house": house_paya[moon_house - 1], "birth_nakshatra": star_paya,
                 "convention": "two_almanac_methods"},
        "yunja": yunja,
        "naming_syllable": _NAMAKSHARA[nak][moon.pada - 1],
        "moon_nakshatra": moon.nakshatra_name,
        "nakshatra": moon.nakshatra_name,
        "nakshatra_charan": moon.pada,
        "pada": moon.pada,
        "classification_method": "Standard BPHS / Muhurta Chintamani Lunar Ashtakoota Table",
        "disclaimer": "Avakhada classifications are traditional Jyotish matching conventions and never determine social status or human worth.",
        "references": list(AVAKHADA_REFERENCES),
    }
