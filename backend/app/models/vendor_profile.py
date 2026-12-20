import uuid
from datetime import datetime, timezone
from decimal import Decimal
from typing import TYPE_CHECKING

from sqlalchemy import (
    Boolean,
    DateTime,
    Enum as SAEnum,
    ForeignKey,
    Integer,
    Numeric,
    String,
    Text,
    Uuid,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base
from app.models.enums import VendorVerificationStatus

if TYPE_CHECKING:
    from app.models.intelligence import VendorTrustMetric
    from app.models.user import User
    from app.models.vendor_availability import VendorAvailability
    from app.models.vendor_category import VendorCategory
    from app.models.vendor_media import VendorPortfolioImage, VendorVerificationDocument
    from app.models.vendor_service import VendorPackage, VendorService


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class VendorProfile(Base):
    """Business profile, verification state, and baseline trust metrics for a Vendor user."""

    __tablename__ = "vendor_profiles"

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        unique=True,
        nullable=False,
        index=True,
    )
    category_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("vendor_categories.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    business_name: Mapped[str] = mapped_column(String(200), nullable=False, index=True)
    business_description: Mapped[str | None] = mapped_column(Text, nullable=True)
    primary_category: Mapped[str | None] = mapped_column(String(100), nullable=True, index=True)
    business_email: Mapped[str | None] = mapped_column(String(255), nullable=True)
    business_phone: Mapped[str | None] = mapped_column(String(30), nullable=True)
    address: Mapped[str | None] = mapped_column(Text, nullable=True)
    city: Mapped[str | None] = mapped_column(String(100), nullable=True, index=True)
    state: Mapped[str | None] = mapped_column(String(100), nullable=True)
    country: Mapped[str | None] = mapped_column(String(100), nullable=True)
    service_radius_km: Mapped[int | None] = mapped_column(Integer, nullable=True)
    years_experience: Mapped[int | None] = mapped_column(Integer, nullable=True)

    verification_status: Mapped[VendorVerificationStatus] = mapped_column(
        SAEnum(
            VendorVerificationStatus,
            name="vendor_verification_status",
            values_callable=lambda enum_cls: [member.value for member in enum_cls],
        ),
        nullable=False,
        default=VendorVerificationStatus.PENDING,
        server_default=VendorVerificationStatus.PENDING.value,
        index=True,
    )
    verification_notes: Mapped[str | None] = mapped_column(Text, nullable=True)

    # Baseline metrics updated by future trust & review modules (Parts 6+)
    trust_score: Mapped[Decimal] = mapped_column(
        Numeric(4, 3), nullable=False, default=Decimal("0.500"), server_default="0.500"
    )
    average_rating: Mapped[Decimal] = mapped_column(
        Numeric(3, 2), nullable=False, default=Decimal("0.00"), server_default="0.00"
    )
    total_reviews: Mapped[int] = mapped_column(
        Integer, nullable=False, default=0, server_default="0"
    )
    is_accepting_bookings: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=True, server_default="true"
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

    user: Mapped["User"] = relationship("User", back_populates="vendor_profile")
    category: Mapped["VendorCategory | None"] = relationship(
        "VendorCategory", back_populates="vendors"
    )
    services: Mapped[list["VendorService"]] = relationship(
        "VendorService",
        back_populates="vendor",
        cascade="all, delete-orphan",
        passive_deletes=True,
    )
    packages: Mapped[list["VendorPackage"]] = relationship(
        "VendorPackage",
        back_populates="vendor",
        cascade="all, delete-orphan",
        passive_deletes=True,
    )
    portfolio_images: Mapped[list["VendorPortfolioImage"]] = relationship(
        "VendorPortfolioImage",
        back_populates="vendor",
        cascade="all, delete-orphan",
        passive_deletes=True,
    )
    verification_documents: Mapped[list["VendorVerificationDocument"]] = relationship(
        "VendorVerificationDocument",
        back_populates="vendor",
        cascade="all, delete-orphan",
        passive_deletes=True,
    )
    availability_slots: Mapped[list["VendorAvailability"]] = relationship(
        "VendorAvailability",
        back_populates="vendor",
        cascade="all, delete-orphan",
        passive_deletes=True,
    )
    trust_metric: Mapped["VendorTrustMetric | None"] = relationship(
        "VendorTrustMetric",
        back_populates="vendor",
        uselist=False,
        cascade="all, delete-orphan",
        passive_deletes=True,
    )
