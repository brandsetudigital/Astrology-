"""Prokerala Astrology API v2 provider with OAuth2 client_credentials token caching."""

import asyncio
import time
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


class ProkeralaProvider(AstrologyProvider):
    """Integration client for Prokerala Astrology API v2 (https://api.prokerala.com)."""

    provider_name = "prokerala"
    display_name = "Prokerala Astrology API v2"
    cost_per_call_usd = 0.0025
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
        AstrologyFeature.COMPATIBILITY,
        AstrologyFeature.MUHURAT,
    }

    _AYANAMSA_CODE = {
        AyanamsaMode.LAHIRI: 1,
        AyanamsaMode.RAMAN: 3,
        AyanamsaMode.KP: 5,
    }

    def __init__(self) -> None:
        super().__init__(rate_limit_rpm=90)
        self._access_token: str | None = None
        self._token_expires_at: float = 0.0
        self._token_lock = asyncio.Lock()

    def is_configured(self) -> bool:
        return bool(settings.PROKERALA_CLIENT_ID and settings.PROKERALA_CLIENT_SECRET)

    async def _get_access_token(self) -> str:
        if not self.is_configured():
            raise ProviderAuthenticationError(
                "PROKERALA_CLIENT_ID and PROKERALA_CLIENT_SECRET are not configured",
                provider=self.provider_name,
            )
        async with self._token_lock:
            if self._access_token and time.monotonic() < self._token_expires_at - 30:
                return self._access_token

            base = settings.PROKERALA_BASE_URL.rstrip("/")
            token_url = f"{base}/token"
            _, payload, _ = await self._request_with_retry(
                "POST",
                token_url,
                data={
                    "grant_type": "client_credentials",
                    "client_id": settings.PROKERALA_CLIENT_ID,
                    "client_secret": settings.PROKERALA_CLIENT_SECRET,
                },
            )
            token = payload.get("access_token")
            if not token:
                raise ProviderAuthenticationError(
                    "Prokerala OAuth token response missing access_token",
                    provider=self.provider_name,
                )
            expires_in = float(payload.get("expires_in", 3600))
            self._access_token = str(token)
            self._token_expires_at = time.monotonic() + expires_in
            return self._access_token

    def _build_params(self, birth_input: AstroBirthInput, language: str = "en") -> dict[str, Any]:
        local_dt, _, _, _ = resolve_birth_datetime(
            dob=birth_input.date_of_birth,
            birth_time=birth_input.birth_time,
            iana_timezone=birth_input.iana_timezone,
            birth_time_accuracy=birth_input.birth_time_accuracy,
        )
        return {
            "ayanamsa": self._AYANAMSA_CODE.get(birth_input.ayanamsa, 1),
            "coordinates": f"{birth_input.latitude},{birth_input.longitude}",
            "datetime": local_dt.isoformat(),
            "la": language,
        }

    async def _get(self, path: str, params: dict[str, Any]) -> dict[str, Any]:
        token = await self._get_access_token()
        base = settings.PROKERALA_BASE_URL.rstrip("/")
        url = f"{base}/{path.lstrip('/')}"
        _, payload, latency_ms = await self._request_with_retry(
            "GET",
            url,
            headers={"Authorization": f"Bearer {token}"},
            params=params,
        )
        return {"endpoint": path, "latency_ms": latency_ms, "raw": payload}

    async def get_birth_details(self, birth_input: AstroBirthInput, **kwargs: Any) -> dict[str, Any]:
        self._require_supported(AstrologyFeature.BIRTH_DETAILS)
        res = await self._get("v2/astrology/birth-details", self._build_params(birth_input, kwargs.get("language", "en")))
        return normalize_provider_response(
            provider=self.provider_name,
            feature=AstrologyFeature.BIRTH_DETAILS.value,
            raw_payload=res["raw"],
        )

    async def get_planet_positions(self, birth_input: AstroBirthInput, **kwargs: Any) -> dict[str, Any]:
        self._require_supported(AstrologyFeature.PLANET_POSITIONS)
        res = await self._get("v2/astrology/planet-position", self._build_params(birth_input, kwargs.get("language", "en")))
        data_node = res["raw"].get("data", res["raw"])
        planets_raw = data_node.get("planet_position", data_node) if isinstance(data_node, dict) else data_node
        return normalize_provider_response(
            provider=self.provider_name,
            feature=AstrologyFeature.PLANET_POSITIONS.value,
            raw_payload={"planets": normalize_planet_list(self.provider_name, planets_raw), "raw": res["raw"]},
        )

    async def get_birth_chart(self, birth_input: AstroBirthInput, **kwargs: Any) -> dict[str, Any]:
        self._require_supported(AstrologyFeature.BIRTH_CHART)
        params = self._build_params(birth_input, kwargs.get("language", "en"))
        params["chart_type"] = kwargs.get("chart_type", "rasi")
        params["chart_style"] = kwargs.get("chart_style", "north-indian")
        params["format"] = "json"
        res = await self._get("v2/astrology/birth-chart", params)
        return normalize_provider_response(
            provider=self.provider_name,
            feature=AstrologyFeature.BIRTH_CHART.value,
            raw_payload=res["raw"],
        )

    async def get_divisional_chart(
        self, birth_input: AstroBirthInput, division: str = "D9", **kwargs: Any
    ) -> dict[str, Any]:
        self._require_supported(AstrologyFeature.DIVISIONAL_CHART)
        params = self._build_params(birth_input, kwargs.get("language", "en"))
        params["chart_type"] = division.lower()
        res = await self._get("v2/astrology/divisional-planet-position", params)
        return normalize_provider_response(
            provider=self.provider_name,
            feature=AstrologyFeature.DIVISIONAL_CHART.value,
            raw_payload={"division": division, "chart": res["raw"]},
        )

    async def get_nakshatra(self, birth_input: AstroBirthInput, **kwargs: Any) -> dict[str, Any]:
        self._require_supported(AstrologyFeature.NAKSHATRA)
        return await self.get_birth_details(birth_input, **kwargs)

    async def get_panchang(self, birth_input: AstroBirthInput, **kwargs: Any) -> dict[str, Any]:
        self._require_supported(AstrologyFeature.PANCHANG)
        res = await self._get("v2/astrology/panchang", self._build_params(birth_input, kwargs.get("language", "en")))
        return normalize_provider_response(
            provider=self.provider_name,
            feature=AstrologyFeature.PANCHANG.value,
            raw_payload=res["raw"],
        )

    async def get_dasha(self, birth_input: AstroBirthInput, **kwargs: Any) -> dict[str, Any]:
        self._require_supported(AstrologyFeature.DASHA)
        res = await self._get("v2/astrology/dasha-periods", self._build_params(birth_input, kwargs.get("language", "en")))
        return normalize_provider_response(
            provider=self.provider_name,
            feature=AstrologyFeature.DASHA.value,
            raw_payload=res["raw"],
        )

    async def get_yogas(self, birth_input: AstroBirthInput, **kwargs: Any) -> dict[str, Any]:
        self._require_supported(AstrologyFeature.YOGAS)
        res = await self._get("v2/astrology/yoga-details", self._build_params(birth_input, kwargs.get("language", "en")))
        return normalize_provider_response(
            provider=self.provider_name,
            feature=AstrologyFeature.YOGAS.value,
            raw_payload=res["raw"],
        )

    async def get_doshas(self, birth_input: AstroBirthInput, **kwargs: Any) -> dict[str, Any]:
        self._require_supported(AstrologyFeature.DOSHAS)
        params = self._build_params(birth_input, kwargs.get("language", "en"))
        mangal = await self._get("v2/astrology/mangal-dosha", params)
        kaalsarp = await self._get("v2/astrology/kaalsarp-dosha", params)
        sadesati = await self._get("v2/astrology/sade-sati", params)
        return normalize_provider_response(
            provider=self.provider_name,
            feature=AstrologyFeature.DOSHAS.value,
            raw_payload={
                "mangal_dosha": mangal["raw"],
                "kaalsarp_dosha": kaalsarp["raw"],
                "sade_sati": sadesati["raw"],
            },
        )

    async def get_compatibility(
        self, bride: AstroBirthInput, groom: AstroBirthInput, **kwargs: Any
    ) -> dict[str, Any]:
        self._require_supported(AstrologyFeature.COMPATIBILITY)
        b = self._build_params(bride, kwargs.get("language", "en"))
        g = self._build_params(groom, kwargs.get("language", "en"))
        params = {
            "ayanamsa": b["ayanamsa"],
            "girl_coordinates": b["coordinates"],
            "girl_dob": b["datetime"],
            "boy_coordinates": g["coordinates"],
            "boy_dob": g["datetime"],
            "la": kwargs.get("language", "en"),
        }
        res = await self._get("v2/astrology/kundli-matching", params)
        return normalize_provider_response(
            provider=self.provider_name,
            feature=AstrologyFeature.COMPATIBILITY.value,
            raw_payload=res["raw"],
        )

    async def get_muhurat(self, **kwargs: Any) -> dict[str, Any]:
        self._require_supported(AstrologyFeature.MUHURAT)
        birth_input: AstroBirthInput = kwargs["birth_input"]
        res = await self._get(
            "v2/astrology/auspicious-period",
            self._build_params(birth_input, kwargs.get("language", "en")),
        )
        return normalize_provider_response(
            provider=self.provider_name,
            feature=AstrologyFeature.MUHURAT.value,
            raw_payload=res["raw"],
        )
