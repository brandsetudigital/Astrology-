"""Tests for the 18-Phase Master Vedic Astrology CRM Upgrade."""

from datetime import UTC, date, datetime, time

from httpx import AsyncClient

from app.core.enums import BirthTimeAccuracy
from app.engines.astronomy import AstroBirthInput, AyanamsaMode, astronomy_engine
from app.modules.kp.engine import run_kp_module
from app.modules.remedies.service import format_pandit_remedy_hi
from app.modules.users.models import User
from app.modules.vedic.attributes import avakhada_chakra
from app.modules.vedic.engine import (
    calculate_panchang,
    compute_ashtakavarga,
    compute_bhava_bala,
    compute_gochar,
    compute_shadbala,
    compute_vimshottari_dasha,
    detect_yogas_and_doshas,
    run_vedic_module,
)
from app.utils.validators import format_birth_datetimes, validate_birth_time
from tests.conftest import auth_headers


def test_birth_time_ampm_and_local_utc_formatting() -> None:
    assert validate_birth_time("12:00 AM") == time(0, 0, 0)
    assert validate_birth_time("12:00 PM") == time(12, 0, 0)
    assert validate_birth_time("11:20 pm") == time(23, 20, 0)
    fmt = format_birth_datetimes(date(1997, 7, 10), time(0, 50), "Asia/Kolkata")
    assert fmt["utc_offset_label"] == "UTC+05:30"
    assert fmt["local_birth_datetime"] and fmt["utc_birth_datetime"]


def test_avakhada_panchang_bhava_bala_ashtakavarga_kp_and_dasha() -> None:
    birth = AstroBirthInput(
        date_of_birth=date(1992, 6, 15),
        birth_time=time(10, 30, 0),
        birth_time_accuracy=BirthTimeAccuracy.EXACT,
        latitude=19.076,
        longitude=72.8777,
        iana_timezone="Asia/Kolkata",
        ayanamsa=AyanamsaMode.LAHIRI,
    )
    chart = astronomy_engine.calculate_chart(birth)
    avk = avakhada_chakra(chart, full_name="Aarav Sharma")
    assert avk["available"] is True
    assert avk["janma_rashi"] == avk["rashi"]
    assert avk["naam_rashi"] == "Aries"
    assert avk["classification_method"]

    panchang = calculate_panchang(
        chart.utc_datetime, birth.latitude, birth.longitude, birth.iana_timezone,
        lagna_rashi_index=chart.ascendant_rashi_index,
    )
    assert panchang["sunrise_local"] and panchang["sunset_local"]
    assert panchang["lagna_lord"] == "Sun"
    assert panchang["civil_vs_panchang_day_note"]

    shadbala = compute_shadbala(chart)
    assert "sthana_breakdown" in shadbala["planets"]["Sun"]
    bhava_bala = compute_bhava_bala(chart, shadbala)
    assert bhava_bala["available"] is True
    assert len(bhava_bala["houses"]) == 12
    assert all("bhava_dig_bala" in row and "bhava_drik_bala" in row for row in bhava_bala["houses"])

    akv = compute_ashtakavarga(chart)
    assert akv["total_sav_bindus"] == 337
    assert len(akv["lagna_ashtakavarga"]) == 12
    assert akv["reduction_status"] == "unreduced_parashari"
    assert len(akv["charts"]) == 8 and akv["lagna_chart_svg"].startswith("<svg")

    vedic = run_vedic_module(birth)
    assert vedic.data["chart_layouts"]["east_indian_svg"].startswith("<svg")
    assert "east_indian_svg" in vedic.data["divisional_chart_layouts"]["D9"]
    assert vedic.data["shodashavarga"]["D60"]["birth_time_sensitivity_warning"]

    vim = compute_vimshottari_dasha(chart.planets["Moon"].longitude, chart.utc_datetime, datetime(2026, 12, 16, tzinfo=UTC))
    assert vim["current_sukshma_dasha"] and vim["current_prana_dasha"]

    gochar = compute_gochar(chart, datetime(2026, 12, 16, tzinfo=UTC), include_sade_sati_timeline=True)
    assert gochar["sade_sati_timeline"]["available"] is True

    yd = detect_yogas_and_doshas(chart)
    rule_ids = {e["rule_id"] for e in yd["evaluations"]}
    assert {"raj_yoga", "dhan_yoga", "vipreet_raj_yoga", "guru_chandal", "grahan_yoga"} <= rule_ids

    kp = run_kp_module(birth, reference_utc=datetime(2026, 12, 16, tzinfo=UTC))
    assert "planet_significators" in kp.data
    assert kp.data["query_ruling_planets"]["moment_type"] == "consultation_query"
    assert "career" in kp.data["kp_domain_analysis"]

    txt = format_pandit_remedy_hi({"related_planet_or_rule": "Mars", "instructions": "हनुमान चालीसा पाठ", "mantra_text": "ॐ हनुमते नमः"})
    assert "**ज्योतिषीय आधार:**" in txt and "**सावधानी:**" in txt


