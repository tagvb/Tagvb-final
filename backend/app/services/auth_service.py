from datetime import datetime, timezone

from fastapi import HTTPException, status
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, joinedload

from app.core.security import create_access_token, hash_password, verify_password
from app.models.customer_profile import CustomerProfile
from app.models.enums import AccountStatus, NotificationType, UserRole, VendorVerificationStatus
from app.models.user import User
from app.models.vendor_category import VendorCategory
from app.models.vendor_profile import VendorProfile
from app.schemas.auth import (
    AuthTokenResponse,
    CustomerRegisterRequest,
    LoginRequest,
    VendorRegisterRequest,
)
from app.schemas.user import ProfileUpdateRequest, UserOut
from app.services import notification_service


def _load_user_with_profiles(db: Session, user_id) -> User:
    stmt = (
        select(User)
        .options(joinedload(User.customer_profile), joinedload(User.vendor_profile))
        .where(User.id == user_id)
    )
    return db.execute(stmt).scalar_one()


def _ensure_email_available(db: Session, email: str) -> None:
    existing = db.execute(select(User.id).where(User.email == email)).scalar_one_or_none()
    if existing is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="An account with this email address already exists.",
        )


def _issue_auth_response(user: User) -> AuthTokenResponse:
    token = create_access_token(subject=str(user.id), role=user.role.value)
    return AuthTokenResponse(
        access_token=token,
        token_type="bearer",
        user=UserOut.model_validate(user),
    )


def register_customer(db: Session, payload: CustomerRegisterRequest) -> AuthTokenResponse:
    """Create a Customer user and associated CustomerProfile in one atomic transaction."""
    _ensure_email_available(db, payload.email)

    user = User(
        email=payload.email,
        password_hash=hash_password(payload.password),
        full_name=payload.full_name,
        phone=payload.phone,
        role=UserRole.CUSTOMER,
        account_status=AccountStatus.ACTIVE,
    )
    profile = CustomerProfile(
        user=user,
        city=payload.city.strip() if payload.city else None,
        state=payload.state.strip() if payload.state else None,
        country=payload.country.strip() if payload.country else None,
    )

    try:
        db.add(user)
        db.add(profile)
        db.flush()
        notification_service.create_notification(
            db,
            user_id=user.id,
            notification_type=NotificationType.REGISTRATION,
            title="Welcome to TAG-VB!",
            message="Your customer account is active. You can now explore verified vendors and plan events.",
            link_path="/customer/dashboard",
        )
        notification_service.notify_admins(
            db,
            notification_type=NotificationType.REGISTRATION,
            title="New Customer Registered",
            message=f"{user.full_name} ({user.email}) joined TAG-VB as a customer.",
            related_entity_type="user",
            related_entity_id=user.id,
            link_path="/admin/customers",
        )
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="An account with this email address already exists.",
        ) from exc

    hydrated_user = _load_user_with_profiles(db, user.id)
    return _issue_auth_response(hydrated_user)


def register_vendor(db: Session, payload: VendorRegisterRequest) -> AuthTokenResponse:
    """Create a Vendor user and pending VendorProfile in one atomic transaction."""
    _ensure_email_available(db, payload.email)

    matched_category = db.execute(
        select(VendorCategory).where(
            func.lower(VendorCategory.name) == payload.primary_category.strip().lower()
        )
    ).scalar_one_or_none()

    user = User(
        email=payload.email,
        password_hash=hash_password(payload.password),
        full_name=payload.full_name,
        phone=payload.phone,
        role=UserRole.VENDOR,
        account_status=AccountStatus.ACTIVE,
    )
    profile = VendorProfile(
        user=user,
        category_id=matched_category.id if matched_category else None,
        business_name=payload.business_name,
        primary_category=matched_category.name if matched_category else payload.primary_category,
        business_description=payload.business_description.strip()
        if payload.business_description
        else None,
        business_email=payload.business_email or payload.email,
        business_phone=payload.business_phone.strip() if payload.business_phone else payload.phone,
        address=payload.address.strip() if payload.address else None,
        city=payload.city.strip() if payload.city else None,
        state=payload.state.strip() if payload.state else None,
        country=payload.country.strip() if payload.country else None,
        years_experience=payload.years_experience,
        verification_status=VendorVerificationStatus.PENDING,
    )

    try:
        db.add(user)
        db.add(profile)
        db.flush()
        notification_service.create_notification(
            db,
            user_id=user.id,
            notification_type=NotificationType.REGISTRATION,
            title="Vendor Account Created",
            message="Your business account is active. Upload your verification documents to request admin approval.",
            link_path="/vendor/verification",
        )
        notification_service.notify_admins(
            db,
            notification_type=NotificationType.REGISTRATION,
            title="New Vendor Registered",
            message=f"{profile.business_name} ({user.email}) registered and is pending verification.",
            related_entity_type="vendor",
            related_entity_id=user.id,
            link_path=f"/admin/vendors/{user.id}",
        )
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="An account with this email address already exists.",
        ) from exc

    hydrated_user = _load_user_with_profiles(db, user.id)
    return _issue_auth_response(hydrated_user)


