import uuid
from datetime import date, datetime, time, timezone
from decimal import Decimal

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload, selectinload

from app.models.booking import Booking, BookingItem
from app.models.customer_profile import CustomerProfile
from app.models.enums import (
    AccountStatus,
    AvailabilityStatus,
    BookingItemStatus,
    BookingStatus,
    BookingType,
    NotificationType,
    PricingUnit,
    VendorVerificationStatus,
)
from app.models.event import Event
from app.models.optimization import OptimizationBundle, OptimizationBundleItem, OptimizationRun
from app.models.user import User
from app.models.vendor_availability import VendorAvailability
from app.models.vendor_profile import VendorProfile
from app.models.vendor_service import VendorPackage, VendorService
from app.schemas.booking import (
    BookingItemOut,
    BookingOut,
    BundleBookingCreateRequest,
    BundlePeerItemOut,
    IndividualBookingCreateRequest,
)
from app.services import notification_service


def _estimate_price(
    unit_price: Decimal, pricing_unit: str, guest_count: int, duration_hours: Decimal | None
) -> Decimal:
    if pricing_unit == PricingUnit.PER_GUEST.value:
        return (unit_price * Decimal(guest_count)).quantize(Decimal("0.01"))
    if pricing_unit == PricingUnit.PER_HOUR.value:
        hours = duration_hours if duration_hours and duration_hours > 0 else Decimal("4")
        return (unit_price * hours).quantize(Decimal("0.01"))
    return unit_price.quantize(Decimal("0.01"))


def _check_vendor_eligibility_and_availability(
    db: Session,
    vendor_id: uuid.UUID,
    service_date: date,
    start_time: time,
    end_time: time,
    guest_count: int,
    min_cap: int | None = None,
    max_cap: int | None = None,
    exclude_item_id: uuid.UUID | None = None,
) -> VendorProfile:
    vendor = db.execute(
        select(VendorProfile)
        .options(
            joinedload(VendorProfile.user),
            selectinload(VendorProfile.availability_slots),
        )
        .where(VendorProfile.id == vendor_id)
    ).scalar_one_or_none()
    if (
        vendor is None
        or vendor.verification_status != VendorVerificationStatus.APPROVED
        or vendor.user is None
        or vendor.user.account_status != AccountStatus.ACTIVE
    ):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Vendor is not active and approved for bookings.",
        )

    if not vendor.is_accepting_bookings:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"{vendor.business_name} is not currently accepting bookings.",
        )

    if min_cap is not None and guest_count < min_cap:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=f"Guest count ({guest_count}) is below minimum capacity ({min_cap}).",
        )
    if max_cap is not None and guest_count > max_cap:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=f"Guest count ({guest_count}) exceeds maximum capacity ({max_cap}).",
        )

    # Check vendor_availability blocks/booked slots
    for slot in vendor.availability_slots:
        if slot.available_date != service_date:
            continue
        overlaps = start_time < slot.end_time and end_time > slot.start_time
        if overlaps and slot.status in (AvailabilityStatus.UNAVAILABLE, AvailabilityStatus.BOOKED):
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=(
                    f"{vendor.business_name} is {slot.status.value} on {service_date} "
                    f"({slot.start_time.strftime('%H:%M')} - {slot.end_time.strftime('%H:%M')})."
                ),
            )

    # Check overlapping accepted/completed booking_items (double-booking guard)
    existing_items = (
        db.execute(
            select(BookingItem).where(
                BookingItem.vendor_id == vendor.id,
                BookingItem.service_date == service_date,
                BookingItem.item_status.in_(
                    [BookingItemStatus.ACCEPTED, BookingItemStatus.COMPLETED]
                ),
            )
        )
        .scalars()
        .all()
    )
    for item in existing_items:
        if exclude_item_id is not None and item.id == exclude_item_id:
            continue
        if start_time < item.end_time and end_time > item.start_time:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=f"{vendor.business_name} already has a confirmed booking on {service_date}.",
            )

    return vendor


