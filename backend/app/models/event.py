import uuid
from datetime import date, datetime, time, timezone
from decimal import Decimal
from typing import TYPE_CHECKING, Any

from sqlalchemy import (
    Date,
    DateTime,
    Enum as SAEnum,
    ForeignKey,
    Integer,
    JSON,
    Numeric,
    String,
    Text,
    Time,
    UniqueConstraint,
    Uuid,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base
from app.models.enums import EventStatus

if TYPE_CHECKING:
    from app.models.customer_profile import CustomerProfile
    from app.models.optimization import OptimizationRun
    from app.models.vendor_category import VendorCategory


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class Event(Base):
    """Customer event planning record containing core constraints and preferences."""

    __tablename__ = "events"

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    customer_profile_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("customer_profiles.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    event_name: Mapped[str] = mapped_column(String(200), nullable=False)
    event_type: Mapped[str | None] = mapped_column(String(100), nullable=True)
    event_date: Mapped[date] = mapped_column(Date, nullable=False, index=True)
    start_time: Mapped[time | None] = mapped_column(Time, nullable=True)
    end_time: Mapped[time | None] = mapped_column(Time, nullable=True)

    location: Mapped[str] = mapped_column(String(255), nullable=False)
    city: Mapped[str | None] = mapped_column(String(100), nullable=True, index=True)
    state: Mapped[str | None] = mapped_column(String(100), nullable=True)
    country: Mapped[str | None] = mapped_column(String(100), nullable=True)

    guest_count: Mapped[int] = mapped_column(Integer, nullable=False)
    total_budget: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    additional_requirements: Mapped[str | None] = mapped_column(Text, nullable=True)
    planning_preferences: Mapped[dict[str, Any]] = mapped_column(
        JSON, nullable=False, default=dict
    )

    status: Mapped[EventStatus] = mapped_column(
        SAEnum(
            EventStatus,
            name="event_status",
            values_callable=lambda enum_cls: [member.value for member in enum_cls],
        ),
        nullable=False,
        default=EventStatus.PLANNING,
        server_default=EventStatus.PLANNING.value,
        index=True,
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

    customer_profile: Mapped["CustomerProfile"] = relationship(
        "CustomerProfile", back_populates="events"
    )
    requirements: Mapped[list["EventRequirement"]] = relationship(
        "EventRequirement",
        back_populates="event",
        cascade="all, delete-orphan",
        passive_deletes=True,
    )
    optimization_runs: Mapped[list["OptimizationRun"]] = relationship(
        "OptimizationRun",
        back_populates="event",
        cascade="all, delete-orphan",
        passive_deletes=True,
    )


class EventRequirement(Base):
    """A required vendor category (and optional sub-budget/priority) for an Event."""

    __tablename__ = "event_requirements"
    __table_args__ = (
        UniqueConstraint("event_id", "category_id", name="uq_event_requirement_category"),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    event_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("events.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    category_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("vendor_categories.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    allocated_budget: Mapped[Decimal | None] = mapped_column(Numeric(12, 2), nullable=True)
    priority_weight: Mapped[Decimal] = mapped_column(
        Numeric(4, 3), nullable=False, default=Decimal("1.000"), server_default="1.000"
    )
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utcnow, server_default=func.now()
    )

    event: Mapped["Event"] = relationship("Event", back_populates="requirements")
    category: Mapped["VendorCategory"] = relationship("VendorCategory")
