from datetime import date, time, timedelta
from decimal import Decimal

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.core.security import hash_password
from app.models.enums import AccountStatus, UserRole, VendorVerificationStatus
from app.models.user import User
from app.models.vendor_profile import VendorProfile
from app.services import compatibility_engine, ga_optimizer, storage_service, trust_engine

VALID_PNG_BYTES = b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR\x00\x00\x00\x01\x00\x00\x00\x01\x08\x02\x00\x00\x00\x90wS\xde"
VALID_PDF_BYTES = b"%PDF-1.4\n1 0 obj\n<<>>\nendobj\ntrailer\n<<>>\n%%EOF"


@pytest.fixture(autouse=True)
def isolated_local_storage(tmp_path, monkeypatch):
    monkeypatch.setattr(storage_service, "LOCAL_STORAGE_ROOT", tmp_path / "storage_local")


def _register_customer(client: TestClient, email: str = "evcust@example.com") -> dict:
    res = client.post(
        "/api/v1/auth/register/customer",
        json={
            "full_name": "Divya Nair",
            "email": email,
            "phone": "+919876543210",
            "password": "Password123",
            "city": "Coimbatore",
            "state": "Tamil Nadu",
            "country": "India",
        },
    )
    assert res.status_code == 201, res.text
    return res.json()


def _create_admin_token(client: TestClient, db_session: Session) -> str:
    admin = User(
        email="gaadmin@tagvb.com",
        password_hash=hash_password("AdminPass123"),
        full_name="GA Admin",
        phone="+910000000000",
        role=UserRole.ADMIN,
        account_status=AccountStatus.ACTIVE,
    )
    db_session.add(admin)
    db_session.commit()
    res = client.post(
        "/api/v1/auth/login",
        json={"email": "gaadmin@tagvb.com", "password": "AdminPass123"},
    )
    assert res.status_code == 200
    return res.json()["access_token"]


def _get_categories_map(client: TestClient, token: str) -> dict[str, str]:
    res = client.get("/api/v1/categories", headers={"Authorization": f"Bearer {token}"})
    assert res.status_code == 200
    return {cat["slug"]: cat["id"] for cat in res.json()}


def _setup_vendor(
    client: TestClient,
    admin_headers: dict[str, str],
    *,
    email: str,
    business_name: str,
    category_name: str,
    category_id: str,
    city: str = "Coimbatore",
    state: str = "Tamil Nadu",
    approve: bool = True,
    upload_doc: bool = True,
    upload_image: bool = True,
    available_date: date | None = None,
    availability_status: str = "available",
    service_price: str = "50000.00",
    pricing_unit: str = "per_event",
    max_capacity: int = 500,
    service_radius_km: int = 100,
) -> dict:
    reg = client.post(
        "/api/v1/auth/register/vendor",
        json={
            "full_name": f"{business_name} Owner",
            "email": email,
            "phone": "+919811112222",
            "password": "Password123",
            "business_name": business_name,
            "primary_category": category_name,
            "business_description": "Full-service professional event execution team.",
            "city": city,
            "state": state,
            "country": "India",
            "years_experience": 6,
        },
    )
    assert reg.status_code == 201, reg.text
    data = reg.json()
    headers = {"Authorization": f"Bearer {data['access_token']}"}

    client.patch(
        "/api/v1/vendors/profile",
        headers=headers,
        json={"category_id": category_id, "service_radius_km": service_radius_km},
    )

    if upload_image:
        img_res = client.post(
            "/api/v1/vendors/portfolio",
            headers=headers,
            files={"file": ("sample.png", VALID_PNG_BYTES, "image/png")},
            data={"title": "Showcase", "is_cover": "true"},
        )
        assert img_res.status_code == 201

    if upload_doc:
        doc_res = client.post(
            "/api/v1/vendors/verification/documents",
            headers=headers,
            files={"file": ("license.pdf", VALID_PDF_BYTES, "application/pdf")},
            data={"document_type": "business_license", "document_name": "License"},
        )
        assert doc_res.status_code == 201

    svc_res = client.post(
        "/api/v1/vendors/services",
        headers=headers,
        json={
            "category_id": category_id,
            "title": f"{business_name} Standard",
            "price": service_price,
            "pricing_unit": pricing_unit,
            "min_capacity": 20,
            "max_capacity": max_capacity,
        },
    )
    assert svc_res.status_code == 201

    if available_date is not None:
        av_res = client.post(
            "/api/v1/vendors/availability",
            headers=headers,
            json={"available_date": available_date.isoformat(), "status": availability_status},
        )
        assert av_res.status_code == 201

    if approve:
        app_res = client.post(
            f"/api/v1/admin/vendors/{data['user']['id']}/approve",
            headers=admin_headers,
            json={"verification_notes": "Verified for test."},
        )
        assert app_res.status_code == 200

    return data


