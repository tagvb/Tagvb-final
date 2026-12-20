"""TAG-VB Pairwise & Bundle Vendor Compatibility Engine (Part 8).

Evaluates vendor pairs across four normalized [0, 1] dimensions:
  1. service_coordination  (weight 0.30): Complementary vs. duplicate categories & event workflow fit.
  2. time_compatibility    (weight 0.25): Availability overlap / scheduling conflicts on event date.
  3. location_compatibility(weight 0.25): Shared city/state/country & service radius coverage.
  4. operational_suitability(weight 0.20): Capacity compatibility, active status, booking acceptance.

Missing compatibility evidence never defaults to 1.0 (perfect); conservative neutral scores
are used and flagged in `calculation_details`.
"""

import uuid
from datetime import date, datetime, time, timezone
from decimal import Decimal
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload, selectinload

from app.models.enums import AccountStatus, AvailabilityStatus
from app.models.intelligence import VendorCompatibility
from app.models.vendor_profile import VendorProfile
from app.schemas.intelligence import BundleCompatibilityOut, PairwiseCompatibilityOut

COORD_WEIGHT = 0.30
TIME_WEIGHT = 0.25
LOCATION_WEIGHT = 0.25
OPERATIONAL_WEIGHT = 0.20

MIN_PAIR_COMPATIBILITY = 0.50

# Complementary event-service pairings observed in multi-vendor event planning
COMPLEMENTARY_CATEGORY_PAIRS: set[frozenset[str]] = {
    frozenset({"catering", "venue"}),
    frozenset({"catering", "decoration"}),
    frozenset({"decoration", "venue"}),
    frozenset({"decoration", "florist"}),
    frozenset({"decoration", "lighting-sound"}),
    frozenset({"music-dj", "lighting-sound"}),
    frozenset({"music-dj", "venue"}),
    frozenset({"photography", "decoration"}),
    frozenset({"photography", "makeup-styling"}),
    frozenset({"photography", "lighting-sound"}),
    frozenset({"security", "venue"}),
    frozenset({"transportation", "venue"}),
}


def _clamp01(value: float) -> float:
    return max(0.0, min(1.0, float(value)))


def _d3(value: float) -> Decimal:
    return Decimal(f"{_clamp01(value):.3f}")


def _category_slug(vendor: VendorProfile) -> str | None:
    if vendor.category and vendor.category.slug:
        return vendor.category.slug.lower()
    if vendor.primary_category:
        return vendor.primary_category.strip().lower().replace(" & ", "-").replace(" ", "-")
    return None


def _vendor_slot_for_date(
    vendor: VendorProfile,
    event_date: date,
    start_time: time | None = None,
    end_time: time | None = None,
) -> tuple[bool | None, str]:
    """Return (is_available_or_None_if_unknown, explanation)."""
    day_slots = [s for s in (vendor.availability_slots or []) if s.available_date == event_date]
    if not day_slots:
        return None, "No availability entry published for event date"

    for slot in day_slots:
        overlaps = True
        if start_time is not None and end_time is not None:
            overlaps = start_time < slot.end_time and end_time > slot.start_time
        if not overlaps:
            continue
        if slot.status in (AvailabilityStatus.UNAVAILABLE, AvailabilityStatus.BOOKED):
            return False, f"Slot {slot.status.value} on {event_date}"
        if slot.status == AvailabilityStatus.AVAILABLE:
            return True, f"Available on {event_date}"

    return None, "No matching time window on event date"


