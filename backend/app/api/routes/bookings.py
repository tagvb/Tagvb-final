import uuid

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from app.core.dependencies import require_admin, require_customer, require_vendor
from app.db.session import get_db
from app.models.enums import BookingStatus
from app.models.user import User
from app.schemas.booking import (
    BookingCancelRequest,
    BookingItemOut,
    BookingOut,
    BundleBookingCreateRequest,
    IndividualBookingCreateRequest,
    VendorBookingDecisionRequest,
)
from app.services import booking_service

router = APIRouter()


# --- Customer Booking Endpoints ---


@router.post("/individual", response_model=BookingOut, status_code=status.HTTP_201_CREATED)
def create_individual_booking(
    payload: IndividualBookingCreateRequest,
    current_user: User = Depends(require_customer),
    db: Session = Depends(get_db),
) -> BookingOut:
    """Create a booking request for a single vendor service or package."""
    return booking_service.create_individual_booking(db, current_user, payload)


@router.post("/bundle", response_model=BookingOut, status_code=status.HTTP_201_CREATED)
def create_bundle_booking(
    payload: BundleBookingCreateRequest,
    current_user: User = Depends(require_customer),
    db: Session = Depends(get_db),
) -> BookingOut:
    """Create a multi-vendor booking request from a valid GA-optimized bundle."""
    return booking_service.create_bundle_booking(db, current_user, payload)


@router.get("/my", response_model=list[BookingOut])
def list_my_bookings(
    current_user: User = Depends(require_customer),
    db: Session = Depends(get_db),
) -> list[BookingOut]:
    """List booking history for the authenticated customer."""
    return booking_service.list_customer_bookings(db, current_user)


@router.get("/my/{booking_id}", response_model=BookingOut)
def get_my_booking(
    booking_id: uuid.UUID,
    current_user: User = Depends(require_customer),
    db: Session = Depends(get_db),
) -> BookingOut:
    """View details of a booking owned by the authenticated customer."""
    return booking_service.get_customer_booking(db, current_user, booking_id)


@router.post("/my/{booking_id}/cancel", response_model=BookingOut)
def cancel_my_booking(
    booking_id: uuid.UUID,
    payload: BookingCancelRequest,
    current_user: User = Depends(require_customer),
    db: Session = Depends(get_db),
) -> BookingOut:
    """Cancel an owned booking (releasing reserved vendor slots)."""
    return booking_service.cancel_booking(db, current_user, booking_id, payload.reason, is_admin=False)


# --- Vendor Booking Request Endpoints ---


@router.get("/vendor/requests", response_model=list[BookingItemOut])
def list_vendor_requests(
    current_user: User = Depends(require_vendor),
    db: Session = Depends(get_db),
) -> list[BookingItemOut]:
    """List incoming booking requests assigned to the authenticated vendor."""
    return booking_service.list_vendor_booking_items(db, current_user)


@router.post("/vendor/requests/{item_id}/accept", response_model=BookingItemOut)
def accept_vendor_request(
    item_id: uuid.UUID,
    payload: VendorBookingDecisionRequest | None = None,
    current_user: User = Depends(require_vendor),
    db: Session = Depends(get_db),
) -> BookingItemOut:
    """Accept an incoming booking request after revalidating availability."""
    return booking_service.vendor_respond_booking_item(
        db, current_user, item_id, accept=True, notes=payload.notes if payload else None
    )


@router.post("/vendor/requests/{item_id}/reject", response_model=BookingItemOut)
def reject_vendor_request(
    item_id: uuid.UUID,
    payload: VendorBookingDecisionRequest | None = None,
    current_user: User = Depends(require_vendor),
    db: Session = Depends(get_db),
) -> BookingItemOut:
    """Reject an incoming booking request."""
    return booking_service.vendor_respond_booking_item(
        db, current_user, item_id, accept=False, notes=payload.notes if payload else None
    )


@router.post("/vendor/requests/{item_id}/complete", response_model=BookingItemOut)
def complete_vendor_request(
    item_id: uuid.UUID,
    current_user: User = Depends(require_vendor),
    db: Session = Depends(get_db),
) -> BookingItemOut:
    """Mark an accepted booking item as completed (enables customer review)."""
    return booking_service.complete_booking_item(db, item_id, vendor_user=current_user, is_admin=False)


# --- Admin Booking Management Endpoints ---


@router.get("/admin/all", response_model=list[BookingOut])
def list_all_bookings_admin(
    status_filter: BookingStatus | None = Query(default=None, alias="status"),
    _: User = Depends(require_admin),
    db: Session = Depends(get_db),
) -> list[BookingOut]:
    """Admin-only view of all platform bookings."""
    return booking_service.list_all_bookings_admin(db, status_filter=status_filter)


@router.get("/admin/{booking_id}", response_model=BookingOut)
def get_booking_admin(
    booking_id: uuid.UUID,
    _: User = Depends(require_admin),
    db: Session = Depends(get_db),
) -> BookingOut:
    """Admin-only booking detail view."""
    return booking_service.get_booking_admin(db, booking_id)


@router.post("/admin/{booking_id}/cancel", response_model=BookingOut)
def cancel_booking_admin(
    booking_id: uuid.UUID,
    payload: BookingCancelRequest,
    current_user: User = Depends(require_admin),
    db: Session = Depends(get_db),
) -> BookingOut:
    """Admin-only booking cancellation."""
    return booking_service.cancel_booking(db, current_user, booking_id, payload.reason, is_admin=True)


@router.post("/admin/items/{item_id}/complete", response_model=BookingItemOut)
def complete_booking_item_admin(
    item_id: uuid.UUID,
    _: User = Depends(require_admin),
    db: Session = Depends(get_db),
) -> BookingItemOut:
    """Admin-only completion override for an accepted booking item."""
    return booking_service.complete_booking_item(db, item_id, is_admin=True)
