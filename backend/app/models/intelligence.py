import uuid
from datetime import datetime, timezone
from decimal import Decimal
from typing import TYPE_CHECKING, Any

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    DateTime,
    ForeignKey,
    JSON,
    Numeric,
    UniqueConstraint,
    Uuid,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base

if TYPE_CHECKING:
    from app.models.vendor_profile import VendorProfile


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class VendorTrustMetric(Base):
    """Persisted multidimensional trust score & audit breakdown for a Vendor."""

    __tablename__ = "trust_metrics"

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    vendor_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("vendor_profiles.id", ondelete="CASCADE"),
        unique=True,
        nullable=False,
        index=True,
    )

    verification_proof_score: Mapped[Decimal] = mapped_column(Numeric(4, 3), nullable=False)
    past_performance_score: Mapped[Decimal] = mapped_column(Numeric(4, 3), nullable=False)
    service_quality_score: Mapped[Decimal] = mapped_column(Numeric(4, 3), nullable=False)
    reputation_score: Mapped[Decimal] = mapped_column(Numeric(4, 3), nullable=False)
    reliability_score: Mapped[Decimal] = mapped_column(Numeric(4, 3), nullable=False)
    past_event_results_score: Mapped[Decimal] = mapped_column(Numeric(4, 3), nullable=False)

    composite_trust_score: Mapped[Decimal] = mapped_column(Numeric(4, 3), nullable=False, index=True)
    meets_min_threshold: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=False, server_default="false"
    )
    min_threshold_used: Mapped[Decimal] = mapped_column(
        Numeric(4, 3), nullable=False, default=Decimal("0.600"), server_default="0.600"
    )
    data_completeness_ratio: Mapped[Decimal] = mapped_column(
        Numeric(4, 3), nullable=False, default=Decimal("0.000"), server_default="0.000"
    )

    weights_json: Mapped[dict[str, float]] = mapped_column(JSON, nullable=False, default=dict)
    calculation_details: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False, default=dict)

    calculated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utcnow, server_default=func.now()
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utcnow, server_default=func.now()
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=utcnow,
        onupdate=utcnow,
        server_default=func.now(),
    )

    vendor: Mapped["VendorProfile"] = relationship("VendorProfile", back_populates="trust_metric")


class VendorCompatibility(Base):
    """Persisted pairwise compatibility evaluation between two distinct vendors."""

    __tablename__ = "vendor_compatibility"
    __table_args__ = (
        UniqueConstraint("vendor_a_id", "vendor_b_id", name="uq_vendor_compatibility_pair"),
        CheckConstraint("vendor_a_id < vendor_b_id", name="ck_vendor_compatibility_order"),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    vendor_a_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("vendor_profiles.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    vendor_b_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("vendor_profiles.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )

    service_coordination_score: Mapped[Decimal] = mapped_column(Numeric(4, 3), nullable=False)
    time_compatibility_score: Mapped[Decimal] = mapped_column(Numeric(4, 3), nullable=False)
    location_compatibility_score: Mapped[Decimal] = mapped_column(Numeric(4, 3), nullable=False)
    operational_suitability_score: Mapped[Decimal] = mapped_column(Numeric(4, 3), nullable=False)
    overall_compatibility_score: Mapped[Decimal] = mapped_column(Numeric(4, 3), nullable=False)

    conflict_flags: Mapped[list[str]] = mapped_column(JSON, nullable=False, default=list)
    calculation_details: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False, default=dict)

    calculated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utcnow, server_default=func.now()
    )

    vendor_a: Mapped["VendorProfile"] = relationship("VendorProfile", foreign_keys=[vendor_a_id])
    vendor_b: Mapped["VendorProfile"] = relationship("VendorProfile", foreign_keys=[vendor_b_id])
