import uuid
from datetime import datetime, timezone

from fastapi import HTTPException, status
from sqlalchemy import or_, select
from sqlalchemy.orm import Session, joinedload, selectinload

from app.models.customer_profile import CustomerProfile
from app.models.enums import (
    AccountStatus,
    DocumentReviewStatus,
    NotificationType,
    UserRole,
    VendorVerificationStatus,
)
from app.services import notification_service
from app.models.user import User
from app.models.vendor_media import VendorVerificationDocument
from app.models.vendor_profile import VendorProfile
from app.models.vendor_service import VendorPackage, VendorService
from app.schemas.admin import (
    AdminCustomerDetailOut,
    AdminCustomerSummaryOut,
    AdminProfileUpdateRequest,
    AdminVendorDetailOut,
    AdminVendorSummaryOut,
)
from app.schemas.common import PaginatedResponse
from app.schemas.user import UserOut, VendorProfileOut
from app.schemas.vendor import VendorAvailabilityOut, VendorCategoryOut
from app.services.serialization_helpers import (
    serialize_package,
    serialize_portfolio_image,
    serialize_service,
    serialize_verification_document,
    total_pages_for,
)
from app.services.storage_service import read_object_bytes
from app.services.trust_engine import calculate_and_persist_vendor_trust


def update_admin_profile(
    db: Session, current_admin: User, payload: AdminProfileUpdateRequest
) -> UserOut:
    if payload.full_name is not None:
        cleaned = payload.full_name.strip()
        if not cleaned:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail="full_name cannot be blank.",
            )
        current_admin.full_name = cleaned
    if payload.phone is not None:
        current_admin.phone = payload.phone.strip() or None
    db.commit()
    db.refresh(current_admin)
    return UserOut.model_validate(current_admin)


# --- Customer Management ---


def list_customers(
    db: Session,
    *,
    page: int = 1,
    page_size: int = 20,
    search: str | None = None,
    account_status: AccountStatus | None = None,
) -> PaginatedResponse[AdminCustomerSummaryOut]:
    stmt = (
        select(User)
        .outerjoin(CustomerProfile, CustomerProfile.user_id == User.id)
        .options(joinedload(User.customer_profile))
        .where(User.role == UserRole.CUSTOMER)
    )
    if search:
        term = f"%{search.strip()}%"
        stmt = stmt.where(
            or_(
                User.full_name.ilike(term),
                User.email.ilike(term),
                User.phone.ilike(term),
                CustomerProfile.city.ilike(term),
            )
        )
    if account_status is not None:
        stmt = stmt.where(User.account_status == account_status)

    stmt = stmt.order_by(User.created_at.desc())
    rows = db.execute(stmt).scalars().unique().all()
    total = len(rows)
    start = (page - 1) * page_size
    page_rows = rows[start : start + page_size]

    return PaginatedResponse[AdminCustomerSummaryOut](
        items=[AdminCustomerSummaryOut.model_validate(u) for u in page_rows],
        total=total,
        page=page,
        page_size=page_size,
        total_pages=total_pages_for(total, page_size),
    )


def get_customer_detail(db: Session, customer_user_id: uuid.UUID) -> AdminCustomerDetailOut:
    customer = db.execute(
        select(User)
        .options(joinedload(User.customer_profile))
        .where(User.id == customer_user_id, User.role == UserRole.CUSTOMER)
    ).scalar_one_or_none()
    if customer is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Customer account not found."
        )
    return AdminCustomerDetailOut.model_validate(customer)


def update_customer_account_status(
    db: Session,
    customer_user_id: uuid.UUID,
    new_status: AccountStatus,
) -> AdminCustomerDetailOut:
    customer = db.execute(
        select(User)
        .options(joinedload(User.customer_profile))
        .where(User.id == customer_user_id, User.role == UserRole.CUSTOMER)
    ).scalar_one_or_none()
    if customer is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Customer account not found."
        )
    customer.account_status = new_status
    db.commit()
    db.refresh(customer)
    return AdminCustomerDetailOut.model_validate(customer)


# --- Vendor Management & Verification ---


