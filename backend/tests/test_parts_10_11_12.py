from datetime import date, timedelta
from decimal import Decimal

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.core.security import hash_password
from app.models.enums import AccountStatus, UserRole
from app.models.user import User
from app.services import storage_service

VALID_PNG_BYTES = b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR\x00\x00\x00\x01\x00\x00\x00\x01\x08\x02\x00\x00\x00\x90wS\xde"
VALID_PDF_BYTES = b"%PDF-1.4\n1 0 obj\n<<>>\nendobj\ntrailer\n<<>>\n%%EOF"


@pytest.fixture(autouse=True)
def isolated_local_storage(tmp_path, monkeypatch):
    monkeypatch.setattr(storage_service, "LOCAL_STORAGE_ROOT", tmp_path / "storage_local")


def _create_admin_token(client: TestClient, db_session: Session) -> str:
    admin = User(
        email="e2eadmin@tagvb.com",
        password_hash=hash_password("AdminPass123"),
        full_name="E2E Admin",
        phone="+910000000000",
        role=UserRole.ADMIN,
        account_status=AccountStatus.ACTIVE,
    )
    db_session.add(admin)
    db_session.commit()
    res = client.post(
        "/api/v1/auth/login",
        json={"email": "e2eadmin@tagvb.com", "password": "AdminPass123"},
    )
    assert res.status_code == 200
    return res.json()["access_token"]


def _get_categories(client: TestClient, token: str) -> dict[str, str]:
    res = client.get("/api/v1/categories", headers={"Authorization": f"Bearer {token}"})
    assert res.status_code == 200
    return {cat["slug"]: cat["id"] for cat in res.json()}


def _create_ready_vendor(
    client: TestClient,
    admin_headers: dict[str, str],
    *,
    email: str,
    business_name: str,
    category_name: str,
    category_id: str,
    event_date: date,
    service_price: str,
) -> dict:
    reg = client.post(
        "/api/v1/auth/register/vendor",
        json={
            "full_name": f"{business_name} Owner",
            "email": email,
            "phone": "+919800000001",
            "password": "Password123",
            "business_name": business_name,
            "primary_category": category_name,
            "business_description": "Full-service verified event provider.",
            "city": "Coimbatore",
            "state": "Tamil Nadu",
            "country": "India",
            "years_experience": 5,
        },
    )
    assert reg.status_code == 201, reg.text
    data = reg.json()
    headers = {"Authorization": f"Bearer {data['access_token']}"}

    client.patch(
        "/api/v1/vendors/profile",
        headers=headers,
        json={"category_id": category_id, "service_radius_km": 100},
    )
    assert client.post(
        "/api/v1/vendors/portfolio",
        headers=headers,
        files={"file": ("img.png", VALID_PNG_BYTES, "image/png")},
        data={"title": "Cover", "is_cover": "true"},
    ).status_code == 201
    assert client.post(
        "/api/v1/vendors/verification/documents",
        headers=headers,
        files={"file": ("doc.pdf", VALID_PDF_BYTES, "application/pdf")},
        data={"document_type": "business_license", "document_name": "License"},
    ).status_code == 201
    svc_res = client.post(
        "/api/v1/vendors/services",
        headers=headers,
        json={
            "category_id": category_id,
            "title": f"{business_name} Package",
            "price": service_price,
            "pricing_unit": "per_event",
            "min_capacity": 10,
            "max_capacity": 500,
        },
    )
    assert svc_res.status_code == 201
    assert client.post(
        "/api/v1/vendors/availability",
        headers=headers,
        json={"available_date": event_date.isoformat(), "status": "available"},
    ).status_code == 201
    assert client.post(
        f"/api/v1/admin/vendors/{data['user']['id']}/approve",
        headers=admin_headers,
        json={"verification_notes": "Approved for E2E"},
    ).status_code == 200

    return {**data, "headers": headers, "service": svc_res.json()}


