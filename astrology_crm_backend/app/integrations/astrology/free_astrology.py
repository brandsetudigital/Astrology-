"""Free Astrology API (freeastrologyapi.com) provider implementation."""

from typing import Any

from app.core.config import settings
from app.engines.astronomy.schemas import AstroBirthInput, AyanamsaMode
from app.engines.astronomy.timezone import resolve_birth_datetime
from app.integrations.astrology.base import AstrologyProvider
from app.integrations.astrology.capabilities import AstrologyFeature
from app.integrations.astrology.exceptions import ProviderAuthenticationError
from app.integrations.astrology.normalizers import (
    normalize_planet_list,
    normalize_provider_response,
)


class FreeAstrologyAPIProvider(AstrologyProvider):
    """Integration client for Free Astrology API (https://json.freeastrologyapi.com)."""

    provider_name = "free_astrology"
    display_name = "Free Astrology API (freeastrologyapi.com)"
    cost_per_call_usd = 0.0
    supported_features = {
        AstrologyFeature.BIRTH_DETAILS,
        AstrologyFeature.PLANET_POSITIONS,
        AstrologyFeature.BIRTH_CHART,
        AstrologyFeature.DIVISIONAL_CHART,
        AstrologyFeature.NAKSHATRA,
        AstrologyFeature.PANCHANG,
        AstrologyFeature.DASHA,
        AstrologyFeature.COMPATIBILITY,
    }

    def __init__(self) -> None:
        super().__init__(rate_limit_rpm=50)

    def is_configured(self) -> bool:
        return bool(settings.FREE_ASTROLOGY_API_KEY)

    def _build_payload(self, birth_input: AstroBirthInput, language: str = "en") -> dict[str, Any]:
        local_dt, _, _, _ = resolve_birth_datetime(
            dob=birth_input.date_of_birth,
            birth_time=birth_input.birth_time,
            iana_timezone=birth_input.iana_timezone,
            birth_time_accuracy=birth_input.birth_time_accuracy,
        )
        offset = local_dt.utcoffset()
        tz_hours = (offset.total_seconds() / 3600.0) if offset is not None else 0.0
        ayanamsha = "lahiri" if birth_input.ayanamsa != AyanamsaMode.TROPICAL else "sayana"
        return {
            "year": local_dt.year,
            "month": local_dt.month,
            "date": local_dt.day,
            "hours": local_dt.hour,
            "minutes": local_dt.minute,
            "seconds": local_dt.second,
            "latitude": birth_input.latitude,
            "longitude": birth_input.longitude,
            "timezone": round(tz_hours, 4),
            "config": {
                "observation_point": "topocentric",
                "ayanamsha": ayanamsha,
                "language": language,
            },
        }

    async def _post(self, endpoint: str, payload: dict[str, Any]) -> dict[str, Any]:
        if not self.is_configured():
            raise ProviderAuthenticationError(
                "FREE_ASTROLOGY_API_KEY is not configured",
                provider=self.provider_name,
            )
        base = settings.FREE_ASTROLOGY_API_BASE_URL.rstrip("/")
        url = f"{base}/{endpoint.lstrip('/')}"
        _, resp_json, latency_ms = await self._request_with_retry(
            "POST",
            url,
            headers={
                "Content-Type": "application/json",
                "x-api-key": settings.FREE_ASTROLOGY_API_KEY,
            },
            json_body=payload,
        )
        return {"endpoint": endpoint, "latency_ms": latency_ms, "raw": resp_json}

    async def get_birth_details(self, birth_input: AstroBirthInput, **kwargs: Any) -> dict[str, Any]:
        self._require_supported(AstrologyFeature.BIRTH_DETAILS)
        return await self.get_planet_positions(birth_input, **kwargs)

    async def get_planet_positions(self, birth_input: AstroBirthInput, **kwargs: Any) -> dict[str, Any]:
        self._require_supported(AstrologyFeature.PLANET_POSITIONS)
        res = await self._post("planets/extended", self._build_payload(birth_input, kwargs.get("language", "en")))
        return normalize_provider_response(
            provider=self.provider_name,
            feature=AstrologyFeature.PLANET_POSITIONS.value,
            raw_payload={"planets": normalize_planet_list(self.provider_name, res["raw"]), "raw": res["raw"]},
        )

    async def get_birth_chart(self, birth_input: AstroBirthInput, **kwargs: Any) -> dict[str, Any]:
        self._require_supported(AstrologyFeature.BIRTH_CHART)
        res = await self._post("horoscope-chart-svg-code", self._build_payload(birth_input, kwargs.get("language", "en")))
        return normalize_provider_response(
            provider=self.provider_name,
            feature=AstrologyFeature.BIRTH_CHART.value,
            raw_payload=res["raw"],
        )

    async def get_divisional_chart(
        self, birth_input: AstroBirthInput, division: str = "D9", **kwargs: Any
    ) -> dict[str, Any]:
        self._require_supported(AstrologyFeature.DIVISIONAL_CHART)
        endpoint = "navamsa-chart-info" if division.upper() == "D9" else "divisional-chart-info"
        res = await self._post(endpoint, self._build_payload(birth_input, kwargs.get("language", "en")))
        return normalize_provider_response(
            provider=self.provider_name,
            feature=AstrologyFeature.DIVISIONAL_CHART.value,
            raw_payload={"division": division.upper(), "chart": res["raw"]},
        )

    async def get_nakshatra(self, birth_input: AstroBirthInput, **kwargs: Any) -> dict[str, Any]:
        self._require_supported(AstrologyFeature.NAKSHATRA)
        return await self.get_planet_positions(birth_input, **kwargs)

    async def get_panchang(self, birth_input: AstroBirthInput, **kwargs: Any) -> dict[str, Any]:
        self._require_supported(AstrologyFeature.PANCHANG)
        res = await self._post("panchang", self._build_payload(birth_input, kwargs.get("language", "en")))
        return normalize_provider_response(
            provider=self.provider_name,
            feature=AstrologyFeature.PANCHANG.value,
            raw_payload=res["raw"],
        )

    async def get_dasha(self, birth_input: AstroBirthInput, **kwargs: Any) -> dict[str, Any]:
        self._require_supported(AstrologyFeature.DASHA)
        res = await self._post("vimsottari/maha-dashas", self._build_payload(birth_input, kwargs.get("language", "en")))
        return normalize_provider_response(
            provider=self.provider_name,
            feature=AstrologyFeature.DASHA.value,
            raw_payload=res["raw"],
        )

    async def get_compatibility(
        self, bride: AstroBirthInput, groom: AstroBirthInput, **kwargs: Any
    ) -> dict[str, Any]:
        self._require_supported(AstrologyFeature.COMPATIBILITY)
        b = self._build_payload(bride)
        g = self._build_payload(groom)
        payload = {"female": b, "male": g, "config": b["config"]}
        res = await self._post("match-making/ashtakoot-score", payload)
        return normalize_provider_response(
            provider=self.provider_name,
            feature=AstrologyFeature.COMPATIBILITY.value,
            raw_payload=res["raw"],
        )