# ================= PART 7 TESTS =================


def test_event_crud_validation_and_ownership(client: TestClient):
    c1 = _register_customer(client, email="c1@example.com")
    c2 = _register_customer(client, email="c2@example.com")
    c1_headers = {"Authorization": f"Bearer {c1['access_token']}"}
    c2_headers = {"Authorization": f"Bearer {c2['access_token']}"}
    cats = _get_categories_map(client, c1["access_token"])

    future_date = (date.today() + timedelta(days=30)).isoformat()
    past_date = (date.today() - timedelta(days=1)).isoformat()

    # Validation failures: past date, empty categories, negative budget
    assert client.post(
        "/api/v1/events",
        headers=c1_headers,
        json={
            "event_name": "Bad Event",
            "event_date": past_date,
            "location": "Coimbatore Hall",
            "guest_count": 100,
            "total_budget": "100000",
            "required_categories": [{"category_id": cats["catering"]}],
        },
    ).status_code == 422

    assert client.post(
        "/api/v1/events",
        headers=c1_headers,
        json={
            "event_name": "No Cats",
            "event_date": future_date,
            "location": "Coimbatore Hall",
            "guest_count": 100,
            "total_budget": "100000",
            "required_categories": [],
        },
    ).status_code == 422

    # Valid event creation
    create_res = client.post(
        "/api/v1/events",
        headers=c1_headers,
        json={
            "event_name": "Annual Reception",
            "event_type": "Wedding",
            "event_date": future_date,
            "start_time": "10:00:00",
            "end_time": "18:00:00",
            "location": "Brookefields Convention Center",
            "city": "Coimbatore",
            "state": "Tamil Nadu",
            "guest_count": 200,
            "total_budget": "250000.00",
            "required_categories": [
                {"category_id": cats["catering"]},
                {"category_id": cats["photography"]},
            ],
        },
    )
    assert create_res.status_code == 201, create_res.text
    event_id = create_res.json()["id"]
    assert len(create_res.json()["requirements"]) == 2

    # Ownership isolation: Customer 2 cannot read, update, or delete Customer 1's event
    assert client.get(f"/api/v1/events/{event_id}", headers=c2_headers).status_code == 404
    assert client.patch(
        f"/api/v1/events/{event_id}", headers=c2_headers, json={"guest_count": 500}
    ).status_code == 404
    assert client.delete(f"/api/v1/events/{event_id}", headers=c2_headers).status_code == 404

    # Update event & replace required categories
    upd_res = client.patch(
        f"/api/v1/events/{event_id}",
        headers=c1_headers,
        json={"guest_count": 250, "total_budget": "300000.00"},
    )
    assert upd_res.status_code == 200
    assert upd_res.json()["guest_count"] == 250

    req_upd = client.put(
        f"/api/v1/events/{event_id}/requirements",
        headers=c1_headers,
        json={
            "required_categories": [
                {"category_id": cats["catering"]},
                {"category_id": cats["decoration"]},
                {"category_id": cats["photography"]},
            ]
        },
    )
    assert req_upd.status_code == 200
    assert len(req_upd.json()) == 3

    # Archived event cannot be deleted
    client.patch(f"/api/v1/events/{event_id}", headers=c1_headers, json={"status": "archived"})
    assert client.delete(f"/api/v1/events/{event_id}", headers=c1_headers).status_code == 409

    # Restore to planning and delete succeeds
    client.patch(f"/api/v1/events/{event_id}", headers=c1_headers, json={"status": "planning"})
    assert client.delete(f"/api/v1/events/{event_id}", headers=c1_headers).status_code == 204


