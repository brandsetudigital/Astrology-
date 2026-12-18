"""Numerology calculation engine (Chaldean, Pythagorean, Lo Shu Grid, Compatibility)."""

from datetime import date
from typing import Any

from app.core.enums import AstrologySystem, ModuleStatus
from app.modules.vedic.schemas import AstrologyModuleResult

_PYTHAGOREAN_MAP: dict[str, int] = {
    "A": 1, "J": 1, "S": 1,
    "B": 2, "K": 2, "T": 2,
    "C": 3, "L": 3, "U": 3,
    "D": 4, "M": 4, "V": 4,
    "E": 5, "N": 5, "W": 5,
    "F": 6, "O": 6, "X": 6,
    "G": 7, "P": 7, "Y": 7,
    "H": 8, "Q": 8, "Z": 8,
    "I": 9, "R": 9,
}

_CHALDEAN_MAP: dict[str, int] = {
    "A": 1, "I": 1, "J": 1, "Q": 1, "Y": 1,
    "B": 2, "K": 2, "R": 2,
    "C": 3, "G": 3, "L": 3, "S": 3,
    "D": 4, "M": 4, "T": 4,
    "E": 5, "H": 5, "N": 5, "X": 5,
    "U": 6, "V": 6, "W": 6,
    "O": 7, "Z": 7,
    "F": 8, "P": 8,
}

_VOWELS = {"A", "E", "I", "O", "U"}

_PLANET_BY_NUMBER: dict[int, str] = {
    1: "Sun",
    2: "Moon",
    3: "Jupiter",
    4: "Rahu",
    5: "Mercury",
    6: "Venus",
    7: "Ketu",
    8: "Saturn",
    9: "Mars",
}


def _reduce_number(num: int, *, preserve_master: bool = False) -> int:
    while num > 9:
        if preserve_master and num in (11, 22, 33):
            return num
        num = sum(int(ch) for ch in str(num))
    return num


def _name_breakdown(name: str, mapping: dict[str, int], *, preserve_master: bool) -> dict[str, Any]:
    letters = [ch for ch in name.upper() if ch in mapping]
    total = sum(mapping[ch] for ch in letters)
    reduced = _reduce_number(total, preserve_master=preserve_master)
    vowel_sum = sum(mapping[ch] for ch in letters if ch in _VOWELS)
    cons_sum = sum(mapping[ch] for ch in letters if ch not in _VOWELS)
    return {
        "compound_total": total,
        "reduced_number": reduced,
        "ruling_planet": _PLANET_BY_NUMBER.get(_reduce_number(reduced), "Master"),
        "soul_urge_vowel_number": _reduce_number(vowel_sum, preserve_master=preserve_master)
        if vowel_sum
        else 0,
        "personality_consonant_number": _reduce_number(
            cons_sum, preserve_master=preserve_master
        )
        if cons_sum
        else 0,
        "letter_values": [{ch: mapping[ch]} for ch in letters],
    }


def _lo_shu_grid(dob: date) -> dict[str, Any]:
    digits_str = f"{dob.day:02d}{dob.month:02d}{dob.year:04d}"
    counts = {str(n): 0 for n in range(1, 10)}
    for ch in digits_str:
        if ch != "0" and ch in counts:
            counts[ch] += 1

    birth_num = _reduce_number(dob.day)
    destiny_num = _reduce_number(sum(int(c) for c in digits_str))
    # Kua / Driver-Conductor support
    present = [n for n in range(1, 10) if counts[str(n)] > 0]
    missing = [n for n in range(1, 10) if counts[str(n)] == 0]

    planes = {
        "mental_plane_4_9_2": all(counts[str(n)] > 0 for n in (4, 9, 2)),
        "emotional_plane_3_5_7": all(counts[str(n)] > 0 for n in (3, 5, 7)),
        "practical_plane_8_1_6": all(counts[str(n)] > 0 for n in (8, 1, 6)),
        "thought_plane_4_3_8": all(counts[str(n)] > 0 for n in (4, 3, 8)),
        "will_plane_9_5_1": all(counts[str(n)] > 0 for n in (9, 5, 1)),
        "action_plane_2_7_6": all(counts[str(n)] > 0 for n in (2, 7, 6)),
    }
    return {
        "digit_counts": counts,
        "present_numbers": present,
        "missing_numbers": missing,
        "completed_planes": [k for k, v in planes.items() if v],
        "birth_number_moolank": birth_num,
        "destiny_number_bhagyank": destiny_num,
    }


