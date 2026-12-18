"""Approval, version binding, and optional sample export through the actual book API."""

import json
import os
import uuid
from copy import deepcopy
from datetime import date
from io import BytesIO
from pathlib import Path

import pytest
from httpx import AsyncClient
from pypdf import PdfReader
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.modules.reports.customer_life_guide import (
    build_customer_chapters,
    render_customer_life_guide,
)
from app.modules.users.models import User
from app.modules.vedic.models import IndividualAstrologyResult
from tests.conftest import auth_headers
from tests.test_astrology.test_life_analysis_and_pdf import _create_assigned_case


async def test_direct_kundli_pdf_from_birthplace_suggestion(client: AsyncClient, telecaller_user: User) -> None:
    headers = await auth_headers(client, telecaller_user.email, "TelePassword123!")
    url = "/api/v1/astrology/kundli/chart"
    places = await client.get("/api/v1/locations/search", headers=headers, params={"q": "Ameli Dewas", "autocomplete": True})
    assert places.status_code == 200
    location = places.json()["results"][0]
    assert location["display_name"] == "Ameli, Khategaon, Dewas, Madhya Pradesh, India"
    more = await client.get("/api/v1/locations/search", headers=headers, params={"q": "Gunjari", "autocomplete": True})
    assert more.status_code == 200
    assert any(place["city"] == "Gunjari" and place["provider"] == "geonames_offline" for place in more.json()["results"])

    request = {
        "full_name": "Synthetic PDF Reader", "date_of_birth": "1997-07-10",
        "birth_place": location["display_name"], "birth_time": "23:20", "birth_time_accuracy": "exact",
        **{key: location[key] for key in ("latitude", "longitude", "iana_timezone")},
    }
    assert (await client.post(f"{url}/pdf", json=request)).status_code in (401, 403)
    page = await client.post(url, headers=headers, json=request)
    assert page.status_code == 200
    assert page.json()["resolved_location"]["iana_timezone"] == "Asia/Kolkata"

    printed = await client.post(f"{url}/pdf", headers=headers, json={
        **request, "reported_past_event": "Reported accident from 2021", "current_concern": "A promotion question",
    })
    assert printed.status_code == 200, printed.text[:400]
    assert printed.headers["content-type"] == "application/pdf"
    assert "attachment" in printed.headers["content-disposition"]
    pdf = PdfReader(BytesIO(printed.content))
    assert len(pdf.pages) >= 12
    assert "Synthetic PDF Reader" in pdf.pages[0].extract_text()
    assert "Ameli" in pdf.pages[0].extract_text()
    assert all("D1 Rashi" not in item.extract_text() for item in pdf.pages)
    assert all(not item.images for item in pdf.pages)
    assert "Reported accident from 2021" in pdf.pages[2].extract_text()
    assert any("A promotion question" in item.extract_text() for item in pdf.pages)

    for language, document_lang, title, current_title in (
        ("en", "en", "Your Kundli Consultation", "Promotion and career progress"),
        ("hinglish", "hi-Latn", "Aapki Kundli Ka Paramarsh", "Promotion aur career progress"),
    ):
        translated = await client.post(f"{url}/pdf", headers=headers, json={
            **request, "pdf_language": language, "reported_past_event": "Reported accident from 2021",
            "current_concern": "A promotion question",
        })
        assert translated.status_code == 200, translated.text[:500]
        assert f"janam-kundli-{language}.pdf" in translated.headers["content-disposition"]
        localized = PdfReader(BytesIO(translated.content))
        assert localized.metadata.title == title
        assert localized.root_object["/Lang"] == document_lang
        assert len(localized.pages) == len(pdf.pages)
        assert any(current_title in item.extract_text() for item in localized.pages)
        assert "Reported accident from 2021" in localized.pages[2].extract_text()
        assert all(not item.images for item in localized.pages)
        full_text = "\n".join(item.extract_text() for item in localized.pages)
        assert "Vimshottari Dasha" in full_text and "KP" in full_text
        assert "2021" in full_text
        if language == "en":
            assert "Traditional comparison with your reported event" in full_text
            assert "Why might finding a job be difficult?" in full_text
            assert "Business difficulties and opportunities" in full_text
            assert "Upcoming timing indication" in full_text
            assert "accident occurred" in full_text

    printed_unknown = await client.post(f"{url}/pdf", headers=headers, json={**request, "birth_time": None, "birth_time_accuracy": "unknown"})
    assert printed_unknown.status_code == 200
    unknown = PdfReader(BytesIO(printed_unknown.content))
    assert len(unknown.pages) < len(pdf.pages)
    assert all("D1 Rashi" not in item.extract_text() for item in unknown.pages)
    if target := os.environ.get("VEDIC_SAMPLE_OUTPUT"):
        directory = Path(target)
        directory.mkdir(parents=True, exist_ok=True)
        (directory / "sample-consultation-analysis.pdf").write_bytes(printed.content)


