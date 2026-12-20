import re
import uuid

from fastapi import APIRouter, Depends, Query, Response
from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from app.core.dependencies import require_admin
from app.db.session import get_db
from app.models.enums import AccountStatus, UserRole, VendorVerificationStatus
from app.models.user import User
from app.schemas.admin import (
    AdminAccountStatusUpdateRequest,
    AdminCustomerDetailOut,
    AdminCustomerSummaryOut,
    AdminDocumentReviewRequest,
    AdminProfileUpdateRequest,
    AdminVendorApproveRequest,
    AdminVendorDetailOut,
    AdminVendorRejectRequest,
    AdminVendorSummaryOut,
)
from app.schemas.common import PaginatedResponse
from app.schemas.dashboard import AdminDashboardResponse
from app.schemas.intelligence import VendorTrustScoreOut
from app.schemas.user import UserOut
from app.services import admin_service, trust_engine
from app.services.dashboard_service import get_admin_platform_stats

router = APIRouter()


@router.get("/dashboard", response_model=AdminDashboardResponse)
def get_admin_dashboard(
    current_user: User = Depends(require_admin),
    db: Session = Depends(get_db),
) -> AdminDashboardResponse:
    """Admin-only protected dashboard endpoint with live database statistics."""
    stats = get_admin_platform_stats(db)
    return AdminDashboardResponse(
        message="Welcome to the TAG-VB Admin Control Center.",
        user=UserOut.model_validate(current_user),
        stats=stats,
    )


@router.get("/profile", response_model=UserOut)
def get_admin_profile(current_user: User = Depends(require_admin)) -> UserOut:
    return UserOut.model_validate(current_user)


@router.patch("/profile", response_model=UserOut)
def update_admin_profile(
    payload: AdminProfileUpdateRequest,
    current_user: User = Depends(require_admin),
    db: Session = Depends(get_db),
) -> UserOut:
    return admin_service.update_admin_profile(db, current_user, payload)


@router.get("/users", response_model=list[UserOut])
def list_users(
    role: UserRole | None = Query(default=None, description="Optional role filter"),
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    _: User = Depends(require_admin),
    db: Session = Depends(get_db),
) -> list[UserOut]:
    """Admin-only endpoint to inspect registered accounts."""
    stmt = (
        select(User)
        .options(joinedload(User.customer_profile), joinedload(User.vendor_profile))
        .order_by(User.created_at.desc())
        .limit(limit)
        .offset(offset)
    )
    if role is not None:
        stmt = stmt.where(User.role == role)

    users = db.execute(stmt).scalars().unique().all()
    return [UserOut.model_validate(user) for user in users]


# --- Customer Management ---


@router.get("/customers", response_model=PaginatedResponse[AdminCustomerSummaryOut])
def list_customers(
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    search: str | None = Query(default=None, max_length=150),
    account_status: AccountStatus | None = Query(default=None),
    _: User = Depends(require_admin),
    db: Session = Depends(get_db),
) -> PaginatedResponse[AdminCustomerSummaryOut]:
    return admin_service.list_customers(
        db, page=page, page_size=page_size, search=search, account_status=account_status
    )


@router.get("/customers/{customer_user_id}", response_model=AdminCustomerDetailOut)
def get_customer_detail(
    customer_user_id: uuid.UUID,
    _: User = Depends(require_admin),
    db: Session = Depends(get_db),
) -> AdminCustomerDetailOut:
    return admin_service.get_customer_detail(db, customer_user_id)


@router.patch("/customers/{customer_user_id}/status", response_model=AdminCustomerDetailOut)
def update_customer_status(
    customer_user_id: uuid.UUID,
    payload: AdminAccountStatusUpdateRequest,
    _: User = Depends(require_admin),
    db: Session = Depends(get_db),
) -> AdminCustomerDetailOut:
    return admin_service.update_customer_account_status(
        db, customer_user_id, payload.account_status
    )


# --- Vendor Management & Verification ---


