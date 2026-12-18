"""Jatak Shastra natal interpretation calculation engine."""

from typing import Any

from app.core.enums import AstrologySystem
from app.engines.astronomy.schemas import AstroBirthInput
from app.modules.vedic.engine import run_vedic_module
from app.modules.vedic.schemas import AstrologyModuleResult


def run_jatak_module(birth_input: AstroBirthInput) -> AstrologyModuleResult:
    """Synthesize Jatak Shastra natal parameters (Lagna, Moon, Sun, Dignities, Yogas, Bala)."""
    vedic = run_vedic_module(birth_input)
    chart = vedic.data["chart"]
    sun = chart["planets"]["Sun"]
    moon = chart["planets"]["Moon"]
    dignities = vedic.data["planetary_dignities"]
    shadbala = vedic.data["shadbala"]
    yogas_doshas = vedic.data["yogas_and_doshas"]
    panchang = vedic.data["birth_panchang"]

    strong_planets = [
        p for p, d in dignities.items() if d.get("dignity") in ("Exalted", "Own Sign", "Moolatrikona")
    ]
    combust_planets = [p for p, d in dignities.items() if d.get("is_combust")]

    data: dict[str, Any] = {
        "lagna": {
            "rashi": chart.get("ascendant_rashi"),
            "vedic_rashi": chart.get("ascendant_vedic_rashi"),
            "nakshatra": chart.get("ascendant_nakshatra"),
            "pada": chart.get("ascendant_pada"),
        }
        if chart.get("birth_time_known")
        else None,
        "janam_rashi": moon["rashi_name"],
        "sun_sign": sun["rashi_name"],
        "janam_nakshatra": moon["nakshatra_name"],
        "nakshatra_pada": moon["pada"],
        "birth_panchang": panchang,
        "strong_planets": strong_planets,
        "combust_planets": combust_planets,
        "planetary_dignities": dignities,
        "shadbala_summary": shadbala,
        "yogas": yogas_doshas.get("yogas", []),
        "doshas": yogas_doshas.get("doshas", []),
    }

    return AstrologyModuleResult(
        system=AstrologySystem.JATAK,
        status=vedic.status,
        engine_name="jatak-shastra-engine",
        engine_version="1.0.0",
        calculation_settings=vedic.calculation_settings,
        data=data,
        warnings=vedic.warnings,
        missing_inputs=vedic.missing_inputs,
        source_references=["Brihat Jataka", "Saravali", "Phaladeepika", "Brihat Parashara Hora Shastra"],
    )
