import uuid
from datetime import date, datetime, time
from decimal import Decimal
from typing import Any

from pydantic import BaseModel, Field, model_validator


class TrustFactorBreakdownOut(BaseModel):
    factor: str
    score: Decimal
    weight: float
    weighted_contribution: Decimal
    has_real_data: bool
    basis: str


class VendorTrustScoreOut(BaseModel):
    vendor_id: uuid.UUID
    business_name: str
    verification_status: str
    composite_trust_score: Decimal
    meets_min_threshold: bool
    min_threshold_used: Decimal
    data_completeness_ratio: Decimal
    verification_proof_score: Decimal
    past_performance_score: Decimal
    service_quality_score: Decimal
    reputation_score: Decimal
    reliability_score: Decimal
    past_event_results_score: Decimal
    weights: dict[str, float]
    factors: list[TrustFactorBreakdownOut] = Field(default_factory=list)
    calculation_details: dict[str, Any] = Field(default_factory=dict)
    calculated_at: datetime


class PairwiseCompatibilityOut(BaseModel):
    vendor_a_id: uuid.UUID
    vendor_a_name: str
    vendor_b_id: uuid.UUID
    vendor_b_name: str
    service_coordination_score: Decimal
    time_compatibility_score: Decimal
    location_compatibility_score: Decimal
    operational_suitability_score: Decimal
    overall_compatibility_score: Decimal
    is_compatible: bool
    conflict_flags: list[str] = Field(default_factory=list)
    calculation_details: dict[str, Any] = Field(default_factory=dict)


class BundleCompatibilityRequest(BaseModel):
    vendor_ids: list[uuid.UUID] = Field(..., min_length=2)
    event_date: date | None = None
    event_start_time: time | None = None
    event_end_time: time | None = None
    event_city: str | None = Field(default=None, max_length=100)
    event_state: str | None = Field(default=None, max_length=100)
    guest_count: int | None = Field(default=None, gt=0)

    @model_validator(mode="after")
    def validate_unique_vendors(self):
        if len(set(self.vendor_ids)) < 2:
            raise ValueError("Provide at least 2 distinct vendor IDs.")
        return self


class BundleCompatibilityOut(BaseModel):
    vendor_ids: list[uuid.UUID]
    overall_compatibility_score: Decimal
    pairwise_scores: list[PairwiseCompatibilityOut]
    incompatible_pairs: list[PairwiseCompatibilityOut]
    conflicts: list[str]