async def test_personalized_book_workflow(
    client: AsyncClient, db_session: AsyncSession, telecaller_user: User, astrologer_user: User, astrologer_user_2: User,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(settings, "OPENAI_API_KEY", "")
    _, case_id, _, headers = await _create_assigned_case(
        client, telecaller=telecaller_user, astrologer=astrologer_user,
        full_name="अदिति वर्मा (काल्पनिक उदाहरण)", preferred_language="hi",
    )
    unrelated = await auth_headers(client, astrologer_user_2.email, "AstroPassword123!")
    prefix = f"/api/v1/cases/{case_id}"
    generated = await client.post(
        f"{prefix}/life-analysis/generate", headers=headers,
        json={"reference_datetime": "2026-12-15T06:30:00Z", "dasha_year_days": 365.25, "language": "hi",
              "method_inputs": {"business_name": "Example Studio", "vastu": {"property_direction": "east"}}},
    )
    assert generated.status_code == 200, generated.text[:3000]
    analysis = generated.json()
    assert not analysis["validation"]["errors"], analysis["validation"]
    assert analysis["reference_datetime"] == "2026-12-15T06:30:00+00:00"
    assert analysis["calculation_references"][0]["settings"]["dasha_year_days"] == 365.25
    assert analysis["future_life_analysis"]["next_10_years"][0]["end_date"] == "2036-12-15"
    assert analysis["historical_life_stages"]["childhood"]
    career = analysis["career_analysis"]
    assert career["calculation_run_id"] == analysis["calculation_run_id"]
    assert career["divisional_factors"]["chart"] == "D10"
    assert "?" not in career["practical_guidance"][0]
    assert all(row["rule_version"] for row in analysis["yogas"] + analysis["doshas"])
    assert analysis["numerology"]["business_name_analysis"]["business_name"] == "Example Studio"
    assert any(result["system"] == "vastu" and result["status"] == "completed" for result in analysis["individual_results"])
    refs = await client.get(f"{prefix}/analysis/references", headers=headers)
    assert refs.status_code == 200
    assert refs.json()["calculation_run_id"] == analysis["calculation_run_id"]
    verdict = await client.post(f"{prefix}/kundli/validate", headers=headers)
    assert verdict.status_code == 200 and verdict.json()["errors"] == []

    body = {"start_date": "2026-12-15", "duration_months": 6, "analysis_id": analysis["analysis_id"]}
    blocked = await client.post(f"{prefix}/books/generate", json=body, headers=headers)
    assert blocked.status_code == 422
    result_row = (await db_session.execute(select(IndividualAstrologyResult).where(
        IndividualAstrologyResult.calculation_run_id == uuid.UUID(analysis["calculation_run_id"]),
        IndividualAstrologyResult.astrology_system == "vedic",
    ))).scalar_one()
    original = deepcopy(result_row.result_data)
    invalid = deepcopy(original)
    invalid["chart"]["planets"]["Sun"]["house"] = 99
    result_row.result_data = invalid
    await db_session.commit()
    invalid_approval = await client.post(f"{prefix}/life-analysis/approve", headers=headers)
    assert invalid_approval.status_code == 422
    assert invalid_approval.json()["error"]["code"] == "KUNDLI_VALIDATION_FAILED"
    result_row.result_data = original
    await db_session.commit()

    reviewed = await client.post(f"{prefix}/life-analysis/review", headers=headers, json={
        "decision": "under_review", "confirmed_past_events": [{
            "occurred_on": "2014-06-01", "description": "Sample customer reported completing undergraduate studies.",
        }],
    })
    assert reviewed.status_code == 200, reviewed.text[:2500]
    approved = await client.post(f"{prefix}/life-analysis/approve", json={"approve_draft_remedies": False}, headers=headers)
    assert approved.status_code == 200, approved.text[:2500]
    book = await client.post(f"{prefix}/books/generate", json=body, headers=headers)
    assert book.status_code == 200, book.text[:2500]
    assert book.json()["is_approved_snapshot"]
    url = book.json()["download_url"]
    assert (await client.get(url, headers=unrelated)).status_code == 403
    download = await client.get(url, headers=headers)
    assert download.status_code == 200
    document = PdfReader(BytesIO(download.content))
    assert len(document.pages) == 24
    contents = document.pages[1].extract_text()
    assert "????" not in contents
    assert "24" in contents
    text = "\n".join(page.extract_text() for page in document.pages)
    assert "Software Architect" in text
    assert "Career advancement" in text
    assert "Occasional sleep disturbance" in text
    assert "Lahiri" not in text
    assert analysis["calculation_run_id"] not in text
    assert float(document.pages[0].mediabox.width) == pytest.approx(419.53, abs=2)

    advanced = await client.post(f"{prefix}/books/generate", json={**body, "advanced": True}, headers=headers)
    assert advanced.status_code == 200, advanced.text[:2500]
    assert advanced.json()["template_key"].endswith("_advanced")
    advanced_download = await client.get(advanced.json()["download_url"], headers=headers)
    assert advanced_download.status_code == 200
    advanced_pdf = PdfReader(BytesIO(advanced_download.content))
    assert len(advanced_pdf.pages) > len(document.pages)
    adv_text = "\n".join(page.extract_text() or "" for page in advanced_pdf.pages)
    assert "D60" in adv_text
    assert "ideologyby_osho" in adv_text
    assert "माह संस्करण" in adv_text
    assert all((page.extract_text() or "").strip() for page in advanced_pdf.pages)

    for months_opt in (3, 12):
        ed_resp = await client.post(
            f"{prefix}/books/generate",
            json={"start_date": "2026-12-15", "duration_months": months_opt, "analysis_id": analysis["analysis_id"], "advanced": True},
            headers=headers,
        )
        assert ed_resp.status_code == 200, ed_resp.text[:1500]
        assert f"book_{months_opt}m_" in ed_resp.json()["template_key"]

    if target := os.environ.get("VEDIC_SAMPLE_OUTPUT"):
        directory = Path(target)
        (directory / "pdf").mkdir(parents=True, exist_ok=True)
        (directory / "pdf" / "sample-personalized-astrology-book.pdf").write_bytes(download.content)
        (directory / "pdf" / "sample-advanced-hindi-astrology-book.pdf").write_bytes(advanced_download.content)
        snapshot = (await client.get(f"{prefix}/life-analysis", headers=headers)).json()
        (directory / "sample-personalized-analysis.json").write_text(
            json.dumps(snapshot, ensure_ascii=False, indent=2), encoding="utf-8",
        )


def test_customer_guide_adapts_to_business_and_missing_birth_time() -> None:
    start, end = date(2026, 12, 15), date(2027, 6, 15)
    payload = {
        "customer_details": {"name": "Sample Business Owner", "occupation": "Business owner"},
        "kundli_summary": {"moon_sign": "Taurus", "moon_sign_is_provisional": True, "possible_moon_signs": ["Aries", "Taurus"]},
        "antardasha_timeline": [{"local_start_date": "2026-12-01", "local_end_date": "2027-07-01", "lord": "Venus"}],
        "customer_reported_problems": [
            {"category": group, "title": "व्यापार " * 45, "description": "कर्मचारियों और ग्राहकों का समय तय करना है। " * 20}
            for group in ("business", "finance", "family", "education", "foreign_travel")
        ],
    }
    chapters = build_customer_chapters(payload, start, end)
    assert len(chapters) == 23
    assert "भुगतान वाले परीक्षण" in next(c.action for c in chapters if c.title == "बिज़नेस को आगे कैसे बढ़ाएँ?")
    assert "व्यक्तिगत समय का अनुमान उपलब्ध नहीं है" in next(c.blocks[0][1] for c in chapters if c.title == "अगले 30 दिन")
    assert "वृषभ" not in chapters[1].intro
    assert len(PdfReader(BytesIO(render_customer_life_guide(payload, start=start, end=end))).pages) == 25


def test_customer_guide_uses_calculated_d10_d9_and_edition_dates() -> None:
    start, end = date(2026, 12, 15), date(2027, 3, 15)
    payload = {
        "customer_details": {"name": "Case example", "birth_time": "07:10", "birth_time_accuracy": "exact"},
        "divisional_charts": {
            "D10": {"ascendant_rashi": "Leo", "planets": {"Venus": {"house": 3}}},
            "D9": {"ascendant_rashi": "Aries", "planets": {"Venus": {"house": 4}}},
        },
        "antardasha_timeline": [
            {"local_start_date": "2026-11-25", "local_end_date": "2027-02-10", "lord": "Mercury"},
            {"local_start_date": "2027-02-10", "local_end_date": "2027-12-10", "lord": "Venus"},
        ],
    }
    chapters = build_customer_chapters(payload, start, end)
    assert any("काम का चार्ट (D10) में शुक्र भाव 3" in body for chapter in chapters for _, body in chapter.blocks)
    assert any("रिश्तों का चार्ट (D9) में शुक्र भाव 4" in body for chapter in chapters for _, body in chapter.blocks)
    timeline = next(chapter for chapter in chapters if chapter.layout == "timeline")
    assert timeline.blocks[0][0] == "15 दिसंबर 2026 से 10 फ़रवरी 2027"
    assert timeline.blocks[-1][0] == "10 फ़रवरी 2027 से 15 मार्च 2027"
    payload["customer_details"]["birth_time_accuracy"] = "estimated"
    assert all("(D10)" not in body and "(D9)" not in body
               for chapter in build_customer_chapters(payload, start, end) for _, body in chapter.blocks)