def evaluate_pairwise_compatibility(
    vendor_a: VendorProfile,
    vendor_b: VendorProfile,
    *,
    event_date: date | None = None,
    event_start_time: time | None = None,
    event_end_time: time | None = None,
    event_city: str | None = None,
    event_state: str | None = None,
    guest_count: int | None = None,
) -> PairwiseCompatibilityOut:
    """Compute normalized [0, 1] pairwise compatibility between two distinct vendors."""
    if vendor_a.id == vendor_b.id:
        raise ValueError("Cannot evaluate pairwise compatibility of a vendor with itself.")

    # Maintain deterministic ordering (a < b)
    if str(vendor_a.id) > str(vendor_b.id):
        vendor_a, vendor_b = vendor_b, vendor_a

    conflicts: list[str] = []
    details: dict[str, Any] = {}

    # 1. Service Coordination
    slug_a = _category_slug(vendor_a)
    slug_b = _category_slug(vendor_b)
    if not slug_a or not slug_b:
        coord_score = 0.50
        details["service_coordination"] = "Missing category metadata (neutral 0.50)"
    elif slug_a == slug_b:
        coord_score = 0.35
        conflicts.append(f"Same primary category ({slug_a}) may indicate redundant coverage.")
        details["service_coordination"] = f"Duplicate primary category '{slug_a}'"
    elif frozenset({slug_a, slug_b}) in COMPLEMENTARY_CATEGORY_PAIRS:
        coord_score = 0.90
        details["service_coordination"] = f"Complementary pair ({slug_a} + {slug_b})"
    else:
        coord_score = 0.68
        details["service_coordination"] = f"Distinct compatible categories ({slug_a} + {slug_b})"

    # 2. Time Compatibility
    if event_date is None:
        time_score = 0.55
        details["time_compatibility"] = "No event date supplied (neutral 0.55)"
    else:
        avail_a, msg_a = _vendor_slot_for_date(vendor_a, event_date, event_start_time, event_end_time)
        avail_b, msg_b = _vendor_slot_for_date(vendor_b, event_date, event_start_time, event_end_time)
        if avail_a is False or avail_b is False:
            time_score = 0.0
            if avail_a is False:
                conflicts.append(f"{vendor_a.business_name}: {msg_a}")
            if avail_b is False:
                conflicts.append(f"{vendor_b.business_name}: {msg_b}")
            details["time_compatibility"] = f"Scheduling conflict ({msg_a}; {msg_b})"
        elif avail_a is True and avail_b is True:
            time_score = 0.95
            details["time_compatibility"] = f"Both vendors available on {event_date}"
        else:
            time_score = 0.55
            details["time_compatibility"] = f"Partial/unknown availability ({msg_a}; {msg_b})"

    # 3. Location Compatibility
    city_a = (vendor_a.city or "").strip().lower()
    city_b = (vendor_b.city or "").strip().lower()
    state_a = (vendor_a.state or "").strip().lower()
    state_b = (vendor_b.state or "").strip().lower()
    target_city = (event_city or "").strip().lower()
    target_state = (event_state or "").strip().lower()

    if not city_a or not city_b:
        loc_score = 0.50
        details["location_compatibility"] = "Missing vendor city data (neutral 0.50)"
    elif target_city:
        a_match_ev = city_a == target_city
        b_match_ev = city_b == target_city
        if a_match_ev and b_match_ev:
            loc_score = 0.95
            details["location_compatibility"] = f"Both vendors located in event city '{event_city}'"
        elif a_match_ev or b_match_ev:
            other_radius = vendor_b.service_radius_km if a_match_ev else vendor_a.service_radius_km
            if state_a and state_b and state_a == state_b and (other_radius or 0) >= 100:
                loc_score = 0.72
                details["location_compatibility"] = "One vendor local, partner travels within state"
            else:
                loc_score = 0.50
                details["location_compatibility"] = "One vendor outside event city (travel check needed)"
        elif target_state and state_a == target_state and state_b == target_state:
            loc_score = 0.65
            details["location_compatibility"] = f"Both vendors within event state '{event_state}'"
        else:
            loc_score = 0.25
            conflicts.append(
                f"Location mismatch: {vendor_a.city} / {vendor_b.city} vs event city {event_city}."
            )
            details["location_compatibility"] = "Vendors located outside event city/state"
    elif city_a == city_b:
        loc_score = 0.90
        details["location_compatibility"] = f"Both vendors operate in {vendor_a.city}"
    elif state_a and state_b and state_a == state_b:
        loc_score = 0.68
        details["location_compatibility"] = f"Same state ({vendor_a.state})"
    else:
        loc_score = 0.35
        conflicts.append(f"Cross-state vendors: {vendor_a.city} and {vendor_b.city}.")
        details["location_compatibility"] = "Different states/regions"

    # 4. Operational Suitability
    op_score = 0.80
    a_active = vendor_a.user is None or vendor_a.user.account_status == AccountStatus.ACTIVE
    b_active = vendor_b.user is None or vendor_b.user.account_status == AccountStatus.ACTIVE
    if not (a_active and b_active):
        op_score = 0.0
        conflicts.append("One or both vendors have inactive accounts.")
    elif not (vendor_a.is_accepting_bookings and vendor_b.is_accepting_bookings):
        op_score = 0.15
        conflicts.append("One or both vendors are not currently accepting bookings.")
    elif guest_count is not None:
        a_caps = [
            s.max_capacity for s in (vendor_a.services or []) if s.is_active and s.max_capacity
        ] + [p.max_guests for p in (vendor_a.packages or []) if p.is_active and p.max_guests]
        b_caps = [
            s.max_capacity for s in (vendor_b.services or []) if s.is_active and s.max_capacity
        ] + [p.max_guests for p in (vendor_b.packages or []) if p.is_active and p.max_guests]
        a_ok = (not a_caps) or max(a_caps) >= guest_count
        b_ok = (not b_caps) or max(b_caps) >= guest_count
        if a_ok and b_ok:
            op_score = 0.90 if (a_caps and b_caps) else 0.70
            details["operational_suitability"] = (
                f"Both vendors support {guest_count} guests"
                if (a_caps and b_caps)
                else "Capacity data partial (neutral-positive 0.70)"
            )
        else:
            op_score = 0.20
            conflicts.append(f"Guest count ({guest_count}) exceeds capacity for one or both vendors.")
            details["operational_suitability"] = "Capacity constraint violation"
    else:
        details["operational_suitability"] = "Both vendors active and accepting bookings"

    overall = _clamp01(
        COORD_WEIGHT * coord_score
        + TIME_WEIGHT * time_score
        + LOCATION_WEIGHT * loc_score
        + OPERATIONAL_WEIGHT * op_score
    )
    has_blocking_conflict = time_score == 0.0 or op_score == 0.0 or overall < MIN_PAIR_COMPATIBILITY

    return PairwiseCompatibilityOut(
        vendor_a_id=vendor_a.id,
        vendor_a_name=vendor_a.business_name,
        vendor_b_id=vendor_b.id,
        vendor_b_name=vendor_b.business_name,
        service_coordination_score=_d3(coord_score),
        time_compatibility_score=_d3(time_score),
        location_compatibility_score=_d3(loc_score),
        operational_suitability_score=_d3(op_score),
        overall_compatibility_score=_d3(overall),
        is_compatible=not has_blocking_conflict,
        conflict_flags=conflicts,
        calculation_details=details,
    )


