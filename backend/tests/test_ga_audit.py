"""Comprehensive Genetic Algorithm Audit & Performance Benchmark Tests (Read-Only Audit)."""

from datetime import date, time, timedelta
from decimal import Decimal

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.core.security import hash_password
from app.models.enums import AccountStatus, UserRole
from app.models.user import User
from app.services import ga_optimizer, storage_service

VALID_PNG_BYTES = b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR\x00\x00\x00\x01\x00\x00\x00\x01\x08\x02\x00\x00\x00\x90wS\xde"
VALID_PDF_BYTES = b"%PDF-1.4\n1 0 obj\n<<>>\nendobj\ntrailer\n<<>>\n%%EOF"


@pytest.fixture(autouse=True)
def isolated_local_storage(tmp_path, monkeypatch):
    monkeypatch.setattr(storage_service, "LOCAL_STORAGE_ROOT", tmp_path / "storage_local")


def _create_admin_token(client: TestClient, db_session: Session) -> str:
    admin = User(
        email="auditadmin@tagvb.com",
        password_hash=hash_password("AdminPass123"),
        full_name="Audit Admin",
        phone="+910000000000",
        role=UserRole.ADMIN,
        account_status=AccountStatus.ACTIVE,
    )
    db_session.add(admin)
    db_session.commit()
    res = client.post(
        "/api/v1/auth/login",
        json={"email": "auditadmin@tagvb.com", "password": "AdminPass123"},
    )
    assert res.status_code == 200
    return res.json()["access_token"]


def _register_customer_headers(client: TestClient, email: str) -> dict[str, str]:
    res = client.post(
        "/api/v1/auth/register/customer",
        json={
            "full_name": "Audit Customer",
            "email": email,
            "phone": "+919876543210",
            "password": "Password123",
            "city": "Coimbatore",
            "state": "Tamil Nadu",
        },
    )
    assert res.status_code == 201
    return {"Authorization": f"Bearer {res.json()['access_token']}"}


def _get_categories(client: TestClient, token: str) -> dict[str, str]:
    res = client.get("/api/v1/categories", headers={"Authorization": f"Bearer {token}"})
    assert res.status_code == 200
    return {c["slug"]: c["id"] for c in res.json()}


def _create_vendor(
    client: TestClient,
    admin_headers: dict[str, str],
    *,
    email: str,
    business_name: str,
    cat_name: str,
    cat_id: str,
    price: str,
    ev_date: date | None = None,
    avail_status: str = "available",
    min_cap: int = 10,
    max_cap: int = 500,
    city: str = "Coimbatore",
    approve: bool = True,
    with_doc: bool = True,
    with_img: bool = True,
    extra_cat_id: str | None = None,
    extra_price: str | None = None,
) -> dict:
    reg = client.post(
        "/api/v1/auth/register/vendor",
        json={
            "full_name": f"{business_name} Owner",
            "email": email,
            "phone": "+919811110000",
            "password": "Password123",
            "business_name": business_name,
            "primary_category": cat_name,
            "business_description": "Verified event service provider for audit testing.",
            "city": city,
            "state": "Tamil Nadu",
            "country": "India",
            "years_experience": 5,
        },
    )
    assert reg.status_code == 201, reg.text
    data = reg.json()
    vh = {"Authorization": f"Bearer {data['access_token']}"}

    client.patch(
        "/api/v1/vendors/profile",
        headers=vh,
        json={"category_id": cat_id, "service_radius_km": 100},
    )
    if with_img:
        assert client.post(
            "/api/v1/vendors/portfolio",
            headers=vh,
            files={"file": ("img.png", VALID_PNG_BYTES, "image/png")},
            data={"title": "Cover", "is_cover": "true"},
        ).status_code == 201
    if with_doc:
        assert client.post(
            "/api/v1/vendors/verification/documents",
            headers=vh,
            files={"file": ("doc.pdf", VALID_PDF_BYTES, "application/pdf")},
            data={"document_type": "business_license", "document_name": "License"},
        ).status_code == 201

    assert client.post(
        "/api/v1/vendors/services",
        headers=vh,
        json={
            "category_id": cat_id,
            "title": f"{business_name} Service",
            "price": price,
            "pricing_unit": "per_event",
            "min_capacity": min_cap,
            "max_capacity": max_cap,
        },
    ).status_code == 201

    if extra_cat_id and extra_price:
        assert client.post(
            "/api/v1/vendors/services",
            headers=vh,
            json={
                "category_id": extra_cat_id,
                "title": f"{business_name} Extra Service",
                "price": extra_price,
                "pricing_unit": "per_event",
                "min_capacity": min_cap,
                "max_capacity": max_cap,
            },
        ).status_code == 201

    if ev_date is not None:
        assert client.post(
            "/api/v1/vendors/availability",
            headers=vh,
            json={"available_date": ev_date.isoformat(), "status": avail_status},
        ).status_code == 201

    if approve:
        assert client.post(
            f"/api/v1/admin/vendors/{data['user']['id']}/approve",
            headers=admin_headers,
            json={"verification_notes": "Approved"},
        ).status_code == 200

    return {**data, "headers": vh}


