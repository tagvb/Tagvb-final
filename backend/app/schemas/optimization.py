import uuid
from datetime import datetime
from decimal import Decimal
from typing import Any

from pydantic import BaseModel, Field

from app.models.enums import OptimizationStatus


class OptimizationRunRequest(BaseModel):
    population_size: int | None = Field(default=None, ge=10, le=300)
    generations: int | None = Field(default=None, ge=1, le=500)
    crossover_prob: float | None = Field(default=None, ge=0.0, le=1.0)
    mutation_prob: float | None = Field(default=None, ge=0.0, le=1.0)
    min_trust_threshold: float | None = Field(default=None, ge=0.0, le=1.0)
    random_seed: int | None = None
    force_rerun: bool = False
    use_optimizations: bool = True
    early_stopping: bool = False
    early_stop_min_gen: int = Field(default=30, ge=10, le=200)
    early_stop_patience: int = Field(default=20, ge=5, le=100)
    early_stop_min_delta: float = Field(default=1e-4, ge=0.0, le=0.1)


class OptimizationBundleItemOut(BaseModel):
    id: uuid.UUID
    vendor_id: uuid.UUID
    vendor_name: str
    vendor_city: str | None = None
    category_id: uuid.UUID
    category_name: str
    offering_type: str
    offering_id: uuid.UUID
    offering_title: str
    unit_price: Decimal
    pricing_unit: str
    estimated_price: Decimal
    vendor_trust_score: Decimal | None = None
    vendor_rating: Decimal | None = None


class OptimizationBundleOut(BaseModel):
    id: uuid.UUID
    rank: int
    fitness_score: Decimal
    trust_score: Decimal
    quality_score: Decimal
    compatibility_score: Decimal
    normalized_cost: Decimal
    operational_risk: Decimal
    total_cost: Decimal
    remaining_budget: Decimal
    is_valid: bool
    constraint_results: dict[str, Any] = Field(default_factory=dict)
    score_explanation: dict[str, Any] = Field(default_factory=dict)
    items: list[OptimizationBundleItemOut] = Field(default_factory=list)


class OptimizationRunOut(BaseModel):
    id: uuid.UUID
    event_id: uuid.UUID
    status: OptimizationStatus
    population_size: int
    generations: int
    crossover_prob: Decimal
    mutation_prob: Decimal
    min_trust_threshold: Decimal
    weights_json: dict[str, float]
    random_seed: int | None = None
    execution_time_ms: Decimal
    eligible_vendors_count: int
    filtered_out_trust_count: int
    feasible_bundles_found: int
    convergence_history: list[dict[str, Any]] = Field(default_factory=list)
    diagnostic_message: str | None = None
    performance_metrics: dict[str, Any] | None = None
    blockchain: dict[str, Any] | None = None
    bundles: list[OptimizationBundleOut] = Field(default_factory=list)
    created_at: datetime