def _mark_availability_booked(
    db: Session, vendor_id: uuid.UUID, service_date: date, start_time: time, end_time: time
) -> None:
    slots = (
        db.execute(
            select(VendorAvailability).where(
                VendorAvailability.vendor_id == vendor_id,
                VendorAvailability.available_date == service_date,
            )
        )
        .scalars()
        .all()
    )
    matched = None
    for slot in slots:
        if start_time < slot.end_time and end_time > slot.start_time:
            if slot.status in (AvailabilityStatus.UNAVAILABLE, AvailabilityStatus.BOOKED):
                raise HTTPException(
                    status_code=status.HTTP_409_CONFLICT,
                    detail="Selected slot is already unavailable or booked.",
                )
            matched = slot
            break

    if matched is not None:
        matched.status = AvailabilityStatus.BOOKED
    else:
        db.add(
            VendorAvailability(
                vendor_id=vendor_id,
                available_date=service_date,
                start_time=start_time,
                end_time=end_time,
                status=AvailabilityStatus.BOOKED,
                notes="Reserved via confirmed booking.",
            )
        )


def _release_availability_booked(
    db: Session, vendor_id: uuid.UUID, service_date: date, start_time: time, end_time: time
) -> None:
    slots = (
        db.execute(
            select(VendorAvailability).where(
                VendorAvailability.vendor_id == vendor_id,
                VendorAvailability.available_date == service_date,
                VendorAvailability.status == AvailabilityStatus.BOOKED,
            )
        )
        .scalars()
        .all()
    )
    for slot in slots:
        if start_time < slot.end_time and end_time > slot.start_time:
            slot.status = AvailabilityStatus.AVAILABLE


def _recompute_booking_status(booking: Booking) -> BookingStatus:
    """Aggregate item states cleanly for individual and multi-vendor bundle bookings."""
    statuses = [item.item_status for item in booking.items]
    if not statuses:
        return booking.status

    if all(s == BookingItemStatus.CANCELLED for s in statuses):
        return BookingStatus.CANCELLED

    active_statuses = [s for s in statuses if s != BookingItemStatus.CANCELLED]
    if all(s == BookingItemStatus.COMPLETED for s in active_statuses):
        return BookingStatus.COMPLETED
    if all(s == BookingItemStatus.ACCEPTED for s in active_statuses):
        return BookingStatus.CONFIRMED
    if all(s == BookingItemStatus.REJECTED for s in active_statuses):
        return BookingStatus.REJECTED
    if any(s in (BookingItemStatus.ACCEPTED, BookingItemStatus.COMPLETED) for s in active_statuses):
        return BookingStatus.PARTIALLY_ACCEPTED
    if all(s == BookingItemStatus.PENDING for s in active_statuses):
        return BookingStatus.PENDING
    return BookingStatus.PARTIALLY_ACCEPTED


def _load_booking_query(booking_id: uuid.UUID | None = None):
    stmt = (
        select(Booking)
        .options(
            joinedload(Booking.customer_profile).joinedload(CustomerProfile.user),
            joinedload(Booking.event),
            selectinload(Booking.items).joinedload(BookingItem.vendor).joinedload(VendorProfile.user),
            selectinload(Booking.items).joinedload(BookingItem.category),
            selectinload(Booking.items).joinedload(BookingItem.review),
        )
    )
    if booking_id is not None:
        stmt = stmt.where(Booking.id == booking_id)
    return stmt


def serialize_booking_item(item: BookingItem, booking: Booking | None = None) -> BookingItemOut:
    b = booking or item.booking
    cust_name = (
        b.customer_profile.user.full_name
        if b and b.customer_profile and b.customer_profile.user
        else None
    )
    bundle_items_out: list[BundlePeerItemOut] = []
    if b and b.booking_type == BookingType.BUNDLE and b.items:
        bundle_items_out = [
            BundlePeerItemOut(
                id=peer.id,
                vendor_id=peer.vendor_id,
                vendor_name=peer.vendor.business_name if peer.vendor else "",
                category_name=peer.category.name if peer.category else "",
                offering_type=peer.offering_type,
                offering_title=peer.offering_title,
                agreed_price=peer.agreed_price,
                item_status=peer.item_status,
                is_current_vendor=(peer.id == item.id),
            )
            for peer in b.items
        ]
    return BookingItemOut(
        id=item.id,
        booking_id=item.booking_id,
        vendor_id=item.vendor_id,
        vendor_name=item.vendor.business_name if item.vendor else "",
        category_id=item.category_id,
        category_name=item.category.name if item.category else "",
        offering_type=item.offering_type,
        offering_id=item.offering_id,
        offering_title=item.offering_title,
        unit_price=item.unit_price,
        pricing_unit=item.pricing_unit,
        agreed_price=item.agreed_price,
        service_date=item.service_date,
        start_time=item.start_time,
        end_time=item.end_time,
        item_status=item.item_status,
        vendor_response_notes=item.vendor_response_notes,
        responded_at=item.responded_at,
        completed_at=item.completed_at,
        has_review=item.review is not None,
        customer_name=cust_name,
        event_location=b.event_location if b else None,
        guest_count=b.guest_count if b else None,
        booking_type=b.booking_type if b else None,
        event_name=b.event.event_name if b and b.event else None,
        bundle_total_amount=b.total_amount if b and b.booking_type == BookingType.BUNDLE else None,
        bundle_items=bundle_items_out,
    )


