"""Abstract AstrologyProvider interface, rate limiter, and shared retry HTTP helper."""

import asyncio
import time
from abc import ABC, abstractmethod
from collections import deque
from typing import Any

import httpx

from app.core.config import settings
from app.engines.astronomy.schemas import AstroBirthInput
from app.integrations.astrology.capabilities import AstrologyFeature
from app.integrations.astrology.exceptions import (
    ProviderAuthenticationError,
    ProviderRateLimitError,
    ProviderUnavailableError,
    ProviderUnsupportedError,
)


class AsyncRateLimiter:
    """Simple async sliding-window rate limiter per provider."""

    def __init__(self, max_requests_per_minute: int = 60) -> None:
        self.max_rpm = max(1, max_requests_per_minute)
        self._timestamps: deque[float] = deque()
        self._lock = asyncio.Lock()

    async def acquire(self) -> None:
        async with self._lock:
            now = time.monotonic()
            while self._timestamps and now - self._timestamps[0] >= 60.0:
                self._timestamps.popleft()
            if len(self._timestamps) >= self.max_rpm:
                wait_for = 60.0 - (now - self._timestamps[0])
                if wait_for > 0:
                    await asyncio.sleep(min(wait_for, 2.0))
            self._timestamps.append(time.monotonic())


class AstrologyProvider(ABC):
    """Common interface implemented by all Astrology API and local calculation providers."""

    provider_name: str = "base"
    display_name: str = "Base Provider"
    supported_features: set[AstrologyFeature] = set()
    cost_per_call_usd: float = 0.0

    def __init__(self, rate_limit_rpm: int = 60) -> None:
        self._rate_limiter = AsyncRateLimiter(rate_limit_rpm)

    def supports(self, feature: AstrologyFeature) -> bool:
        return feature in self.supported_features

    def _require_supported(self, feature: AstrologyFeature) -> None:
        if not self.supports(feature):
            raise ProviderUnsupportedError(
                f"Provider '{self.provider_name}' does not support '{feature.value}'",
                provider=self.provider_name,
            )

    @abstractmethod
    def is_configured(self) -> bool:
        """Return True if required credentials/dependencies are available."""

    async def health_check(self) -> dict[str, Any]:
        """Return provider readiness and configuration status."""
        return {
            "provider": self.provider_name,
            "display_name": self.display_name,
            "configured": self.is_configured(),
            "status": "configured" if self.is_configured() else "unconfigured",
            "supported_features": sorted(f.value for f in self.supported_features),
        }

    async def _request_with_retry(
        self,
        method: str,
        url: str,
        *,
        headers: dict[str, str] | None = None,
        auth: tuple[str, str] | None = None,
        json_body: dict[str, Any] | None = None,
        params: dict[str, Any] | None = None,
        data: dict[str, Any] | None = None,
    ) -> tuple[int, dict[str, Any], int]:
        """Execute an async HTTP request with rate-limiting and exponential backoff retries."""
        await self._rate_limiter.acquire()
        timeout = httpx.Timeout(float(settings.API_TIMEOUT_SECONDS))
        max_retries = max(1, settings.MAX_API_RETRIES)
        last_exc: Exception | None = None

        for attempt in range(max_retries):
            start = time.perf_counter()
            try:
                async with httpx.AsyncClient(timeout=timeout) as client:
                    resp = await client.request(
                        method=method,
                        url=url,
                        headers=headers,
                        auth=auth,
                        json=json_body,
                        params=params,
                        data=data,
                    )
                latency_ms = int((time.perf_counter() - start) * 1000)

                if resp.status_code in (401, 403):
                    raise ProviderAuthenticationError(
                        f"Authentication failed for provider '{self.provider_name}' ({resp.status_code})",
                        provider=self.provider_name,
                        status_code=resp.status_code,
                    )
                if resp.status_code == 429:
                    if attempt < max_retries - 1:
                        await asyncio.sleep(0.5 * (2**attempt))
                        continue
                    raise ProviderRateLimitError(
                        f"Rate limit exceeded for provider '{self.provider_name}'",
                        provider=self.provider_name,
                        status_code=429,
                        retryable=True,
                    )
                if resp.status_code >= 500:
                    if attempt < max_retries - 1:
                        await asyncio.sleep(0.5 * (2**attempt))
                        continue
                    raise ProviderUnavailableError(
                        f"Provider '{self.provider_name}' returned {resp.status_code}",
                        provider=self.provider_name,
                        status_code=resp.status_code,
                        retryable=True,
                    )
                if resp.status_code >= 400:
                    raise ProviderUnavailableError(
                        f"Provider '{self.provider_name}' error {resp.status_code}: {resp.text[:300]}",
                        provider=self.provider_name,
                        status_code=resp.status_code,
                    )

                payload = resp.json() if resp.content else {}
                if not isinstance(payload, dict):
                    payload = {"items": payload}
                return resp.status_code, payload, latency_ms

            except (httpx.TimeoutException, httpx.TransportError) as exc:
                last_exc = exc
                if attempt < max_retries - 1:
                    await asyncio.sleep(0.5 * (2**attempt))
                    continue
                raise ProviderUnavailableError(
                    f"Network error calling '{self.provider_name}': {exc}",
                    provider=self.provider_name,
                    retryable=True,
                ) from exc

        raise ProviderUnavailableError(
            f"Request failed for '{self.provider_name}': {last_exc}",
            provider=self.provider_name,
        )

    # --- Standard Provider Interface Methods ---

    async def get_birth_details(self, birth_input: AstroBirthInput, **kwargs: Any) -> dict[str, Any]:
        self._require_supported(AstrologyFeature.BIRTH_DETAILS)
        raise ProviderUnsupportedError("Not implemented", provider=self.provider_name)

    async def get_planet_positions(self, birth_input: AstroBirthInput, **kwargs: Any) -> dict[str, Any]:
        self._require_supported(AstrologyFeature.PLANET_POSITIONS)
        raise ProviderUnsupportedError("Not implemented", provider=self.provider_name)

    async def get_birth_chart(self, birth_input: AstroBirthInput, **kwargs: Any) -> dict[str, Any]:
        self._require_supported(AstrologyFeature.BIRTH_CHART)
        raise ProviderUnsupportedError("Not implemented", provider=self.provider_name)

    async def get_divisional_chart(
        self, birth_input: AstroBirthInput, division: str = "D9", **kwargs: Any
    ) -> dict[str, Any]:
        self._require_supported(AstrologyFeature.DIVISIONAL_CHART)
        raise ProviderUnsupportedError("Not implemented", provider=self.provider_name)

    async def get_nakshatra(self, birth_input: AstroBirthInput, **kwargs: Any) -> dict[str, Any]:
        self._require_supported(AstrologyFeature.NAKSHATRA)
        raise ProviderUnsupportedError("Not implemented", provider=self.provider_name)

    async def get_panchang(self, birth_input: AstroBirthInput, **kwargs: Any) -> dict[str, Any]:
        self._require_supported(AstrologyFeature.PANCHANG)
        raise ProviderUnsupportedError("Not implemented", provider=self.provider_name)

    async def get_dasha(self, birth_input: AstroBirthInput, **kwargs: Any) -> dict[str, Any]:
        self._require_supported(AstrologyFeature.DASHA)
        raise ProviderUnsupportedError("Not implemented", provider=self.provider_name)

    async def get_transits(self, birth_input: AstroBirthInput, **kwargs: Any) -> dict[str, Any]:
        self._require_supported(AstrologyFeature.TRANSITS)
        raise ProviderUnsupportedError("Not implemented", provider=self.provider_name)

    async def get_yogas(self, birth_input: AstroBirthInput, **kwargs: Any) -> dict[str, Any]:
        self._require_supported(AstrologyFeature.YOGAS)
        raise ProviderUnsupportedError("Not implemented", provider=self.provider_name)

    async def get_doshas(self, birth_input: AstroBirthInput, **kwargs: Any) -> dict[str, Any]:
        self._require_supported(AstrologyFeature.DOSHAS)
        raise ProviderUnsupportedError("Not implemented", provider=self.provider_name)

    async def get_kp_analysis(self, birth_input: AstroBirthInput, **kwargs: Any) -> dict[str, Any]:
        self._require_supported(AstrologyFeature.KP_ANALYSIS)
        raise ProviderUnsupportedError("Not implemented", provider=self.provider_name)

    async def get_lal_kitab_analysis(self, birth_input: AstroBirthInput, **kwargs: Any) -> dict[str, Any]:
        self._require_supported(AstrologyFeature.LAL_KITAB_ANALYSIS)
        raise ProviderUnsupportedError("Not implemented", provider=self.provider_name)

    async def get_western_analysis(self, birth_input: AstroBirthInput, **kwargs: Any) -> dict[str, Any]:
        self._require_supported(AstrologyFeature.WESTERN_ANALYSIS)
        raise ProviderUnsupportedError("Not implemented", provider=self.provider_name)

    async def get_numerology(self, **kwargs: Any) -> dict[str, Any]:
        self._require_supported(AstrologyFeature.NUMEROLOGY)
        raise ProviderUnsupportedError("Not implemented", provider=self.provider_name)

    async def get_compatibility(
        self, bride: AstroBirthInput, groom: AstroBirthInput, **kwargs: Any
    ) -> dict[str, Any]:
        self._require_supported(AstrologyFeature.COMPATIBILITY)
        raise ProviderUnsupportedError("Not implemented", provider=self.provider_name)

    async def get_muhurat(self, **kwargs: Any) -> dict[str, Any]:
        self._require_supported(AstrologyFeature.MUHURAT)
        raise ProviderUnsupportedError("Not implemented", provider=self.provider_name)

    async def get_remedies(self, birth_input: AstroBirthInput, **kwargs: Any) -> dict[str, Any]:
        self._require_supported(AstrologyFeature.REMEDIES)
        raise ProviderUnsupportedError("Not implemented", provider=self.provider_name)