def _build_admin_vendor_summary(user: User) -> AdminVendorSummaryOut:
    vp = user.vendor_profile
    cat = (
        VendorCategoryOut(
            id=vp.category.id,
            name=vp.category.name,
            slug=vp.category.slug,
            description=vp.category.description,
            is_active=vp.category.is_active,
            vendor_count=0,
        )
        if vp.category
        else None
    )
    return AdminVendorSummaryOut(
        id=user.id,
        email=user.email,
        full_name=user.full_name,
        phone=user.phone,
        account_status=user.account_status,
        last_login_at=user.last_login_at,
        created_at=user.created_at,
        vendor_profile=VendorProfileOut.model_validate(vp),
        category=cat,
        documents_count=len(vp.verification_documents),
        services_count=len(vp.services),
        packages_count=len(vp.packages),
    )


def _get_vendor_user_or_404(db: Session, vendor_user_id: uuid.UUID) -> User:
    user = (
        db.execute(
            select(User)
            .options(
                joinedload(User.vendor_profile).joinedload(VendorProfile.category),
                joinedload(User.vendor_profile).selectinload(VendorProfile.verification_documents),
                joinedload(User.vendor_profile).selectinload(VendorProfile.portfolio_images),
                joinedload(User.vendor_profile)
                .selectinload(VendorProfile.services)
                .joinedload(VendorService.category),
                joinedload(User.vendor_profile)
                .selectinload(VendorProfile.packages)
                .joinedload(VendorPackage.category),
                joinedload(User.vendor_profile).selectinload(VendorProfile.availability_slots),
            )
            .where(User.id == vendor_user_id, User.role == UserRole.VENDOR)
        )
        .scalars()
        .unique()
        .one_or_none()
    )
    if user is None or user.vendor_profile is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Vendor not found.")
    return user


def list_vendors(
    db: Session,
    *,
    page: int = 1,
    page_size: int = 20,
    search: str | None = None,
    verification_status: VendorVerificationStatus | None = None,
    account_status: AccountStatus | None = None,
) -> PaginatedResponse[AdminVendorSummaryOut]:
    stmt = (
        select(User)
        .join(VendorProfile, VendorProfile.user_id == User.id)
        .options(
            joinedload(User.vendor_profile).joinedload(VendorProfile.category),
            joinedload(User.vendor_profile).selectinload(VendorProfile.verification_documents),
            joinedload(User.vendor_profile).selectinload(VendorProfile.services),
            joinedload(User.vendor_profile).selectinload(VendorProfile.packages),
        )
        .where(User.role == UserRole.VENDOR)
    )

    if search:
        term = f"%{search.strip()}%"
        stmt = stmt.where(
            or_(
                VendorProfile.business_name.ilike(term),
                User.full_name.ilike(term),
                User.email.ilike(term),
                VendorProfile.city.ilike(term),
                VendorProfile.primary_category.ilike(term),
            )
        )
    if verification_status is not None:
        stmt = stmt.where(VendorProfile.verification_status == verification_status)
    if account_status is not None:
        stmt = stmt.where(User.account_status == account_status)

    stmt = stmt.order_by(User.created_at.desc())
    rows = db.execute(stmt).scalars().unique().all()
    total = len(rows)
    start = (page - 1) * page_size
    page_rows = rows[start : start + page_size]

    return PaginatedResponse[AdminVendorSummaryOut](
        items=[_build_admin_vendor_summary(u) for u in page_rows],
        total=total,
        page=page,
        page_size=page_size,
        total_pages=total_pages_for(total, page_size),
    )


def get_vendor_detail(db: Session, vendor_user_id: uuid.UUID) -> AdminVendorDetailOut:
    user = _get_vendor_user_or_404(db, vendor_user_id)
    vp = user.vendor_profile
    summary = _build_admin_vendor_summary(user)
    return AdminVendorDetailOut(
        **summary.model_dump(),
        verification_status=vp.verification_status,
        portfolio_images=[
            serialize_portfolio_image(img)
            for img in sorted(vp.portfolio_images, key=lambda i: i.created_at, reverse=True)
        ],
        verification_documents=[
            serialize_verification_document(doc)
            for doc in sorted(vp.verification_documents, key=lambda d: d.created_at, reverse=True)
        ],
        services=[
            serialize_service(s)
            for s in sorted(vp.services, key=lambda item: item.created_at, reverse=True)
        ],
        packages=[
            serialize_package(p)
            for p in sorted(vp.packages, key=lambda item: item.created_at, reverse=True)
        ],
        availability_slots=[
            VendorAvailabilityOut.model_validate(slot)
            for slot in sorted(
                vp.availability_slots, key=lambda s: (s.available_date, s.start_time)
            )
        ],
    )