def serialize_booking(booking: Booking) -> BookingOut:
    summary: dict[str, int] = {
        "total": len(booking.items),
        "pending": 0,
        "accepted": 0,
        "rejected": 0,
        "completed": 0,
        "cancelled": 0,
    }
    for item in booking.items:
        summary[item.item_status.value] = summary.get(item.item_status.value, 0) + 1

    return BookingOut(
        id=booking.id,
        customer_profile_id=booking.customer_profile_id,
        customer_name=(
            booking.customer_profile.user.full_name
            if booking.customer_profile and booking.customer_profile.user
            else ""
        ),
        customer_email=(
            booking.customer_profile.user.email
            if booking.customer_profile and booking.customer_profile.user
            else None
        ),
        event_id=booking.event_id,
        event_name=booking.event.event_name if booking.event else None,
        bundle_id=booking.bundle_id,
        booking_type=booking.booking_type,
        event_date=booking.event_date,
        start_time=booking.start_time,
        end_time=booking.end_time,
        event_location=booking.event_location,
        guest_count=booking.guest_count,
        total_amount=booking.total_amount,
        status=booking.status,
        notes=booking.notes,
        cancellation_reason=booking.cancellation_reason,
        cancelled_at=booking.cancelled_at,
        completed_at=booking.completed_at,
        response_summary=summary,
        items=[serialize_booking_item(it, booking) for it in booking.items],
        created_at=booking.created_at,
        updated_at=booking.updated_at,
    )