def test_complete_e2e_booking_reviews_notifications_and_trust_sync(
    client: TestClient, db_session: Session
):
    admin_token = _create_admin_token(client, db_session)
    admin_headers = {"Authorization": f"Bearer {admin_token}"}
    cats = _get_categories(client, admin_token)
    ev_date = date.today() + timedelta(days=35)

    # 1. Register Customer -> verify registration notification + admin notification
    cust_reg = client.post(
        "/api/v1/auth/register/customer",
        json={
            "full_name": "Ananya Iyer",
            "email": "ananya@example.com",
            "phone": "+919876500001",
            "password": "Password123",
            "city": "Coimbatore",
            "state": "Tamil Nadu",
        },
    )
    assert cust_reg.status_code == 201
    cust_headers = {"Authorization": f"Bearer {cust_reg.json()['access_token']}"}
    cust_notifs = client.get("/api/v1/notifications", headers=cust_headers).json()
    assert cust_notifs["unread_count"] >= 1
    assert "Welcome" in cust_notifs["items"][0]["title"]

    # Second customer for ownership isolation checks
    other_reg = client.post(
        "/api/v1/auth/register/customer",
        json={
            "full_name": "Other User",
            "email": "other@example.com",
            "phone": "+919876500002",
            "password": "Password123",
        },
    )
    other_headers = {"Authorization": f"Bearer {other_reg.json()['access_token']}"}

    # 2. Setup 2 approved vendors for bundle + GA
    v_cat = _create_ready_vendor(
        client, admin_headers,
        email="cat_e2e@example.com", business_name="Spice Garden Catering",
        category_name="Catering", category_id=cats["catering"],
        event_date=ev_date, service_price="60000.00",
    )
    v_dec = _create_ready_vendor(
        client, admin_headers,
        email="dec_e2e@example.com", business_name="Bloom Decor",
        category_name="Decoration", category_id=cats["decoration"],
        event_date=ev_date, service_price="40000.00",
    )

    # 3. Create event & run GA optimizer
    ev = client.post(
        "/api/v1/events",
        headers=cust_headers,
        json={
            "event_name": "Ananya Gala",
            "event_date": ev_date.isoformat(),
            "location": "Coimbatore Grand Hall",
            "city": "Coimbatore",
            "state": "Tamil Nadu",
            "guest_count": 150,
            "total_budget": "150000.00",
            "required_categories": [
                {"category_id": cats["catering"]},
                {"category_id": cats["decoration"]},
            ],
        },
    ).json()
    opt = client.post(
        f"/api/v1/events/{ev['id']}/optimize",
        headers=cust_headers,
        json={"population_size": 30, "generations": 30, "random_seed": 11},
    ).json()
    assert opt["status"] == "completed"
    bundle_id = opt["bundles"][0]["id"]

    # 4. Book the GA bundle
    bk_res = client.post(
        "/api/v1/bookings/bundle",
        headers=cust_headers,
        json={"event_id": ev["id"], "bundle_id": bundle_id, "notes": "Please arrive early."},
    )
    assert bk_res.status_code == 201, bk_res.text
    booking = bk_res.json()
    booking_id = booking["id"]
    assert booking["status"] == "pending"
    assert len(booking["items"]) == 2
    assert Decimal(booking["total_amount"]) == Decimal("100000.00")

    # Ownership check: other customer cannot view or cancel
    assert client.get(f"/api/v1/bookings/my/{booking_id}", headers=other_headers).status_code == 404
    assert client.post(
        f"/api/v1/bookings/my/{booking_id}/cancel",
        headers=other_headers,
        json={"reason": "Trying to cancel someone else booking"},
    ).status_code == 404

    # 5. Partial acceptance -> status becomes 'partially_accepted', NOT 'confirmed'
    item_cat = next(i for i in booking["items"] if i["vendor_id"] == v_cat["user"]["vendor_profile"]["id"])
    item_dec = next(i for i in booking["items"] if i["vendor_id"] == v_dec["user"]["vendor_profile"]["id"])

    # Wrong vendor cannot accept item assigned to another vendor
    assert client.post(
        f"/api/v1/bookings/vendor/requests/{item_cat['id']}/accept",
        headers=v_dec["headers"],
    ).status_code == 404

    acc1 = client.post(
        f"/api/v1/bookings/vendor/requests/{item_cat['id']}/accept",
        headers=v_cat["headers"],
        json={"notes": "Confirmed catering menu."},
    )
    assert acc1.status_code == 200
    bk_mid = client.get(f"/api/v1/bookings/my/{booking_id}", headers=cust_headers).json()
    assert bk_mid["status"] == "partially_accepted"
    assert bk_mid["response_summary"]["accepted"] == 1
    assert bk_mid["response_summary"]["pending"] == 1

    # Double-booking prevention: another customer cannot book v_cat on the same date!
    dup_bk = client.post(
        "/api/v1/bookings/individual",
        headers=other_headers,
        json={
            "vendor_id": v_cat["user"]["vendor_profile"]["id"],
            "offering_type": "service",
            "offering_id": v_cat["service"]["id"],
            "event_date": ev_date.isoformat(),
            "event_location": "Another Hall",
            "guest_count": 100,
        },
    )
    assert dup_bk.status_code == 409

    # 6. Second vendor accepts -> entire bundle becomes 'confirmed'
    assert client.post(
        f"/api/v1/bookings/vendor/requests/{item_dec['id']}/accept",
        headers=v_dec["headers"],
    ).status_code == 200
    bk_conf = client.get(f"/api/v1/bookings/my/{booking_id}", headers=cust_headers).json()
    assert bk_conf["status"] == "confirmed"

    # 7. Review before completion must be rejected (409)
    assert client.post(
        "/api/v1/reviews",
        headers=cust_headers,
        json={
            "booking_item_id": item_cat["id"],
            "rating": 5,
            "comment": "Trying to review too early!",
        },
    ).status_code == 409

    # 8. Complete booking item -> review succeeds, duplicate review rejected
    assert client.post(
        f"/api/v1/bookings/vendor/requests/{item_cat['id']}/complete",
        headers=v_cat["headers"],
    ).status_code == 200

    trust_before = float(
        client.get("/api/v1/vendors/trust-score", headers=v_cat["headers"]).json()[
            "composite_trust_score"
        ]
    )
    rev_res = client.post(
        "/api/v1/reviews",
        headers=cust_headers,
        json={
            "booking_item_id": item_cat["id"],
            "rating": 5,
            "title": "Outstanding catering",
            "comment": "Food arrived on time and guests loved every dish.",
        },
    )
    assert rev_res.status_code == 201, rev_res.text
    review_id = rev_res.json()["id"]

    # Duplicate review rejected (409)
    assert client.post(
        "/api/v1/reviews",
        headers=cust_headers,
        json={
            "booking_item_id": item_cat["id"],
            "rating": 4,
            "comment": "Duplicate attempt",
        },
    ).status_code == 409

    trust_after = float(
        client.get("/api/v1/vendors/trust-score", headers=v_cat["headers"]).json()[
            "composite_trust_score"
        ]
    )
    assert trust_after > trust_before

    # 9. Admin review moderation preserves audit log & recalculates vendor rating
    mod_res = client.patch(
        f"/api/v1/reviews/admin/{review_id}/moderate",
        headers=admin_headers,
        json={"moderation_status": "flagged", "reason": "Investigating review authenticity."},
    )
    assert mod_res.status_code == 200
    assert mod_res.json()["moderation_status"] == "flagged"
    assert len(mod_res.json()["moderation_logs"]) == 1

    # Public vendor summary excludes flagged review
    pub_rev = client.get(
        f"/api/v1/reviews/vendor/{v_cat['user']['vendor_profile']['id']}",
        headers=cust_headers,
    ).json()
    assert pub_rev["total_published_reviews"] == 0

    # 10. Individual booking cancellation releases vendor slot
    ev_date_2 = date.today() + timedelta(days=50)
    ind_bk = client.post(
        "/api/v1/bookings/individual",
        headers=other_headers,
        json={
            "vendor_id": v_cat["user"]["vendor_profile"]["id"],
            "offering_type": "service",
            "offering_id": v_cat["service"]["id"],
            "event_date": ev_date_2.isoformat(),
            "event_location": "Garden Venue",
            "guest_count": 80,
        },
    ).json()
    ind_item_id = ind_bk["items"][0]["id"]
    assert client.post(
        f"/api/v1/bookings/vendor/requests/{ind_item_id}/accept",
        headers=v_cat["headers"],
    ).status_code == 200
    cancel_res = client.post(
        f"/api/v1/bookings/my/{ind_bk['id']}/cancel",
        headers=other_headers,
        json={"reason": "Event postponed to next quarter."},
    )
    assert cancel_res.status_code == 200
    assert cancel_res.json()["status"] == "cancelled"

    # Re-booking same date now succeeds because slot was released!
    rebook = client.post(
        "/api/v1/bookings/individual",
        headers=cust_headers,
        json={
            "vendor_id": v_cat["user"]["vendor_profile"]["id"],
            "offering_type": "service",
            "offering_id": v_cat["service"]["id"],
            "event_date": ev_date_2.isoformat(),
            "event_location": "New Venue",
            "guest_count": 80,
        },
    )
    assert rebook.status_code == 201

    # 11. Notifications mark read & mark-all-read
    admin_notifs = client.get("/api/v1/notifications", headers=admin_headers).json()
    assert admin_notifs["unread_count"] > 0
    first_notif_id = admin_notifs["items"][0]["id"]
    assert client.patch(
        f"/api/v1/notifications/{first_notif_id}/read", headers=admin_headers
    ).json()["is_read"] is True
    assert client.post("/api/v1/notifications/read-all", headers=admin_headers).status_code == 200
    assert client.get("/api/v1/notifications", headers=admin_headers).json()["unread_count"] == 0

    # Admin bookings listing works
    assert len(client.get("/api/v1/bookings/admin/all", headers=admin_headers).json()) >= 2

    # 12. Regression checks:
    # 12a. Deleting an event with active/confirmed bookings must be rejected (409)
    assert client.delete(f"/api/v1/events/{ev['id']}", headers=cust_headers).status_code == 409

    # 12b. Customer cannot view reviews for an unapproved/pending vendor (404)
    unapproved_v = client.post(
        "/api/v1/auth/register/vendor",
        json={
            "full_name": "Unapproved Owner",
            "email": "unapp_rev@example.com",
            "phone": "+919800009999",
            "password": "Password123",
            "business_name": "Unapproved Studio",
            "primary_category": "Photography",
        },
    ).json()
    unapp_vid = unapproved_v["user"]["vendor_profile"]["id"]
    assert client.get(f"/api/v1/reviews/vendor/{unapp_vid}", headers=cust_headers).status_code == 404
