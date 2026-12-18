"""AstrologyAPI (astrologyapi.com) HTTP Basic Auth provider implementation."""

from typing import Any

from app.core.config import settings
from app.engines.astronomy.schemas import AstroBirthInput
from app.engines.astronomy.timezone import resolve_birth_datetime
from app.integrations.astrology.base import AstrologyProvider
from app.integrations.astrology.capabilities import AstrologyFeature
from app.integrations.astrology.exceptions import ProviderAuthenticationError
from app.integrations.astrology.normalizers import (
    normalize_planet_list,
    normalize_provider_response,
)


class AstrologyAPIProvider(AstrologyProvider):
    """Integration client for AstrologyAPI (https://json.astrologyapi.com/v1)."""

    provider_name = "astrologyapi"
    display_name = "AstrologyAPI (json.astrologyapi.com)"
    cost_per_call_usd = 0.002
    supported_features = {
        AstrologyFeature.BIRTH_DETAILS,
        AstrologyFeature.PLANET_POSITIONS,
        AstrologyFeature.BIRTH_CHART,
        AstrologyFeature.DIVISIONAL_CHART,
        AstrologyFeature.NAKSHATRA,
        AstrologyFeature.PANCHANG,
        AstrologyFeature.DASHA,
        AstrologyFeature.YOGAS,
        AstrologyFeature.DOSHAS,
        AstrologyFeature.KP_ANALYSIS,
        AstrologyFeature.LAL_KITAB_ANALYSIS,
        AstrologyFeature.WESTERN_ANALYSIS,
        AstrologyFeature.NUMEROLOGY,
        AstrologyFeature.COMPATIBILITY,
        AstrologyFeature.REMEDIES,
    }

    def __init__(self) -> None:
        super().__init__(rate_limit_rpm=120)

    def is_configured(self) -> bool:
        # Supports either (User ID + API Key Basic Auth) OR token-only x-astrologyapi-key header
        return bool(settings.ASTROLOGY_API_KEY)

    def _auth_headers_and_tuple(self) -> tuple[dict[str, str], tuple[str, str] | None]:
        if not self.is_configured():
            raise ProviderAuthenticationError(
                "ASTROLOGY_API_KEY is not configured",
                provider=self.provider_name,
            )
        if settings.ASTROLOGY_API_USER_ID:
            return {}, (settings.ASTROLOGY_API_USER_ID, settings.ASTROLOGY_API_KEY)
        return {"x-astrologyapi-key": settings.ASTROLOGY_API_KEY}, None

    def _build_birth_payload(self, birth_input: AstroBirthInput) -> dict[str, Any]:
        local_dt, _, _, _ = resolve_birth_datetime(
            dob=birth_input.date_of_birth,
            birth_time=birth_input.birth_time,
            iana_timezone=birth_input.iana_timezone,
            birth_time_accuracy=birth_input.birth_time_accuracy,
        )
        offset = local_dt.utcoffset()
        tzone_hours = (offset.total_seconds() / 3600.0) if offset is not None else 0.0
        return {
            "day": local_dt.day,
            "month": local_dt.month,
            "year": local_dt.year,
            "hour": local_dt.hour,
            "min": local_dt.minute,
            "lat": birth_input.latitude,
            "lon": birth_input.longitude,
            "tzone": round(tzone_hours, 4),
        }

    async def _post(
        self, endpoint: str, payload: dict[str, Any], language: str = "en"
    ) -> dict[str, Any]:
        base = settings.ASTROLOGY_API_BASE_URL.rstrip("/")
        url = f"{base}/{endpoint.lstrip('/')}"
        auth_headers, auth_tuple = self._auth_headers_and_tuple()
        headers = {"Content-Type": "application/json", "Accept-Language": language, **auth_headers}
        _, resp_json, latency_ms = await self._request_with_retry(
            "POST",
            url,
            headers=headers,
            auth=auth_tuple,
            json_body=payload,
        )
        return {"endpoint": endpoint, "latency_ms": latency_ms, "raw": resp_json}

    async def get_birth_details(self, birth_input: AstroBirthInput, **kwargs: Any) -> dict[str, Any]:
        self._require_supported(AstrologyFeature.BIRTH_DETAILS)
        lang = kwargs.get("language", "en")
        res = await self._post("birth_details", self._build_birth_payload(birth_input), lang)
        return normalize_provider_response(
            provider=self.provider_name,
            feature=AstrologyFeature.BIRTH_DETAILS.value,
            raw_payload=res["raw"],
            calculation_settings={"ayanamsa": birth_input.ayanamsa.value},
        )

    async def get_planet_positions(self, birth_input: AstroBirthInput, **kwargs: Any) -> dict[str, Any]:
        self._require_supported(AstrologyFeature.PLANET_POSITIONS)
        lang = kwargs.get("language", "en")
        res = await self._post("planets/extended", self._build_birth_payload(birth_input), lang)
        raw = res["raw"]
        return normalize_provider_response(
            provider=self.provider_name,
            feature=AstrologyFeature.PLANET_POSITIONS.value,
            raw_payload={"planets": normalize_planet_list(self.provider_name, raw), "raw": raw},
            calculation_settings={"ayanamsa": birth_input.ayanamsa.value},
        )

    async def get_birth_chart(self, birth_input: AstroBirthInput, **kwargs: Any) -> dict[str, Any]:
        self._require_supported(AstrologyFeature.BIRTH_CHART)
        lang = kwargs.get("language", "en")
        res = await self._post("horo_chart/D1", self._build_birth_payload(birth_input), lang)
        return normalize_provider_response(
            provider=self.provider_name,
            feature=AstrologyFeature.BIRTH_CHART.value,
            raw_payload=res["raw"],
        )

    async def get_divisional_chart(
        self, birth_input: AstroBirthInput, division: str = "D9", **kwargs: Any
    ) -> dict[str, Any]:
        self._require_supported(AstrologyFeature.DIVISIONAL_CHART)
        lang = kwargs.get("language", "en")
        varga = division.upper()
        res = await self._post(f"horo_chart/{varga}", self._build_birth_payload(birth_input), lang)
        return normalize_provider_response(
            provider=self.provider_name,
            feature=AstrologyFeature.DIVISIONAL_CHART.value,
            raw_payload={"division": varga, "chart": res["raw"]},
        )

    async def get_nakshatra(self, birth_input: AstroBirthInput, **kwargs: Any) -> dict[str, Any]:
        self._require_supported(AstrologyFeature.NAKSHATRA)
        lang = kwargs.get("language", "en")
        res = await self._post("astro_details", self._build_birth_payload(birth_input), lang)
        return normalize_provider_response(
            provider=self.provider_name,
            feature=AstrologyFeature.NAKSHATRA.value,
            raw_payload=res["raw"],
        )

    async def get_panchang(self, birth_input: AstroBirthInput, **kwargs: Any) -> dict[str, Any]:
        self._require_supported(AstrologyFeature.PANCHANG)
        lang = kwargs.get("language", "en")
        res = await self._post("basic_panchang", self._build_birth_payload(birth_input), lang)
        return normalize_provider_response(
            provider=self.provider_name,
            feature=AstrologyFeature.PANCHANG.value,
            raw_payload=res["raw"],
        )

    async def get_dasha(self, birth_input: AstroBirthInput, **kwargs: Any) -> dict[str, Any]:
        self._require_supported(AstrologyFeature.DASHA)
        lang = kwargs.get("language", "en")
        res = await self._post("current_vdasha_all", self._build_birth_payload(birth_input), lang)
        return normalize_provider_response(
            provider=self.provider_name,
            feature=AstrologyFeature.DASHA.value,
            raw_payload=res["raw"],
        )

    async def get_yogas(self, birth_input: AstroBirthInput, **kwargs: Any) -> dict[str, Any]:
        self._require_supported(AstrologyFeature.YOGAS)
        lang = kwargs.get("language", "en")
        res = await self._post("astro_details", self._build_birth_payload(birth_input), lang)
        return normalize_provider_response(
            provider=self.provider_name,
            feature=AstrologyFeature.YOGAS.value,
            raw_payload=res["raw"],
        )

    async def get_doshas(self, birth_input: AstroBirthInput, **kwargs: Any) -> dict[str, Any]:
        self._require_supported(AstrologyFeature.DOSHAS)
        lang = kwargs.get("language", "en")
        payload = self._build_birth_payload(birth_input)
        manglik = await self._post("manglik", payload, lang)
        kalsarpa = await self._post("kalsarpa_details", payload, lang)
        pitra = await self._post("pitra_dosha_report", payload, lang)
        return normalize_provider_response(
            provider=self.provider_name,
            feature=AstrologyFeature.DOSHAS.value,
            raw_payload={
                "manglik_dosha": manglik["raw"],
                "kalsarpa_details": kalsarpa["raw"],
                "pitra_dosha": pitra["raw"],
            },
        )

    async def get_kp_analysis(self, birth_input: AstroBirthInput, **kwargs: Any) -> dict[str, Any]:
        self._require_supported(AstrologyFeature.KP_ANALYSIS)
        lang = kwargs.get("language", "en")
        payload = self._build_birth_payload(birth_input)
        planets = await self._post("kp_planets", payload, lang)
        cusps = await self._post("kp_house_cusps", payload, lang)
        return normalize_provider_response(
            provider=self.provider_name,
            feature=AstrologyFeature.KP_ANALYSIS.value,
            raw_payload={"kp_planets": planets["raw"], "kp_house_cusps": cusps["raw"]},
        )

    async def get_lal_kitab_analysis(self, birth_input: AstroBirthInput, **kwargs: Any) -> dict[str, Any]:
        self._require_supported(AstrologyFeature.LAL_KITAB_ANALYSIS)
        lang = kwargs.get("language", "en")
        payload = self._build_birth_payload(birth_input)
        horoscope = await self._post("lalkitab_horoscope", payload, lang)
        planets = await self._post("lalkitab_planets", payload, lang)
        return normalize_provider_response(
            provider=self.provider_name,
            feature=AstrologyFeature.LAL_KITAB_ANALYSIS.value,
            raw_payload={"lalkitab_horoscope": horoscope["raw"], "lalkitab_planets": planets["raw"]},
        )

    async def get_western_analysis(self, birth_input: AstroBirthInput, **kwargs: Any) -> dict[str, Any]:
        self._require_supported(AstrologyFeature.WESTERN_ANALYSIS)
        lang = kwargs.get("language", "en")
        res = await self._post("western_horoscope", self._build_birth_payload(birth_input), lang)
        return normalize_provider_response(
            provider=self.provider_name,
            feature=AstrologyFeature.WESTERN_ANALYSIS.value,
            raw_payload=res["raw"],
        )

    async def get_numerology(self, **kwargs: Any) -> dict[str, Any]:
        self._require_supported(AstrologyFeature.NUMEROLOGY)
        birth_input: AstroBirthInput | None = kwargs.get("birth_input")
        name: str = kwargs.get("full_name", "")
        if birth_input is None:
            raise ValueError("birth_input is required for AstrologyAPI numerology")
        payload = {
            "day": birth_input.date_of_birth.day,
            "month": birth_input.date_of_birth.month,
            "year": birth_input.date_of_birth.year,
            "name": name,
        }
        res = await self._post("numero_table", payload, kwargs.get("language", "en"))
        return normalize_provider_response(
            provider=self.provider_name,
            feature=AstrologyFeature.NUMEROLOGY.value,
            raw_payload=res["raw"],
        )

    async def get_compatibility(
        self, bride: AstroBirthInput, groom: AstroBirthInput, **kwargs: Any
    ) -> dict[str, Any]:
        self._require_supported(AstrologyFeature.COMPATIBILITY)
        b = self._build_birth_payload(bride)
        g = self._build_birth_payload(groom)
        payload = {
            "m_day": g["day"], "m_month": g["month"], "m_year": g["year"],
            "m_hour": g["hour"], "m_min": g["min"], "m_lat": g["lat"], "m_lon": g["lon"], "m_tzone": g["tzone"],
            "f_day": b["day"], "f_month": b["month"], "f_year": b["year"],
            "f_hour": b["hour"], "f_min": b["min"], "f_lat": b["lat"], "f_lon": b["lon"], "f_tzone": b["tzone"],
        }
        res = await self._post("match_ashtakoot_points", payload, kwargs.get("language", "en"))
        return normalize_provider_response(
            provider=self.provider_name,
            feature=AstrologyFeature.COMPATIBILITY.value,
            raw_payload=res["raw"],
        )

    async def get_remedies(self, birth_input: AstroBirthInput, **kwargs: Any) -> dict[str, Any]:
        self._require_supported(AstrologyFeature.REMEDIES)
        lang = kwargs.get("language", "en")
        payload = self._build_birth_payload(birth_input)
        gem = await self._post("gem_suggestion", payload, lang)
        rudraksha = await self._post("rudraksha_suggestion", payload, lang)
        puja = await self._post("puja_suggestion", payload, lang)
        return normalize_provider_response(
            provider=self.provider_name,
            feature=AstrologyFeature.REMEDIES.value,
            raw_payload={
                "gem_suggestion": gem["raw"],
                "rudraksha_suggestion": rudraksha["raw"],
                "puja_suggestion": puja["raw"],
                "requires_astrologer_filtering": True,
            },
        )