def test_ga_edge_cases_and_seed_reproducibility(client: TestClient, db_session: Session):
    admin_token = _create_admin_token(client, db_session)
    admin_headers = {"Authorization": f"Bearer {admin_token}"}
    cust_headers = _register_customer_headers(client, "edge@example.com")
    cats = _get_categories(client, admin_token)
    ev_date = date.today() + timedelta(days=45)

    # 1. Missing category (no vendors in 'venue')
    _create_vendor(
        client, admin_headers,
        email="c1@example.com", business_name="Cat One",
        cat_name="Catering", cat_id=cats["catering"], price="40000", ev_date=ev_date,
    )
    ev_missing = client.post(
        "/api/v1/events",
        headers=cust_headers,
        json={
            "event_name": "Missing Venue",
            "event_date": ev_date.isoformat(),
            "location": "Coimbatore",
            "city": "Coimbatore",
            "guest_count": 100,
            "total_budget": "200000",
            "required_categories": [
                {"category_id": cats["catering"]},
                {"category_id": cats["venue"]},
            ],
        },
    ).json()
    res_missing = client.post(
        f"/api/v1/events/{ev_missing['id']}/optimize",
        headers=cust_headers,
        json={"random_seed": 99},
    ).json()
    assert res_missing["status"] == "no_feasible_bundle"
    assert "Venue" in res_missing["diagnostic_message"]

    # 2. Capacity exclusion (max_capacity=50 vs guest_count=200)
    _create_vendor(
        client, admin_headers,
        email="small_ven@example.com", business_name="Tiny Venue",
        cat_name="Venue", cat_id=cats["venue"], price="30000", ev_date=ev_date, max_cap=50,
    )
    ev_cap = client.post(
        "/api/v1/events",
        headers=cust_headers,
        json={
            "event_name": "Too Many Guests",
            "event_date": ev_date.isoformat(),
            "location": "Coimbatore",
            "city": "Coimbatore",
            "guest_count": 200,
            "total_budget": "200000",
            "required_categories": [
                {"category_id": cats["catering"]},
                {"category_id": cats["venue"]},
            ],
        },
    ).json()
    res_cap = client.post(
        f"/api/v1/events/{ev_cap['id']}/optimize",
        headers=cust_headers,
        json={"random_seed": 99},
    ).json()
    assert res_cap["status"] == "no_feasible_bundle"

    # 3. Duplicate vendor across 2 categories: single vendor covers both -> rejected by unique_vendors
    _create_vendor(
        client, admin_headers,
        email="multi@example.com", business_name="AllInOne Vendor",
        cat_name="Decoration", cat_id=cats["decoration"], price="20000", ev_date=ev_date,
        extra_cat_id=cats["photography"], extra_price="20000",
    )
    ev_dup = client.post(
        "/api/v1/events",
        headers=cust_headers,
        json={
            "event_name": "Duplicate Vendor Test",
            "event_date": ev_date.isoformat(),
            "location": "Coimbatore",
            "city": "Coimbatore",
            "guest_count": 100,
            "total_budget": "200000",
            "required_categories": [
                {"category_id": cats["decoration"]},
                {"category_id": cats["photography"]},
            ],
        },
    ).json()
    res_dup = client.post(
        f"/api/v1/events/{ev_dup['id']}/optimize",
        headers=cust_headers,
        json={"random_seed": 99},
    ).json()
    assert res_dup["status"] == "no_feasible_bundle"
    assert res_dup["feasible_bundles_found"] == 0

    # 4. Fixed random seed reproducibility with force_rerun=True
    _create_vendor(
        client, admin_headers,
        email="p1@example.com", business_name="Photo Alpha",
        cat_name="Photography", cat_id=cats["photography"], price="25000", ev_date=ev_date,
    )
    _create_vendor(
        client, admin_headers,
        email="d1@example.com", business_name="Decor Beta",
        cat_name="Decoration", cat_id=cats["decoration"], price="22000", ev_date=ev_date,
    )
    run_a = client.post(
        f"/api/v1/events/{ev_dup['id']}/optimize",
        headers=cust_headers,
        json={"population_size": 50, "generations": 100, "random_seed": 12345, "force_rerun": True},
    ).json()
    run_b = client.post(
        f"/api/v1/events/{ev_dup['id']}/optimize",
        headers=cust_headers,
        json={"population_size": 50, "generations": 100, "random_seed": 12345, "force_rerun": True},
    ).json()
    assert run_a["id"] != run_b["id"]
    assert run_a["status"] == "completed"
    assert [b["fitness_score"] for b in run_a["bundles"]] == [
        b["fitness_score"] for b in run_b["bundles"]
    ]
    assert run_a["convergence_history"] == run_b["convergence_history"]


