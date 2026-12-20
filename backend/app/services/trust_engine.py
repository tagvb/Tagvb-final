"""TAG-VB Multidimensional Vendor Trust Score Engine (Part 8).

Six normalized [0, 1] factors with configurable weights summing to 1.0:
  1. verification_proof  (default 0.25): Admin verification status + approved documents.
     Never claims blockchain verification (deferred to future phase).
  2. past_performance    (default 0.15): Derived from verified review ratings when available;
     conservative prior (0.40) when no booking/performance history exists yet.
  3. service_quality     (default 0.20): Real profile completeness, catalog offerings, portfolio
     media, and customer rating component when reviews exist.
  4. reputation          (default 0.15): Confidence-damped average customer rating; conservative
     prior (0.35) when no reviews exist.
  5. reliability         (default 0.15): Active account, booking acceptance toggle, and
     published upcoming availability dates.
  6. past_event_results  (default 0.10): Conservative prior (0.40) until booking outcomes exist.

Minimum Trust Threshold for GA optimization: 0.60 (configurable via MIN_TRUST_THRESHOLD).
"""

import math
import uuid
from dataclasses import dataclass
from datetime import date, datetime, timezone
from decimal import Decimal
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload, selectinload

from app.core.config import Settings, get_settings
from app.models.enums import (
    AccountStatus,
    AvailabilityStatus,
    DocumentReviewStatus,
    VendorVerificationStatus,
)
from app.models.intelligence import VendorTrustMetric
from app.models.vendor_profile import VendorProfile
from app.schemas.intelligence import TrustFactorBreakdownOut, VendorTrustScoreOut


def _clamp01(value: float) -> float:
    return max(0.0, min(1.0, float(value)))


def _d4(value: float) -> Decimal:
    return Decimal(f"{_clamp01(value):.3f}")


@dataclass(frozen=True)
class TrustWeights:
    verification_proof: float
    past_performance: float
    service_quality: float
    reputation: float
    reliability: float
    past_event_results: float

    @classmethod
    def from_settings(cls, settings: Settings | None = None) -> "TrustWeights":
        s = settings or get_settings()
        weights = cls(
            verification_proof=s.TRUST_W_VERIFICATION,
            past_performance=s.TRUST_W_PERFORMANCE,
            service_quality=s.TRUST_W_QUALITY,
            reputation=s.TRUST_W_REPUTATION,
            reliability=s.TRUST_W_RELIABILITY,
            past_event_results=s.TRUST_W_PAST_EVENTS,
        )
        weights.validate()
        return weights

    def validate(self) -> None:
        total = sum(self.as_dict().values())
        if not math.isclose(total, 1.0, abs_tol=1e-6):
            raise ValueError(f"Trust score weights must sum to 1.0 (got {total:.6f}).")
        for key, val in self.as_dict().items():
            if val < 0 or val > 1:
                raise ValueError(f"Trust weight '{key}' must be within [0, 1].")

    def as_dict(self) -> dict[str, float]:
        return {
            "verification_proof": self.verification_proof,
            "past_performance": self.past_performance,
            "service_quality": self.service_quality,
            "reputation": self.reputation,
            "reliability": self.reliability,
            "past_event_results": self.past_event_results,
        }


