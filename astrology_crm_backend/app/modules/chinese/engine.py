"""Chinese Astrology / BaZi (Four Pillars of Destiny) calculation engine."""

from datetime import date, datetime
from typing import Any

from app.core.enums import AstrologySystem, ModuleStatus
from app.engines.astronomy import AstroBirthInput, AyanamsaMode, astronomy_engine
from app.modules.vedic.schemas import AstrologyModuleResult

HEAVENLY_STEMS: tuple[dict[str, str], ...] = (
    {"name": "Jia", "chinese": "甲", "element": "Wood", "polarity": "Yang"},
    {"name": "Yi", "chinese": "乙", "element": "Wood", "polarity": "Yin"},
    {"name": "Bing", "chinese": "丙", "element": "Fire", "polarity": "Yang"},
    {"name": "Ding", "chinese": "丁", "element": "Fire", "polarity": "Yin"},
    {"name": "Wu", "chinese": "戊", "element": "Earth", "polarity": "Yang"},
    {"name": "Ji", "chinese": "己", "element": "Earth", "polarity": "Yin"},
    {"name": "Geng", "chinese": "庚", "element": "Metal", "polarity": "Yang"},
    {"name": "Xin", "chinese": "辛", "element": "Metal", "polarity": "Yin"},
    {"name": "Ren", "chinese": "壬", "element": "Water", "polarity": "Yang"},
    {"name": "Gui", "chinese": "癸", "element": "Water", "polarity": "Yin"},
)

EARTHLY_BRANCHES: tuple[dict[str, str], ...] = (
    {"name": "Zi", "chinese": "子", "animal": "Rat", "element": "Water", "polarity": "Yang"},
    {"name": "Chou", "chinese": "丑", "animal": "Ox", "element": "Earth", "polarity": "Yin"},
    {"name": "Yin", "chinese": "寅", "animal": "Tiger", "element": "Wood", "polarity": "Yang"},
    {"name": "Mao", "chinese": "卯", "animal": "Rabbit", "element": "Wood", "polarity": "Yin"},
    {"name": "Chen", "chinese": "辰", "animal": "Dragon", "element": "Earth", "polarity": "Yang"},
    {"name": "Si", "chinese": "巳", "animal": "Snake", "element": "Fire", "polarity": "Yin"},
    {"name": "Wu", "chinese": "午", "animal": "Horse", "element": "Fire", "polarity": "Yang"},
    {"name": "Wei", "chinese": "未", "animal": "Goat", "element": "Earth", "polarity": "Yin"},
    {"name": "Shen", "chinese": "申", "animal": "Monkey", "element": "Metal", "polarity": "Yang"},
    {"name": "You", "chinese": "酉", "animal": "Rooster", "element": "Metal", "polarity": "Yin"},
    {"name": "Xu", "chinese": "戌", "animal": "Dog", "element": "Earth", "polarity": "Yang"},
    {"name": "Hai", "chinese": "亥", "animal": "Pig", "element": "Water", "polarity": "Yin"},
)


def _pillar_dict(stem_idx: int, branch_idx: int) -> dict[str, Any]:
    s = HEAVENLY_STEMS[stem_idx % 10]
    b = EARTHLY_BRANCHES[branch_idx % 12]
    return {
        "stem": s["name"],
        "stem_chinese": s["chinese"],
        "stem_element": s["element"],
        "stem_polarity": s["polarity"],
        "branch": b["name"],
        "branch_chinese": b["chinese"],
        "zodiac_animal": b["animal"],
        "branch_element": b["element"],
        "branch_polarity": b["polarity"],
    }


def _jdn(d: date) -> int:
    """Gregorian calendar date to integer Julian Day Number (noon-based)."""
    a = (14 - d.month) // 12
    y = d.year + 4800 - a
    m = d.month + 12 * a - 3
    return d.day + (153 * m + 2) // 5 + 365 * y + y // 4 - y // 100 + y // 400 - 32045


