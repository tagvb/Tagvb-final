import uuid
from datetime import date, datetime, time, timezone
from decimal import Decimal
from typing import TYPE_CHECKING

from sqlalchemy import (
    Date,
    DateTime,
    Enum as SAEnum,
    ForeignKey,
    Integer,
    Numeric,
    String,
    Text,
    Time,
    Uuid,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base
from app.models.enums import BookingItemStatus, BookingStatus, BookingType

if TYPE_CHECKING:
    from app.models.customer_profile import CustomerProfile
    from app.models.event import Event
    from app.models.optimization import OptimizationBundle
    from app.models.review import Review
    from app.models.vendor_category import VendorCategory
    from app.models.vendor_profile import VendorProfile


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class Booking(Base):
    """Customer booking record for either an individual vendor or an optimized vendor bundle."""

    __tablename__ = "bookings"

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    customer_profile_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("customer_profiles.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    event_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("events.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    bundle_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("optimization_bundles.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )

    booking_type: Mapped[BookingType] = mapped_column(
        SAEnum(
            BookingType,
            name="booking_type",
            values_callable=lambda enum_cls: [member.value for member in enum_cls],
        ),
        nullable=False,
    )
    event_date: Mapped[date] = mapped_column(Date, nullable=False, index=True)
    start_time: Mapped[time] = mapped_column(Time, nullable=False, default=time(0, 0))
    end_time: Mapped[time] = mapped_column(Time, nullable=False, default=time(23, 59, 59))
    event_location: Mapped[str] = mapped_column(String(255), nullable=False)
    guest_count: Mapped[int] = mapped_column(Integer, nullable=False)
    total_amount: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)

    status: Mapped[BookingStatus] = mapped_column(
        SAEnum(
            BookingStatus,
            name="booking_status",
            values_callable=lambda enum_cls: [member.value for member in enum_cls],
        ),
        nullable=False,
        default=BookingStatus.PENDING,
        server_default=BookingStatus.PENDING.value,
        index=True,
    )
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    cancellation_reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    cancelled_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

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

    customer_profile: Mapped["CustomerProfile"] = relationship("CustomerProfile")
    event: Mapped["Event | None"] = relationship("Event")
    bundle: Mapped["OptimizationBundle | None"] = relationship("OptimizationBundle")
    items: Mapped[list["BookingItem"]] = relationship(
        "BookingItem",
        back_populates="booking",
        cascade="all, delete-orphan",
        passive_deletes=True,
    )


class BookingItem(Base):
    """Per-vendor reservation line item inside a Booking."""

    __tablename__ = "booking_items"

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    booking_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("bookings.id", ondelete="CASCADE"),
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
    agreed_price: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)

    service_date: Mapped[date] = mapped_column(Date, nullable=False, index=True)
    start_time: Mapped[time] = mapped_column(Time, nullable=False, default=time(0, 0))
    end_time: Mapped[time] = mapped_column(Time, nullable=False, default=time(23, 59, 59))

    item_status: Mapped[BookingItemStatus] = mapped_column(
        SAEnum(
            BookingItemStatus,
            name="booking_item_status",
            values_callable=lambda enum_cls: [member.value for member in enum_cls],
        ),
        nullable=False,
        default=BookingItemStatus.PENDING,
        server_default=BookingItemStatus.PENDING.value,
        index=True,
    )
    vendor_response_notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    responded_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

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

    booking: Mapped["Booking"] = relationship("Booking", back_populates="items")
    vendor: Mapped["VendorProfile"] = relationship("VendorProfile")
    category: Mapped["VendorCategory"] = relationship("VendorCategory")
    review: Mapped["Review | None"] = relationship(
        "Review", back_populates="booking_item", uselist=False
    )