def create_individual_booking(
    db: Session, current_user: User, payload: IndividualBookingCreateRequest
) -> BookingOut:
    customer_profile = current_user.customer_profile
    if customer_profile is None:
        raise HTTPException(status_code=404, detail="Customer profile not found.")

    if payload.event_id is not None:
        ev = db.execute(
            select(Event).where(
                Event.id == payload.event_id,
                Event.customer_profile_id == customer_profile.id,
            )
        ).scalar_one_or_none()
        if ev is None:
            raise HTTPException(status_code=404, detail="Referenced event not found.")

    # Resolve offering and pricing
    if payload.offering_type == "service":
        offering = db.execute(
            select(VendorService).where(
                VendorService.id == payload.offering_id,
                VendorService.vendor_id == payload.vendor_id,
                VendorService.is_active.is_(True),
            )
        ).scalar_one_or_none()
        if offering is None:
            raise HTTPException(status_code=404, detail="Active vendor service not found.")
        min_cap, max_cap = offering.min_capacity, offering.max_capacity
        unit_price = offering.price
        pricing_unit = offering.pricing_unit.value
        agreed_price = _estimate_price(
            unit_price, pricing_unit, payload.guest_count, offering.duration_hours
        )
        title = offering.title
        category_id = offering.category_id
    else:
        offering = db.execute(
            select(VendorPackage).where(
                VendorPackage.id == payload.offering_id,
                VendorPackage.vendor_id == payload.vendor_id,
                VendorPackage.is_active.is_(True),
            )
        ).scalar_one_or_none()
        if offering is None:
            raise HTTPException(status_code=404, detail="Active vendor package not found.")
        min_cap, max_cap = offering.min_guests, offering.max_guests
        unit_price = offering.price
        pricing_unit = PricingUnit.PER_EVENT.value
        agreed_price = unit_price.quantize(Decimal("0.01"))
        title = offering.title
        category_id = offering.category_id

    # Individual booking requests allow higher guest counts (up to 5,000) so customers
    # can request custom capacity even when an offering lists a smaller standard tier.
    effective_max_cap = max(max_cap, 5000) if max_cap is not None else None

    vendor = _check_vendor_eligibility_and_availability(
        db,
        payload.vendor_id,
        payload.event_date,
        payload.start_time,
        payload.end_time,
        payload.guest_count,
        min_cap=1,
        max_cap=effective_max_cap,
    )

    booking = Booking(
        customer_profile_id=customer_profile.id,
        event_id=payload.event_id,
        bundle_id=None,
        booking_type=BookingType.INDIVIDUAL,
        event_date=payload.event_date,
        start_time=payload.start_time,
        end_time=payload.end_time,
        event_location=payload.event_location.strip(),
        guest_count=payload.guest_count,
        total_amount=agreed_price,
        status=BookingStatus.PENDING,
        notes=payload.notes.strip() if payload.notes else None,
    )
    db.add(booking)
    db.flush()

    db.add(
        BookingItem(
            booking_id=booking.id,
            vendor_id=vendor.id,
            category_id=category_id,
            offering_type=payload.offering_type,
            offering_id=payload.offering_id,
            offering_title=title,
            unit_price=unit_price,
            pricing_unit=pricing_unit,
            agreed_price=agreed_price,
            service_date=payload.event_date,
            start_time=payload.start_time,
            end_time=payload.end_time,
            item_status=BookingItemStatus.PENDING,
        )
    )

    # Notifications
    notification_service.create_notification(
        db,
        user_id=current_user.id,
        notification_type=NotificationType.BOOKING,
        title="Booking Request Submitted",
        message=f"Your booking request for {vendor.business_name} ({title}) on {payload.event_date} has been sent.",
        related_entity_type="booking",
        related_entity_id=booking.id,
        link_path=f"/customer/bookings/{booking.id}",
    )
    notification_service.create_notification(
        db,
        user_id=vendor.user_id,
        notification_type=NotificationType.BOOKING,
        title="New Booking Request",
        message=f"{current_user.full_name} requested '{title}' for {payload.event_date}.",
        related_entity_type="booking",
        related_entity_id=booking.id,
        link_path="/vendor/bookings",
    )
    notification_service.notify_admins(
        db,
        notification_type=NotificationType.BOOKING,
        title="New Individual Booking",
        message=f"{current_user.full_name} submitted a booking with {vendor.business_name} ({agreed_price}).",
        related_entity_type="booking",
        related_entity_id=booking.id,
        link_path="/admin/bookings",
    )

    db.commit()
    return serialize_booking(db.execute(_load_booking_query(booking.id)).scalars().unique().one())


