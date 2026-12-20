import uuid
from datetime import date, time

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.core.dependencies import get_current_user, require_admin
from app.db.session import get_db
from app.models.enums import AccountStatus, UserRole, VendorVerificationStatus
from app.models.user import User
from app.models.vendor_profile import VendorProfile
from app.schemas.intelligence import (
    BundleCompatibilityOut,
    BundleCompatibilityRequest,
    PairwiseCompatibilityOut,
    VendorTrustScoreOut,
)
from app.services import compatibility_engine, trust_engine

router = APIRouter()


@router.get("/vendors/{vendor_id}/trust", response_model=VendorTrustScoreOut)
def get_vendor_trust_score(
    vendor_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> VendorTrustScoreOut:
    """Retrieve a vendor's trust score and factor breakdown with role-scoped visibility."""
    vendor = db.get(VendorProfile, vendor_id)
    if vendor is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Vendor not found.")

    if current_user.role == UserRole.VENDOR and (
        current_user.vendor_profile is None or current_user.vendor_profile.id != vendor.id
    ):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Vendors may only view their own trust score.",
        )

    if current_user.role == UserRole.CUSTOMER:
        owner = vendor.user
        if (
            vendor.verification_status != VendorVerificationStatus.APPROVED
            or owner is None
            or owner.account_status != AccountStatus.ACTIVE
        ):
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Approved vendor not found.",
            )

    return trust_engine.get_or_calculate_vendor_trust(db, vendor.id)


@router.post("/vendors/{vendor_id}/trust/recalculate", response_model=VendorTrustScoreOut)
def recalculate_vendor_trust_score(
    vendor_id: uuid.UUID,
    _: User = Depends(require_admin),
    db: Session = Depends(get_db),
) -> VendorTrustScoreOut:
    """Admin-only recalculation of a vendor's multidimensional trust score."""
    try:
        return trust_engine.calculate_and_persist_vendor_trust(db, vendor_id)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc


@router.get("/compatibility/pair", response_model=PairwiseCompatibilityOut)
def get_pairwise_compatibility(
    vendor_a_id: uuid.UUID = Query(...),
    vendor_b_id: uuid.UUID = Query(...),
    event_date: date | None = Query(default=None),
    event_start_time: time | None = Query(default=None),
    event_end_time: time | None = Query(default=None),
    event_city: str | None = Query(default=None, max_length=100),
    event_state: str | None = Query(default=None, max_length=100),
    guest_count: int | None = Query(default=None, gt=0),
    _: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> PairwiseCompatibilityOut:
    """Compute pairwise compatibility between two distinct vendors."""
    if vendor_a_id == vendor_b_id:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="vendor_a_id and vendor_b_id must be distinct.",
        )

    vendors = compatibility_engine.load_vendors_by_ids(db, [vendor_a_id, vendor_b_id])
    if len(vendors) != 2:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="One or both vendors were not found.",
        )

    pair = compatibility_engine.evaluate_pairwise_compatibility(
        vendors[0],
        vendors[1],
        event_date=event_date,
        event_start_time=event_start_time,
        event_end_time=event_end_time,
        event_city=event_city,
        event_state=event_state,
        guest_count=guest_count,
    )
    compatibility_engine.persist_pairwise_compatibility(db, pair)
    return pair


@router.post("/compatibility/bundle", response_model=BundleCompatibilityOut)
def evaluate_bundle_compatibility(
    payload: BundleCompatibilityRequest,
    _: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> BundleCompatibilityOut:
    """Evaluate pairwise & overall compatibility for a selected vendor bundle."""
    unique_ids = list(dict.fromkeys(payload.vendor_ids))
    vendors = compatibility_engine.load_vendors_by_ids(db, unique_ids)
    if len(vendors) != len(unique_ids):
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="One or more vendors in vendor_ids were not found.",
        )

    return compatibility_engine.evaluate_bundle_compatibility(
        vendors,
        event_date=payload.event_date,
        event_start_time=payload.event_start_time,
        event_end_time=payload.event_end_time,
        event_city=payload.event_city,
        event_state=payload.event_state,
        guest_count=payload.guest_count,
    )