_LUCKY_TRADITIONS: dict[int, dict[str, Any]] = {
    1: {"lucky_numbers": [1, 3, 5, 9], "lucky_colors": ["Gold", "Saffron", "Light Yellow"], "lucky_days": ["Sunday", "Thursday"]},
    2: {"lucky_numbers": [1, 2, 5, 7], "lucky_colors": ["White", "Cream", "Silver"], "lucky_days": ["Monday", "Friday"]},
    3: {"lucky_numbers": [1, 3, 6, 9], "lucky_colors": ["Yellow", "Orange", "Rose"], "lucky_days": ["Thursday", "Tuesday"]},
    4: {"lucky_numbers": [1, 5, 6, 7], "lucky_colors": ["Electric Blue", "Grey", "Khaki"], "lucky_days": ["Saturday", "Sunday"]},
    5: {"lucky_numbers": [1, 3, 5, 6], "lucky_colors": ["Emerald Green", "Light Grey", "White"], "lucky_days": ["Wednesday", "Friday"]},
    6: {"lucky_numbers": [3, 5, 6, 9], "lucky_colors": ["Light Blue", "Pink", "White"], "lucky_days": ["Friday", "Wednesday"]},
    7: {"lucky_numbers": [1, 2, 4, 5], "lucky_colors": ["Light Green", "White", "Pale Yellow"], "lucky_days": ["Monday", "Sunday"]},
    8: {"lucky_numbers": [3, 5, 6], "lucky_colors": ["Dark Blue", "Black", "Purple"], "lucky_days": ["Saturday", "Wednesday"]},
    9: {"lucky_numbers": [1, 3, 6, 9], "lucky_colors": ["Red", "Coral", "Pink"], "lucky_days": ["Tuesday", "Thursday"]},
}


_COLOR_HI = {
    "Gold": "सुनहरा", "Saffron": "केसरिया", "Light Yellow": "हल्का पीला",
    "White": "सफ़ेद", "Cream": "क्रीम", "Silver": "चाँदी जैसा",
    "Yellow": "पीला", "Orange": "नारंगी", "Rose": "गुलाबी",
    "Electric Blue": "चमकीला नीला", "Grey": "धूसर", "Khaki": "खाकी",
    "Emerald Green": "पन्ना हरा", "Light Grey": "हल्का धूसर", "Light Blue": "हल्का नीला",
    "Pink": "गुलाबी", "Light Green": "हल्का हरा", "Pale Yellow": "फीका पीला",
    "Dark Blue": "गहरा नीला", "Black": "काला", "Purple": "बैंगनी", "Red": "लाल", "Coral": "मूंगा रंग",
}


