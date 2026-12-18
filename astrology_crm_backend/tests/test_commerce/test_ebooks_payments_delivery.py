"""Integration tests for Packages, Templates, Month-wise eBooks, Sandbox Razorpay, Invoices, Delivery & Public Store."""

import hashlib
import hmac
import json
from io import BytesIO

import pytest
from httpx import AsyncClient
from pypdf import PdfReader

from app.modules.users.models import User
from tests.conftest import auth_headers


@pytest.mark.asyncio
async def test_packages_templates_ebooks_chapters_and_pdfs(
    client: AsyncClient, telecaller_user: User, astrologer_user: User
) -> None:
    t_hdr = await auth_headers(client, telecaller_user.email, "TelePassword123!")
    a_hdr = await auth_headers(client, astrologer_user.email, "AstroPassword123!")

    # 1. Default packages readable by Telecaller, while Templates & Package mutations require Astrologer
    pkgs = await client.get("/api/v1/packages", headers=t_hdr)
    assert pkgs.status_code == 200
    assert {p["code"]: p["price_inr"] for p in pkgs.json()} == {"3M": 499.0, "6M": 999.0, "12M": 1999.0}

    assert (await client.post("/api/v1/packages", json={"code": "T1", "name": "Blocked", "duration_months": 1, "price_inr": 100}, headers=t_hdr)).status_code == 403
    assert (await client.get("/api/v1/ebook-templates", headers=t_hdr)).status_code == 403

    tpls = await client.get("/api/v1/ebook-templates", headers=a_hdr)
    assert tpls.status_code == 200
    assert len(tpls.json()) >= 5
    dup_tpl = await client.post(f"/api/v1/ebook-templates/{tpls.json()[0]['id']}/duplicate", headers=a_hdr)
    assert dup_tpl.status_code == 200 and "(Copy)" in dup_tpl.json()["name"]

    # 2. Create customer with valid coords
    rc = await client.post(
        "/api/v1/customers",
        json={
            "full_name": "Sandbox Reader",
            "mobile_number": "+919811112222",
            "email": "reader@example.com",
            "date_of_birth": "1994-11-22",
            "birth_time": "07:45:00",
            "birth_time_accuracy": "exact",
            "birth_place": "Jaipur, India",
            "latitude": 26.9124,
            "longitude": 75.7873,
            "iana_timezone": "Asia/Kolkata",
            "preferred_language": "hi",
        },
        headers=t_hdr,
    )
    assert rc.status_code == 201
    cid = rc.json()["id"]

    # Telecaller blocked from generating or editing chapters, even on own customer
    assert (
        await client.post(
            "/api/v1/ebooks/generate",
            json={"customer_id": cid, "package_code": "3M", "start_date": "2025-01-31"},
            headers=t_hdr,
        )
    ).status_code == 403

    # Unassigned astrologer cannot generate an eBook for this customer
    denied = await client.post(
        "/api/v1/ebooks/generate",
        json={"customer_id": cid, "package_code": "3M", "start_date": "2025-01-31"},
        headers=a_hdr,
    )
    assert denied.status_code == 403

    # Telecaller opens a case and assigns it to astrologer_user
    case_res = await client.post(
        "/api/v1/cases",
        headers=t_hdr,
        json={
            "customer_id": cid,
            "case_type": "complete_life_analysis",
            "priority": "medium",
            "problem_summary": "3-Month personalized Vedic eBook",
        },
    )
    assert case_res.status_code == 201
    case_id = case_res.json()["id"]
    assign_res = await client.post(
        f"/api/v1/cases/{case_id}/assign",
        headers=t_hdr,
        json={"astrologer_id": str(astrologer_user.id), "assignment_reason": "eBook generation"},
    )
    assert assign_res.status_code == 200

    # 3. Generate 3-Month eBook starting on Jan 31 (month-end date boundary check)
    eb_res = await client.post(
        "/api/v1/ebooks/generate",
        json={
            "customer_id": cid,
            "case_id": case_id,
            "package_code": "3M",
            "start_date": "2025-01-31",
            "language": "hi",
            "design_theme": "cosmic_purple",
            "title": "Test 3-Month Vedic eBook",
        },
        headers=a_hdr,
    )
    assert eb_res.status_code == 200, eb_res.text
    ebook = eb_res.json()["ebook"]
    chapters = eb_res.json()["chapters"]
    assert ebook["duration_months"] == 3
    assert len(chapters) == 3
    # Feb has 28 days in 2025 -> end date of month 1 should not crash and month 2 starts 2025-02-28
    assert chapters[0]["start_date"] == "2025-01-31"
    assert chapters[1]["start_date"] == "2025-02-28"
    assert len({c["overview_text"] for c in chapters}) == 3  # distinct content per month

    # 4. Edit & regenerate chapter (Telecaller blocked, Astrologer allowed) + verify preview vs final PDFs
    ch1_id = chapters[0]["id"]
    assert (
        await client.patch(
            f"/api/v1/ebooks/{ebook['id']}/chapters/{ch1_id}",
            json={"overview_text": "Blocked telecaller edit"},
            headers=t_hdr,
        )
    ).status_code == 403
    ed = await client.patch(
        f"/api/v1/ebooks/{ebook['id']}/chapters/{ch1_id}",
        json={"overview_text": "Custom Astrologer edited Month 1 summary."},
        headers=a_hdr,
    )
    assert ed.status_code == 200 and ed.json()["is_edited"] is True

    reg = await client.post(f"/api/v1/ebooks/{ebook['id']}/chapters/{ch1_id}/regenerate", headers=a_hdr)
    assert reg.status_code == 200 and reg.json()["is_edited"] is False

    prev_dl = await client.get(f"/api/v1/ebooks/{ebook['id']}/download?preview=true", headers=t_hdr)
    final_dl = await client.get(f"/api/v1/ebooks/{ebook['id']}/download?preview=false", headers=t_hdr)
    assert prev_dl.status_code == 200 and final_dl.status_code == 200
    assert len(PdfReader(BytesIO(final_dl.content)).pages) > len(PdfReader(BytesIO(prev_dl.content)).pages)


