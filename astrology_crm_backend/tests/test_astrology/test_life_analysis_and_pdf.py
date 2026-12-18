"""Comprehensive tests for Sampoorna Jeevan Vishleshan Life Analysis, Remedies, Scripts, SVGs, and PDFs."""

from io import BytesIO

import pytest
from httpx import AsyncClient
from pypdf import PdfReader

from app.modules.users.models import User
from tests.conftest import auth_headers


async def _create_assigned_case(
    client: AsyncClient,
    *,
    telecaller: User,
    astrologer: User,
    full_name: str,
    birth_time: str | None = "08:30:00",
    birth_time_accuracy: str = "exact",
    preferred_language: str = "hi",
) -> tuple[str, str, dict[str, str], dict[str, str]]:
    t_hdr = await auth_headers(client, telecaller.email, "TelePassword123!")
    a_hdr = await auth_headers(client, astrologer.email, "AstroPassword123!")

    cust_payload = {
        "full_name": full_name,
        "mobile_number": f"+9198{abs(hash(full_name)) % 100000000:08d}",
        "date_of_birth": "1992-07-15",
        "birth_time": birth_time,
        "birth_time_accuracy": birth_time_accuracy,
        "birth_place": "Pune, Maharashtra, India",
        "latitude": 18.5204,
        "longitude": 73.8567,
        "iana_timezone": "Asia/Kolkata",
        "preferred_language": preferred_language,
        "occupation": "Software Architect",
        "education": "B.Tech",
        "marital_status": "single",
        "data_processing_consent": True,
    }
    rc = await client.post("/api/v1/customers", json=cust_payload, headers=t_hdr)
    assert rc.status_code == 201, rc.text
    cid = rc.json()["id"]

    # Record multiple problems (career + health_concerns)
    rp1 = await client.post(
        f"/api/v1/customers/{cid}/problems",
        json={
            "category": "career",
            "problem_title": "Career advancement",
            "detailed_description": "Evaluating upcoming leadership transition and role stability.",
            "customer_question": "Meri naukri aur career promotion kab aur kaise aage badhega?",
        },
        headers=t_hdr,
    )
    assert rp1.status_code == 201, rp1.text

    rp2 = await client.post(
        f"/api/v1/customers/{cid}/problems",
        json={
            "category": "health_concerns",
            "problem_title": "Sleep & stress routine",
            "detailed_description": "Occasional sleep disturbance during work deadlines.",
            "customer_question": "Stress kam karne ke liye lifestyle aur routine kaise sudharein?",
        },
        headers=t_hdr,
    )
    assert rp2.status_code == 201, rp2.text

    rcase = await client.post(
        "/api/v1/cases",
        json={
            "customer_id": cid,
            "case_type": "complete_life_analysis",
            "consultation_language": preferred_language,
            "problem_summary": "Career growth & routine wellbeing",
        },
        headers=t_hdr,
    )
    assert rcase.status_code == 201, rcase.text
    case_id = rcase.json()["id"]

    r_assign = await client.post(
        f"/api/v1/cases/{case_id}/assign",
        json={"astrologer_id": str(astrologer.id), "notes": "Assigned for complete life report"},
        headers=t_hdr,
    )
    assert r_assign.status_code == 200, r_assign.text
    return cid, case_id, t_hdr, a_hdr


