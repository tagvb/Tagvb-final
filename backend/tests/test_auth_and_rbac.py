from datetime import timedelta

from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.security import create_access_token, hash_password
from app.models.enums import AccountStatus, UserRole
from app.models.user import User


def _register_customer(client: TestClient, email: str = "customer@example.com"):
    return client.post(
        "/api/v1/auth/register/customer",
        json={
            "full_name": "Aarav Sharma",
            "email": email,
            "phone": "+919876543210",
            "password": "Password123",
            "city": "Coimbatore",
            "state": "Tamil Nadu",
            "country": "India",
        },
    )


def _register_vendor(client: TestClient, email: str = "vendor@example.com"):
    return client.post(
        "/api/v1/auth/register/vendor",
        json={
            "full_name": "Priya Nair",
            "email": email,
            "phone": "+919812345678",
            "password": "Password123",
            "business_name": "Royal Spice Catering",
            "primary_category": "Catering",
            "business_description": "Full-service event catering.",
            "city": "Coimbatore",
            "years_experience": 5,
        },
    )


def _create_admin(db_session: Session, email: str = "admin@tagvb.com", password: str = "AdminPass123") -> User:
    admin = User(
        email=email,
        password_hash=hash_password(password),
        full_name="Platform Admin",
        phone="+910000000000",
        role=UserRole.ADMIN,
        account_status=AccountStatus.ACTIVE,
    )
    db_session.add(admin)
    db_session.commit()
    db_session.refresh(admin)
    return admin


def test_health_endpoint(client: TestClient):
    res = client.get("/api/v1/health")
    assert res.status_code == 200
    assert res.json() == {"status": "ok", "service": "tag-vb-api", "database": "connected"}


def test_customer_registration_and_profile_creation(client: TestClient, db_session: Session):
    res = _register_customer(client)
    assert res.status_code == 201
    data = res.json()
    assert data["token_type"] == "bearer"
    assert isinstance(data["access_token"], str) and len(data["access_token"]) > 20
    user = data["user"]
    assert user["email"] == "customer@example.com"
    assert user["role"] == "customer"
    assert user["account_status"] == "active"
    assert "password_hash" not in user
    assert user["customer_profile"]["city"] == "Coimbatore"
    assert user["vendor_profile"] is None

    db_user = db_session.execute(select(User).where(User.email == "customer@example.com")).scalar_one()
    assert db_user.password_hash != "Password123"
    assert db_user.customer_profile is not None


def test_vendor_registration_and_pending_verification(client: TestClient):
    res = _register_vendor(client)
    assert res.status_code == 201
    data = res.json()
    user = data["user"]
    assert user["role"] == "vendor"
    assert user["account_status"] == "active"
    assert user["vendor_profile"]["business_name"] == "Royal Spice Catering"
    assert user["vendor_profile"]["verification_status"] == "pending"
    assert user["customer_profile"] is None


def test_duplicate_email_registration_rejected_case_insensitive(client: TestClient):
    first = _register_customer(client, email="Repeat@Example.com")
    assert first.status_code == 201

    second_customer = _register_customer(client, email="repeat@example.com")
    assert second_customer.status_code == 409

    second_vendor = _register_vendor(client, email="REPEAT@example.com")
    assert second_vendor.status_code == 409


def test_weak_password_rejected(client: TestClient):
    res = client.post(
        "/api/v1/auth/register/customer",
        json={
            "full_name": "Test User",
            "email": "weak@example.com",
            "phone": "9876543210",
            "password": "onlyletters",
        },
    )
    assert res.status_code == 422


def test_login_valid_and_invalid_credentials(client: TestClient, db_session: Session):
    _register_customer(client)
    _create_admin(db_session)

    ok_res = client.post(
        "/api/v1/auth/login",
        json={"email": "CUSTOMER@example.com", "password": "Password123"},
    )
    assert ok_res.status_code == 200
    assert ok_res.json()["user"]["role"] == "customer"

    admin_res = client.post(
        "/api/v1/auth/login",
        json={"email": "admin@tagvb.com", "password": "AdminPass123"},
    )
    assert admin_res.status_code == 200
    assert admin_res.json()["user"]["role"] == "admin"

    bad_pw = client.post(
        "/api/v1/auth/login",
        json={"email": "customer@example.com", "password": "WrongPassword1"},
    )
    assert bad_pw.status_code == 401

    missing_user = client.post(
        "/api/v1/auth/login",
        json={"email": "nobody@example.com", "password": "Password123"},
    )
    assert missing_user.status_code == 401


def test_unauthenticated_and_invalid_token_rejected(client: TestClient):
    for path in (
        "/api/v1/auth/me",
        "/api/v1/customers/dashboard",
        "/api/v1/vendors/dashboard",
        "/api/v1/admin/dashboard",
        "/api/v1/admin/users",
    ):
        res = client.get(path)
        assert res.status_code == 401

    bad_token_res = client.get(
        "/api/v1/auth/me",
        headers={"Authorization": "Bearer not-a-valid-jwt"},
    )
    assert bad_token_res.status_code == 401

    expired_token = create_access_token(
        subject="00000000-0000-0000-0000-000000000001",
        role="customer",
        expires_delta=timedelta(minutes=-5),
    )
    expired_res = client.get(
        "/api/v1/auth/me",
        headers={"Authorization": f"Bearer {expired_token}"},
    )
    assert expired_res.status_code == 401


