from datetime import date, timedelta

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.security import hash_password
from app.models.enums import AccountStatus, UserRole
from app.models.user import User
from app.services import storage_service

# Minimal valid file headers for upload validation tests
VALID_PNG_BYTES = b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR\x00\x00\x00\x01\x00\x00\x00\x01\x08\x02\x00\x00\x00\x90wS\xde"
VALID_PDF_BYTES = b"%PDF-1.4\n1 0 obj\n<<>>\nendobj\ntrailer\n<<>>\n%%EOF"


@pytest.fixture(autouse=True)
def isolated_local_storage(tmp_path, monkeypatch):
    monkeypatch.setattr(storage_service, "LOCAL_STORAGE_ROOT", tmp_path / "storage_local")


def _register_customer(client: TestClient, email: str = "cust1@example.com", city: str = "Coimbatore") -> dict:
    res = client.post(
        "/api/v1/auth/register/customer",
        json={
            "full_name": "Meera Krishnan",
            "email": email,
            "phone": "+919876543210",
            "password": "Password123",
            "city": city,
            "state": "Tamil Nadu",
            "country": "India",
        },
    )
    assert res.status_code == 201, res.text
    return res.json()


def _register_vendor(
    client: TestClient,
    email: str = "vendor1@example.com",
    business_name: str = "Saffron Feast Catering",
    category: str = "Catering",
    city: str = "Coimbatore",
) -> dict:
    res = client.post(
        "/api/v1/auth/register/vendor",
        json={
            "full_name": "Karthik Rajan",
            "email": email,
            "phone": "+919812345678",
            "password": "Password123",
            "business_name": business_name,
            "primary_category": category,
            "business_description": "Bespoke wedding and corporate event services.",
            "city": city,
            "state": "Tamil Nadu",
            "country": "India",
            "years_experience": 7,
        },
    )
    assert res.status_code == 201, res.text
    return res.json()


def _create_and_login_admin(client: TestClient, db_session: Session) -> str:
    admin = User(
        email="superadmin@tagvb.com",
        password_hash=hash_password("AdminPass123"),
        full_name="Root Admin",
        phone="+910000000000",
        role=UserRole.ADMIN,
        account_status=AccountStatus.ACTIVE,
    )
    db_session.add(admin)
    db_session.commit()
    res = client.post(
        "/api/v1/auth/login",
        json={"email": "superadmin@tagvb.com", "password": "AdminPass123"},
    )
    assert res.status_code == 200
    return res.json()["access_token"]


def _get_category_id(client: TestClient, token: str, slug: str = "catering") -> str:
    res = client.get("/api/v1/categories", headers={"Authorization": f"Bearer {token}"})
    assert res.status_code == 200
    for cat in res.json():
        if cat["slug"] == slug:
            return cat["id"]
    raise AssertionError(f"Category {slug} not found")


def test_customer_profile_and_unauthorized_access(client: TestClient):
    cust = _register_customer(client)
    cust_headers = {"Authorization": f"Bearer {cust['access_token']}"}
    vend = _register_vendor(client)
    vend_headers = {"Authorization": f"Bearer {vend['access_token']}"}

    # Retrieve & update own profile
    get_res = client.get("/api/v1/customers/profile", headers=cust_headers)
    assert get_res.status_code == 200
    assert get_res.json()["email"] == "cust1@example.com"

    upd_res = client.patch(
        "/api/v1/customers/profile",
        headers=cust_headers,
        json={
            "full_name": "Meera K.",
            "city": "Chennai",
            "preferred_budget_min": "50000.00",
            "preferred_budget_max": "200000.00",
        },
    )
    assert upd_res.status_code == 200
    assert upd_res.json()["full_name"] == "Meera K."
    assert upd_res.json()["customer_profile"]["city"] == "Chennai"

    # Invalid budget range rejected
    bad_budget = client.patch(
        "/api/v1/customers/profile",
        headers=cust_headers,
        json={"preferred_budget_min": "300000", "preferred_budget_max": "100000"},
    )
    assert bad_budget.status_code == 422

    # Vendor and unauthenticated blocked from customer routes
    assert client.get("/api/v1/customers/profile", headers=vend_headers).status_code == 403
    assert client.get("/api/v1/customers/vendors", headers=vend_headers).status_code == 403
    assert client.get("/api/v1/customers/vendors").status_code == 401