def approve_vendor(
    db: Session,
    current_admin: User,
    vendor_user_id: uuid.UUID,
    notes: str | None = None,
) -> AdminVendorDetailOut:
    user = _get_vendor_user_or_404(db, vendor_user_id)
    vp = user.vendor_profile
    vp.verification_status = VendorVerificationStatus.APPROVED
    vp.verification_notes = notes.strip() if notes else None

    now = datetime.now(timezone.utc)
    for doc in vp.verification_documents:
        if doc.review_status == DocumentReviewStatus.PENDING:
            doc.review_status = DocumentReviewStatus.APPROVED
            doc.reviewed_by = current_admin.id
            doc.reviewed_at = now

    notification_service.create_notification(
        db,
        user_id=user.id,
        notification_type=NotificationType.VERIFICATION,
        title="Vendor Application Approved",
        message=f"Congratulations! '{vp.business_name}' has been approved and is now visible to customers.",
        related_entity_type="vendor",
        related_entity_id=vp.id,
        link_path="/vendor/dashboard",
    )

    db.commit()
    calculate_and_persist_vendor_trust(db, vp.id)
    return get_vendor_detail(db, vendor_user_id)


def reject_vendor(
    db: Session,
    current_admin: User,
    vendor_user_id: uuid.UUID,
    reason: str,
) -> AdminVendorDetailOut:
    cleaned_reason = reason.strip()
    if len(cleaned_reason) < 5:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="A rejection reason of at least 5 characters is required.",
        )

    user = _get_vendor_user_or_404(db, vendor_user_id)
    vp = user.vendor_profile
    vp.verification_status = VendorVerificationStatus.REJECTED
    vp.verification_notes = cleaned_reason
    notification_service.create_notification(
        db,
        user_id=user.id,
        notification_type=NotificationType.VERIFICATION,
        title="Vendor Application Rejected",
        message=f"'{vp.business_name}' verification was rejected. Reason: {cleaned_reason}",
        related_entity_type="vendor",
        related_entity_id=vp.id,
        link_path="/vendor/verification",
    )
    db.commit()
    calculate_and_persist_vendor_trust(db, vp.id)
    return get_vendor_detail(db, vendor_user_id)


def review_vendor_document(
    db: Session,
    current_admin: User,
    vendor_user_id: uuid.UUID,
    document_id: uuid.UUID,
    review_status: DocumentReviewStatus,
    reviewer_notes: str | None = None,
) -> AdminVendorDetailOut:
    user = _get_vendor_user_or_404(db, vendor_user_id)
    vp = user.vendor_profile
    doc = db.execute(
        select(VendorVerificationDocument).where(
            VendorVerificationDocument.id == document_id,
            VendorVerificationDocument.vendor_id == vp.id,
        )
    ).scalar_one_or_none()
    if doc is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Verification document not found."
        )

    doc.review_status = review_status
    doc.reviewer_notes = reviewer_notes.strip() if reviewer_notes else None
    doc.reviewed_by = current_admin.id
    doc.reviewed_at = datetime.now(timezone.utc)
    if vp.verification_status == VendorVerificationStatus.PENDING:
        vp.verification_status = VendorVerificationStatus.UNDER_REVIEW
    db.commit()
    calculate_and_persist_vendor_trust(db, vp.id)
    return get_vendor_detail(db, vendor_user_id)


def read_vendor_document_for_admin(
    db: Session, vendor_user_id: uuid.UUID, document_id: uuid.UUID
) -> tuple[bytes, str, str]:
    user = _get_vendor_user_or_404(db, vendor_user_id)
    doc = db.execute(
        select(VendorVerificationDocument).where(
            VendorVerificationDocument.id == document_id,
            VendorVerificationDocument.vendor_id == user.vendor_profile.id,
        )
    ).scalar_one_or_none()
    if doc is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Verification document not found."
        )
    return read_object_bytes(doc.storage_bucket, doc.storage_path), doc.mime_type, doc.document_name


def update_vendor_account_status(
    db: Session,
    vendor_user_id: uuid.UUID,
    new_status: AccountStatus,
) -> AdminVendorDetailOut:
    user = _get_vendor_user_or_404(db, vendor_user_id)
    user.account_status = new_status
    db.commit()
    calculate_and_persist_vendor_trust(db, user.vendor_profile.id)
    return get_vendor_detail(db, vendor_user_id)
