"""Tests for customer creation, duplicates, birth profiles, consents, uploads, and isolation."""

from io import BytesIO

from httpx import AsyncClient
from PIL import Image

from app.modules.users.models import User
from tests.conftest import auth_headers


def _make_png_bytes(width: int = 128, height: int = 128) -> bytes:
    buf = BytesIO()
    Image.new("RGB", (width, height), color=(200, 180, 150)).save(buf, format="PNG")
    return buf.getvalue()


async def test_customer_creation_duplicate_detection_and_isolation(
    client: AsyncClient,
    telecaller_user: User,
    telecaller_user_2: User,
    astrologer_user: User,
) -> None:
    tel1_headers = await auth_headers(client, telecaller_user.email, "TelePassword123!")
    tel2_headers = await auth_headers(client, telecaller_user_2.email, "TelePassword123!")
    ast_headers = await auth_headers(client, astrologer_user.email, "AstroPassword123!")

    create_payload = {
        "full_name": "Rohan Kulkarni",
        "mobile_number": "9820112233",
        "email": "rohan@example.com",
        "date_of_birth": "1994-05-15",
        "birth_time": "08:30",
        "birth_time_accuracy": "exact",
        "birth_place": "Pune, Maharashtra, India",
        "latitude": 18.5204,
        "longitude": 73.8567,
        "iana_timezone": "Asia/Kolkata",
        "preferred_language": "hi",
    }
    resp = await client.post("/api/v1/customers", headers=tel1_headers, json=create_payload)
    assert resp.status_code == 201, resp.text
    customer = resp.json()
    customer_id = customer["id"]
    assert customer["mobile_number"] == "+919820112233"
    # 08:30 IST == 03:00 UTC
    assert "03:00:00" in customer["utc_birth_datetime"]

    # Duplicate detection blocks second creation with same mobile unless allow_duplicate=True
    dup_resp = await client.post("/api/v1/customers", headers=tel1_headers, json=create_payload)
    assert dup_resp.status_code == 409
    assert dup_resp.json()["error"]["code"] == "POTENTIAL_DUPLICATE_CUSTOMER"

    # Telecaller 2 and unassigned Astrologer cannot read Telecaller 1's customer
    assert (await client.get(f"/api/v1/customers/{customer_id}", headers=tel2_headers)).status_code == 403
    assert (await client.get(f"/api/v1/customers/{customer_id}", headers=ast_headers)).status_code == 403

    # Telecaller 1 search finds customer
    list_resp = await client.get(
        "/api/v1/customers?search=Rohan", headers=tel1_headers
    )
    assert list_resp.status_code == 200
    assert list_resp.json()["total"] == 1


