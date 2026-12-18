"""Duration-based eBook snapshots, access controls, and current consent."""

from datetime import date, datetime, timedelta

import pytest
from httpx import AsyncClient

from app.core.enums import BirthTimeAccuracy
from app.engines.astronomy.schemas import AstroBirthInput
from app.modules.users.models import User
from app.modules.vedic.report_preview import calculate_preview
from tests.conftest import auth_headers


@pytest.mark.parametrize(("months", "end"), [(3, "2026-04-29"), (6, "2026-07-30"), (12, "2027-01-30")])
def test_preview_month_boundaries_and_chart_data(months: int, end: str) -> None:
    birth = AstroBirthInput(
        date_of_birth=date(1990, 7, 12),
        birth_time_accuracy=BirthTimeAccuracy.UNKNOWN,
        latitude=51.5,
        longitude=0,
        iana_timezone="Europe/London",
    )
    report = calculate_preview(birth, date(2026, 1, 31), months)
    assert report.ends_on.isoformat() == end
    assert report.warnings
    assert len(report.chapters) == months
    assert report.chapters[1].starts_on == date(2026, 2, 28)
    assert report.chapters[2].starts_on == date(2026, 3, 31)
    assert report.chapters[0].sampled_at_utc.hour == 12
    assert report.chapters[2].sampled_at_utc.hour == 11
    assert report.chapters[0].mahadasha
    assert report.chapters[0].antardasha
    assert report.chapters[0].transits != report.chapters[1].transits
    for previous, current in zip(report.chapters, report.chapters[1:]):
        assert previous.ends_on + timedelta(days=1) == current.starts_on


async def test_preview_role_access_consent_and_revocation(
    client: AsyncClient,
    astrologer_user: User,
    astrologer_user_2: User,
    telecaller_user: User,
) -> None:
    astro = await auth_headers(client, astrologer_user.email, "AstroPassword123!")
    other = await auth_headers(client, astrologer_user_2.email, "AstroPassword123!")
    tele = await auth_headers(client, telecaller_user.email, "TelePassword123!")
    created = await client.post("/api/v1/customers", headers=astro, json={
        "full_name": "Test Preview Customer",
        "mobile_number": "+919820119876",
        "date_of_birth": "1990-07-12",
        "birth_time_accuracy": "unknown",
        "latitude": 51.5,
        "longitude": 0,
        "iana_timezone": "Europe/London",
    })
    assert created.status_code == 201, created.text
    customer_id = created.json()["id"]
    url = "/api/v1/ebook-previews"
    body = {"customer_id": customer_id, "start_date": "2026-01-31", "months": 3}
    assert (await client.post(url, headers=tele, json=body)).status_code == 403
    assert (await client.post(url, headers=other, json=body)).status_code == 403
    assert (await client.post(url, headers=astro, json=body)).json()["error"]["code"] == "DATA_PROCESSING_CONSENT_REQUIRED"

    async def consent(granted: bool) -> None:
        response = await client.post(f"/api/v1/customers/{customer_id}/consents", headers=astro, json={
            "consent_type": "data_processing",
            "granted": granted,
        })
        assert response.status_code == 201, response.text

    await consent(True)
    result = await client.post(url, headers=astro, json=body)
    assert result.status_code == 200, result.text
    assert result.headers["cache-control"] == "private, no-store"
    assert len(result.json()["chapters"]) == 3
    assert datetime.fromisoformat(result.json()["chapters"][0]["sampled_at_utc"]).hour == 12
    await consent(False)
    assert (await client.post(url, headers=astro, json=body)).status_code == 403