def authenticate_user(db: Session, payload: LoginRequest) -> AuthTokenResponse:
    """Authenticate credentials across Customer, Vendor, and Admin roles."""
    stmt = (
        select(User)
        .options(joinedload(User.customer_profile), joinedload(User.vendor_profile))
        .where(User.email == payload.email)
    )
    user = db.execute(stmt).scalar_one_or_none()

    if user is None or not verify_password(payload.password, user.password_hash):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password.",
            headers={"WWW-Authenticate": "Bearer"},
        )

    if user.account_status != AccountStatus.ACTIVE:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=f"Your account is currently {user.account_status.value}. Please contact support.",
        )

    user.last_login_at = datetime.now(timezone.utc)
    db.commit()
    db.refresh(user)
    hydrated_user = _load_user_with_profiles(db, user.id)
    return _issue_auth_response(hydrated_user)


def update_current_user_profile(
    db: Session, current_user: User, payload: ProfileUpdateRequest
) -> User:
    """Update basic account info and role-specific profile fields for the logged-in user."""
    if payload.full_name is not None:
        cleaned_name = payload.full_name.strip()
        if not cleaned_name:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail="full_name cannot be blank.",
            )
        current_user.full_name = cleaned_name

    if payload.phone is not None:
        current_user.phone = payload.phone.strip() or None

    if current_user.role == UserRole.CUSTOMER:
        if current_user.customer_profile is None:
            current_user.customer_profile = CustomerProfile(user_id=current_user.id)
            db.add(current_user.customer_profile)

        profile = current_user.customer_profile
        _apply_optional_text_fields(profile, payload, ("city", "state", "country", "address", "preferences_notes"))
        if payload.preferred_budget_min is not None:
            profile.preferred_budget_min = payload.preferred_budget_min
        if payload.preferred_budget_max is not None:
            profile.preferred_budget_max = payload.preferred_budget_max
        if (
            profile.preferred_budget_min is not None
            and profile.preferred_budget_max is not None
            and profile.preferred_budget_min > profile.preferred_budget_max
        ):
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail="preferred_budget_min cannot exceed preferred_budget_max.",
            )

    elif current_user.role == UserRole.VENDOR:
        if current_user.vendor_profile is None:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Vendor profile record is missing.",
            )

        profile = current_user.vendor_profile
        if payload.business_name is not None:
            cleaned_business_name = payload.business_name.strip()
            if not cleaned_business_name:
                raise HTTPException(
                    status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                    detail="business_name cannot be blank.",
                )
            profile.business_name = cleaned_business_name

        _apply_optional_text_fields(
            profile,
            payload,
            (
                "business_description",
                "primary_category",
                "business_phone",
                "city",
                "state",
                "country",
                "address",
            ),
        )
        if payload.business_email is not None:
            profile.business_email = str(payload.business_email).strip().lower()
        if payload.service_radius_km is not None:
            profile.service_radius_km = payload.service_radius_km
        if payload.years_experience is not None:
            profile.years_experience = payload.years_experience
        if payload.is_accepting_bookings is not None:
            profile.is_accepting_bookings = payload.is_accepting_bookings

    db.commit()
    return _load_user_with_profiles(db, current_user.id)


def _apply_optional_text_fields(target: object, payload: ProfileUpdateRequest, fields: tuple[str, ...]) -> None:
    for field_name in fields:
        value = getattr(payload, field_name)
        if value is not None:
            cleaned = value.strip()
            setattr(target, field_name, cleaned or None)