# ================= PART 8 TESTS =================


def test_trust_engine_and_compatibility_engine(client: TestClient, db_session: Session):
    admin_token = _create_admin_token(client, db_session)
    admin_headers = {"Authorization": f"Bearer {admin_token}"}
    cust = _register_customer(client, email="intelcust@example.com")
    cust_headers = {"Authorization": f"Bearer {cust['access_token']}"}
    cats = _get_categories_map(client, admin_token)
    ev_date = date.today() + timedelta(days=25)

    # 1. Approved vendor WITH doc, image, service, availability -> clears 0.60
    v_strong = _setup_vendor(
        client,
        admin_headers,
        email="strong@example.com",
        business_name="Strong Caterers",
        category_name="Catering",
        category_id=cats["catering"],
        available_date=ev_date,
        service_price="45000",
    )
    # 2. Approved vendor with NO doc, NO image, NO availability -> must NOT auto-clear 0.60!
    v_bare = _setup_vendor(
        client,
        admin_headers,
        email="bare@example.com",
        business_name="Bare Approved Decor",
        category_name="Decoration",
        category_id=cats["decoration"],
        upload_doc=False,
        upload_image=False,
        available_date=None,
    )
    # 3. Unverified pending vendor -> well below 0.60
    v_pending = _setup_vendor(
        client,
        admin_headers,
        email="pending@example.com",
        business_name="Pending Photos",
        category_name="Photography",
        category_id=cats["photography"],
        approve=False,
        upload_doc=False,
        available_date=ev_date,
    )

    t_strong = client.get(
        f"/api/v1/intelligence/vendors/{v_strong['user']['vendor_profile']['id']}/trust",
        headers=admin_headers,
    )
    assert t_strong.status_code == 200
    assert float(t_strong.json()["composite_trust_score"]) >= 0.60
    assert t_strong.json()["meets_min_threshold"] is True
    assert t_strong.json()["calculation_details"]["blockchain_verified"] is False
    assert len(t_strong.json()["factors"]) == 6

    t_bare = client.get(
        f"/api/v1/intelligence/vendors/{v_bare['user']['vendor_profile']['id']}/trust",
        headers=admin_headers,
    ).json()
    assert float(t_bare["composite_trust_score"]) < 0.60
    assert t_bare["meets_min_threshold"] is False

    t_pending = client.get(
        f"/api/v1/intelligence/vendors/{v_pending['user']['vendor_profile']['id']}/trust",
        headers=admin_headers,
    ).json()
    assert float(t_pending["composite_trust_score"]) < 0.60

    # Vendors cannot view other vendor trust or trigger admin recalculate
    v_strong_headers = {"Authorization": f"Bearer {v_strong['access_token']}"}
    assert client.get(
        f"/api/v1/intelligence/vendors/{v_bare['user']['vendor_profile']['id']}/trust",
        headers=v_strong_headers,
    ).status_code == 403
    assert client.post(
        f"/api/v1/intelligence/vendors/{v_strong['user']['vendor_profile']['id']}/trust/recalculate",
        headers=v_strong_headers,
    ).status_code == 403
    assert client.get("/api/v1/vendors/trust-score", headers=v_strong_headers).status_code == 200

    # Weight validation guard
    with pytest.raises(ValueError):
        trust_engine.TrustWeights(0.5, 0.5, 0.5, 0.0, 0.0, 0.0).validate()

    # Compatibility: complementary pair in same city vs blocked vendor
    v_decor_ok = _setup_vendor(
        client,
        admin_headers,
        email="decor_ok@example.com",
        business_name="Coimbatore Decor Pros",
        category_name="Decoration",
        category_id=cats["decoration"],
        available_date=ev_date,
        city="Coimbatore",
    )
    v_photo_blocked = _setup_vendor(
        client,
        admin_headers,
        email="photo_blk@example.com",
        business_name="Blocked Photos",
        category_name="Photography",
        category_id=cats["photography"],
        available_date=ev_date,
        availability_status="unavailable",
        city="Mumbai",
        state="Maharashtra",
    )

    pair_ok = client.get(
        "/api/v1/intelligence/compatibility/pair",
        headers=cust_headers,
        params={
            "vendor_a_id": v_strong["user"]["vendor_profile"]["id"],
            "vendor_b_id": v_decor_ok["user"]["vendor_profile"]["id"],
            "event_date": ev_date.isoformat(),
            "event_city": "Coimbatore",
            "guest_count": 200,
        },
    ).json()
    assert pair_ok["is_compatible"] is True
    assert float(pair_ok["overall_compatibility_score"]) > 0.75

    bundle_bad = client.post(
        "/api/v1/intelligence/compatibility/bundle",
        headers=cust_headers,
        json={
            "vendor_ids": [
                v_strong["user"]["vendor_profile"]["id"],
                v_photo_blocked["user"]["vendor_profile"]["id"],
            ],
            "event_date": ev_date.isoformat(),
            "event_city": "Coimbatore",
            "event_state": "Tamil Nadu",
            "guest_count": 200,
        },
    ).json()
    assert len(bundle_bad["incompatible_pairs"]) == 1
    assert len(bundle_bad["conflicts"]) > 0