def test_vendor_catalog_media_availability_and_ownership(client: TestClient):
    v1 = _register_vendor(client, email="v1@example.com", business_name="V1 Decor", category="Decoration")
    v2 = _register_vendor(client, email="v2@example.com", business_name="V2 Photos", category="Photography")
    v1_headers = {"Authorization": f"Bearer {v1['access_token']}"}
    v2_headers = {"Authorization": f"Bearer {v2['access_token']}"}
    cust = _register_customer(client)
    cust_headers = {"Authorization": f"Bearer {cust['access_token']}"}

    # Profile update & 409 on duplicate create
    assert client.post(
        "/api/v1/vendors/profile",
        headers=v1_headers,
        json={"business_name": "Duplicate"},
    ).status_code == 409

    cat_decor_id = _get_category_id(client, v1["access_token"], "decoration")
    prof_upd = client.patch(
        "/api/v1/vendors/profile",
        headers=v1_headers,
        json={"business_name": "V1 Royal Decor", "category_id": cat_decor_id, "service_radius_km": 150},
    )
    assert prof_upd.status_code == 200
    assert prof_upd.json()["vendor_profile"]["business_name"] == "V1 Royal Decor"

    # Services CRUD
    svc_res = client.post(
        "/api/v1/vendors/services",
        headers=v1_headers,
        json={
            "category_id": cat_decor_id,
            "title": "Floral Mandap Setup",
            "description": "Fresh jasmine and marigold mandap",
            "price": "45000.00",
            "pricing_unit": "per_event",
            "min_capacity": 50,
            "max_capacity": 500,
        },
    )
    assert svc_res.status_code == 201
    svc_id = svc_res.json()["id"]

    assert client.patch(
        f"/api/v1/vendors/services/{svc_id}",
        headers=v1_headers,
        json={"price": "48000.00"},
    ).status_code == 200

    # Packages CRUD
    pkg_res = client.post(
        "/api/v1/vendors/packages",
        headers=v1_headers,
        json={
            "category_id": cat_decor_id,
            "title": "Grand Wedding Decor Bundle",
            "price": "95000.00",
            "included_items": ["Stage Backdrop", "Entrance Arch", "Table Centerpieces"],
            "min_guests": 100,
            "max_guests": 600,
        },
    )
    assert pkg_res.status_code == 201
    pkg_id = pkg_res.json()["id"]

    # Ownership enforcement: Vendor 2 cannot modify or delete Vendor 1's service or package
    assert client.patch(
        f"/api/v1/vendors/services/{svc_id}", headers=v2_headers, json={"price": "1.00"}
    ).status_code == 404
    assert client.delete(f"/api/v1/vendors/services/{svc_id}", headers=v2_headers).status_code == 404
    assert client.patch(
        f"/api/v1/vendors/packages/{pkg_id}", headers=v2_headers, json={"price": "1.00"}
    ).status_code == 404
    assert client.delete(f"/api/v1/vendors/packages/{pkg_id}", headers=v2_headers).status_code == 404

    # Portfolio image upload & validation
    bad_img = client.post(
        "/api/v1/vendors/portfolio",
        headers=v1_headers,
        files={"file": ("malware.exe", b"MZ\x90\x00not-an-image", "application/octet-stream")},
    )
    assert bad_img.status_code == 400

    img_res = client.post(
        "/api/v1/vendors/portfolio",
        headers=v1_headers,
        files={"file": ("mandap.png", VALID_PNG_BYTES, "image/png")},
        data={"title": "Main Stage", "is_cover": "true"},
    )
    assert img_res.status_code == 201
    img_data = img_res.json()
    assert img_data["is_cover"] is True
    assert "/api/v1/storage/local/" in img_data["image_url"]

    # Signed image URL works for rendering; tampering fails with 403
    assert client.get(img_data["image_url"]).status_code == 200
    assert client.get(img_data["image_url"] + "tamper").status_code == 403

    # Vendor 2 cannot delete Vendor 1's portfolio image
    assert client.delete(
        f"/api/v1/vendors/portfolio/{img_data['id']}", headers=v2_headers
    ).status_code == 404

    # Verification document upload & security
    bad_doc = client.post(
        "/api/v1/vendors/verification/documents",
        headers=v1_headers,
        files={"file": ("script.txt", b"hello world", "text/plain")},
        data={"document_type": "business_license"},
    )
    assert bad_doc.status_code == 400

    doc_res = client.post(
        "/api/v1/vendors/verification/documents",
        headers=v1_headers,
        files={"file": ("license.pdf", VALID_PDF_BYTES, "application/pdf")},
        data={"document_type": "business_license", "document_name": "GST & Trade License"},
    )
    assert doc_res.status_code == 201
    doc_id = doc_res.json()["id"]

    # Owner can download; Vendor 2 and Customer cannot!
    assert client.get(
        f"/api/v1/vendors/verification/documents/{doc_id}/download", headers=v1_headers
    ).status_code == 200
    assert client.get(
        f"/api/v1/vendors/verification/documents/{doc_id}/download", headers=v2_headers
    ).status_code == 404
    assert client.get(
        f"/api/v1/vendors/verification/documents/{doc_id}/download", headers=cust_headers
    ).status_code == 403

    # Availability management & duplicate/overlap prevention
    future_date = (date.today() + timedelta(days=14)).isoformat()
    slot_res = client.post(
        "/api/v1/vendors/availability",
        headers=v1_headers,
        json={"available_date": future_date, "status": "available", "notes": "Open for booking"},
    )
    assert slot_res.status_code == 201
    slot_id = slot_res.json()["id"]

    dup_slot = client.post(
        "/api/v1/vendors/availability",
        headers=v1_headers,
        json={"available_date": future_date, "status": "unavailable"},
    )
    assert dup_slot.status_code == 409

    assert client.patch(
        f"/api/v1/vendors/availability/{slot_id}",
        headers=v1_headers,
        json={"status": "unavailable"},
    ).status_code == 200
    assert client.patch(
        f"/api/v1/vendors/availability/{slot_id}",
        headers=v2_headers,
        json={"status": "available"},
    ).status_code == 404

    # Vendor dashboard real metrics
    dash = client.get("/api/v1/vendors/dashboard", headers=v1_headers)
    assert dash.status_code == 200
    assert dash.json()["services_count"] == 1
    assert dash.json()["packages_count"] == 1
    assert dash.json()["portfolio_images_count"] == 1
    assert dash.json()["verification_documents_count"] == 1
    assert dash.json()["upcoming_available_dates_count"] == 0  # marked unavailable above


