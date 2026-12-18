"""Tests for Astrology provider auth, normalization, fallback, caching, rate limiting, and locations."""

from datetime import date, time
from unittest.mock import AsyncMock, patch

from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.enums import BirthTimeAccuracy
from app.engines.astronomy.schemas import AstroBirthInput, AyanamsaMode
from app.integrations.astrology.astrology_api import AstrologyAPIProvider
from app.integrations.astrology.capabilities import AstrologyFeature
from app.integrations.astrology.exceptions import ProviderRateLimitError, ProviderUnavailableError
from app.integrations.astrology.normalizers import normalize_planet_list
from app.integrations.astrology.prokerala import ProkeralaProvider
from app.integrations.astrology.registry import ProviderRegistry
from app.integrations.timezone.service import convert_historical_birth_time
from app.modules.users.models import User
from tests.conftest import auth_headers


def test_historical_timezone_dst_and_non_ist_offsets() -> None:
    """Verify historical timezone conversion does not assume +05:30 and handles DST transitions."""
    # Summer in New York (EDT = -04:00)
    summer = convert_historical_birth_time(
        dob=date(1998, 7, 15),
        birth_time=time(10, 30),
        latitude=40.7128,
        longitude=-74.0060,
        iana_timezone=None,
        birth_time_accuracy=BirthTimeAccuracy.EXACT,
    )
    assert summer["iana_timezone"] == "America/New_York"
    assert summer["historical_utc_offset"] == "-04:00"
    assert summer["is_dst"] is True

    # Winter in New York (EST = -05:00)
    winter = convert_historical_birth_time(
        dob=date(1998, 1, 15),
        birth_time=time(10, 30),
        latitude=40.7128,
        longitude=-74.0060,
        iana_timezone=None,
        birth_time_accuracy=BirthTimeAccuracy.EXACT,
    )
    assert winter["historical_utc_offset"] == "-05:00"
    assert winter["is_dst"] is False


def test_provider_response_normalization() -> None:
    """Verify AstrologyAPI/Prokerala/FreeAstrologyAPI planet structures normalize uniformly."""
    sample = [
        {"name": "Sun", "fullDegree": 118.5, "normDegree": 28.5, "sign": "Cancer", "nakshatra": "Ashlesha", "isRetro": "false", "house": 10},
        {"name": "Saturn", "fullDegree": 8.2, "normDegree": 8.2, "sign": "Aries", "nakshatra": "Ashwini", "isRetro": "true", "house": 7},
    ]
    norm = normalize_planet_list("astrologyapi", sample)
    assert len(norm) == 2
    assert norm[0]["planet"] == "Sun"
    assert norm[0]["is_retrograde"] is False
    assert norm[1]["is_retrograde"] is True
    assert norm[1]["house"] == 7


async def test_astrology_api_basic_auth_and_prokerala_oauth_caching() -> None:
    """Verify Basic Auth payload formatting and Prokerala OAuth2 token caching with mocked HTTP."""
    orig_uid, orig_key = settings.ASTROLOGY_API_USER_ID, settings.ASTROLOGY_API_KEY
    orig_cid, orig_csec = settings.PROKERALA_CLIENT_ID, settings.PROKERALA_CLIENT_SECRET
    settings.ASTROLOGY_API_USER_ID = "test_uid"
    settings.ASTROLOGY_API_KEY = "test_key"
    settings.PROKERALA_CLIENT_ID = "pk_id"
    settings.PROKERALA_CLIENT_SECRET = "pk_secret"

    try:
        birth = AstroBirthInput(
            date_of_birth=date(1998, 8, 15),
            birth_time=time(10, 30),
            latitude=22.7196,
            longitude=75.8577,
            iana_timezone="Asia/Kolkata",
        )
        a_api = AstrologyAPIProvider()
        with patch.object(a_api, "_request_with_retry", new_callable=AsyncMock) as mock_req:
            mock_req.return_value = (200, {"ascendant": "Virgo", "sunrise": "06:01:00"}, 25)
            res = await a_api.get_birth_details(birth)
            assert res["provider"] == "astrologyapi"
            assert res["normalized"]["ascendant"] == "Virgo"
            _, kwargs = mock_req.call_args
            assert kwargs["auth"] == ("test_uid", "test_key")

        # Token-only x-astrologyapi-key auth (when ASTROLOGY_API_USER_ID is empty)
        settings.ASTROLOGY_API_USER_ID = ""
        settings.ASTROLOGY_API_KEY = "ak-sample-token"
        with patch.object(a_api, "_request_with_retry", new_callable=AsyncMock) as mock_tok:
            mock_tok.return_value = (200, {"items": [{"name": "SUN", "fullDegree": 118.3, "normDegree": 28.3, "sign": "Cancer", "nakshatra": "Ashlesha", "isRetro": "false", "house": 11}]}, 15)
            p_res = await a_api.get_planet_positions(birth)
            assert p_res["normalized"]["planets"][0]["planet"] == "Sun"
            _, kw2 = mock_tok.call_args
            assert kw2["auth"] is None
            assert kw2["headers"]["x-astrologyapi-key"] == "ak-sample-token"

        pk = ProkeralaProvider()
        with patch.object(pk, "_request_with_retry", new_callable=AsyncMock) as mock_pk:
            mock_pk.side_effect = [
                (200, {"access_token": "tok_123", "expires_in": 3600}, 15),
                (200, {"status": "ok", "data": {"nakshatra": {"name": "Rohini"}}}, 20),
                (200, {"status": "ok", "data": {"panchang": {}}}, 18),
            ]
            await pk.get_birth_details(birth)
            await pk.get_panchang(birth)
            # Token endpoint called only once across two API calls due to token caching
            assert mock_pk.call_count == 3
    finally:
        settings.ASTROLOGY_API_USER_ID, settings.ASTROLOGY_API_KEY = orig_uid, orig_key
        settings.PROKERALA_CLIENT_ID, settings.PROKERALA_CLIENT_SECRET = orig_cid, orig_csec


