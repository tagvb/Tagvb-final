import uuid

from fastapi import HTTPException, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session, joinedload, selectinload

from app.models.booking import Booking
from app.models.customer_profile import CustomerProfile
from app.models.enums import BookingStatus, EventStatus
from app.models.event import Event, EventRequirement
from app.models.optimization import OptimizationRun
from app.models.user import User
from app.models.vendor_category import VendorCategory
from app.schemas.event import (
    EventCreateRequest,
    EventOut,
    EventRequirementInput,
    EventRequirementOut,
    EventUpdateRequest,
)


def get_customer_profile_or_404(db: Session, current_user: User) -> CustomerProfile:
    profile = db.execute(
        select(CustomerProfile).where(CustomerProfile.user_id == current_user.id)
    ).scalar_one_or_none()
    if profile is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Customer profile not found.",
        )
    return profile


def _validate_categories_exist(
    db: Session, requirements: list[EventRequirementInput]
) -> dict[uuid.UUID, VendorCategory]:
    category_ids = {req.category_id for req in requirements}
    categories = (
        db.execute(
            select(VendorCategory).where(
                VendorCategory.id.in_(category_ids),
                VendorCategory.is_active.is_(True),
            )
        )
        .scalars()
        .all()
    )
    found = {cat.id: cat for cat in categories}
    missing = category_ids - set(found.keys())
    if missing:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="One or more selected vendor categories do not exist or are inactive.",
        )
    return found


def serialize_event(event: Event, optimization_runs_count: int = 0) -> EventOut:
    reqs = [
        EventRequirementOut(
            id=req.id,
            event_id=req.event_id,
            category_id=req.category_id,
            category_name=req.category.name if req.category else None,
            category_slug=req.category.slug if req.category else None,
            allocated_budget=req.allocated_budget,
            priority_weight=req.priority_weight,
            notes=req.notes,
            created_at=req.created_at,
        )
        for req in sorted(event.requirements, key=lambda r: (r.category.name if r.category else ""))
    ]
    return EventOut(
        id=event.id,
        customer_profile_id=event.customer_profile_id,
        event_name=event.event_name,
        event_type=event.event_type,
        event_date=event.event_date,
        start_time=event.start_time,
        end_time=event.end_time,
        location=event.location,
        city=event.city,
        state=event.state,
        country=event.country,
        guest_count=event.guest_count,
        total_budget=event.total_budget,
        additional_requirements=event.additional_requirements,
        planning_preferences=dict(event.planning_preferences or {}),
        status=event.status,
        requirements=reqs,
        optimization_runs_count=optimization_runs_count,
        created_at=event.created_at,
        updated_at=event.updated_at,
    )


def get_owned_event_or_404(
    db: Session, customer_profile: CustomerProfile, event_id: uuid.UUID
) -> Event:
    event = (
        db.execute(
            select(Event)
            .options(
                selectinload(Event.requirements).joinedload(EventRequirement.category),
            )
            .where(
                Event.id == event_id,
                Event.customer_profile_id == customer_profile.id,
            )
        )
        .scalars()
        .unique()
        .one_or_none()
    )
    if event is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Event not found.",
        )
    return event


def _get_runs_count(db: Session, event_id: uuid.UUID) -> int:
    return db.execute(
        select(func.count(OptimizationRun.id)).where(OptimizationRun.event_id == event_id)
    ).scalar_one()


def create_event(
    db: Session, customer_profile: CustomerProfile, payload: EventCreateRequest
) -> EventOut:
    _validate_categories_exist(db, payload.required_categories)

    event = Event(
        customer_profile_id=customer_profile.id,
        event_name=payload.event_name,
        event_type=payload.event_type.strip() if payload.event_type else None,
        event_date=payload.event_date,
        start_time=payload.start_time,
        end_time=payload.end_time,
        location=payload.location,
        city=payload.city.strip() if payload.city else None,
        state=payload.state.strip() if payload.state else None,
        country=payload.country.strip() if payload.country else None,
        guest_count=payload.guest_count,
        total_budget=payload.total_budget,
        additional_requirements=payload.additional_requirements.strip()
        if payload.additional_requirements
        else None,
        planning_preferences=payload.planning_preferences or {},
        status=EventStatus.PLANNING,
    )
    db.add(event)
    db.flush()

    for req in payload.required_categories:
        db.add(
            EventRequirement(
                event_id=event.id,
                category_id=req.category_id,
                allocated_budget=req.allocated_budget,
                priority_weight=req.priority_weight,
                notes=req.notes.strip() if req.notes else None,
            )
        )

    db.commit()
    hydrated = get_owned_event_or_404(db, customer_profile, event.id)
    return serialize_event(hydrated, optimization_runs_count=0)