def create_bundle_booking(
    db: Session, current_user: User, payload: BundleBookingCreateRequest
) -> BookingOut:
    customer_profile = current_user.customer_profile
    if customer_profile is None:
        raise HTTPException(status_code=404, detail="Customer profile not found.")

    event = db.execute(
        select(Event).where(
            Event.id == payload.event_id,
            Event.customer_profile_id == customer_profile.id,
        )
    ).scalar_one_or_none()
    if event is None:
        raise HTTPException(status_code=404, detail="Event not found.")

    bundle = (
        db.execute(
            select(OptimizationBundle)
            .join(OptimizationRun, OptimizationRun.id == OptimizationBundle.run_id)
            .options(selectinload(OptimizationBundle.items))
            .where(
                OptimizationBundle.id == payload.bundle_id,
                OptimizationRun.event_id == event.id,
            )
        )
        .scalars()
        .unique()
        .one_or_none()
    )
    if bundle is None or not bundle.is_valid:
        raise HTTPException(
            status_code=404,
            detail="Valid optimized bundle not found for this event.",
        )

    start_t = event.start_time or time(0, 0)
    end_t = event.end_time or time(23, 59, 59)

    validated_vendors: list[tuple[OptimizationBundleItem, VendorProfile]] = []
    for b_item in bundle.items:
        vendor = _check_vendor_eligibility_and_availability(
            db,
            b_item.vendor_id,
            event.event_date,
            start_t,
            end_t,
            event.guest_count,
        )
        validated_vendors.append((b_item, vendor))

    booking = Booking(
        customer_profile_id=customer_profile.id,
        event_id=event.id,
        bundle_id=bundle.id,
        booking_type=BookingType.BUNDLE,
        event_date=event.event_date,
        start_time=start_t,
        end_time=end_t,
        event_location=event.location,
        guest_count=event.guest_count,
        total_amount=bundle.total_cost,
        status=BookingStatus.PENDING,
        notes=payload.notes.strip() if payload.notes else None,
    )
    db.add(booking)
    db.flush()

    for b_item, vendor in validated_vendors:
        db.add(
            BookingItem(
                booking_id=booking.id,
                vendor_id=vendor.id,
                category_id=b_item.category_id,
                offering_type=b_item.offering_type,
                offering_id=b_item.offering_id,
                offering_title=b_item.offering_title,
                unit_price=b_item.unit_price,
                pricing_unit=b_item.pricing_unit,
                agreed_price=b_item.estimated_price,
                service_date=event.event_date,
                start_time=start_t,
                end_time=end_t,
                item_status=BookingItemStatus.PENDING,
            )
        )
        notification_service.create_notification(
            db,
            user_id=vendor.user_id,
            notification_type=NotificationType.BOOKING,
            title="New Bundle Booking Request",
            message=f"{current_user.full_name} requested '{b_item.offering_title}' as part of event '{event.event_name}' on {event.event_date}.",
            related_entity_type="booking",
            related_entity_id=booking.id,
            link_path="/vendor/bookings",
        )

    notification_service.create_notification(
        db,
        user_id=current_user.id,
        notification_type=NotificationType.BOOKING,
        title="Bundle Booking Submitted",
        message=f"Requests sent to {len(validated_vendors)} vendor(s) for '{event.event_name}'. Bundle confirms once all vendors accept.",
        related_entity_type="booking",
        related_entity_id=booking.id,
        link_path=f"/customer/bookings/{booking.id}",
    )
    notification_service.notify_admins(
        db,
        notification_type=NotificationType.BOOKING,
        title="New Bundle Booking",
        message=f"{current_user.full_name} booked an optimized bundle ({len(validated_vendors)} vendors, {bundle.total_cost}) for '{event.event_name}'.",
        related_entity_type="booking",
        related_entity_id=booking.id,
        link_path="/admin/bookings",
    )

    db.commit()
    return serialize_booking(db.execute(_load_booking_query(booking.id)).scalars().unique().one())


def list_customer_bookings(db: Session, current_user: User) -> list[BookingOut]:
    cp = current_user.customer_profile
    if cp is None:
        return []
    rows = (
        db.execute(
            _load_booking_query()
            .where(Booking.customer_profile_id == cp.id)
            .order_by(Booking.created_at.desc())
        )
        .scalars()
        .unique()
        .all()
    )
    return [serialize_booking(b) for b in rows]


def get_customer_booking(db: Session, current_user: User, booking_id: uuid.UUID) -> BookingOut:
    cp = current_user.customer_profile
    booking = (
        db.execute(
            _load_booking_query(booking_id).where(Booking.customer_profile_id == cp.id)
        )
        .scalars()
        .unique()
        .one_or_none()
    )
    if booking is None:
        raise HTTPException(status_code=404, detail="Booking not found.")
    return serialize_booking(booking)


