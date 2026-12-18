"""Tests for case lifecycle, assignment/reassignment, transitions, calls, and follow-ups."""

from datetime import UTC, date, datetime, timedelta

from httpx import AsyncClient

from app.modules.users.models import User
from tests.conftest import auth_headers


async def test_case_assignment_reassignment_and_status_transitions(
    client: AsyncClient,
    telecaller_user: User,
    telecaller_user_2: User,
    astrologer_user: User,
    astrologer_user_2: User,
) -> None:
    tel1_headers = await auth_headers(client, telecaller_user.email, "TelePassword123!")
    tel2_headers = await auth_headers(client, telecaller_user_2.email, "TelePassword123!")
    ast1_headers = await auth_headers(client, astrologer_user.email, "AstroPassword123!")
    ast2_headers = await auth_headers(client, astrologer_user_2.email, "AstroPassword123!")

    # Create customer
    c_resp = await client.post(
        "/api/v1/customers",
        headers=tel1_headers,
        json={"full_name": "Ananya Sharma", "mobile_number": "+919777888999"},
    )
    cid = c_resp.json()["id"]

    # List active astrologers
    ast_list = await client.get("/api/v1/astrologers", headers=tel1_headers)
    assert ast_list.status_code == 200
    assert len(ast_list.json()) == 2

    # Create case
    case_resp = await client.post(
        "/api/v1/cases",
        headers=tel1_headers,
        json={
            "customer_id": cid,
            "case_type": "marriage_consultation",
            "priority": "high",
            "consultation_language": "hi",
            "problem_summary": "Marriage timing and compatibility analysis",
        },
    )
    assert case_resp.status_code == 201
    case_id = case_resp.json()["id"]
    assert case_resp.json()["case_status"] == "new"

    # Unauthorized telecaller 2 and unassigned astrologer 1 cannot access case
    assert (await client.get(f"/api/v1/cases/{case_id}", headers=tel2_headers)).status_code == 403
    assert (await client.get(f"/api/v1/cases/{case_id}", headers=ast1_headers)).status_code == 403

    # Assign case to astrologer 1
    assign_resp = await client.post(
        f"/api/v1/cases/{case_id}/assign",
        headers=tel1_headers,
        json={
            "astrologer_id": str(astrologer_user.id),
            "assignment_reason": "Specialist in Vedic & KP marriage charts",
        },
    )
    assert assign_resp.status_code == 200
    assert assign_resp.json()["case_status"] == "assigned"
    assert assign_resp.json()["assigned_astrologer_id"] == str(astrologer_user.id)

    # Telecaller cannot transition case to astrologer-only analysis status
    forbidden_status = await client.patch(
        f"/api/v1/cases/{case_id}/status",
        headers=tel1_headers,
        json={"case_status": "analysis_in_progress"},
    )
    assert forbidden_status.status_code == 403

    # Assigned astrologer 1 sees case in /astrologer/assigned-cases and starts analysis
    assigned_q = await client.get("/api/v1/astrologer/assigned-cases", headers=ast1_headers)
    assert assigned_q.status_code == 200
    assert assigned_q.json()["total"] == 1

    # Invalid jump directly from assigned -> closed is rejected
    bad_jump = await client.patch(
        f"/api/v1/cases/{case_id}/status",
        headers=ast1_headers,
        json={"case_status": "closed"},
    )
    assert bad_jump.status_code == 409

    # Valid transition: assigned -> analysis_in_progress
    start_resp = await client.patch(
        f"/api/v1/cases/{case_id}/status",
        headers=ast1_headers,
        json={"case_status": "analysis_in_progress", "reason": "Started Kundli review"},
    )
    assert start_resp.status_code == 200
    assert start_resp.json()["analysis_started_at"] is not None

    # Reassign to astrologer 2
    reassign_resp = await client.post(
        f"/api/v1/cases/{case_id}/reassign",
        headers=tel1_headers,
        json={
            "astrologer_id": str(astrologer_user_2.id),
            "assignment_reason": "Workload balancing",
        },
    )
    assert reassign_resp.status_code == 200
    assert reassign_resp.json()["assigned_astrologer_id"] == str(astrologer_user_2.id)

    # Old astrologer 1 loses access; new astrologer 2 gains access
    assert (await client.get(f"/api/v1/cases/{case_id}", headers=ast1_headers)).status_code == 403
    assert (await client.get(f"/api/v1/cases/{case_id}", headers=ast2_headers)).status_code == 200

    # History records both assignments and status changes
    hist_resp = await client.get(f"/api/v1/cases/{case_id}/history", headers=ast2_headers)
    assert hist_resp.status_code == 200
    assert len(hist_resp.json()["assignments"]) == 2
    assert len(hist_resp.json()["status_history"]) >= 3


