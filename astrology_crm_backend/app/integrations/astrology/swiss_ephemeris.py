"""Local Swiss Ephemeris / AstronomyEngine provider implementation."""

from datetime import datetime
from typing import Any

from app.core.config import settings
from app.engines.astronomy import astronomy_engine
from app.engines.astronomy.schemas import AstroBirthInput, AyanamsaMode
from app.integrations.astrology.base import AstrologyProvider
from app.integrations.astrology.capabilities import AstrologyFeature
from app.integrations.astrology.normalizers import (
    normalize_planet_list,
    normalize_provider_response,
)


class SwissEphemerisProvider(AstrologyProvider):
    """Deterministic local astronomy provider (Swiss Ephemeris if enabled/installed, else astronomy-engine)."""

    provider_name = "swiss_ephemeris"
    display_name = "Local Swiss Ephemeris / Astronomy Engine"
    cost_per_call_usd = 0.0
    supported_features = {
        AstrologyFeature.BIRTH_DETAILS,
        AstrologyFeature.PLANET_POSITIONS,
        AstrologyFeature.BIRTH_CHART,
        AstrologyFeature.DIVISIONAL_CHART,
        AstrologyFeature.NAKSHATRA,
        AstrologyFeature.PANCHANG,
        AstrologyFeature.DASHA,
        AstrologyFeature.TRANSITS,
        AstrologyFeature.YOGAS,
        AstrologyFeature.DOSHAS,
        AstrologyFeature.KP_ANALYSIS,
        AstrologyFeature.LAL_KITAB_ANALYSIS,
        AstrologyFeature.WESTERN_ANALYSIS,
        AstrologyFeature.NUMEROLOGY,
        AstrologyFeature.COMPATIBILITY,
        AstrologyFeature.MUHURAT,
    }

    def is_configured(self) -> bool:
        return True

    async def health_check(self) -> dict[str, Any]:
        return {
            "provider": self.provider_name,
            "display_name": self.display_name,
            "configured": True,
            "status": "ready",
            "active_backend": astronomy_engine.engine_name,
            "swiss_ephemeris_enabled_flag": settings.SWISS_EPHEMERIS_ENABLED,
            "licensing_notice": "Verify Swiss Ephemeris AGPL/Commercial license before commercial production use.",
            "supported_features": sorted(f.value for f in self.supported_features),
        }

    async def get_birth_details(self, birth_input: AstroBirthInput, **kwargs: Any) -> dict[str, Any]:
        chart = astronomy_engine.calculate_chart(birth_input)
        return normalize_provider_response(
            provider=chart.engine_name,
            feature=AstrologyFeature.BIRTH_DETAILS.value,
            raw_payload=chart.model_dump(mode="json"),
            calculation_settings=chart.calculation_settings,
        )

    async def get_planet_positions(self, birth_input: AstroBirthInput, **kwargs: Any) -> dict[str, Any]:
        chart = astronomy_engine.calculate_chart(birth_input)
        raw_planets = {k: v.model_dump(mode="json") for k, v in chart.planets.items()}
        return normalize_provider_response(
            provider=chart.engine_name,
            feature=AstrologyFeature.PLANET_POSITIONS.value,
            raw_payload={"planets": normalize_planet_list(chart.engine_name, raw_planets), "chart": chart.model_dump(mode="json")},
            calculation_settings=chart.calculation_settings,
        )

    async def get_birth_chart(self, birth_input: AstroBirthInput, **kwargs: Any) -> dict[str, Any]:
        from app.modules.vedic.engine import run_vedic_module
        res = run_vedic_module(birth_input, transit_utc=kwargs.get("transit_utc"))
        return normalize_provider_response(
            provider=res.engine_name,
            feature=AstrologyFeature.BIRTH_CHART.value,
            raw_payload=res.data,
            calculation_settings=res.calculation_settings,
        )

    async def get_divisional_chart(
        self, birth_input: AstroBirthInput, division: str = "D9", **kwargs: Any
    ) -> dict[str, Any]:
        from app.modules.vedic.engine import compute_shodashavarga
        chart = astronomy_engine.calculate_chart(birth_input)
        vargas = compute_shodashavarga(chart)
        v_key = division.upper()
        return normalize_provider_response(
            provider=chart.engine_name,
            feature=AstrologyFeature.DIVISIONAL_CHART.value,
            raw_payload={"division": v_key, "chart": vargas.get(v_key), "all_shodashavarga": vargas},
            calculation_settings=chart.calculation_settings,
        )

    async def get_nakshatra(self, birth_input: AstroBirthInput, **kwargs: Any) -> dict[str, Any]:
        chart = astronomy_engine.calculate_chart(birth_input)
        moon = chart.planets["Moon"]
        return normalize_provider_response(
            provider=chart.engine_name,
            feature=AstrologyFeature.NAKSHATRA.value,
            raw_payload={
                "moon_nakshatra": moon.nakshatra_name,
                "moon_nakshatra_lord": moon.nakshatra_lord,
                "moon_pada": moon.pada,
                "moon_rashi": moon.rashi_name,
            },
            calculation_settings=chart.calculation_settings,
        )

    async def get_panchang(self, birth_input: AstroBirthInput, **kwargs: Any) -> dict[str, Any]:
        from app.modules.vedic.engine import calculate_panchang
        chart = astronomy_engine.calculate_chart(birth_input)
        target_utc: datetime = kwargs.get("target_utc") or chart.utc_datetime
        panchang = calculate_panchang(
            target_utc, birth_input.latitude, birth_input.longitude, birth_input.iana_timezone
        )
        return normalize_provider_response(
            provider=chart.engine_name,
            feature=AstrologyFeature.PANCHANG.value,
            raw_payload=panchang,
            calculation_settings=chart.calculation_settings,
        )

    async def get_dasha(self, birth_input: AstroBirthInput, **kwargs: Any) -> dict[str, Any]:
        from app.modules.vedic.engine import compute_vimshottari_dasha
        chart = astronomy_engine.calculate_chart(birth_input)
        dasha = compute_vimshottari_dasha(
            chart.planets["Moon"].longitude, chart.utc_datetime, kwargs.get("transit_utc")
        )
        return normalize_provider_response(
            provider=chart.engine_name,
            feature=AstrologyFeature.DASHA.value,
            raw_payload=dasha,
            calculation_settings=chart.calculation_settings,
        )

    async def get_transits(self, birth_input: AstroBirthInput, **kwargs: Any) -> dict[str, Any]:
        from app.modules.vedic.engine import compute_gochar
        chart = astronomy_engine.calculate_chart(birth_input)
        gochar = compute_gochar(chart, kwargs.get("transit_utc"))
        return normalize_provider_response(
            provider=chart.engine_name,
            feature=AstrologyFeature.TRANSITS.value,
            raw_payload=gochar,
            calculation_settings=chart.calculation_settings,
        )

    async def get_yogas(self, birth_input: AstroBirthInput, **kwargs: Any) -> dict[str, Any]:
        from app.modules.vedic.engine import detect_yogas_and_doshas
        chart = astronomy_engine.calculate_chart(birth_input)
        yd = detect_yogas_and_doshas(chart)
        return normalize_provider_response(
            provider=chart.engine_name,
            feature=AstrologyFeature.YOGAS.value,
            raw_payload={"yogas": yd["yogas"]},
            calculation_settings=chart.calculation_settings,
        )

    async def get_doshas(self, birth_input: AstroBirthInput, **kwargs: Any) -> dict[str, Any]:
        from app.modules.vedic.engine import detect_yogas_and_doshas
        chart = astronomy_engine.calculate_chart(birth_input)
        yd = detect_yogas_and_doshas(chart)
        return normalize_provider_response(
            provider=chart.engine_name,
            feature=AstrologyFeature.DOSHAS.value,
            raw_payload={"doshas": yd["doshas"]},
            calculation_settings=chart.calculation_settings,
        )

    async def get_kp_analysis(self, birth_input: AstroBirthInput, **kwargs: Any) -> dict[str, Any]:
        from app.modules.kp.engine import run_kp_module
        res = run_kp_module(birth_input, horary_number=kwargs.get("horary_number"))
        return normalize_provider_response(
            provider=res.engine_name,
            feature=AstrologyFeature.KP_ANALYSIS.value,
            raw_payload=res.data,
            calculation_settings=res.calculation_settings,
        )

    async def get_lal_kitab_analysis(self, birth_input: AstroBirthInput, **kwargs: Any) -> dict[str, Any]:
        from app.modules.lal_kitab.engine import run_lal_kitab_module
        res = run_lal_kitab_module(birth_input, target_year=kwargs.get("target_year"))
        return normalize_provider_response(
            provider=res.engine_name,
            feature=AstrologyFeature.LAL_KITAB_ANALYSIS.value,
            raw_payload=res.data,
            calculation_settings=res.calculation_settings,
        )

    async def get_western_analysis(self, birth_input: AstroBirthInput, **kwargs: Any) -> dict[str, Any]:
        from app.modules.western.engine import run_western_module
        trop_input = birth_input.model_copy(update={"ayanamsa": AyanamsaMode.TROPICAL})
        res = run_western_module(trop_input, transit_utc=kwargs.get("transit_utc"), target_year=kwargs.get("target_year"))
        return normalize_provider_response(
            provider=res.engine_name,
            feature=AstrologyFeature.WESTERN_ANALYSIS.value,
            raw_payload=res.data,
            calculation_settings=res.calculation_settings,
        )

    async def get_numerology(self, **kwargs: Any) -> dict[str, Any]:
        from app.modules.numerology.engine import run_numerology_module
        res = run_numerology_module(
            full_name=kwargs.get("full_name"),
            dob=kwargs.get("dob"),
            business_name=kwargs.get("business_name"),
            partner_name=kwargs.get("partner_name"),
            partner_dob=kwargs.get("partner_dob"),
            target_date=kwargs.get("target_date"),
        )
        return normalize_provider_response(
            provider=res.engine_name,
            feature=AstrologyFeature.NUMEROLOGY.value,
            raw_payload=res.data,
        )

    async def get_compatibility(
        self, bride: AstroBirthInput, groom: AstroBirthInput, **kwargs: Any
    ) -> dict[str, Any]:
        from app.modules.kundli_milan.engine import run_kundli_milan_module
        from app.modules.vedic.schemas import PartnerBirthInput
        b_in = PartnerBirthInput(
            full_name=kwargs.get("bride_name", "Bride"),
            date_of_birth=bride.date_of_birth,
            birth_time=bride.birth_time,
            birth_time_accuracy=bride.birth_time_accuracy,
            latitude=bride.latitude,
            longitude=bride.longitude,
            iana_timezone=bride.iana_timezone,
        )
        g_in = PartnerBirthInput(
            full_name=kwargs.get("groom_name", "Groom"),
            date_of_birth=groom.date_of_birth,
            birth_time=groom.birth_time,
            birth_time_accuracy=groom.birth_time_accuracy,
            latitude=groom.latitude,
            longitude=groom.longitude,
            iana_timezone=groom.iana_timezone,
        )
        res = run_kundli_milan_module(b_in, g_in)
        return normalize_provider_response(
            provider=res.engine_name,
            feature=AstrologyFeature.COMPATIBILITY.value,
            raw_payload=res.data,
        )

    async def get_muhurat(self, **kwargs: Any) -> dict[str, Any]:
        from app.modules.muhurat.engine import run_muhurat_module
        res = run_muhurat_module(
            event_type=kwargs.get("event_type", "general_auspicious"),
            start_date=kwargs["start_date"],
            days_ahead=kwargs.get("days_ahead", 7),
            latitude=kwargs["latitude"],
            longitude=kwargs["longitude"],
            iana_timezone=kwargs.get("iana_timezone", "Asia/Kolkata"),
        )
        return normalize_provider_response(
            provider=res.engine_name,
            feature=AstrologyFeature.MUHURAT.value,
            raw_payload=res.data,
        )