def test_ga_realistic_pool_performance_and_convergence(client: TestClient, db_session: Session):
    """Benchmark GA with 24 vendors across 4 categories (6 per category) + multiple runs."""
    admin_token = _create_admin_token(client, db_session)
    admin_headers = {"Authorization": f"Bearer {admin_token}"}
    cust_headers = _register_customer_headers(client, "bench@example.com")
    cats = _get_categories(client, admin_token)
    ev_date = date.today() + timedelta(days=60)

    cat_specs = [
        ("Catering", cats["catering"], 40000),
        ("Decoration", cats["decoration"], 30000),
        ("Photography", cats["photography"], 25000),
        ("Venue", cats["venue"], 50000),
    ]
    for cat_name, cat_id, base_price in cat_specs:
        for idx in range(6):
            _create_vendor(
                client,
                admin_headers,
                email=f"bench_{cat_name.lower()}_{idx}@example.com",
                business_name=f"{cat_name} Pro {idx + 1}",
                cat_name=cat_name,
                cat_id=cat_id,
                price=str(base_price + idx * 7500),
                ev_date=ev_date,
                city="Coimbatore" if idx % 2 == 0 else "Chennai",
            )

    ev = client.post(
        "/api/v1/events",
        headers=cust_headers,
        json={
            "event_name": "Benchmark Gala 24 Vendors",
            "event_date": ev_date.isoformat(),
            "location": "Coimbatore Trade Center",
            "city": "Coimbatore",
            "state": "Tamil Nadu",
            "guest_count": 200,
            "total_budget": "190000.00",
            "required_categories": [{"category_id": cid} for _, cid, _ in cat_specs],
        },
    ).json()

    run1 = client.post(
        f"/api/v1/events/{ev['id']}/optimize",
        headers=cust_headers,
        json={"population_size": 50, "generations": 100, "random_seed": 42, "force_rerun": True},
    ).json()
    run2 = client.post(
        f"/api/v1/events/{ev['id']}/optimize",
        headers=cust_headers,
        json={"population_size": 50, "generations": 100, "random_seed": 77, "force_rerun": True},
    ).json()

    assert run1["status"] == "completed"
    assert run1["eligible_vendors_count"] == 24
    assert run1["feasible_bundles_found"] == 5
    assert run2["status"] == "completed"
    assert run2["feasible_bundles_found"] == 5

    # Verify convergence non-decreasing best fitness
    hist = run1["convergence_history"]
    assert hist[-1]["best_fitness"] >= hist[0]["best_fitness"]

    print(
        f"\n[GA BENCHMARK 24 VENDORS x 4 CATS]\n"
        f"  Run 1 (seed=42): time_ms={run1['execution_time_ms']}, "
        f"top_fitness={run1['bundles'][0]['fitness_score']}, "
        f"cost={run1['bundles'][0]['total_cost']}, "
        f"gen1_best={hist[0]['best_fitness']} -> gen100_best={hist[-1]['best_fitness']}\n"
        f"  Run 2 (seed=77): time_ms={run2['execution_time_ms']}, "
        f"top_fitness={run2['bundles'][0]['fitness_score']}, "
        f"cost={run2['bundles'][0]['total_cost']}"
    )