def compute_vendor_trust_scores(
    vendor: VendorProfile,
    *,
    weights: TrustWeights | None = None,
    min_threshold: float | None = None,
    reference_date: date | None = None,
) -> dict[str, Any]:
    """Pure, deterministic trust score calculation from real vendor records."""
    settings = get_settings()
    w = weights or TrustWeights.from_settings(settings)
    w.validate()
    threshold = settings.MIN_TRUST_THRESHOLD if min_threshold is None else min_threshold
    today = reference_date or date.today()

    # 1. Verification Proof (NO blockchain claims; strictly admin verification + docs)
    docs = list(vendor.verification_documents or [])
    approved_docs = sum(1 for d in docs if d.review_status == DocumentReviewStatus.APPROVED)
    submitted_docs = len(docs)

    if vendor.verification_status == VendorVerificationStatus.APPROVED:
        ver_base = 0.70
        ver_basis = "Admin verification approved"
        ver_has_real = True
    elif vendor.verification_status == VendorVerificationStatus.UNDER_REVIEW:
        ver_base = 0.35
        ver_basis = "Verification under admin review"
        ver_has_real = True
    elif vendor.verification_status == VendorVerificationStatus.PENDING:
        ver_base = 0.20
        ver_basis = "Verification pending admin review"
        ver_has_real = True
    else:
        ver_base = 0.0
        ver_basis = "Verification rejected"
        ver_has_real = True

    doc_bonus = min(approved_docs * 0.15, 0.30)
    verification_proof = _clamp01(ver_base + doc_bonus)
    if approved_docs > 0:
        ver_basis += f" (+{approved_docs} approved document(s))"
    elif submitted_docs > 0:
        ver_basis += f" ({submitted_docs} document(s) awaiting approval)"

    # 2. Past Performance (conservative prior when no completed event/review history)
    total_reviews = int(vendor.total_reviews or 0)
    avg_rating = float(vendor.average_rating or 0.0)
    if total_reviews > 0:
        past_performance = _clamp01(avg_rating / 5.0)
        perf_has_real = True
        perf_basis = f"Derived from {total_reviews} customer rating(s)"
    else:
        past_performance = 0.40
        perf_has_real = False
        perf_basis = "No historical booking/performance data yet (conservative baseline 0.40)"

    # 3. Service Quality (real profile/catalog/media completeness + rating when available)
    profile_checks = [
        bool(vendor.business_description and len(vendor.business_description.strip()) >= 15),
        bool(vendor.city),
        bool(vendor.business_phone),
        bool(vendor.business_email),
        vendor.years_experience is not None,
    ]
    profile_completeness = sum(profile_checks) / len(profile_checks)
    active_offerings = sum(1 for s in (vendor.services or []) if s.is_active) + sum(
        1 for p in (vendor.packages or []) if p.is_active
    )
    offering_signal = 1.0 if active_offerings >= 1 else 0.0
    portfolio_signal = 1.0 if len(vendor.portfolio_images or []) >= 1 else 0.0
    operational_quality = 0.45 * profile_completeness + 0.35 * offering_signal + 0.20 * portfolio_signal

    if total_reviews > 0:
        service_quality = _clamp01(0.60 * operational_quality + 0.40 * (avg_rating / 5.0))
        quality_basis = (
            f"Profile/catalog/portfolio completeness ({operational_quality:.2f}) + "
            f"customer rating ({avg_rating:.2f}/5)"
        )
    else:
        # Cap at 0.60 when unreviewed so missing reviews cannot yield a perfect score
        service_quality = _clamp01(0.60 * operational_quality)
        quality_basis = (
            f"Profile/catalog/portfolio completeness ({operational_quality:.2f}); "
            "no customer reviews yet (max 0.60)"
        )
    quality_has_real = True

    # 4. Reputation (confidence-damped rating; no reviews -> conservative baseline)
    if total_reviews > 0:
        confidence = min(total_reviews / 10.0, 1.0)
        raw_rep = avg_rating / 5.0
        reputation = _clamp01(confidence * raw_rep + (1.0 - confidence) * 0.45)
        rep_has_real = True
        rep_basis = f"Rating {avg_rating:.2f}/5 damped by review volume ({total_reviews} reviews)"
    else:
        reputation = 0.35
        rep_has_real = False
        rep_basis = "No customer reviews yet (conservative baseline 0.35)"

    # 5. Reliability (real account status, accepting bookings, published availability)
    is_active = vendor.user is not None and vendor.user.account_status == AccountStatus.ACTIVE
    upcoming_available = sum(
        1
        for slot in (vendor.availability_slots or [])
        if slot.status == AvailabilityStatus.AVAILABLE and slot.available_date >= today
    )
    if not is_active:
        reliability = 0.0
        rel_basis = "Account is not active"
    else:
        rel_score = 0.35
        if vendor.is_accepting_bookings:
            rel_score += 0.25
        if upcoming_available >= 1:
            rel_score += 0.20
        if upcoming_available >= 3:
            rel_score += 0.10
        if vendor.service_radius_km is not None:
            rel_score += 0.10
        reliability = _clamp01(rel_score)
        rel_basis = (
            f"Active account, accepting_bookings={vendor.is_accepting_bookings}, "
            f"{upcoming_available} upcoming open date(s)"
        )
    rel_has_real = True

    # 6. Past Event Results (no booking outcomes module yet)
    past_event_results = 0.40
    past_events_has_real = False
    past_events_basis = "Booking outcomes module not yet active (conservative baseline 0.40)"

    raw_factors = [
        ("verification_proof", verification_proof, w.verification_proof, ver_has_real, ver_basis),
        ("past_performance", past_performance, w.past_performance, perf_has_real, perf_basis),
        ("service_quality", service_quality, w.service_quality, quality_has_real, quality_basis),
        ("reputation", reputation, w.reputation, rep_has_real, rep_basis),
        ("reliability", reliability, w.reliability, rel_has_real, rel_basis),
        (
            "past_event_results",
            past_event_results,
            w.past_event_results,
            past_events_has_real,
            past_events_basis,
        ),
    ]

    composite = _clamp01(sum(score * weight for _, score, weight, _, _ in raw_factors))
    completeness = sum(1 for _, _, _, has_real, _ in raw_factors if has_real) / len(raw_factors)

    factors_detail = [
        {
            "factor": name,
            "score": round(_clamp01(score), 3),
            "weight": weight,
            "weighted_contribution": round(_clamp01(score) * weight, 4),
            "has_real_data": has_real,
            "basis": basis,
        }
        for name, score, weight, has_real, basis in raw_factors
    ]

    return {
        "verification_proof_score": _d4(verification_proof),
        "past_performance_score": _d4(past_performance),
        "service_quality_score": _d4(service_quality),
        "reputation_score": _d4(reputation),
        "reliability_score": _d4(reliability),
        "past_event_results_score": _d4(past_event_results),
        "composite_trust_score": _d4(composite),
        "meets_min_threshold": round(_clamp01(composite), 3) >= round(threshold, 3),
        "min_threshold_used": _d4(threshold),
        "data_completeness_ratio": _d4(completeness),
        "weights_json": w.as_dict(),
        "calculation_details": {
            "factors": factors_detail,
            "blockchain_verified": False,
            "note": (
                "Verification proof reflects admin verification status and approved documents only. "
                "Blockchain verification is outside current scope. Missing historical metrics use "
                "transparent conservative priors rather than fabricated scores."
            ),
        },
    }


