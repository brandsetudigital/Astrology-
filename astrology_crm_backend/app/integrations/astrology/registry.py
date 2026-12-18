"""Provider Registry, compatible fallback router, response caching, and usage tracking."""

import hashlib
import json
import time
import uuid
from datetime import UTC, datetime, timedelta
from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.engines.astronomy.schemas import AstroBirthInput, AyanamsaMode
from app.integrations.astrology.astrology_api import AstrologyAPIProvider
from app.integrations.astrology.base import AstrologyProvider
from app.integrations.astrology.capabilities import (
    PROVIDER_CAPABILITY_MATRIX,
    AstrologyFeature,
    build_module_capability_registry,
)
from app.integrations.astrology.exceptions import (
    AstrologyProviderError,
    ProviderUnsupportedError,
)
from app.integrations.astrology.free_astrology import FreeAstrologyAPIProvider
from app.integrations.astrology.models import ApiUsageLog, AstrologyApiResponseLog
from app.integrations.astrology.prokerala import ProkeralaProvider
from app.integrations.astrology.swiss_ephemeris import SwissEphemerisProvider


class ProviderRegistry:
    """Central registry managing astrology provider selection, compatible fallback, caching, and telemetry."""

    def __init__(self) -> None:
        self._providers: dict[str, AstrologyProvider] = {
            "astrologyapi": AstrologyAPIProvider(),
            "prokerala": ProkeralaProvider(),
            "free_astrology": FreeAstrologyAPIProvider(),
            "swiss_ephemeris": SwissEphemerisProvider(),
            "local_astronomy": SwissEphemerisProvider(),
        }
        # Per-feature primary overrides when desired
        self._feature_overrides: dict[AstrologyFeature, str] = {}

    def get_provider(self, name: str) -> AstrologyProvider | None:
        return self._providers.get(name.strip().lower())

    def set_feature_provider(self, feature: AstrologyFeature, provider_name: str) -> None:
        self._feature_overrides[feature] = provider_name.strip().lower()

    def select_provider_name(self, feature: AstrologyFeature) -> str:
        if feature in self._feature_overrides:
            return self._feature_overrides[feature]
        configured = (settings.ASTROLOGY_PROVIDER or "local_astronomy").strip().lower()
        provider = self._providers.get(configured)
        if provider and provider.is_configured() and provider.supports(feature):
            return configured
        return "local_astronomy"

    @staticmethod
    def are_conventions_compatible(
        primary_name: str, fallback_name: str, birth_input: AstroBirthInput | None = None
    ) -> bool:
        """Verify calculation conventions match before using a silent fallback."""
        if primary_name == fallback_name:
            return True
        if birth_input is not None and birth_input.ayanamsa == AyanamsaMode.TROPICAL:
            # Free Astrology API is sidereal-only on standard endpoints
            if fallback_name == "free_astrology":
                return False
        # Sidereal Lahiri/KP/Raman Vedic providers are convention-compatible for Lahiri charts
        return True

    @staticmethod
    def _build_request_hash(provider_name: str, feature: AstrologyFeature, params: dict[str, Any]) -> str:
        raw = json.dumps(
            {"provider": provider_name, "feature": feature.value, "params": params},
            sort_keys=True,
            default=str,
        )
        return hashlib.sha256(raw.encode("utf-8")).hexdigest()

    async def execute_feature(
        self,
        feature: AstrologyFeature,
        *,
        birth_input: AstroBirthInput | None = None,
        db: AsyncSession | None = None,
        case_id: uuid.UUID | None = None,
        user_id: uuid.UUID | None = None,
        provider_override: str | None = None,
        cache_ttl_seconds: int = 86400,
        **kwargs: Any,
    ) -> dict[str, Any]:
        """Execute a capability with caching, compatible fallback, and usage tracking."""
        primary_name = (provider_override or self.select_provider_name(feature)).strip().lower()
        provider = self._providers.get(primary_name)
        if provider is None:
            provider = self._providers["local_astronomy"]
            primary_name = "local_astronomy"

        params_for_hash = {
            "birth_input": birth_input.model_dump(mode="json") if birth_input else None,
            **{k: v for k, v in kwargs.items() if k not in ("db",)},
        }
        req_hash = self._build_request_hash(primary_name, feature, params_for_hash)

        # 1. Check response cache if DB session available
        if db is not None and cache_ttl_seconds > 0:
            now = datetime.now(UTC)
            cached = (
                await db.execute(
                    select(AstrologyApiResponseLog)
                    .where(
                        AstrologyApiResponseLog.provider_name == primary_name,
                        AstrologyApiResponseLog.request_hash == req_hash,
                    )
                    .order_by(AstrologyApiResponseLog.created_at.desc())
                    .limit(1)
                )
            ).scalar_one_or_none()
            if cached is not None and (cached.cached_until is None or cached.cached_until.replace(tzinfo=UTC) > now):
                db.add(
                    ApiUsageLog(
                        provider_name=primary_name,
                        feature_key=feature.value,
                        endpoint=cached.endpoint,
                        case_id=case_id,
                        user_id=user_id,
                        cache_hit=True,
                        status_code=200,
                        latency_ms=0,
                        estimated_cost_usd=0.0,
                    )
                )
                await db.flush()
                return {**cached.normalized_payload, "cache_hit": True}

        # 2. Execute primary provider
        start = time.perf_counter()
        try:
            if not provider.is_configured():
                raise AstrologyProviderError(
                    f"Provider '{primary_name}' is not configured",
                    provider=primary_name,
                    retryable=True,
                )
            if not provider.supports(feature):
                raise ProviderUnsupportedError(
                    f"Provider '{primary_name}' does not support '{feature.value}'",
                    provider=primary_name,
                )

            method = getattr(provider, feature.value)
            if birth_input is not None and feature not in (
                AstrologyFeature.NUMEROLOGY,
                AstrologyFeature.COMPATIBILITY,
                AstrologyFeature.MUHURAT,
            ):
                result = await method(birth_input, **kwargs)
            elif feature == AstrologyFeature.COMPATIBILITY:
                result = await method(kwargs["bride"], kwargs["groom"], **kwargs)
            else:
                result = await method(**{**kwargs, **({"birth_input": birth_input} if birth_input else {})})

            latency_ms = int((time.perf_counter() - start) * 1000)

            if db is not None:
                expires = datetime.now(UTC) + timedelta(seconds=cache_ttl_seconds) if cache_ttl_seconds > 0 else None
                db.add(
                    AstrologyApiResponseLog(
                        provider_name=primary_name,
                        endpoint=feature.value,
                        request_hash=req_hash,
                        response_status=200,
                        normalized_payload=result,
                        raw_payload=None,
                        cached_until=expires,
                    )
                )
                db.add(
                    ApiUsageLog(
                        provider_name=primary_name,
                        feature_key=feature.value,
                        endpoint=feature.value,
                        case_id=case_id,
                        user_id=user_id,
                        cache_hit=False,
                        status_code=200,
                        latency_ms=latency_ms,
                        estimated_cost_usd=provider.cost_per_call_usd,
                    )
                )
                await db.flush()
            return {**result, "cache_hit": False}

        except AstrologyProviderError as exc:
            latency_ms = int((time.perf_counter() - start) * 1000)
            if db is not None:
                db.add(
                    ApiUsageLog(
                        provider_name=primary_name,
                        feature_key=feature.value,
                        endpoint=feature.value,
                        case_id=case_id,
                        user_id=user_id,
                        cache_hit=False,
                        status_code=exc.status_code,
                        latency_ms=latency_ms,
                        estimated_cost_usd=0.0,
                        error_message=str(exc),
                    )
                )
                await db.flush()

            # 3. Evaluate configured fallback provider
            fallback_name = (settings.ASTROLOGY_FALLBACK_PROVIDER or "local_astronomy").strip().lower()
            fallback = self._providers.get(fallback_name)
            if fallback and fallback_name != primary_name and fallback.is_configured() and fallback.supports(feature):
                compatible = self.are_conventions_compatible(primary_name, fallback_name, birth_input)
                fb_res = await self.execute_feature(
                    feature,
                    birth_input=birth_input,
                    db=db,
                    case_id=case_id,
                    user_id=user_id,
                    provider_override=fallback_name,
                    cache_ttl_seconds=cache_ttl_seconds,
                    **kwargs,
                )
                fb_res["fallback_used"] = True
                fb_res["primary_provider_error"] = str(exc)
                fb_res["conventions_compatible"] = compatible
                if not compatible:
                    fb_res["alternative_result_notice"] = (
                        f"Fallback provider '{fallback_name}' uses different calculation conventions from '{primary_name}'."
                    )
                return fb_res
            raise

    async def list_providers_health(self) -> list[dict[str, Any]]:
        results: list[dict[str, Any]] = []
        for key in ("astrologyapi", "prokerala", "free_astrology", "swiss_ephemeris"):
            p = self._providers[key]
            health = await p.health_check()
            health["is_primary_configured"] = (settings.ASTROLOGY_PROVIDER or "").lower() == key
            health["is_fallback_configured"] = (settings.ASTROLOGY_FALLBACK_PROVIDER or "").lower() == key
            results.append(health)
        return results

    @staticmethod
    def get_capability_matrix() -> dict[str, Any]:
        return {
            "providers": {
                prov: {feat.value: meta for feat, meta in feats.items()}
                for prov, feats in PROVIDER_CAPABILITY_MATRIX.items()
            },
            "modules": [m.model_dump(mode="json") for m in build_module_capability_registry()],
        }


provider_registry = ProviderRegistry()