def cancel_booking(
    db: Session, current_user: User, booking_id: uuid.UUID, reason: str, is_admin: bool = False
) -> BookingOut:
    stmt = _load_booking_query(booking_id)
    if not is_admin:
        cp = current_user.customer_profile
        if cp is None:
            raise HTTPException(status_code=404, detail="Booking not found.")
        stmt = stmt.where(Booking.customer_profile_id == cp.id)

    booking = db.execute(stmt).scalars().unique().one_or_none()
    if booking is None:
        raise HTTPException(status_code=404, detail="Booking not found.")

    if booking.status in (BookingStatus.COMPLETED, BookingStatus.CANCELLED, BookingStatus.REJECTED):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Cannot cancel a booking with status '{booking.status.value}'.",
        )

    now = datetime.now(timezone.utc)
    booking.status = BookingStatus.CANCELLED
    booking.cancellation_reason = reason.strip()
    booking.cancelled_at = now

    for item in booking.items:
        if item.item_status == BookingItemStatus.ACCEPTED:
            _release_availability_booked(
                db, item.vendor_id, item.service_date, item.start_time, item.end_time
            )
        if item.item_status in (BookingItemStatus.PENDING, BookingItemStatus.ACCEPTED):
            item.item_status = BookingItemStatus.CANCELLED
            notification_service.create_notification(
                db,
                user_id=item.vendor.user_id,
                notification_type=NotificationType.BOOKING,
                title="Booking Cancelled",
                message=f"Booking for '{item.offering_title}' on {item.service_date} was cancelled. Reason: {reason.strip()}",
                related_entity_type="booking",
                related_entity_id=booking.id,
                link_path="/vendor/bookings",
            )

    notification_service.create_notification(
        db,
        user_id=booking.customer_profile.user_id,
        notification_type=NotificationType.BOOKING,
        title="Booking Cancelled",
        message=f"Your booking on {booking.event_date} has been cancelled.",
        related_entity_type="booking",
        related_entity_id=booking.id,
        link_path=f"/customer/bookings/{booking.id}",
    )
    if not is_admin:
        notification_service.notify_admins(
            db,
            notification_type=NotificationType.BOOKING,
            title="Customer Cancelled Booking",
            message=f"{current_user.full_name} cancelled booking {booking.id} ({reason.strip()}).",
            related_entity_type="booking",
            related_entity_id=booking.id,
            link_path="/admin/bookings",
        )

    db.commit()
    return serialize_booking(db.execute(_load_booking_query(booking.id)).scalars().unique().one())


def list_vendor_booking_items(db: Session, current_user: User) -> list[BookingItemOut]:
    vp = current_user.vendor_profile
    if vp is None:
        raise HTTPException(status_code=404, detail="Vendor profile not found.")
    rows = (
        db.execute(
            select(BookingItem)
            .options(
                joinedload(BookingItem.booking)
                .joinedload(Booking.customer_profile)
                .joinedload(CustomerProfile.user),
                joinedload(BookingItem.booking).joinedload(Booking.event),
                joinedload(BookingItem.booking)
                .selectinload(Booking.items)
                .joinedload(BookingItem.vendor),
                joinedload(BookingItem.booking)
                .selectinload(Booking.items)
                .joinedload(BookingItem.category),
                joinedload(BookingItem.vendor),
                joinedload(BookingItem.category),
                joinedload(BookingItem.review),
            )
            .where(BookingItem.vendor_id == vp.id)
            .order_by(BookingItem.created_at.desc())
        )
        .scalars()
        .unique()
        .all()
    )

    # Prioritize pending bundle/package bookings at the top for vendor action
    def _sort_key(item: BookingItem) -> tuple[int, int]:
        is_pending = 0 if item.item_status == BookingItemStatus.PENDING else 1
        is_bundle_or_pkg = (
            0
            if (
                (item.booking and item.booking.booking_type == BookingType.BUNDLE)
                or item.offering_type == "package"
            )
            else 1
        )
        return (is_pending, is_bundle_or_pkg)

    rows.sort(key=_sort_key)
    return [serialize_booking_item(item) for item in rows]