def run_numerology_module(
    *,
    full_name: str | None,
    dob: date | None,
    business_name: str | None = None,
    alternative_names: list[str] | None = None,
    partner_name: str | None = None,
    partner_dob: date | None = None,
    target_date: date | None = None,
) -> AstrologyModuleResult:
    """Compute Chaldean, Pythagorean, Personal cycles, Business Name, Compatibility, and Lo Shu."""
    if not full_name and dob is None:
        return AstrologyModuleResult(
            system=AstrologySystem.NUMEROLOGY,
            status=ModuleStatus.NEEDS_INPUT,
            engine_name="numerology-engine",
            engine_version="1.1.0",
            data={},
            missing_inputs=["full_name", "date_of_birth"],
            source_references=["Chaldean & Pythagorean Numerology Standards"],
        )

    ref_date = target_date or date.today()
    data: dict[str, Any] = {
        "policies": {
            "reduction_policy": "Recursive digit summation to 1-9; Master numbers (11, 22, 33) preserved in Pythagorean/Life Path and reduced in Chaldean/Moolank.",
            "transliteration_policy": "ASCII A-Z uppercase letter mapping (non-alphabetic characters ignored).",
            "number_mappings": {"chaldean": _CHALDEAN_MAP, "pythagorean": _PYTHAGOREAN_MAP},
        }
    }
    missing: list[str] = []

    if dob is not None:
        birth_num = _reduce_number(dob.day)
        digits = [int(ch) for ch in f"{dob.day:02d}{dob.month:02d}{dob.year:04d}"]
        raw_dob_sum = sum(digits)
        life_path = _reduce_number(raw_dob_sum, preserve_master=True)
        bhagyank = _reduce_number(raw_dob_sum, preserve_master=False)
        personal_year = _reduce_number(
            _reduce_number(dob.day) + _reduce_number(dob.month) + _reduce_number(ref_date.year)
        )
        personal_month = _reduce_number(personal_year + ref_date.month)
        personal_day = _reduce_number(personal_month + ref_date.day)
        data["dob_numbers"] = {
            "mulank": birth_num,
            "birth_number_moolank": birth_num,
            "birth_number_planet": _PLANET_BY_NUMBER.get(birth_num),
            "bhagyank": bhagyank,
            "life_path_number": life_path,
            "life_path_number_bhagyank": life_path,
            "life_path_planet": _PLANET_BY_NUMBER.get(_reduce_number(life_path)),
            "personal_year": personal_year,
            "personal_month": personal_month,
            "personal_day": personal_day,
            "reference_date": ref_date.isoformat(),
            "calculation_steps": {
                "mulank_steps": f"day={dob.day} -> sum={birth_num}",
                "bhagyank_steps": f"digits={digits} -> sum={raw_dob_sum} -> reduced={bhagyank} (master_preserved={life_path})",
                "personal_year_steps": f"day_red({_reduce_number(dob.day)}) + month_red({_reduce_number(dob.month)}) + year_red({_reduce_number(ref_date.year)}) -> {personal_year}",
                "personal_month_steps": f"personal_year({personal_year}) + month({ref_date.month}) -> {personal_month}",
                "personal_day_steps": f"personal_month({personal_month}) + day({ref_date.day}) -> {personal_day}",
            },
        }
        data["lo_shu_grid"] = _lo_shu_grid(dob)
        preferences = _LUCKY_TRADITIONS[birth_num]
        data["traditional_lucky_preferences"] = {
            **preferences, "based_on": "mulank", "mulank": birth_num,
            "lucky_colors_hi": [_COLOR_HI[color] for color in preferences["lucky_colors"]],
        }
    else:
        missing.append("date_of_birth")

    if full_name:
        chaldean = _name_breakdown(full_name, _CHALDEAN_MAP, preserve_master=False)
        pythagorean = _name_breakdown(full_name, _PYTHAGOREAN_MAP, preserve_master=True)
        data["chaldean_name"] = chaldean
        data["pythagorean_name"] = pythagorean
        data["namank"] = {
            "chaldean_namank": chaldean["reduced_number"],
            "chaldean_compound": chaldean["compound_total"],
            "pythagorean_expression": pythagorean["reduced_number"],
            "soul_urge_number": pythagorean["soul_urge_vowel_number"],
        }
    else:
        missing.append("full_name")

    if business_name:
        data["business_name_analysis"] = {
            "business_name": business_name,
            "chaldean": _name_breakdown(business_name, _CHALDEAN_MAP, preserve_master=False),
            "pythagorean": _name_breakdown(business_name, _PYTHAGOREAN_MAP, preserve_master=True),
        }

    if alternative_names:
        data["alternative_name_spellings"] = [
            {
                "candidate_name": alt,
                "chaldean": _name_breakdown(alt, _CHALDEAN_MAP, preserve_master=False),
                "pythagorean": _name_breakdown(alt, _PYTHAGOREAN_MAP, preserve_master=True),
            }
            for alt in alternative_names
            if alt and alt.strip()
        ]

    if partner_dob is not None and dob is not None:
        p_birth = _reduce_number(partner_dob.day)
        self_birth = _reduce_number(dob.day)
        diff = abs(self_birth - p_birth)
        harmony = "Harmonious" if diff in (0, 2, 4) else ("Neutral" if diff in (1, 3, 5) else "Challenging")
        data["compatibility"] = {
            "self_birth_number": self_birth,
            "partner_birth_number": p_birth,
            "partner_name": partner_name,
            "alignment": harmony,
        }

    status = ModuleStatus.COMPLETED if not missing else ModuleStatus.PARTIAL
    return AstrologyModuleResult(
        system=AstrologySystem.NUMEROLOGY,
        status=status,
        engine_name="numerology-engine",
        engine_version="1.1.0",
        calculation_settings={"methods": ["Chaldean", "Pythagorean", "LoShu"]},
        data=data,
        missing_inputs=missing,
        source_references=[
            "Cheiro's Book of Numbers (Chaldean)",
            "Pythagorean Numerology",
            "Lo Shu Grid Traditions",
        ],
    )