def build_compatibility_matrix(
    vendors: list[VendorProfile],
    *,
    event_date: date | None = None,
    event_start_time: time | None = None,
    event_end_time: time | None = None,
    event_city: str | None = None,
    event_state: str | None = None,
    guest_count: int | None = None,
) -> dict[tuple[uuid.UUID, uuid.UUID], PairwiseCompatibilityOut]:
    """Build symmetric lookup dict mapping (id_a, id_b) -> PairwiseCompatibilityOut."""
    matrix: dict[tuple[uuid.UUID, uuid.UUID], PairwiseCompatibilityOut] = {}
    for i in range(len(vendors)):
        for j in range(i + 1, len(vendors)):
            pair = evaluate_pairwise_compatibility(
                vendors[i],
                vendors[j],
                event_date=event_date,
                event_start_time=event_start_time,
                event_end_time=event_end_time,
                event_city=event_city,
                event_state=event_state,
                guest_count=guest_count,
            )
            matrix[(pair.vendor_a_id, pair.vendor_b_id)] = pair
            matrix[(pair.vendor_b_id, pair.vendor_a_id)] = pair
    return matrix


def evaluate_bundle_compatibility(
    vendors: list[VendorProfile],
    *,
    event_date: date | None = None,
    event_start_time: time | None = None,
    event_end_time: time | None = None,
    event_city: str | None = None,
    event_state: str | None = None,
    guest_count: int | None = None,
) -> BundleCompatibilityOut:
    """Evaluate compatibility across an entire vendor bundle."""
    if len(vendors) == 1:
        # Single-vendor bundle has no inter-vendor friction (neutral-high 0.85, never fabricated 1.0)
        return BundleCompatibilityOut(
            vendor_ids=[vendors[0].id],
            overall_compatibility_score=_d3(0.85),
            pairwise_scores=[],
            incompatible_pairs=[],
            conflicts=[],
        )

    pairwise: list[PairwiseCompatibilityOut] = []
    incompatible: list[PairwiseCompatibilityOut] = []
    all_conflicts: list[str] = []

    for i in range(len(vendors)):
        for j in range(i + 1, len(vendors)):
            pair = evaluate_pairwise_compatibility(
                vendors[i],
                vendors[j],
                event_date=event_date,
                event_start_time=event_start_time,
                event_end_time=event_end_time,
                event_city=event_city,
                event_state=event_state,
                guest_count=guest_count,
            )
            pairwise.append(pair)
            if not pair.is_compatible:
                incompatible.append(pair)
            for flag in pair.conflict_flags:
                if flag not in all_conflicts:
                    all_conflicts.append(flag)

    overall = (
        sum(float(p.overall_compatibility_score) for p in pairwise) / len(pairwise)
        if pairwise
        else 0.0
    )

    return BundleCompatibilityOut(
        vendor_ids=[v.id for v in vendors],
        overall_compatibility_score=_d3(overall),
        pairwise_scores=pairwise,
        incompatible_pairs=incompatible,
        conflicts=all_conflicts,
    )