def test_role_based_access_control(client: TestClient, db_session: Session):
    customer_token = _register_customer(client).json()["access_token"]
    vendor_token = _register_vendor(client).json()["access_token"]
    _create_admin(db_session)
    admin_token = client.post(
        "/api/v1/auth/login",
        json={"email": "admin@tagvb.com", "password": "AdminPass123"},
    ).json()["access_token"]

    # Customer access
    assert client.get("/api/v1/customers/dashboard", headers={"Authorization": f"Bearer {customer_token}"}).status_code == 200
    assert client.get("/api/v1/vendors/dashboard", headers={"Authorization": f"Bearer {customer_token}"}).status_code == 403
    assert client.get("/api/v1/admin/dashboard", headers={"Authorization": f"Bearer {customer_token}"}).status_code == 403

    # Vendor access
    assert client.get("/api/v1/vendors/dashboard", headers={"Authorization": f"Bearer {vendor_token}"}).status_code == 200
    assert client.get("/api/v1/customers/dashboard", headers={"Authorization": f"Bearer {vendor_token}"}).status_code == 403
    assert client.get("/api/v1/admin/dashboard", headers={"Authorization": f"Bearer {vendor_token}"}).status_code == 403

    # Admin access
    admin_dash = client.get("/api/v1/admin/dashboard", headers={"Authorization": f"Bearer {admin_token}"})
    assert admin_dash.status_code == 200
    assert admin_dash.json()["stats"]["total_users"] == 3
    assert admin_dash.json()["stats"]["total_customers"] == 1
    assert admin_dash.json()["stats"]["total_vendors"] == 1
    assert admin_dash.json()["stats"]["pending_vendor_verifications"] == 1

    assert client.get("/api/v1/admin/users", headers={"Authorization": f"Bearer {admin_token}"}).status_code == 200
    assert client.get("/api/v1/customers/dashboard", headers={"Authorization": f"Bearer {admin_token}"}).status_code == 403
    assert client.get("/api/v1/vendors/dashboard", headers={"Authorization": f"Bearer {admin_token}"}).status_code == 403


def test_profile_retrieval_and_updates(client: TestClient):
    cust_token = _register_customer(client).json()["access_token"]
    headers = {"Authorization": f"Bearer {cust_token}"}

    me_res = client.get("/api/v1/auth/me", headers=headers)
    assert me_res.status_code == 200
    assert me_res.json()["full_name"] == "Aarav Sharma"

    patch_res = client.patch(
        "/api/v1/auth/me",
        headers=headers,
        json={
            "full_name": "Aarav K. Sharma",
            "city": "Chennai",
            "preferred_budget_min": "50000.00",
            "preferred_budget_max": "250000.00",
        },
    )
    assert patch_res.status_code == 200
    updated = patch_res.json()
    assert updated["full_name"] == "Aarav K. Sharma"
    assert updated["customer_profile"]["city"] == "Chennai"
    assert updated["customer_profile"]["preferred_budget_max"] == "250000.00"

    # Vendor profile update
    vend_token = _register_vendor(client).json()["access_token"]
    vend_patch = client.patch(
        "/api/v1/auth/me",
        headers={"Authorization": f"Bearer {vend_token}"},
        json={
            "business_name": "Royal Spice Events & Catering",
            "service_radius_km": 120,
            "is_accepting_bookings": False,
        },
    )
    assert vend_patch.status_code == 200
    vend_data = vend_patch.json()
    assert vend_data["vendor_profile"]["business_name"] == "Royal Spice Events & Catering"
    assert vend_data["vendor_profile"]["service_radius_km"] == 120
    assert vend_data["vendor_profile"]["is_accepting_bookings"] is False


def test_suspended_account_blocked(client: TestClient, db_session: Session):
    reg = _register_customer(client)
    token = reg.json()["access_token"]

    user = db_session.execute(select(User).where(User.email == "customer@example.com")).scalar_one()
    user.account_status = AccountStatus.SUSPENDED
    db_session.commit()

    login_res = client.post(
        "/api/v1/auth/login",
        json={"email": "customer@example.com", "password": "Password123"},
    )
    assert login_res.status_code == 403

    me_res = client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {token}"})
    assert me_res.status_code == 403


def test_seed_admin_idempotent(monkeypatch, db_session: Session):
    from sqlalchemy.orm import sessionmaker

    from app.scripts import seed_admin as seed_module

    session_factory = sessionmaker(
        autocommit=False, autoflush=False, bind=db_session.get_bind(), class_=Session
    )
    monkeypatch.setattr(seed_module, "get_session_factory", lambda: session_factory)

    created_first = seed_module.seed_admin(
        email="seedadmin@tagvb.com",
        password="AdminSeed123",
        full_name="Seeded Admin",
        phone="+910000000001",
    )
    created_second = seed_module.seed_admin(
        email="seedadmin@tagvb.com",
        password="AdminSeed123",
        full_name="Seeded Admin",
    )
    assert created_first is True
    assert created_second is False

    admin = db_session.execute(select(User).where(User.email == "seedadmin@tagvb.com")).scalar_one()
    assert admin.role == UserRole.ADMIN
    assert admin.account_status == AccountStatus.ACTIVE