def _load_vendor_for_trust(db: Session, vendor_id: uuid.UUID) -> VendorProfile | None:
    return (
        db.execute(
            select(VendorProfile)
            .options(
                joinedload(VendorProfile.user),
                selectinload(VendorProfile.verification_documents),
                selectinload(VendorProfile.services),
                selectinload(VendorProfile.packages),
                selectinload(VendorProfile.portfolio_images),
                selectinload(VendorProfile.availability_slots),
                joinedload(VendorProfile.trust_metric),
            )
            .where(VendorProfile.id == vendor_id)
        )
        .scalars()
        .unique()
        .one_or_none()
    )


def calculate_and_persist_vendor_trust(
    db: Session,
    vendor_id: uuid.UUID,
    *,
    weights: TrustWeights | None = None,
    min_threshold: float | None = None,
) -> VendorTrustScoreOut:
    """Compute, persist to `trust_metrics`, sync `vendor_profiles.trust_score`, and return."""
    vendor = _load_vendor_for_trust(db, vendor_id)
    if vendor is None:
        raise ValueError(f"Vendor '{vendor_id}' not found.")

    computed = compute_vendor_trust_scores(vendor, weights=weights, min_threshold=min_threshold)
    now = datetime.now(timezone.utc)

    metric = vendor.trust_metric
    if metric is None:
        metric = VendorTrustMetric(vendor_id=vendor.id)
        db.add(metric)

    metric.verification_proof_score = computed["verification_proof_score"]
    metric.past_performance_score = computed["past_performance_score"]
    metric.service_quality_score = computed["service_quality_score"]
    metric.reputation_score = computed["reputation_score"]
    metric.reliability_score = computed["reliability_score"]
    metric.past_event_results_score = computed["past_event_results_score"]
    metric.composite_trust_score = computed["composite_trust_score"]
    metric.meets_min_threshold = computed["meets_min_threshold"]
    metric.min_threshold_used = computed["min_threshold_used"]
    metric.data_completeness_ratio = computed["data_completeness_ratio"]
    metric.weights_json = computed["weights_json"]
    metric.calculation_details = computed["calculation_details"]
    metric.calculated_at = now

    vendor.trust_score = computed["composite_trust_score"]
    db.commit()
    db.refresh(metric)

    return _serialize_trust_metric(vendor, metric)


def _serialize_trust_metric(vendor: VendorProfile, metric: VendorTrustMetric) -> VendorTrustScoreOut:
    raw_factors = (metric.calculation_details or {}).get("factors", [])
    factors = [
        TrustFactorBreakdownOut(
            factor=f["factor"],
            score=Decimal(f"{f['score']:.3f}"),
            weight=f["weight"],
            weighted_contribution=Decimal(f"{f['weighted_contribution']:.4f}"),
            has_real_data=bool(f["has_real_data"]),
            basis=f["basis"],
        )
        for f in raw_factors
    ]
    return VendorTrustScoreOut(
        vendor_id=vendor.id,
        business_name=vendor.business_name,
        verification_status=vendor.verification_status.value,
        composite_trust_score=metric.composite_trust_score,
        meets_min_threshold=metric.meets_min_threshold,
        min_threshold_used=metric.min_threshold_used,
        data_completeness_ratio=metric.data_completeness_ratio,
        verification_proof_score=metric.verification_proof_score,
        past_performance_score=metric.past_performance_score,
        service_quality_score=metric.service_quality_score,
        reputation_score=metric.reputation_score,
        reliability_score=metric.reliability_score,
        past_event_results_score=metric.past_event_results_score,
        weights=dict(metric.weights_json or {}),
        factors=factors,
        calculation_details=dict(metric.calculation_details or {}),
        calculated_at=metric.calculated_at,
    )


def get_or_calculate_vendor_trust(
    db: Session, vendor_id: uuid.UUID, force_recalculate: bool = False
) -> VendorTrustScoreOut:
    vendor = _load_vendor_for_trust(db, vendor_id)
    if vendor is None:
        raise ValueError(f"Vendor '{vendor_id}' not found.")
    if vendor.trust_metric is None or force_recalculate:
        return calculate_and_persist_vendor_trust(db, vendor_id)
    return _serialize_trust_metric(vendor, vendor.trust_metric)


def recalculate_all_vendors_trust(db: Session) -> list[VendorTrustScoreOut]:
    vendor_ids = db.execute(select(VendorProfile.id)).scalars().all()
    results = []
    for vid in vendor_ids:
        results.append(calculate_and_persist_vendor_trust(db, vid))
    return results
