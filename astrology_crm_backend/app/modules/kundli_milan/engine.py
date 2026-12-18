"""Kundli Milan (Ashtakoot 36-point compatibility & Mangal Dosha) calculation engine."""


from app.core.enums import AstrologySystem, ModuleStatus
from app.engines.astronomy import (
    NAKSHATRAS,
    RASHI_LORDS,
    RASHIS,
    AstroBirthInput,
    AyanamsaMode,
    HouseSystem,
    astronomy_engine,
)
from app.modules.vedic.attributes import (
    _GANA_BY_NAK,
    _NADI_BY_NAK,
    _VARNA,
    _YONI_BY_NAK,
    vashya_index,
)
from app.modules.vedic.engine import detect_yogas_and_doshas
from app.modules.vedic.schemas import AstrologyModuleResult, PartnerBirthInput

_YONI_ENEMIES = {(0, 8), (1, 13), (2, 11), (3, 12), (4, 10), (5, 6), (7, 9)}

_PLANET_FRIENDSHIP: dict[str, dict[str, str]] = {
    "Sun": {"Sun": "F", "Moon": "F", "Mars": "F", "Mercury": "N", "Jupiter": "F", "Venus": "E", "Saturn": "E"},
    "Moon": {"Sun": "F", "Moon": "F", "Mars": "N", "Mercury": "F", "Jupiter": "N", "Venus": "N", "Saturn": "N"},
    "Mars": {"Sun": "F", "Moon": "F", "Mars": "F", "Mercury": "E", "Jupiter": "F", "Venus": "N", "Saturn": "N"},
    "Mercury": {"Sun": "F", "Moon": "E", "Mars": "N", "Mercury": "F", "Jupiter": "N", "Venus": "F", "Saturn": "N"},
    "Jupiter": {"Sun": "F", "Moon": "F", "Mars": "F", "Mercury": "E", "Jupiter": "F", "Venus": "E", "Saturn": "N"},
    "Venus": {"Sun": "E", "Moon": "E", "Mars": "N", "Mercury": "F", "Jupiter": "N", "Venus": "F", "Saturn": "F"},
    "Saturn": {"Sun": "E", "Moon": "E", "Mars": "E", "Mercury": "F", "Jupiter": "N", "Venus": "F", "Saturn": "F"},
}