def test_admin_workflow_approval_activation_and_customer_discovery(client: TestClient, db_session: Session):
    admin_token = _create_and_login_admin(client, db_session)
    admin_headers = {"Authorization": f"Bearer {admin_token}"}

    cust = _register_customer(client, email="cust_disc@example.com")
    cust_headers = {"Authorization": f"Bearer {cust['access_token']}"}

    v_approved = _register_vendor(
        client,
        email="approved@example.com",
        business_name="Royal Lotus Catering",
        category="Catering",
        city="Coimbatore",
    )
    v_rejected = _register_vendor(
        client,
        email="rejected@example.com",
        business_name="Shady Events",
        category="Decoration",
        city="Madurai",
    )
    v_app_headers = {"Authorization": f"Bearer {v_approved['access_token']}"}

    cat_catering_id = _get_category_id(client, v_approved["access_token"], "catering")
    client.post(
        "/api/v1/vendors/services",
        headers=v_app_headers,
        json={
            "category_id": cat_catering_id,
            "title": "South Indian Sadya",
            "price": "600.00",
            "pricing_unit": "per_guest",
        },
    )
    avail_date = (date.today() + timedelta(days=20)).isoformat()
    client.post(
        "/api/v1/vendors/availability",
        headers=v_app_headers,
        json={"available_date": avail_date, "status": "available"},
    )
    doc_up = client.post(
        "/api/v1/vendors/verification/documents",
        headers=v_app_headers,
        files={"file": ("fssai.pdf", VALID_PDF_BYTES, "application/pdf")},
        data={"document_type": "business_license", "document_name": "FSSAI Certificate"},
    )
    doc_id = doc_up.json()["id"]

    # Before approval: Customer sees ZERO vendors
    list_before = client.get("/api/v1/customers/vendors", headers=cust_headers)
    assert list_before.status_code == 200
    assert list_before.json()["total"] == 0
    assert (
        client.get(
            f"/api/v1/customers/vendors/{v_approved['user']['vendor_profile']['id']}",
            headers=cust_headers,
        ).status_code
        == 404
    )

    # Non-admin cannot access admin endpoints
    assert client.get("/api/v1/admin/vendors", headers=cust_headers).status_code == 403
    assert client.post(
        f"/api/v1/admin/vendors/{v_approved['user']['id']}/approve", headers=cust_headers
    ).status_code == 403
    assert client.patch(
        f"/api/v1/admin/customers/{cust['user']['id']}/status",
        headers=v_app_headers,
        json={"account_status": "deactivated"},
    ).status_code == 403

    # Admin inspects vendor detail & downloads document
    v_detail = client.get(
        f"/api/v1/admin/vendors/{v_approved['user']['id']}", headers=admin_headers
    )
    assert v_detail.status_code == 200
    assert len(v_detail.json()["verification_documents"]) == 1
    assert (
        client.get(
            f"/api/v1/admin/vendors/{v_approved['user']['id']}/documents/{doc_id}/download",
            headers=admin_headers,
        ).status_code
        == 200
    )

    # Admin approves v_approved and rejects v_rejected
    app_res = client.post(
        f"/api/v1/admin/vendors/{v_approved['user']['id']}/approve",
        headers=admin_headers,
        json={"verification_notes": "All documents verified."},
    )
    assert app_res.status_code == 200
    assert app_res.json()["vendor_profile"]["verification_status"] == "approved"

    # Reject without valid reason -> 422; with valid reason -> 200
    assert (
        client.post(
            f"/api/v1/admin/vendors/{v_rejected['user']['id']}/reject",
            headers=admin_headers,
            json={"reason": "bad"},
        ).status_code
        == 422
    )
    rej_res = client.post(
        f"/api/v1/admin/vendors/{v_rejected['user']['id']}/reject",
        headers=admin_headers,
        json={"reason": "Missing valid business registration documents."},
    )
    assert rej_res.status_code == 200
    assert rej_res.json()["vendor_profile"]["verification_status"] == "rejected"

    # Customer now discovers ONLY the approved & active vendor
    list_after = client.get("/api/v1/customers/vendors", headers=cust_headers)
    assert list_after.status_code == 200
    assert list_after.json()["total"] == 1
    item = list_after.json()["items"][0]
    assert item["business_name"] == "Royal Lotus Catering"
    assert item["min_price"] == "600.00"
    assert item["average_rating"] is None  # Do not fabricate ratings when total_reviews == 0
    assert item["available_dates_count"] == 1

    # Filters: search, category, location, price, available_date
    assert (
        client.get(
            "/api/v1/customers/vendors",
            headers=cust_headers,
            params={
                "search": "Lotus",
                "category": "catering",
                "location": "Coimbatore",
                "min_price": 500,
                "max_price": 1000,
                "available_date": avail_date,
            },
        ).json()["total"]
        == 1
    )
    assert (
        client.get(
            "/api/v1/customers/vendors",
            headers=cust_headers,
            params={"location": "Mumbai"},
        ).json()["total"]
        == 0
    )

    # Vendor detail page endpoint
    detail_res = client.get(
        f"/api/v1/customers/vendors/{v_approved['user']['vendor_profile']['id']}",
        headers=cust_headers,
    )
    assert detail_res.status_code == 200
    assert len(detail_res.json()["services"]) == 1
    assert len(detail_res.json()["upcoming_availability"]) == 1

    # Separate state: deactivating approved vendor hides them from customer discovery
    deact_vendor = client.patch(
        f"/api/v1/admin/vendors/{v_approved['user']['id']}/status",
        headers=admin_headers,
        json={"account_status": "deactivated"},
    )
    assert deact_vendor.status_code == 200
    assert deact_vendor.json()["vendor_profile"]["verification_status"] == "approved"
    assert deact_vendor.json()["account_status"] == "deactivated"

    assert (
        client.get("/api/v1/customers/vendors", headers=cust_headers).json()["total"] == 0
    )

    # Reactivate vendor -> visible again
    client.patch(
        f"/api/v1/admin/vendors/{v_approved['user']['id']}/status",
        headers=admin_headers,
        json={"account_status": "active"},
    )
    assert (
        client.get("/api/v1/customers/vendors", headers=cust_headers).json()["total"] == 1
    )

    # Admin dashboard live stats
    stats = client.get("/api/v1/admin/dashboard", headers=admin_headers).json()["stats"]
    assert stats["total_customers"] == 1
    assert stats["total_vendors"] == 2
    assert stats["approved_vendors"] == 1
    assert stats["rejected_vendors"] == 1
    assert stats["pending_vendor_verifications"] == 0
    assert stats["total_services"] == 1

    # Admin customer management & deactivation (no password_hash exposed)
    cust_list = client.get("/api/v1/admin/customers", headers=admin_headers)
    assert cust_list.status_code == 200
    assert "password_hash" not in cust_list.json()["items"][0]

    deact_cust = client.patch(
        f"/api/v1/admin/customers/{cust['user']['id']}/status",
        headers=admin_headers,
        json={"account_status": "deactivated"},
    )
    assert deact_cust.status_code == 200
    assert deact_cust.json()["account_status"] == "deactivated"

    # Deactivated customer cannot log in
    assert (
        client.post(
            "/api/v1/auth/login",
            json={"email": "cust_disc@example.com", "password": "Password123"},
        ).status_code
        == 403
    )

    # Admin profile update
    adm_upd = client.patch(
        "/api/v1/admin/profile",
        headers=admin_headers,
        json={"full_name": "Root Admin Updated"},
    )
    assert adm_upd.status_code == 200
    assert adm_upd.json()["full_name"] == "Root Admin Updated"
