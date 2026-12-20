import uuid

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from app.core.dependencies import get_current_user, require_admin, require_customer
from app.db.session import get_db
from app.models.enums import (
    AccountStatus,
    ReviewModerationStatus,
    UserRole,
    VendorVerificationStatus,
)
from app.models.user import User
from app.models.vendor_profile import VendorProfile
from app.schemas.review import (
    ReviewCreateRequest,
    ReviewModerationUpdateRequest,
    ReviewOut,
    VendorReviewsSummaryOut,
)
from app.services import review_service

router = APIRouter()


@router.post("", response_model=ReviewOut, status_code=status.HTTP_201_CREATED)
def submit_review(
    payload: ReviewCreateRequest,
    current_user: User = Depends(require_customer),
    db: Session = Depends(get_db),
) -> ReviewOut:
    """Submit a 1–5 star review for a completed booking item (prevents duplicates)."""
    return review_service.create_review(db, current_user, payload)


@router.get("/vendor/{vendor_id}", response_model=VendorReviewsSummaryOut)
def get_vendor_reviews(
    vendor_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> VendorReviewsSummaryOut:
    """List vendor reviews and average rating (admins/owner can also see non-published items)."""
    if current_user.role == UserRole.CUSTOMER:
        vendor = db.execute(
            select(VendorProfile)
            .options(joinedload(VendorProfile.user))
            .where(VendorProfile.id == vendor_id)
        ).scalar_one_or_none()
        if (
            vendor is None
            or vendor.verification_status != VendorVerificationStatus.APPROVED
            or vendor.user is None
            or vendor.user.account_status != AccountStatus.ACTIVE
        ):
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Approved vendor not found.",
            )

    include_non_pub = current_user.role == UserRole.ADMIN or (
        current_user.role == UserRole.VENDOR
        and current_user.vendor_profile is not None
        and current_user.vendor_profile.id == vendor_id
    )
    return review_service.get_vendor_reviews_summary(
        db, vendor_id, include_non_published=include_non_pub
    )


@router.get("/admin/all", response_model=list[ReviewOut])
def list_all_reviews_admin(
    moderation_status: ReviewModerationStatus | None = Query(default=None, alias="status"),
    _: User = Depends(require_admin),
    db: Session = Depends(get_db),
) -> list[ReviewOut]:
    """Admin-only list of all customer reviews with moderation history."""
    return review_service.list_reviews_admin(db, status_filter=moderation_status)


@router.patch("/admin/{review_id}/moderate", response_model=ReviewOut)
def moderate_review(
    review_id: uuid.UUID,
    payload: ReviewModerationUpdateRequest,
    current_user: User = Depends(require_admin),
    db: Session = Depends(get_db),
) -> ReviewOut:
    """Admin-only moderation of a review (preserves audit trail and updates vendor trust score)."""
    return review_service.moderate_review(db, current_user, review_id, payload)
