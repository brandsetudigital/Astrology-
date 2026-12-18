"""Tests for Astrologer case-based multi-module Kundli generation and versioning."""

from httpx import AsyncClient

from app.modules.users.models import User
from tests.conftest import auth_headers


async def test_case_multi_module_kundli_generation_and_isolation(
    client: AsyncClient,
    telecaller_user: User,
    astrologer_user: User,
    astrologer_user_2: User,
) -> None:
    tel_headers = await auth_headers(client, telecaller_user.email, "TelePassword123!")
    ast1_headers = await auth_headers(client, astrologer_user.email, "AstroPassword123!")
    ast2_headers = await auth_headers(client, astrologer_user_2.email, "AstroPassword123!")

    # Telecaller collects customer data once and assigns case to Astrologer 1
    c_resp = await client.post(
        "/api/v1/customers",
        headers=tel_headers,
        json={
            "full_name": "Karan Malhotra",
            "mobile_number": "+919822334455",
            "gender": "male",
            "date_of_birth": "1991-11-05",
            "birth_time": "06:45",
            "birth_time_accuracy": "exact",
            "birth_place": "Delhi, India",
            "latitude": 28.6139,
            "longitude": 77.2090,
            "iana_timezone": "Asia/Kolkata",
        },
    )
    assert c_resp.status_code == 201
    cid = c_resp.json()["id"]

    case_resp = await client.post(
        "/api/v1/cases",
        headers=tel_headers,
        json={
            "customer_id": cid,
            "assigned_astrologer_id": str(astrologer_user.id),
            "problem_summary": "Career growth and business stability questions",
        },
    )
    assert case_resp.status_code == 201
    case_id = case_resp.json()["id"]

    # Telecaller cannot execute astrology engines on cases
    tel_gen = await client.post(
        f"/api/v1/cases/{case_id}/generate-all-astrology",
        headers=tel_headers,
    )
    assert tel_gen.status_code == 403

    # Unassigned Astrologer 2 cannot run or view results
    assert (
        await client.post(
            f"/api/v1/cases/{case_id}/generate-all-astrology",
            headers=ast2_headers,
        )
    ).status_code == 403

    # Astrologer 1 generates Kundli (v1) then executes all modules (v2)
    kundli_resp = await client.post(
        f"/api/v1/cases/{case_id}/generate-kundli",
        headers=ast1_headers,
    )
    assert kundli_resp.status_code == 200
    assert kundli_resp.json()["run_version"] == 1

    all_resp = await client.post(
        f"/api/v1/cases/{case_id}/generate-all-astrology",
        headers=ast1_headers,
    )
    assert all_resp.status_code == 200
    all_data = all_resp.json()
    assert all_data["run_version"] == 2

    # All 6 core Kundli systems + functional systems produce separate results
    results_map = all_data["individual_module_results"]
    for sys_key in ("vedic", "kp", "jaimini", "lal_kitab", "western", "chinese", "varshphal", "numerology", "prashna"):
        assert sys_key in results_map
        assert results_map[sys_key]["status"] == "completed"
    assert results_map["nadi"]["status"] == "unavailable"

    # Fetch stored results and per-system result
    get_all = await client.get(f"/api/v1/cases/{case_id}/results", headers=ast1_headers)
    assert get_all.status_code == 200
    assert get_all.json()["run_version"] == 2

    get_kp = await client.get(f"/api/v1/cases/{case_id}/results/kp", headers=ast1_headers)
    assert get_kp.status_code == 200
    assert get_kp.json()["system"] == "kp"
    assert len(get_kp.json()["data"]["cuspal_sub_lords"]) == 12


async def test_case_partial_modules_when_birth_time_unknown(
    client: AsyncClient,
    telecaller_user: User,
    astrologer_user: User,
) -> None:
    """Unknown birth time marks Lal Kitab/Varshphal NEEDS_INPUT while Chinese/Numerology/Vedic continue."""
    tel_headers = await auth_headers(client, telecaller_user.email, "TelePassword123!")
    ast_headers = await auth_headers(client, astrologer_user.email, "AstroPassword123!")

    c_resp = await client.post(
        "/api/v1/customers",
        headers=tel_headers,
        json={
            "full_name": "Sunita Devi",
            "mobile_number": "+919855667788",
            "date_of_birth": "1985-03-22",
            "birth_time_accuracy": "unknown",
            "birth_place": "Jaipur, India",
            "latitude": 26.9124,
            "longitude": 75.7873,
            "iana_timezone": "Asia/Kolkata",
        },
    )
    cid = c_resp.json()["id"]

    case_resp = await client.post(
        "/api/v1/cases",
        headers=tel_headers,
        json={"customer_id": cid, "assigned_astrologer_id": str(astrologer_user.id)},
    )
    case_id = case_resp.json()["id"]

    all_resp = await client.post(
        f"/api/v1/cases/{case_id}/generate-all-astrology",
        headers=ast_headers,
    )
    assert all_resp.status_code == 200
    res = all_resp.json()["individual_module_results"]
    assert res["vedic"]["status"] == "partial"
    assert res["kp"]["status"] == "partial"
    assert res["lal_kitab"]["status"] == "needs_input"
    assert res["varshphal"]["status"] == "needs_input"
    assert res["numerology"]["status"] == "completed"
    assert res["chinese"]["status"] == "partial"