async def test_birth_profile_versioning_corrections_and_problems(
    client: AsyncClient,
    telecaller_user: User,
) -> None:
    headers = await auth_headers(client, telecaller_user.email, "TelePassword123!")
    c_resp = await client.post(
        "/api/v1/customers",
        headers=headers,
        json={"full_name": "Meera Nair", "mobile_number": "+919811223344"},
    )
    assert c_resp.status_code == 201
    cid = c_resp.json()["id"]

    # Invalid IANA timezone rejected
    bad_bp = await client.post(
        f"/api/v1/customers/{cid}/birth-profile",
        headers=headers,
        json={
            "date_of_birth": "1992-08-20",
            "birth_time": "14:15",
            "birth_time_accuracy": "exact",
            "birth_place": "Kochi, India",
            "latitude": 9.9312,
            "longitude": 76.2673,
            "iana_timezone": "Mars/Olympus",
        },
    )
    assert bad_bp.status_code == 422

    # Valid birth profile v1
    bp1 = await client.post(
        f"/api/v1/customers/{cid}/birth-profile",
        headers=headers,
        json={
            "date_of_birth": "1992-08-20",
            "birth_time": "14:15",
            "birth_time_accuracy": "estimated",
            "birth_place": "Kochi, India",
            "latitude": 9.9312,
            "longitude": 76.2673,
            "iana_timezone": "Asia/Kolkata",
        },
    )
    assert bp1.status_code == 201
    assert bp1.json()["version"] == 1
    assert bp1.json()["is_current"] is True

    # Birth profile v2 (correction)
    bp2 = await client.post(
        f"/api/v1/customers/{cid}/birth-profile",
        headers=headers,
        json={
            "date_of_birth": "1992-08-20",
            "birth_time": "14:25",
            "birth_time_accuracy": "exact",
            "birth_place": "Kochi, India",
            "latitude": 9.9312,
            "longitude": 76.2673,
            "iana_timezone": "Asia/Kolkata",
            "correction_reason": "Hospital discharge card verified",
        },
    )
    assert bp2.status_code == 201
    assert bp2.json()["version"] == 2

    # Problem logging
    prob_resp = await client.post(
        f"/api/v1/customers/{cid}/problems",
        headers=headers,
        json={
            "category": "career",
            "problem_title": "Promotion delay",
            "detailed_description": "Awaiting senior role promotion for 18 months.",
            "customer_question": "When is the favorable period for career advancement?",
            "priority": "high",
        },
    )
    assert prob_resp.status_code == 201

    hist = await client.get(f"/api/v1/customers/{cid}/history", headers=headers)
    assert hist.status_code == 200
    h_data = hist.json()
    assert len(h_data["birth_profiles"]) == 2
    assert len(h_data["problems"]) == 1
    assert len(h_data["profile_corrections"]) >= 2


async def test_consent_and_secure_document_uploads(
    client: AsyncClient,
    telecaller_user: User,
) -> None:
    headers = await auth_headers(client, telecaller_user.email, "TelePassword123!")
    c_resp = await client.post(
        "/api/v1/customers",
        headers=headers,
        json={"full_name": "Suresh Raina", "mobile_number": "+919900112233"},
    )
    cid = c_resp.json()["id"]
    png_bytes = _make_png_bytes()

    # Upload blocked without consent
    no_consent = await client.post(
        f"/api/v1/customers/{cid}/documents",
        headers=headers,
        data={"document_type": "left_palm", "dominant_hand": "right"},
        files={"file": ("palm.png", png_bytes, "image/png")},
    )
    assert no_consent.status_code == 403
    assert no_consent.json()["error"]["code"] == "CONSENT_REQUIRED"

    # Grant DATA_PROCESSING only -> palm image still blocked for missing IMAGE_PROCESSING
    await client.post(
        f"/api/v1/customers/{cid}/consents",
        headers=headers,
        json={"consent_type": "data_processing", "granted": True},
    )
    no_img_consent = await client.post(
        f"/api/v1/customers/{cid}/documents",
        headers=headers,
        data={"document_type": "left_palm"},
        files={"file": ("palm.png", png_bytes, "image/png")},
    )
    assert no_img_consent.status_code == 403

    # Grant IMAGE_PROCESSING -> spoofed/corrupt bytes rejected
    await client.post(
        f"/api/v1/customers/{cid}/consents",
        headers=headers,
        json={"consent_type": "image_processing", "granted": True},
    )
    bad_bytes = await client.post(
        f"/api/v1/customers/{cid}/documents",
        headers=headers,
        data={"document_type": "left_palm"},
        files={"file": ("fake.png", b"not-a-real-png", "image/png")},
    )
    assert bad_bytes.status_code == 422

    # Valid PNG upload succeeds
    ok_upload = await client.post(
        f"/api/v1/customers/{cid}/documents",
        headers=headers,
        data={"document_type": "left_palm", "dominant_hand": "right"},
        files={"file": ("palm.png", png_bytes, "image/png")},
    )
    assert ok_upload.status_code == 201
    assert ok_upload.json()["width"] == 128
    assert ok_upload.json()["height"] == 128