def vendor_respond_booking_item(
    db: Session,
    current_user: User,
    item_id: uuid.UUID,
    accept: bool,
    notes: str | None = None,
) -> BookingItemOut:
    vp = current_user.vendor_profile
    if vp is None:
        raise HTTPException(status_code=404, detail="Vendor profile not found.")

    item = (
        db.execute(
            select(BookingItem)
            .options(
                joinedload(BookingItem.booking)
                .selectinload(Booking.items)
                .joinedload(BookingItem.vendor),
                joinedload(BookingItem.booking).joinedload(Booking.customer_profile),
                joinedload(BookingItem.vendor),
                joinedload(BookingItem.category),
                joinedload(BookingItem.review),
            )
            .where(BookingItem.id == item_id, BookingItem.vendor_id == vp.id)
        )
        .scalars()
        .unique()
        .one_or_none()
    )
    if item is None:
        raise HTTPException(status_code=404, detail="Booking request not found.")

    if item.item_status != BookingItemStatus.PENDING:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Booking request is already '{item.item_status.value}'.",
        )

    booking = item.booking
    if booking.status == BookingStatus.CANCELLED:
        raise HTTPException(status_code=409, detail="Booking has been cancelled.")

    now = datetime.now(timezone.utc)
    if accept:
        # Revalidate eligibility, availability, and overlapping bookings transactionally
        _check_vendor_eligibility_and_availability(
            db,
            vp.id,
            item.service_date,
            item.start_time,
            item.end_time,
            booking.guest_count,
            exclude_item_id=item.id,
        )
        _mark_availability_booked(
            db, vp.id, item.service_date, item.start_time, item.end_time
        )
        item.item_status = BookingItemStatus.ACCEPTED
    else:
        item.item_status = BookingItemStatus.REJECTED

    item.vendor_response_notes = notes.strip() if notes else None
    item.responded_at = now

    prev_status = booking.status
    booking.status = _recompute_booking_status(booking)

    # Notifications
    action_word = "accepted" if accept else "rejected"
    notification_service.create_notification(
        db,
        user_id=booking.customer_profile.user_id,
        notification_type=NotificationType.BOOKING,
        title=f"Vendor {action_word.title()} Your Request",
        message=f"{vp.business_name} {action_word} '{item.offering_title}' for {item.service_date}.",
        related_entity_type="booking",
        related_entity_id=booking.id,
        link_path=f"/customer/bookings/{booking.id}",
    )
    if prev_status != BookingStatus.CONFIRMED and booking.status == BookingStatus.CONFIRMED:
        notification_service.create_notification(
            db,
            user_id=booking.customer_profile.user_id,
            notification_type=NotificationType.BOOKING,
            title="Booking Confirmed!",
            message=f"All vendors accepted your booking for {booking.event_date}.",
            related_entity_type="booking",
            related_entity_id=booking.id,
            link_path=f"/customer/bookings/{booking.id}",
        )

    db.commit()
    return serialize_booking_item(item, booking)


def complete_booking_item(
    db: Session,
    item_id: uuid.UUID,
    *,
    vendor_user: User | None = None,
    is_admin: bool = False,
) -> BookingItemOut:
    stmt = (
        select(BookingItem)
        .options(
            joinedload(BookingItem.booking).selectinload(Booking.items),
            joinedload(BookingItem.booking).joinedload(Booking.customer_profile),
            joinedload(BookingItem.vendor),
            joinedload(BookingItem.category),
            joinedload(BookingItem.review),
        )
        .where(BookingItem.id == item_id)
    )
    if not is_admin:
        if vendor_user is None or vendor_user.vendor_profile is None:
            raise HTTPException(status_code=403, detail="Not authorized.")
        stmt = stmt.where(BookingItem.vendor_id == vendor_user.vendor_profile.id)

    item = db.execute(stmt).scalars().unique().one_or_none()
    if item is None:
        raise HTTPException(status_code=404, detail="Booking item not found.")

    if item.item_status != BookingItemStatus.ACCEPTED:
        raise HTTPException(
            status_code=409,
            detail="Only accepted booking items can be marked as completed.",
        )

    now = datetime.now(timezone.utc)
    item.item_status = BookingItemStatus.COMPLETED
    item.completed_at = now

    booking = item.booking
    booking.status = _recompute_booking_status(booking)
    if booking.status == BookingStatus.COMPLETED:
        booking.completed_at = now

    notification_service.create_notification(
        db,
        user_id=booking.customer_profile.user_id,
        notification_type=NotificationType.BOOKING,
        title="Service Completed — Leave a Review",
        message=f"{item.vendor.business_name} completed '{item.offering_title}'. You can now submit a review.",
        related_entity_type="booking",
        related_entity_id=booking.id,
        link_path=f"/customer/bookings/{booking.id}",
    )

    db.commit()
    return serialize_booking_item(item, booking)


def list_all_bookings_admin(
    db: Session, status_filter: BookingStatus | None = None
) -> list[BookingOut]:
    stmt = _load_booking_query().order_by(Booking.created_at.desc())
    if status_filter is not None:
        stmt = stmt.where(Booking.status == status_filter)
    rows = db.execute(stmt).scalars().unique().all()
    return [serialize_booking(b) for b in rows]


def get_booking_admin(db: Session, booking_id: uuid.UUID) -> BookingOut:
    booking = db.execute(_load_booking_query(booking_id)).scalars().unique().one_or_none()
    if booking is None:
        raise HTTPException(status_code=404, detail="Booking not found.")
    return serialize_booking(booking)