def run_chinese_bazi_module(
    birth_input: AstroBirthInput,
    gender: str | None = None,
) -> AstrologyModuleResult:
    """Calculate BaZi Four Pillars, Sexagenary cycle, Five Elements, and 10-year Luck Pillars."""
    trop_input = birth_input.model_copy(update={"ayanamsa": AyanamsaMode.TROPICAL})
    chart = astronomy_engine.calculate_chart(trop_input)
    sun_lon = chart.planets["Sun"].longitude  # 0..360 Tropical
    local_dt: datetime = chart.local_datetime

    # 1. Solar BaZi Year (begins at Lichun = 315° Tropical Sun longitude)
    bazi_year = local_dt.year
    if local_dt.month <= 2 and sun_lon < 315.0:
        bazi_year -= 1
    year_stem_idx = (bazi_year - 4) % 10
    year_branch_idx = (bazi_year - 4) % 12
    year_pillar = _pillar_dict(year_stem_idx, year_branch_idx)

    # 2. Solar BaZi Month (each 30° from 315° = Yin/Tiger month index 2)
    month_offset = int(((sun_lon - 315.0) % 360.0) // 30.0)  # 0..11
    month_branch_idx = (2 + month_offset) % 12
    # Five Tigers rule: Jia/Ji year -> Yin month starts with Bing (2)
    month_stem_start = ((year_stem_idx % 5) * 2 + 2) % 10
    month_stem_idx = (month_stem_start + month_offset) % 10
    month_pillar = _pillar_dict(month_stem_idx, month_branch_idx)

    # 3. Day Pillar (continuous Sexagenary cycle from JDN; 23:00-24:00 rolls to next day in BaZi)
    effective_date = local_dt.date()
    jdn = _jdn(effective_date)
    # Reference: 1949-10-01 (JDN 2433191) was Jia-Zi (index 0)
    day_cycle_idx = (jdn - 2433191) % 60
    day_stem_idx = day_cycle_idx % 10
    day_branch_idx = day_cycle_idx % 12
    day_pillar = _pillar_dict(day_stem_idx, day_branch_idx)

    # 4. Hour Pillar (if birth time is known)
    hour_pillar: dict[str, Any] | None = None
    if chart.birth_time_known:
        # 23:00-01:00 -> Zi (0), 01:00-03:00 -> Chou (1), ...
        hour_branch_idx = ((local_dt.hour + 1) // 2) % 12
        # Five Rats rule: Jia/Ji day -> Zi hour starts with Jia (0)
        hour_stem_start = (day_stem_idx % 5) * 2
        hour_stem_idx = (hour_stem_start + hour_branch_idx) % 10
        hour_pillar = _pillar_dict(hour_stem_idx, hour_branch_idx)

    # 5. Five Elements & Yin-Yang distribution across available pillars
    pillars = [year_pillar, month_pillar, day_pillar]
    if hour_pillar is not None:
        pillars.append(hour_pillar)

    elements_count = {"Wood": 0, "Fire": 0, "Earth": 0, "Metal": 0, "Water": 0}
    yin_yang_count = {"Yang": 0, "Yin": 0}
    for p in pillars:
        elements_count[p["stem_element"]] += 1
        elements_count[p["branch_element"]] += 1
        yin_yang_count[p["stem_polarity"]] += 1
        yin_yang_count[p["branch_polarity"]] += 1

    # 6. 10-Year Luck Pillars (Da Yun)
    is_yang_year = (year_stem_idx % 2) == 0
    is_male = (gender or "").strip().lower() in {"male", "m"}
    forward = is_yang_year if is_male else not is_yang_year
    # Days to next/prev Jieqi (30° boundary from 315°) -> 3 days = 1 year
    deg_into_month = (sun_lon - 315.0) % 30.0
    deg_dist = (30.0 - deg_into_month) if forward else deg_into_month
    start_age = max(1, int(round(deg_dist / 3.0)))

    luck_pillars: list[dict[str, Any]] = []
    for i in range(1, 9):
        step = i if forward else -i
        lp = _pillar_dict(month_stem_idx + step, month_branch_idx + step)
        lp["start_age"] = start_age + (i - 1) * 10
        lp["end_age"] = start_age + i * 10 - 1
        luck_pillars.append(lp)

    status = ModuleStatus.COMPLETED if chart.birth_time_known else ModuleStatus.PARTIAL
    missing = [] if chart.birth_time_known else ["exact_birth_time_for_hour_pillar"]

    return AstrologyModuleResult(
        system=AstrologySystem.CHINESE,
        status=status,
        engine_name=chart.engine_name,
        engine_version=chart.engine_version,
        calculation_settings={"solar_term_reference": "Lichun 315 deg Tropical"},
        data={
            "bazi_solar_year": bazi_year,
            "zodiac_animal": year_pillar["zodiac_animal"],
            "day_master": {
                "stem": day_pillar["stem"],
                "chinese": day_pillar["stem_chinese"],
                "element": day_pillar["stem_element"],
                "polarity": day_pillar["stem_polarity"],
            },
            "four_pillars": {
                "year": year_pillar,
                "month": month_pillar,
                "day": day_pillar,
                "hour": hour_pillar,
            },
            "five_elements": elements_count,
            "yin_yang_balance": yin_yang_count,
            "luck_pillars_direction": "forward" if forward else "backward",
            "luck_pillars": luck_pillars,
        },
        warnings=chart.warnings,
        missing_inputs=missing,
        source_references=["BaZi / Four Pillars of Destiny (Solar Jieqi System)"],
    )