async def test_calls_follow_ups_dashboards_and_health(
    client: AsyncClient,
    telecaller_user: User,
    astrologer_user: User,
) -> None:
    root = await client.get("/")
    assert root.status_code == 200
    assert root.json()["success"] is True
    assert root.json()["documentation"] == "/api/v1/docs"

    root_health = await client.get("/health")
    assert root_health.status_code == 200
    assert root_health.json()["status"] == "healthy"

    docs_redirect = await client.get("/docs", follow_redirects=False)
    assert docs_redirect.status_code in (302, 307)
    assert docs_redirect.headers["location"] == "/api/v1/docs"

    test_ui = await client.get("/test-ui")
    assert test_ui.status_code == 200
    assert "Astrology CRM" in test_ui.text

    health = await client.get("/api/v1/health")
    assert health.status_code == 200
    assert health.json()["status"] == "ok"

    ready = await client.get("/api/v1/ready")
    assert ready.status_code == 200
    assert ready.json()["status"] == "ready"

    tel_headers = await auth_headers(client, telecaller_user.email, "TelePassword123!")

    c_resp = await client.post(
        "/api/v1/customers",
        headers=tel_headers,
        json={"full_name": "Deepak Joshi", "mobile_number": "+919666555444"},
    )
    cid = c_resp.json()["id"]

    case_resp = await client.post(
        "/api/v1/cases",
        headers=tel_headers,
        json={
            "customer_id": cid,
            "assigned_astrologer_id": str(astrologer_user.id),
        },
    )
    case_id = case_resp.json()["id"]

    start_dt = datetime.now(UTC) - timedelta(minutes=10)
    end_dt = datetime.now(UTC)
    call_resp = await client.post(
        "/api/v1/calls",
        headers=tel_headers,
        json={
            "customer_id": cid,
            "case_id": case_id,
            "call_type": "outbound",
            "call_start_time": start_dt.isoformat(),
            "call_end_time": end_dt.isoformat(),
            "call_status": "connected",
            "call_summary": "Collected birth details and marriage question.",
            "customer_response": "Customer will share palm photo after consent.",
        },
    )
    assert call_resp.status_code == 201
    assert call_resp.json()["duration"] >= 590

    calls_list = await client.get(f"/api/v1/customers/{cid}/calls", headers=tel_headers)
    assert calls_list.status_code == 200
    assert calls_list.json()["total"] == 1

    fu_resp = await client.post(
        "/api/v1/follow-ups",
        headers=tel_headers,
        json={
            "customer_id": cid,
            "case_id": case_id,
            "follow_up_date": date.today().isoformat(),
            "reason": "Check consultation feedback",
        },
    )
    assert fu_resp.status_code == 201
    fu_id = fu_resp.json()["id"]

    fu_patch = await client.patch(
        f"/api/v1/follow-ups/{fu_id}",
        headers=tel_headers,
        json={"status": "completed", "outcome": "Customer satisfied with session"},
    )
    assert fu_patch.status_code == 200
    assert fu_patch.json()["status"] == "completed"

    dash_resp = await client.get("/api/v1/telecaller/dashboard", headers=tel_headers)
    assert dash_resp.status_code == 200
    dash = dash_resp.json()
    assert dash["total_customers"] == 1
    assert dash["total_cases"] == 1
    assert dash["calls_logged"] == 1
