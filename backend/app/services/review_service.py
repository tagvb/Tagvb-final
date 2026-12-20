import uuid
from datetime import datetime, timezone
from decimal import Decimal

from fastapi import HTTPException, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session, joinedload, selectinload

from app.models.booking import Booking, BookingItem
from app.models.customer_profile import CustomerProfile
from app.models.enums import BookingItemStatus, NotificationType, ReviewModerationStatus
from app.models.review import Review, ReviewModerationLog
from app.models.user import User
from app.models.vendor_profile import VendorProfile
from app.schemas.review import (
    ReviewCreateRequest,
    ReviewModerationLogOut,
    ReviewModerationUpdateRequest,
    ReviewOut,
    VendorReviewsSummaryOut,
)
from app.services import notification_service
from app.services.trust_engine import calculate_and_persist_vendor_trust


def _sync_vendor_rating_stats(db: Session, vendor_id: uuid.UUID) -> None:
    """Recompute vendor average_rating & total_reviews strictly from published reviews."""
    row = db.execute(
        select(func.count(Review.id), func.avg(Review.rating)).where(
            Review.vendor_id == vendor_id,
            Review.moderation_status == ReviewModerationStatus.PUBLISHED,
        )
    ).one()
    count = int(row[0] or 0)
    avg_val = Decimal(f"{float(row[1]):.2f}") if row[1] is not None else Decimal("0.00")

    vendor = db.get(VendorProfile, vendor_id)
    if vendor is not None:
        vendor.total_reviews = count
        vendor.average_rating = avg_val
        db.flush()
        calculate_and_persist_vendor_trust(db, vendor_id)


def serialize_review(review: Review) -> ReviewOut:
    return ReviewOut(
        id=review.id,
        booking_item_id=review.booking_item_id,
        booking_id=review.booking_id,
        vendor_id=review.vendor_id,
        vendor_name=review.vendor.business_name if review.vendor else "",
        customer_name=(
            review.customer_profile.user.full_name
            if review.customer_profile and review.customer_profile.user
            else ""
        ),
        rating=review.rating,
        title=review.title,
        comment=review.comment,
        moderation_status=review.moderation_status,
        moderation_notes=review.moderation_notes,
        moderated_at=review.moderated_at,
        moderation_logs=[
            ReviewModerationLogOut.model_validate(log) for log in (review.moderation_logs or [])
        ],
        created_at=review.created_at,
    )


def _review_query():
    return select(Review).options(
        joinedload(Review.vendor),
        joinedload(Review.customer_profile).joinedload(CustomerProfile.user),
        selectinload(Review.moderation_logs),
    )


def create_review(db: Session, current_user: User, payload: ReviewCreateRequest) -> ReviewOut:
    cp = current_user.customer_profile
    if cp is None:
        raise HTTPException(status_code=404, detail="Customer profile not found.")

    item = (
        db.execute(
            select(BookingItem)
            .options(joinedload(BookingItem.booking), joinedload(BookingItem.vendor))
            .where(BookingItem.id == payload.booking_item_id)
        )
        .scalars()
        .unique()
        .one_or_none()
    )
    if item is None or item.booking.customer_profile_id != cp.id:
        raise HTTPException(status_code=404, detail="Eligible booking item not found.")

    if item.item_status != BookingItemStatus.COMPLETED:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Reviews can only be submitted after the booking service is completed.",
        )

    existing = db.execute(
        select(Review.id).where(Review.booking_item_id == item.id)
    ).scalar_one_or_none()
    if existing is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="A review has already been submitted for this booking item.",
        )

    review = Review(
        booking_item_id=item.id,
        booking_id=item.booking_id,
        customer_profile_id=cp.id,
        vendor_id=item.vendor_id,
        rating=payload.rating,
        title=payload.title.strip() if payload.title else None,
        comment=payload.comment.strip(),
        moderation_status=ReviewModerationStatus.PUBLISHED,
    )
    db.add(review)
    db.flush()

    notification_service.create_notification(
        db,
        user_id=item.vendor.user_id,
        notification_type=NotificationType.REVIEW,
        title=f"New {payload.rating}-Star Review Received",
        message=f"{current_user.full_name} reviewed '{item.offering_title}'. Your trust score has been updated.",
        related_entity_type="review",
        related_entity_id=review.id,
        link_path="/vendor/trust-score",
    )
    db.commit()

    _sync_vendor_rating_stats(db, item.vendor_id)
    hydrated = db.execute(_review_query().where(Review.id == review.id)).scalars().unique().one()
    return serialize_review(hydrated)


def get_vendor_reviews_summary(
    db: Session, vendor_id: uuid.UUID, include_non_published: bool = False
) -> VendorReviewsSummaryOut:
    vendor = db.get(VendorProfile, vendor_id)
    if vendor is None:
        raise HTTPException(status_code=404, detail="Vendor not found.")

    stmt = _review_query().where(Review.vendor_id == vendor_id)
    if not include_non_published:
        stmt = stmt.where(Review.moderation_status == ReviewModerationStatus.PUBLISHED)
    stmt = stmt.order_by(Review.created_at.desc())

    rows = db.execute(stmt).scalars().unique().all()
    published = [r for r in rows if r.moderation_status == ReviewModerationStatus.PUBLISHED]
    return VendorReviewsSummaryOut(
        vendor_id=vendor.id,
        business_name=vendor.business_name,
        average_rating=vendor.average_rating if vendor.total_reviews > 0 else None,
        total_published_reviews=len(published),
        reviews=[serialize_review(r) for r in rows],
    )


def list_reviews_admin(
    db: Session, status_filter: ReviewModerationStatus | None = None
) -> list[ReviewOut]:
    stmt = _review_query().order_by(Review.created_at.desc())
    if status_filter is not None:
        stmt = stmt.where(Review.moderation_status == status_filter)
    rows = db.execute(stmt).scalars().unique().all()
    return [serialize_review(r) for r in rows]


def moderate_review(
    db: Session,
    admin_user: User,
    review_id: uuid.UUID,
    payload: ReviewModerationUpdateRequest,
) -> ReviewOut:
    review = db.execute(_review_query().where(Review.id == review_id)).scalars().unique().one_or_none()
    if review is None:
        raise HTTPException(status_code=404, detail="Review not found.")

    prev_status = review.moderation_status.value
    review.moderation_status = payload.moderation_status
    review.moderation_notes = payload.reason.strip()
    review.moderated_by = admin_user.id
    review.moderated_at = datetime.now(timezone.utc)

    db.add(
        ReviewModerationLog(
            review_id=review.id,
            admin_user_id=admin_user.id,
            previous_status=prev_status,
            new_status=payload.moderation_status.value,
            reason=payload.reason.strip(),
        )
    )
    db.commit()

    _sync_vendor_rating_stats(db, review.vendor_id)
    hydrated = db.execute(_review_query().where(Review.id == review.id)).scalars().unique().one()
    return serialize_review(hydrated)