async def test_birth_invalidation_and_lazy_case_astrology_endpoints(
    client: AsyncClient,
    telecaller_user: User,
    astrologer_user: User,
) -> None:
    tel_hdr = await auth_headers(client, telecaller_user.email, "TelePassword123!")
    ast_hdr = await auth_headers(client, astrologer_user.email, "AstroPassword123!")

    c_resp = await client.post(
        "/api/v1/customers",
        headers=tel_hdr,
        json={
            "full_name": "Arjun Meena",
            "mobile_number": "+919877665544",
            "date_of_birth": "1997-07-10",
            "birth_time": "12:50 AM",
            "birth_time_accuracy": "exact",
            "birth_place": "Ameli, Khategaon, Dewas, Madhya Pradesh",
            "village": "Ameli",
            "tehsil": "Khategaon",
            "district": "Dewas",
            "latitude": 22.44,
            "longitude": 76.91,
            "iana_timezone": "Asia/Kolkata",
        },
    )
    assert c_resp.status_code == 201, c_resp.text
    c_json = c_resp.json()
    assert c_json["birth_time"] == "00:50:00"
    assert c_json["village"] == "Ameli" and c_json["tehsil"] == "Khategaon"
    assert c_json["utc_offset_label"] == "UTC+05:30"
    cid = c_json["id"]

    case_resp = await client.post(
        "/api/v1/cases",
        headers=tel_hdr,
        json={"customer_id": cid, "assigned_astrologer_id": str(astrologer_user.id)},
    )
    assert case_resp.status_code == 201
    case_id = case_resp.json()["id"]

    # Telecaller blocked from calculate/validate
    assert (await client.post(f"/api/v1/cases/{case_id}/astrology/calculate", headers=tel_hdr)).status_code == 403
    assert (await client.post(f"/api/v1/cases/{case_id}/astrology/validate", headers=tel_hdr)).status_code == 403

    calc = await client.post(f"/api/v1/cases/{case_id}/astrology/calculate", headers=ast_hdr)
    assert calc.status_code == 200, calc.text

    for section in ("panchang", "avakhada", "bhavabala", "graha-phal", "bhava-phal", "rudraksha", "gemstones"):
        sec_resp = await client.get(f"/api/v1/cases/{case_id}/astrology/{section}", headers=ast_hdr)
        assert sec_resp.status_code == 200, f"{section} failed: {sec_resp.text}"

    # Update birth time -> must invalidate existing CalculationRun cleanly
    upd = await client.patch(
        f"/api/v1/customers/{cid}",
        headers=tel_hdr,
        json={"birth_time": "01:15:00", "correction_reason": "Verified hospital slip"},
    )
    assert upd.status_code == 200
    overview = await client.get(f"/api/v1/cases/{case_id}/astrology/overview", headers=ast_hdr)
    assert overview.status_code == 200
    assert overview.json()["is_invalidated"] is True
    assert "Verified hospital slip" in (overview.json()["invalidated_reason"] or "")