# ================= PART 9 TESTS =================


def test_genetic_algorithm_optimization_and_persistence(client: TestClient, db_session: Session):
    admin_token = _create_admin_token(client, db_session)
    admin_headers = {"Authorization": f"Bearer {admin_token}"}
    cust = _register_customer(client, email="gacust@example.com")
    cust_headers = {"Authorization": f"Bearer {cust['access_token']}"}
    cats = _get_categories_map(client, admin_token)
    ev_date = date.today() + timedelta(days=40)

    # Seed controlled pool across 3 categories (Catering, Decoration, Photography)
    _setup_vendor(
        client, admin_headers,
        email="cat_a@example.com", business_name="Lotus Catering",
        category_name="Catering", category_id=cats["catering"],
        available_date=ev_date, service_price="60000",
    )
    _setup_vendor(
        client, admin_headers,
        email="cat_b@example.com", business_name="Royal Feast",
        category_name="Catering", category_id=cats["catering"],
        available_date=ev_date, service_price="75000",
    )
    # Low-trust catering (approved but no doc/image/avail) -> must be filtered out pre-GA
    _setup_vendor(
        client, admin_headers,
        email="cat_low@example.com", business_name="LowTrust Cheap Catering",
        category_name="Catering", category_id=cats["catering"],
        upload_doc=False, upload_image=False, available_date=None, service_price="5000",
    )
    _setup_vendor(
        client, admin_headers,
        email="dec_a@example.com", business_name="Jasmine Decor",
        category_name="Decoration", category_id=cats["decoration"],
        available_date=ev_date, service_price="40000",
    )
    _setup_vendor(
        client, admin_headers,
        email="dec_b@example.com", business_name="Aura Designs",
        category_name="Decoration", category_id=cats["decoration"],
        available_date=ev_date, service_price="55000",
    )
    _setup_vendor(
        client, admin_headers,
        email="pho_a@example.com", business_name="FrameCraft Studios",
        category_name="Photography", category_id=cats["photography"],
        available_date=ev_date, service_price="35000",
    )
    # Unavailable photographer -> must be excluded
    _setup_vendor(
        client, admin_headers,
        email="pho_unavail@example.com", business_name="Booked Out Photos",
        category_name="Photography", category_id=cats["photography"],
        available_date=ev_date, availability_status="unavailable", service_price="10000",
    )

    # Create feasible event (budget 180,000)
    ev_res = client.post(
        "/api/v1/events",
        headers=cust_headers,
        json={
            "event_name": "Grand Anniversary",
            "event_date": ev_date.isoformat(),
            "location": "Coimbatore Convention Hall",
            "city": "Coimbatore",
            "state": "Tamil Nadu",
            "guest_count": 180,
            "total_budget": "180000.00",
            "required_categories": [
                {"category_id": cats["catering"]},
                {"category_id": cats["decoration"]},
                {"category_id": cats["photography"]},
            ],
        },
    )
    assert ev_res.status_code == 201
    event_id = ev_res.json()["id"]

    opt_res = client.post(
        f"/api/v1/events/{event_id}/optimize",
        headers=cust_headers,
        json={"population_size": 50, "generations": 100, "random_seed": 42},
    )
    assert opt_res.status_code == 200, opt_res.text
    run = opt_res.json()
    assert run["status"] == "completed"
    assert run["filtered_out_trust_count"] >= 1
    assert run["feasible_bundles_found"] >= 1
    assert len(run["convergence_history"]) >= 2

    top_bundle = run["bundles"][0]
    assert top_bundle["is_valid"] is True
    assert Decimal(top_bundle["total_cost"]) <= Decimal("180000.00")
    assert len(top_bundle["items"]) == 3
    vendor_names = {item["vendor_name"] for item in top_bundle["items"]}
    assert "LowTrust Cheap Catering" not in vendor_names
    assert "Booked Out Photos" not in vendor_names
    assert top_bundle["constraint_results"]["all_categories_covered"] is True
    assert top_bundle["constraint_results"]["within_budget"] is True
    assert top_bundle["constraint_results"]["meets_trust_threshold"] is True

    # Ranked descending by fitness score
    fitnesses = [float(b["fitness_score"]) for b in run["bundles"]]
    assert fitnesses == sorted(fitnesses, reverse=True)

    # Idempotency with same seed returns persisted run
    repeat_res = client.post(
        f"/api/v1/events/{event_id}/optimize",
        headers=cust_headers,
        json={"population_size": 50, "generations": 100, "random_seed": 42},
    )
    assert repeat_res.json()["id"] == run["id"]

    # Retrieve optimization history
    hist = client.get(f"/api/v1/events/{event_id}/optimization-runs", headers=cust_headers)
    assert hist.status_code == 200
    assert len(hist.json()) == 1

    # Impossible budget -> NO_FEASIBLE_BUNDLE with clear diagnostic message (zero invalid bundles)
    tight_ev = client.post(
        "/api/v1/events",
        headers=cust_headers,
        json={
            "event_name": "Impossible Budget Event",
            "event_date": ev_date.isoformat(),
            "location": "Coimbatore",
            "city": "Coimbatore",
            "guest_count": 100,
            "total_budget": "50000.00",
            "required_categories": [
                {"category_id": cats["catering"]},
                {"category_id": cats["decoration"]},
                {"category_id": cats["photography"]},
            ],
        },
    ).json()
    tight_opt = client.post(
        f"/api/v1/events/{tight_ev['id']}/optimize",
        headers=cust_headers,
        json={"population_size": 30, "generations": 40, "random_seed": 7},
    )
    assert tight_opt.status_code == 200
    assert tight_opt.json()["status"] == "no_feasible_bundle"
    assert tight_opt.json()["feasible_bundles_found"] == 0
    assert len(tight_opt.json()["bundles"]) == 0
    assert "budget" in tight_opt.json()["diagnostic_message"].lower()

    print(
        f"\n[GA SAMPLE RUN] time_ms={run['execution_time_ms']}, "
        f"feasible={run['feasible_bundles_found']}, "
        f"top_fitness={top_bundle['fitness_score']}, "
        f"cost={top_bundle['total_cost']}, "
        f"remaining={top_bundle['remaining_budget']}, "
        f"vendors={sorted(vendor_names)}"
    )