async def test_provider_failure_fallback_and_response_caching(db_session: AsyncSession) -> None:
    """Verify fallback on primary failure, convention mismatch notice, and DB response cache hit."""
    reg = ProviderRegistry()
    birth = AstroBirthInput(
        date_of_birth=date(1998, 8, 15),
        birth_time=time(10, 30),
        latitude=22.7196,
        longitude=75.8577,
        iana_timezone="Asia/Kolkata",
        ayanamsa=AyanamsaMode.TROPICAL,
    )

    # First call: force astrologyapi failure -> falls back to local_astronomy
    orig_uid, orig_key = settings.ASTROLOGY_API_USER_ID, settings.ASTROLOGY_API_KEY
    settings.ASTROLOGY_API_USER_ID = "uid"
    settings.ASTROLOGY_API_KEY = "key"
    try:
        api_prov = reg.get_provider("astrologyapi")
        assert api_prov is not None
        with patch.object(
            api_prov,
            "get_planet_positions",
            new_callable=AsyncMock,
            side_effect=ProviderUnavailableError("503 upstream", provider="astrologyapi", status_code=503),
        ):
            res = await reg.execute_feature(
                AstrologyFeature.PLANET_POSITIONS,
                birth_input=birth,
                db=db_session,
                provider_override="astrologyapi",
            )
            assert res["fallback_used"] is True
            assert len(res["normalized"]["planets"]) >= 9

        # Second call on local_astronomy hits AstrologyApiResponseLog cache
        cached_res = await reg.execute_feature(
            AstrologyFeature.PLANET_POSITIONS,
            birth_input=birth,
            db=db_session,
            provider_override="local_astronomy",
        )
        assert cached_res["cache_hit"] is True

        # Verify convention incompatibility check
        assert reg.are_conventions_compatible("astrologyapi", "free_astrology", birth) is False
    finally:
        settings.ASTROLOGY_API_USER_ID, settings.ASTROLOGY_API_KEY = orig_uid, orig_key


async def test_rate_limit_error_propagation() -> None:
    """Verify 429 rate limit raises ProviderRateLimitError after retries."""
    a_api = AstrologyAPIProvider()
    orig_uid, orig_key = settings.ASTROLOGY_API_USER_ID, settings.ASTROLOGY_API_KEY
    settings.ASTROLOGY_API_USER_ID = "uid"
    settings.ASTROLOGY_API_KEY = "key"
    birth = AstroBirthInput(
        date_of_birth=date(1998, 8, 15),
        birth_time=time(10, 30),
        latitude=22.7196,
        longitude=75.8577,
    )
    try:
        with patch.object(
            a_api,
            "_request_with_retry",
            new_callable=AsyncMock,
            side_effect=ProviderRateLimitError("429 Too Many Requests", provider="astrologyapi", status_code=429),
        ):
            try:
                await a_api.get_panchang(birth)
                assert False, "Expected ProviderRateLimitError"
            except ProviderRateLimitError as exc:
                assert exc.status_code == 429
    finally:
        settings.ASTROLOGY_API_USER_ID, settings.ASTROLOGY_API_KEY = orig_uid, orig_key


async def test_location_search_resolve_timezone_and_operational_apis(
    client: AsyncClient,
    telecaller_user: User,
) -> None:
    """Verify /locations/* and /integrations/* operational endpoints."""
    headers = await auth_headers(client, telecaller_user.email, "TelePassword123!")

    search = await client.get("/api/v1/locations/search?q=Indore", headers=headers)
    assert search.status_code == 200
    assert search.json()["count"] >= 1
    assert search.json()["results"][0]["iana_timezone"] == "Asia/Kolkata"

    ambig = await client.post("/api/v1/locations/resolve", headers=headers, json={"place": "Springfield"})
    assert ambig.status_code == 200
    assert ambig.json()["ambiguous"] is True

    tz = await client.post(
        "/api/v1/locations/timezone",
        headers=headers,
        json={
            "date_of_birth": "1998-08-15",
            "birth_time": "10:30:00",
            "birth_time_accuracy": "exact",
            "latitude": 22.7196,
            "longitude": 75.8577,
        },
    )
    assert tz.status_code == 200
    assert tz.json()["historical_utc_offset"] == "+05:30"

    provs = await client.get("/api/v1/integrations/providers", headers=headers)
    assert provs.status_code == 200
    assert len(provs.json()["providers"]) == 4

    caps = await client.get("/api/v1/integrations/capabilities", headers=headers)
    assert caps.status_code == 200
    assert len(caps.json()["modules"]) == 19