@router.get("/vendors", response_model=PaginatedResponse[AdminVendorSummaryOut])
def list_vendors(
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    search: str | None = Query(default=None, max_length=150),
    verification_status: VendorVerificationStatus | None = Query(default=None),
    account_status: AccountStatus | None = Query(default=None),
    _: User = Depends(require_admin),
    db: Session = Depends(get_db),
) -> PaginatedResponse[AdminVendorSummaryOut]:
    return admin_service.list_vendors(
        db,
        page=page,
        page_size=page_size,
        search=search,
        verification_status=verification_status,
        account_status=account_status,
    )


@router.get("/vendors/{vendor_user_id}", response_model=AdminVendorDetailOut)
def get_vendor_detail(
    vendor_user_id: uuid.UUID,
    _: User = Depends(require_admin),
    db: Session = Depends(get_db),
) -> AdminVendorDetailOut:
    return admin_service.get_vendor_detail(db, vendor_user_id)


@router.post("/vendors/{vendor_user_id}/approve", response_model=AdminVendorDetailOut)
def approve_vendor(
    vendor_user_id: uuid.UUID,
    payload: AdminVendorApproveRequest | None = None,
    current_user: User = Depends(require_admin),
    db: Session = Depends(get_db),
) -> AdminVendorDetailOut:
    return admin_service.approve_vendor(
        db,
        current_user,
        vendor_user_id,
        notes=payload.verification_notes if payload else None,
    )


@router.post("/vendors/{vendor_user_id}/reject", response_model=AdminVendorDetailOut)
def reject_vendor(
    vendor_user_id: uuid.UUID,
    payload: AdminVendorRejectRequest,
    current_user: User = Depends(require_admin),
    db: Session = Depends(get_db),
) -> AdminVendorDetailOut:
    return admin_service.reject_vendor(db, current_user, vendor_user_id, reason=payload.reason)


@router.patch("/vendors/{vendor_user_id}/status", response_model=AdminVendorDetailOut)
def update_vendor_status(
    vendor_user_id: uuid.UUID,
    payload: AdminAccountStatusUpdateRequest,
    _: User = Depends(require_admin),
    db: Session = Depends(get_db),
) -> AdminVendorDetailOut:
    return admin_service.update_vendor_account_status(
        db, vendor_user_id, payload.account_status
    )


@router.patch(
    "/vendors/{vendor_user_id}/documents/{document_id}",
    response_model=AdminVendorDetailOut,
)
def review_vendor_document(
    vendor_user_id: uuid.UUID,
    document_id: uuid.UUID,
    payload: AdminDocumentReviewRequest,
    current_user: User = Depends(require_admin),
    db: Session = Depends(get_db),
) -> AdminVendorDetailOut:
    return admin_service.review_vendor_document(
        db,
        current_user,
        vendor_user_id,
        document_id,
        review_status=payload.review_status,
        reviewer_notes=payload.reviewer_notes,
    )


@router.get("/vendors/{vendor_user_id}/documents/{document_id}/download")
def download_vendor_document_for_admin(
    vendor_user_id: uuid.UUID,
    document_id: uuid.UUID,
    _: User = Depends(require_admin),
    db: Session = Depends(get_db),
) -> Response:
    content, mime_type, doc_name = admin_service.read_vendor_document_for_admin(
        db, vendor_user_id, document_id
    )
    safe_filename = re.sub(r'["\\\r\n;/]+', "_", doc_name or "document")
    return Response(
        content=content,
        media_type=mime_type,
        headers={
            "Content-Disposition": f'inline; filename="{safe_filename}"',
            "X-Content-Type-Options": "nosniff",
        },
    )


# --- Part 8: Admin Trust Score Monitoring ---


@router.get("/trust-scores", response_model=list[VendorTrustScoreOut])
def list_vendor_trust_scores(
    _: User = Depends(require_admin),
    db: Session = Depends(get_db),
) -> list[VendorTrustScoreOut]:
    """List calculated trust scores & component breakdowns for all vendors."""
    return trust_engine.recalculate_all_vendors_trust(db)


@router.post("/trust-scores/recalculate", response_model=list[VendorTrustScoreOut])
def recalculate_all_trust_scores(
    _: User = Depends(require_admin),
    db: Session = Depends(get_db),
) -> list[VendorTrustScoreOut]:
    """Recalculate and persist trust scores for all vendors."""
    return trust_engine.recalculate_all_vendors_trust(db)