def run_kundli_milan_module(
    bride: PartnerBirthInput,
    groom: PartnerBirthInput,
) -> AstrologyModuleResult:
    """Compute 36-point Ashtakoot Gun Milan and Mangal Dosha comparison."""
    bride_chart = astronomy_engine.calculate_chart(
        AstroBirthInput(
            date_of_birth=bride.date_of_birth,
            birth_time=bride.birth_time,
            birth_time_accuracy=bride.birth_time_accuracy,
            latitude=bride.latitude,
            longitude=bride.longitude,
            iana_timezone=bride.iana_timezone,
            ayanamsa=AyanamsaMode.LAHIRI,
            house_system=HouseSystem.WHOLE_SIGN,
        )
    )
    groom_chart = astronomy_engine.calculate_chart(
        AstroBirthInput(
            date_of_birth=groom.date_of_birth,
            birth_time=groom.birth_time,
            birth_time_accuracy=groom.birth_time_accuracy,
            latitude=groom.latitude,
            longitude=groom.longitude,
            iana_timezone=groom.iana_timezone,
            ayanamsa=AyanamsaMode.LAHIRI,
            house_system=HouseSystem.WHOLE_SIGN,
        )
    )

    b_moon = bride_chart.planets["Moon"]
    g_moon = groom_chart.planets["Moon"]
    b_r, b_n = b_moon.rashi_index, b_moon.nakshatra_index
    g_r, g_n = g_moon.rashi_index, g_moon.nakshatra_index

    # 1. Varna (1)
    varna = 1.0 if _VARNA[g_r] >= _VARNA[b_r] else 0.0

    # 2. Vashya (2)
    b_vashya, g_vashya = vashya_index(b_moon.longitude), vashya_index(g_moon.longitude)
    if g_vashya == b_vashya:
        vashya = 2.0
    elif {g_vashya, b_vashya} in ({0, 1}, {1, 2}):
        vashya = 1.0
    else:
        vashya = 0.5

    # 3. Tara (3)
    t1 = ((g_n - b_n) % 27) % 9 + 1
    t2 = ((b_n - g_n) % 27) % 9 + 1
    bad_taras = {3, 5, 7}
    if t1 not in bad_taras and t2 not in bad_taras:
        tara = 3.0
    elif t1 not in bad_taras or t2 not in bad_taras:
        tara = 1.5
    else:
        tara = 0.0

    # 4. Yoni (4)
    y_b, y_g = _YONI_BY_NAK[b_n], _YONI_BY_NAK[g_n]
    pair = (min(y_b, y_g), max(y_b, y_g))
    if y_b == y_g:
        yoni = 4.0
    elif pair in _YONI_ENEMIES:
        yoni = 0.0
    else:
        yoni = 2.0

    # 5. Graha Maitri (5)
    l_b, l_g = RASHI_LORDS[b_r], RASHI_LORDS[g_r]
    rel1 = _PLANET_FRIENDSHIP[l_b][l_g]
    rel2 = _PLANET_FRIENDSHIP[l_g][l_b]
    if rel1 == "F" and rel2 == "F":
        maitri = 5.0
    elif {rel1, rel2} == {"F", "N"}:
        maitri = 4.0
    elif rel1 == "N" and rel2 == "N":
        maitri = 3.0
    elif {rel1, rel2} == {"F", "E"}:
        maitri = 1.0
    elif {rel1, rel2} == {"N", "E"}:
        maitri = 0.5
    else:
        maitri = 0.0

    # 6. Gana (6)
    g_b, g_g = _GANA_BY_NAK[b_n], _GANA_BY_NAK[g_n]
    if g_b == g_g:
        gana = 6.0
    elif {g_b, g_g} == {0, 1}:
        gana = 5.0
    elif {g_b, g_g} == {1, 2}:
        gana = 1.0
    else:
        gana = 0.0

    # 7. Bhakoot (7)
    dist_r = ((g_r - b_r) % 12) + 1
    bad_bhakoot = dist_r in {2, 12, 5, 9, 6, 8}
    bhakoot = 0.0 if (bad_bhakoot and l_b != l_g) else 7.0

    # 8. Nadi (8)
    nadi = 0.0 if _NADI_BY_NAK[b_n] == _NADI_BY_NAK[g_n] else 8.0

    total_score = round(varna + vashya + tara + yoni + maitri + gana + bhakoot + nadi, 2)

    b_doshas = detect_yogas_and_doshas(bride_chart)["doshas"]
    g_doshas = detect_yogas_and_doshas(groom_chart)["doshas"]
    b_mangal = next((d for d in b_doshas if "Mangal" in d["name"]), None)
    g_mangal = next((d for d in g_doshas if "Mangal" in d["name"]), None)
    both_manglik = bool(b_mangal and b_mangal["present"] and g_mangal and g_mangal["present"])

    return AstrologyModuleResult(
        system=AstrologySystem.KUNDLI_MILAN,
        status=ModuleStatus.COMPLETED,
        engine_name=bride_chart.engine_name,
        engine_version=bride_chart.engine_version,
        calculation_settings={"ayanamsa": "lahiri", "method": "Ashtakoot"},
        data={
            "bride": {
                "full_name": bride.full_name,
                "moon_rashi": RASHIS[b_r],
                "moon_nakshatra": NAKSHATRAS[b_n],
                "mangal_dosha": b_mangal,
            },
            "groom": {
                "full_name": groom.full_name,
                "moon_rashi": RASHIS[g_r],
                "moon_nakshatra": NAKSHATRAS[g_n],
                "mangal_dosha": g_mangal,
            },
            "ashtakoot_breakdown": {
                "varna": {"score": varna, "max": 1.0},
                "vashya": {"score": vashya, "max": 2.0},
                "tara": {"score": tara, "max": 3.0},
                "yoni": {"score": yoni, "max": 4.0},
                "graha_maitri": {"score": maitri, "max": 5.0},
                "gana": {"score": gana, "max": 6.0},
                "bhakoot": {"score": bhakoot, "max": 7.0},
                "nadi": {"score": nadi, "max": 8.0},
            },
            "total_score": total_score,
            "max_score": 36.0,
            "traditional_threshold_met": total_score >= 18.0,
            "mangal_dosha_mutual_cancellation": both_manglik,
        },
        warnings=[*bride_chart.warnings, *groom_chart.warnings],
        missing_inputs=[],
        source_references=["Brihat Parashara Hora Shastra", "Muhurta Chintamani"],
    )
