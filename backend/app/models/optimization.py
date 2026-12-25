import uuid
from datetime import datetime, timezone
from decimal import Decimal
from typing import TYPE_CHECKING, Any

from sqlalchemy import (
    Boolean,
    DateTime,
    Enum as SAEnum,
    ForeignKey,
    Integer,
    JSON,
    Numeric,
    String,
    Text,
    Uuid,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base
from app.models.enums import OptimizationStatus

if TYPE_CHECKING:
    from app.models.event import Event
    from app.models.vendor_category import VendorCategory
    from app.models.vendor_profile import VendorProfile


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class OptimizationRun(Base):
    """Metadata and convergence log for a single GA vendor-bundle optimization execution."""

    __tablename__ = "optimization_runs"

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    event_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("events.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    request_fingerprint: Mapped[str | None] = mapped_column(String(64), nullable=True, index=True)
    status: Mapped[OptimizationStatus] = mapped_column(
        SAEnum(
            OptimizationStatus,
            name="optimization_status",
            values_callable=lambda enum_cls: [member.value for member in enum_cls],
        ),
        nullable=False,
        index=True,
    )

    population_size: Mapped[int] = mapped_column(Integer, nullable=False)
    generations: Mapped[int] = mapped_column(Integer, nullable=False)
    crossover_prob: Mapped[Decimal] = mapped_column(Numeric(4, 3), nullable=False)
    mutation_prob: Mapped[Decimal] = mapped_column(Numeric(4, 3), nullable=False)
    min_trust_threshold: Mapped[Decimal] = mapped_column(Numeric(4, 3), nullable=False)
    weights_json: Mapped[dict[str, float]] = mapped_column(JSON, nullable=False, default=dict)
    random_seed: Mapped[int | None] = mapped_column(Integer, nullable=True)

    execution_time_ms: Mapped[Decimal] = mapped_column(
        Numeric(10, 2), nullable=False, default=Decimal("0.00")
    )
    eligible_vendors_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    filtered_out_trust_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    feasible_bundles_found: Mapped[int] = mapped_column(Integer, nullable=False, default=0)

    convergence_history: Mapped[list[dict[str, Any]]] = mapped_column(
        JSON, nullable=False, default=list
    )
    diagnostic_message: Mapped[str | None] = mapped_column(Text, nullable=True)

    blockchain_hash: Mapped[str | None] = mapped_column(String(64), nullable=True, index=True)
    blockchain_block_index: Mapped[int | None] = mapped_column(Integer, nullable=True)
    blockchain_status: Mapped[str | None] = mapped_column(String(32), nullable=True)

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utcnow, server_default=func.now()
    )

    event: Mapped["Event"] = relationship("Event", back_populates="optimization_runs")
    bundles: Mapped[list["OptimizationBundle"]] = relationship(
        "OptimizationBundle",
        back_populates="run",
        cascade="all, delete-orphan",
        passive_deletes=True,
        order_by="OptimizationBundle.rank.asc()",
    )


class OptimizationBundle(Base):
    """A single ranked feasible vendor bundle produced by an OptimizationRun."""

    __tablename__ = "optimization_bundles"

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    run_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("optimization_runs.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    rank: Mapped[int] = mapped_column(Integer, nullable=False)

    fitness_score: Mapped[Decimal] = mapped_column(Numeric(6, 4), nullable=False)
    trust_score: Mapped[Decimal] = mapped_column(Numeric(4, 3), nullable=False)
    quality_score: Mapped[Decimal] = mapped_column(Numeric(4, 3), nullable=False)
    compatibility_score: Mapped[Decimal] = mapped_column(Numeric(4, 3), nullable=False)
    normalized_cost: Mapped[Decimal] = mapped_column(Numeric(4, 3), nullable=False)
    operational_risk: Mapped[Decimal] = mapped_column(Numeric(4, 3), nullable=False)

    total_cost: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    remaining_budget: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    is_valid: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)

    constraint_results: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False, default=dict)
    score_explanation: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False, default=dict)

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utcnow, server_default=func.now()
    )

    run: Mapped["OptimizationRun"] = relationship("OptimizationRun", back_populates="bundles")
    items: Mapped[list["OptimizationBundleItem"]] = relationship(
        "OptimizationBundleItem",
        back_populates="bundle",
        cascade="all, delete-orphan",
        passive_deletes=True,
    )


class OptimizationBundleItem(Base):
    """Individual vendor + service/package selection inside an OptimizationBundle."""

    __tablename__ = "optimization_bundle_items"

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    bundle_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("optimization_bundles.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    vendor_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("vendor_profiles.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    category_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("vendor_categories.id", ondelete="RESTRICT"),
        nullable=False,
    )
    offering_type: Mapped[str] = mapped_column(String(20), nullable=False)  # "service" | "package"
    offering_id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), nullable=False)
    offering_title: Mapped[str] = mapped_column(String(160), nullable=False)
    unit_price: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    pricing_unit: Mapped[str] = mapped_column(String(30), nullable=False)
    estimated_price: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)

    bundle: Mapped["OptimizationBundle"] = relationship("OptimizationBundle", back_populates="items")
    vendor: Mapped["VendorProfile"] = relationship("VendorProfile")
    category: Mapped["VendorCategory"] = relationship("VendorCategory")