def list_customer_events(db: Session, customer_profile: CustomerProfile) -> list[EventOut]:
    events = (
        db.execute(
            select(Event)
            .options(selectinload(Event.requirements).joinedload(EventRequirement.category))
            .where(Event.customer_profile_id == customer_profile.id)
            .order_by(Event.event_date.asc(), Event.created_at.desc())
        )
        .scalars()
        .unique()
        .all()
    )
    if not events:
        return []

    event_ids = [ev.id for ev in events]
    run_counts_rows = db.execute(
        select(OptimizationRun.event_id, func.count(OptimizationRun.id))
        .where(OptimizationRun.event_id.in_(event_ids))
        .group_by(OptimizationRun.event_id)
    ).all()
    run_counts = {row[0]: row[1] for row in run_counts_rows}
    return [serialize_event(ev, run_counts.get(ev.id, 0)) for ev in events]


def get_event_detail(
    db: Session, customer_profile: CustomerProfile, event_id: uuid.UUID
) -> EventOut:
    event = get_owned_event_or_404(db, customer_profile, event_id)
    return serialize_event(event, _get_runs_count(db, event.id))


def update_event(
    db: Session,
    customer_profile: CustomerProfile,
    event_id: uuid.UUID,
    payload: EventUpdateRequest,
) -> EventOut:
    event = get_owned_event_or_404(db, customer_profile, event_id)

    if payload.event_name is not None:
        cleaned = payload.event_name.strip()
        if len(cleaned) < 2:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail="event_name must be at least 2 characters.",
            )
        event.event_name = cleaned

    if payload.event_type is not None:
        event.event_type = payload.event_type.strip() or None
    if payload.event_date is not None:
        event.event_date = payload.event_date
    if payload.start_time is not None:
        event.start_time = payload.start_time
    if payload.end_time is not None:
        event.end_time = payload.end_time

    if event.start_time and event.end_time and event.start_time >= event.end_time:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="start_time must be earlier than end_time.",
        )

    if payload.location is not None:
        cleaned_loc = payload.location.strip()
        if len(cleaned_loc) < 2:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail="location must be at least 2 characters.",
            )
        event.location = cleaned_loc

    for field in ("city", "state", "country", "additional_requirements"):
        val = getattr(payload, field)
        if val is not None:
            setattr(event, field, val.strip() or None)

    if payload.guest_count is not None:
        event.guest_count = payload.guest_count
    if payload.total_budget is not None:
        event.total_budget = payload.total_budget
    if payload.planning_preferences is not None:
        event.planning_preferences = payload.planning_preferences
    if payload.status is not None:
        event.status = payload.status

    if payload.required_categories is not None:
        _replace_event_requirements(db, event, payload.required_categories)

    db.commit()
    hydrated = get_owned_event_or_404(db, customer_profile, event.id)
    return serialize_event(hydrated, _get_runs_count(db, event.id))


def _replace_event_requirements(
    db: Session, event: Event, requirements: list[EventRequirementInput]
) -> None:
    seen: set[uuid.UUID] = set()
    for req in requirements:
        if req.category_id in seen:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail="Duplicate category_id in required_categories.",
            )
        seen.add(req.category_id)

    _validate_categories_exist(db, requirements)

    for existing in list(event.requirements):
        db.delete(existing)
    db.flush()

    for req in requirements:
        db.add(
            EventRequirement(
                event_id=event.id,
                category_id=req.category_id,
                allocated_budget=req.allocated_budget,
                priority_weight=req.priority_weight,
                notes=req.notes.strip() if req.notes else None,
            )
        )


def update_event_requirements(
    db: Session,
    customer_profile: CustomerProfile,
    event_id: uuid.UUID,
    requirements: list[EventRequirementInput],
) -> list[EventRequirementOut]:
    event = get_owned_event_or_404(db, customer_profile, event_id)
    _replace_event_requirements(db, event, requirements)
    db.commit()
    hydrated = get_owned_event_or_404(db, customer_profile, event.id)
    return serialize_event(hydrated).requirements


def delete_event(
    db: Session, customer_profile: CustomerProfile, event_id: uuid.UUID
) -> None:
    event = get_owned_event_or_404(db, customer_profile, event_id)
    if event.status == EventStatus.ARCHIVED:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Archived events cannot be deleted.",
        )
    dependent_booking = db.execute(
        select(Booking.id).where(
            Booking.event_id == event.id,
            Booking.status.not_in([BookingStatus.CANCELLED, BookingStatus.REJECTED]),
        )
    ).scalar_one_or_none()
    if dependent_booking is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Cannot delete an event that has active or completed bookings.",
        )
    db.delete(event)
    db.commit()