def persist_pairwise_compatibility(db: Session, pair: PairwiseCompatibilityOut) -> VendorCompatibility:
    existing = db.execute(
        select(VendorCompatibility).where(
            VendorCompatibility.vendor_a_id == pair.vendor_a_id,
            VendorCompatibility.vendor_b_id == pair.vendor_b_id,
        )
    ).scalar_one_or_none()
    if existing is None:
        existing = VendorCompatibility(
            vendor_a_id=pair.vendor_a_id,
            vendor_b_id=pair.vendor_b_id,
        )
        db.add(existing)

    existing.service_coordination_score = pair.service_coordination_score
    existing.time_compatibility_score = pair.time_compatibility_score
    existing.location_compatibility_score = pair.location_compatibility_score
    existing.operational_suitability_score = pair.operational_suitability_score
    existing.overall_compatibility_score = pair.overall_compatibility_score
    existing.conflict_flags = pair.conflict_flags
    existing.calculation_details = pair.calculation_details
    existing.calculated_at = datetime.now(timezone.utc)
    db.commit()
    db.refresh(existing)
    return existing


def load_vendors_by_ids(db: Session, vendor_ids: list[uuid.UUID]) -> list[VendorProfile]:
    return (
        db.execute(
            select(VendorProfile)
            .options(
                joinedload(VendorProfile.user),
                joinedload(VendorProfile.category),
                selectinload(VendorProfile.services),
                selectinload(VendorProfile.packages),
                selectinload(VendorProfile.availability_slots),
            )
            .where(VendorProfile.id.in_(vendor_ids))
        )
        .scalars()
        .unique()
        .all()
    )