@pytest.mark.asyncio
async def test_orders_sandbox_payment_signature_webhook_delivery_and_public_checkout(
    client: AsyncClient, telecaller_user: User, astrologer_user: User
) -> None:
    t_hdr = await auth_headers(client, telecaller_user.email, "TelePassword123!")
    a_hdr = await auth_headers(client, astrologer_user.email, "AstroPassword123!")

    # 1. Public Storefront browse & checkout (6M ₹999)
    pub_pkgs = await client.get("/api/v1/public/packages")
    assert pub_pkgs.status_code == 200 and len(pub_pkgs.json()) == 3

    pub_chk = await client.post(
        "/api/v1/public/checkout",
        json={
            "full_name": "Meera Nair",
            "mobile_number": "+919822223333",
            "email": "meera@example.com",
            "date_of_birth": "1995-05-12",
            "birth_time": "09:15:00",
            "birth_place": "Mumbai, India",
            "latitude": 19.0760,
            "longitude": 72.8777,
            "iana_timezone": "Asia/Kolkata",
            "language": "en",
            "package_code": "6M",
            "design_theme": "royal_gold",
            "data_processing_consent": True,
        },
    )
    assert pub_chk.status_code == 200, pub_chk.text
    order = pub_chk.json()["order"]
    pay = pub_chk.json()["payment"]
    ebook = pub_chk.json()["ebook"]
    assert order["net_amount_inr"] == 999.0
    assert order["payment_status"] == "pending"
    assert ebook["duration_months"] == 6

    # Watermarked public preview works unpaid
    prev_pub = await client.get(pub_chk.json()["preview_url"])
    assert prev_pub.status_code == 200

    # Delivery blocked before payment verified!
    blocked_deliv = await client.post(
        "/api/v1/delivery/send",
        json={"ebook_id": ebook["id"], "order_id": order["id"], "channel": "whatsapp"},
        headers=t_hdr,
    )
    assert blocked_deliv.status_code == 422

    # 2. Tampered signature rejected
    bad_ver = await client.post(
        "/api/v1/payments/verify",
        json={
            "order_id": order["id"],
            "razorpay_order_id": pay["razorpay_order_id"],
            "razorpay_payment_id": "pay_bad_001",
            "razorpay_signature": "tampered_sig",
        },
        headers=t_hdr,
    )
    assert bad_ver.status_code == 422

    # 3. Sandbox payment verification succeeds & unlocks Invoice + Delivery + Signed URL
    sim = await client.post(f"/api/v1/payments/{order['id']}/sandbox-simulate", headers=t_hdr)
    assert sim.status_code == 200, sim.text
    assert sim.json()["order"]["payment_status"] == "paid"
    inv_id = sim.json()["invoice"]["id"]

    inv_dl = await client.get(f"/api/v1/invoices/{inv_id}/download", headers=t_hdr)
    assert inv_dl.status_code == 200 and len(inv_dl.content) > 500

    # 4. WhatsApp & Email Sandbox Delivery + Signed Download Token
    wa = await client.post(
        "/api/v1/delivery/send",
        json={"ebook_id": ebook["id"], "order_id": order["id"], "channel": "whatsapp"},
        headers=t_hdr,
    )
    assert wa.status_code == 200 and wa.json()["status"] == "sent_sandbox"
    signed_path = "/api/v1/public/download/" + wa.json()["signed_url"].split("/api/v1/public/download/")[1]
    full_dl = await client.get(signed_path)
    assert full_dl.status_code == 200 and len(PdfReader(BytesIO(full_dl.content)).pages) >= 8

    # 5. Webhook signature check + idempotency
    ord2 = (
        await client.post(
            "/api/v1/orders",
            json={"customer_id": order["customer_id"], "package_code": "12M"},
            headers=t_hdr,
        )
    ).json()
    pay2 = (await client.post("/api/v1/payments/create-order", json={"order_id": ord2["id"]}, headers=t_hdr)).json()
    wh_body = json.dumps(
        {"event_id": "evt_test_001", "razorpay_order_id": pay2["razorpay_order_id"], "razorpay_payment_id": "pay_wh_001"}
    ).encode("utf-8")
    wh_sig = hmac.new(b"sandbox-razorpay-webhook-secret", wh_body, hashlib.sha256).hexdigest()

    wh1 = await client.post("/api/v1/payments/webhook", content=wh_body, headers={"X-Razorpay-Signature": wh_sig})
    wh2 = await client.post("/api/v1/payments/webhook", content=wh_body, headers={"X-Razorpay-Signature": wh_sig})
    assert wh1.status_code == 200 and wh1.json()["status"] == "processed"
    assert wh2.status_code == 200 and wh2.json()["status"] == "duplicate_ignored"

    # 6. Admin analytics/users/settings/refund blocked for Telecaller (403) and full access for Astrologer (200)
    assert (await client.get("/api/v1/analytics/summary", headers=t_hdr)).status_code == 403
    assert (await client.get("/api/v1/admin/users", headers=t_hdr)).status_code == 403
    assert (await client.get("/api/v1/settings", headers=t_hdr)).status_code == 403
    assert (await client.post(f"/api/v1/payments/{order['id']}/refund", headers=t_hdr)).status_code == 403

    stats = await client.get("/api/v1/analytics/summary", headers=a_hdr)
    assert stats.status_code == 200
    assert stats.json()["paid_ebooks"] >= 2
    assert stats.json()["total_revenue_inr"] == 2998.0
    assert (await client.get("/api/v1/admin/users", headers=a_hdr)).status_code == 200
    assert (await client.get("/api/v1/settings", headers=a_hdr)).status_code == 200