@pytest.mark.asyncio
async def test_complete_life_analysis_workflow_and_hindi_pdfs(
    client: AsyncClient, telecaller_user: User, astrologer_user: User, astrologer_user_2: User
) -> None:
    """Verify full Sampoorna Jeevan Vishleshan workflow: Life Engine, Remedies, Script, Approval, Basic & Full PDFs."""
    _, case_id, t_hdr, a_hdr = await _create_assigned_case(
        client,
        telecaller=telecaller_user,
        astrologer=astrologer_user,
        full_name="Fictional Sample — Rohan Kulkarni",
        preferred_language="hi",
    )
    a2_hdr = await auth_headers(client, astrologer_user_2.email, "AstroPassword123!")

    # Telecaller & unassigned Astrologer blocked from generating life analysis
    r_tel_block = await client.post(f"/api/v1/cases/{case_id}/life-analysis/generate", headers=t_hdr)
    assert r_tel_block.status_code == 403
    r_other_block = await client.post(f"/api/v1/cases/{case_id}/life-analysis/generate", headers=a2_hdr)
    assert r_other_block.status_code in (403, 404)

    # 1. Generate Complete Life Analysis (DRAFT initially, deterministic fallback cleanly handles unset OpenAI key)
    r_gen = await client.post(
        f"/api/v1/cases/{case_id}/life-analysis/generate",
        json={"language": "hi", "question": "मेरे जीवन, करियर और स्वास्थ्य में क्या सुधार होगा?"},
        headers=a_hdr,
    )
    assert r_gen.status_code == 200, r_gen.text
    life = r_gen.json()
    assert life["status"] == "draft"
    assert life["review_status"] in ("draft", "pending")
    assert len(life["individual_astrology_results"]) == 19
    assert any(r["system"] == "nadi" and r["status"] == "unavailable" for r in life["individual_astrology_results"])
    assert len(life["past_analysis"]) >= 1
    assert "current_transits" in life["present_analysis"]
    for h_key in ("next_30_days", "next_3_months", "next_6_months", "next_1_year", "next_2_years", "next_5_years"):
        assert len(life["future_analysis"][h_key]) >= 1
    # Validate all 4 SVG formats exist cleanly
    d1_svg = life["birth_chart"]["charts_svg"]["D1"]
    for svg_key in ("north_indian_svg", "south_indian_svg", "east_indian_svg", "western_circular_svg"):
        assert "<svg" in (d1_svg.get(svg_key) or "")
    # Validate medical disclaimer for health problem
    health_pa = [pa for pa in life["problem_analyses"] if pa["problem_category"] == "health_concerns"]
    assert health_pa and health_pa[0]["medical_disclaimer"]

    # 2. Check sub-endpoints: past, present, future, timeline, history, problems, questions, success-guidance
    for ep in ("past", "present", "future", "timeline", "history"):
        rg = await client.get(f"/api/v1/cases/{case_id}/life-analysis/{ep}", headers=a_hdr)
        assert rg.status_code == 200, rg.text

    rq = await client.post(
        f"/api/v1/cases/{case_id}/questions/analyze",
        json={"questions": ["Meri naukri kab aage badhegi?"], "language": "hi"},
        headers=a_hdr,
    )
    assert rq.status_code == 200, rq.text
    assert len(rq.json()["question_answers"]) == 1
    assert (await client.get(f"/api/v1/cases/{case_id}/questions/results", headers=t_hdr)).status_code == 200
    assert (await client.get(f"/api/v1/cases/{case_id}/success-guidance", headers=t_hdr)).status_code == 200

    # 3. Final customer PDF must be blocked until Astrologer approves!
    r_unapp_pdf = await client.post(
        f"/api/v1/cases/{case_id}/generate-life-report", json={"language": "hi"}, headers=a_hdr
    )
    assert r_unapp_pdf.status_code in (400, 422)

    # Astrologer can generate draft preview, and Telecaller is blocked from downloading draft preview!
    r_draft_pdf = await client.post(
        f"/api/v1/cases/{case_id}/generate-life-report",
        json={"language": "hi", "draft_preview": True},
        headers=a_hdr,
    )
    assert r_draft_pdf.status_code == 200, r_draft_pdf.text
    draft_id = r_draft_pdf.json()["id"]
    assert (await client.get(f"/api/v1/reports/{draft_id}/download", headers=t_hdr)).status_code == 403

    # 4. Remedies generate + approve/reject + immutable math review check
    r_rems = await client.post(f"/api/v1/cases/{case_id}/remedies/generate", json={"language": "hi"}, headers=a_hdr)
    assert r_rems.status_code == 200, r_rems.text
    rem_list = r_rems.json()["remedies"]
    assert len(rem_list) >= 1
    r_rej = await client.post(
        f"/api/v1/cases/{case_id}/remedies/{rem_list[-1]['id']}/reject", headers=a_hdr
    )
    assert r_rej.status_code == 200 and r_rej.json()["approval_status"] == "rejected"

    r_bad_rev = await client.post(
        f"/api/v1/cases/{case_id}/life-analysis/review",
        json={"decision": "under_review", "manual_corrections": {"planetary_positions": []}},
        headers=a_hdr,
    )
    assert r_bad_rev.status_code in (400, 422)

    # 5. Consultation script generate & approve
    r_scr = await client.post(
        f"/api/v1/cases/{case_id}/consultation-script/generate", json={"language": "hi"}, headers=a_hdr
    )
    assert r_scr.status_code == 200 and r_scr.json()["review_status"] == "draft"
    r_scr_p = await client.patch(
        f"/api/v1/cases/{case_id}/consultation-script",
        json={"approve": True, "follow_up_points": ["Review at 30 days"]},
        headers=a_hdr,
    )
    assert r_scr_p.status_code == 200 and r_scr_p.json()["review_status"] == "approved"

    # 6. Approve Life Analysis -> generate Basic Kundli PDF & Sampoorna Jeevan Hindi PDF -> Regenerate V2
    r_app = await client.post(
        f"/api/v1/cases/{case_id}/life-analysis/approve",
        json={"approve_draft_remedies": True, "review_notes": "Approved after full review."},
        headers=a_hdr,
    )
    assert r_app.status_code == 200, r_app.text

    r_basic = await client.post(
        f"/api/v1/cases/{case_id}/generate-kundli-report", json={"language": "hi"}, headers=a_hdr
    )
    assert r_basic.status_code == 200, r_basic.text
    b_dl = await client.get(r_basic.json()["download_url"], headers=t_hdr)
    assert b_dl.status_code == 200
    assert len(PdfReader(BytesIO(b_dl.content)).pages) >= 5

    r_full = await client.post(
        f"/api/v1/cases/{case_id}/generate-life-report", json={"language": "hi"}, headers=a_hdr
    )
    assert r_full.status_code == 200, r_full.text
    f_id = r_full.json()["id"]
    f_dl = await client.get(r_full.json()["download_url"], headers=t_hdr)
    assert f_dl.status_code == 200
    assert len(PdfReader(BytesIO(f_dl.content)).pages) >= 16

    r_reg = await client.post(f"/api/v1/reports/{f_id}/regenerate", json={"language": "hi"}, headers=a_hdr)
    assert r_reg.status_code == 200 and r_reg.json()["version"] == r_full.json()["version"] + 1
    assert len((await client.get(f"/api/v1/reports/{f_id}", headers=a_hdr)).json()["versions"]) == 2
    assert (await client.get("/api/v1/reports/templates", headers=t_hdr)).status_code == 200
    r_draft = await client.post(
        f"/api/v1/reports/{f_id}/regenerate",
        json={"language": "hi", "draft_preview": True},
        headers=a_hdr,
    )
    assert r_draft.status_code == 200, r_draft.text
    assert r_draft.json()["is_approved_snapshot"] is False
    download_url = r_draft.json()["download_url"]
    assert (await client.get(download_url, headers=t_hdr)).status_code == 403
    assert (await client.get(download_url, headers=a_hdr)).status_code == 200



@pytest.mark.asyncio
async def test_unknown_birth_time_life_analysis_limits_fabricated_lagna(
    client: AsyncClient, telecaller_user: User, astrologer_user: User
) -> None:
    """When birth time is unknown, Lagna is omitted and conflicting/limitation flags record uncertainty."""
    _, case_id, _, a_hdr = await _create_assigned_case(
        client,
        telecaller=telecaller_user,
        astrologer=astrologer_user,
        full_name="Fictional Unknown Time",
        birth_time=None,
        birth_time_accuracy="unknown",
        preferred_language="en",
    )
    r_gen = await client.post(f"/api/v1/cases/{case_id}/life-analysis/generate", headers=a_hdr)
    assert r_gen.status_code == 200, r_gen.text
    data = r_gen.json()
    assert data["birth_chart"]["birth_time_known"] is False
    assert data["birth_chart"]["lagna"] is None
    assert len(data["limitations"]) >= 1
