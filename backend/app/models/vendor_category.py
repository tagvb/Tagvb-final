import uuid
from datetime import datetime, timezone
from typing import TYPE_CHECKING

from sqlalchemy import Boolean, DateTime, String, Text, Uuid, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base

if TYPE_CHECKING:
    from app.models.vendor_profile import VendorProfile
    from app.models.vendor_service import VendorPackage, VendorService


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class VendorCategory(Base):
    """Master catalog of event service categories (e.g., Catering, Photography)."""

    __tablename__ = "vendor_categories"

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    name: Mapped[str] = mapped_column(String(100), unique=True, nullable=False, index=True)
    slug: Mapped[str] = mapped_column(String(120), unique=True, nullable=False, index=True)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True, server_default="true")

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

    vendors: Mapped[list["VendorProfile"]] = relationship("VendorProfile", back_populates="category")
    services: Mapped[list["VendorService"]] = relationship("VendorService", back_populates="category")
    packages: Mapped[list["VendorPackage"]] = relationship("VendorPackage", back_populates="category")