def test_ga_optimizations_cache_consistency_and_early_stopping(
    client: TestClient, db_session: Session
):
    """Verify fitness cache matches uncached GA identically, instruments metrics, and enforces constraints."""
    admin_token = _create_admin_token(client, db_session)
    admin_headers = {"Authorization": f"Bearer {admin_token}"}
    cust_headers = _register_customer_headers(client, "opt_bench@example.com")
    cats = _get_categories(client, admin_token)
    ev_date = date.today() + timedelta(days=60)

    cat_specs = [
        ("Catering", cats["catering"], 40000),
        ("Decoration", cats["decoration"], 30000),
        ("Photography", cats["photography"], 25000),
        ("Venue", cats["venue"], 50000),
    ]
    for cat_name, cat_id, base_price in cat_specs:
        for idx in range(5):
            _create_vendor(
                client,
                admin_headers,
                email=f"opt_{cat_name.lower()}_{idx}@example.com",
                business_name=f"{cat_name} Opt {idx + 1}",
                cat_name=cat_name,
                cat_id=cat_id,
                price=str(base_price + idx * 6000),
                ev_date=ev_date,
                city="Coimbatore",
            )

    ev = client.post(
        "/api/v1/events",
        headers=cust_headers,
        json={
            "event_name": "GA Optimization Mode Comparison",
            "event_date": ev_date.isoformat(),
            "location": "Coimbatore",
            "city": "Coimbatore",
            "state": "Tamil Nadu",
            "guest_count": 150,
            "total_budget": "200000.00",
            "required_categories": [{"category_id": cid} for _, cid, _ in cat_specs],
        },
    ).json()

    # 1. Baseline mode (no fitness cache, no early stopping, fresh trust calc)
    baseline = client.post(
        f"/api/v1/events/{ev['id']}/optimize",
        headers=cust_headers,
        json={
            "population_size": 50,
            "generations": 100,
            "random_seed": 42,
            "force_rerun": True,
            "use_optimizations": False,
            "early_stopping": False,
        },
    ).json()

    # 2. Cached mode (fitness cache + preloaded trust, no early stopping)
    cached = client.post(
        f"/api/v1/events/{ev['id']}/optimize",
        headers=cust_headers,
        json={
            "population_size": 50,
            "generations": 100,
            "random_seed": 42,
            "force_rerun": True,
            "use_optimizations": True,
            "early_stopping": False,
        },
    ).json()

    assert baseline["status"] == "completed"
    assert cached["status"] == "completed"
    assert [b["fitness_score"] for b in baseline["bundles"]] == [
        b["fitness_score"] for b in cached["bundles"]
    ]
    assert [b["total_cost"] for b in baseline["bundles"]] == [
        b["total_cost"] for b in cached["bundles"]
    ]
    assert baseline["convergence_history"] == cached["convergence_history"]

    base_pm = baseline["performance_metrics"]
    cached_pm = cached["performance_metrics"]
    assert base_pm["fitness_cache_enabled"] is False
    assert base_pm["cache_hits"] == 0
    assert base_pm["generations_completed"] == 100
    assert cached_pm["fitness_cache_enabled"] is True
    assert cached_pm["cache_hits"] > 0
    assert (
        cached_pm["total_fitness_requests"]
        == cached_pm["actual_fitness_computations"] + cached_pm["cache_hits"]
    )

    # 3. Fast mode with early stopping (force_rerun=False should NOT collide with cached/baseline fingerprint)
    fast = client.post(
        f"/api/v1/events/{ev['id']}/optimize",
        headers=cust_headers,
        json={
            "population_size": 50,
            "generations": 100,
            "random_seed": 42,
            "force_rerun": False,
            "use_optimizations": True,
            "early_stopping": True,
            "early_stop_min_gen": 30,
            "early_stop_patience": 20,
        },
    ).json()

    assert fast["id"] != cached["id"]
    assert fast["id"] != baseline["id"]
    assert fast["status"] == "completed"
    fast_pm = fast["performance_metrics"]
    assert fast_pm["early_stopping_enabled"] is True
    assert fast_pm["generations_completed"] <= 100
    if fast_pm["early_stopped"]:
        assert fast_pm["generations_completed"] < 100

    # Verify hard constraints on all returned bundles
    for bundle in fast["bundles"]:
        assert bundle["is_valid"] is True
        assert Decimal(str(bundle["total_cost"])) <= Decimal("200000.00")
        assert float(bundle["trust_score"]) >= 0.60
        vendor_ids = [item["vendor_id"] for item in bundle["items"]]
        assert len(vendor_ids) == len(set(vendor_ids))

