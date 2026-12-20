import uuid
from datetime import date, datetime, time
from decimal import Decimal

from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator, model_validator

from app.models.enums import (
    AvailabilityStatus,
    DocumentReviewStatus,
    PricingUnit,
    VendorVerificationStatus,
    VerificationDocumentType,
)


class VendorCategoryOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    name: str
    slug: str
    description: str | None = None
    is_active: bool
    vendor_count: int = 0


class VendorBusinessProfileCreate(BaseModel):
    business_name: str = Field(..., min_length=2, max_length=200)
    category_id: uuid.UUID | None = None
    primary_category: str | None = Field(default=None, max_length=100)
    business_description: str | None = Field(default=None, max_length=2000)
    business_email: EmailStr | None = None
    business_phone: str | None = Field(default=None, max_length=30)
    address: str | None = Field(default=None, max_length=500)
    city: str | None = Field(default=None, max_length=100)
    state: str | None = Field(default=None, max_length=100)
    country: str | None = Field(default=None, max_length=100)
    service_radius_km: int | None = Field(default=None, ge=0, le=5000)
    years_experience: int | None = Field(default=None, ge=0, le=100)
    is_accepting_bookings: bool = True

    @field_validator("business_name")
    @classmethod
    def check_business_name(cls, value: str) -> str:
        cleaned = value.strip()
        if len(cleaned) < 2:
            raise ValueError("business_name must be at least 2 characters.")
        return cleaned


class VendorBusinessProfileUpdate(BaseModel):
    full_name: str | None = Field(default=None, min_length=2, max_length=150)
    phone: str | None = Field(default=None, max_length=30)
    business_name: str | None = Field(default=None, min_length=2, max_length=200)
    category_id: uuid.UUID | None = None
    primary_category: str | None = Field(default=None, max_length=100)
    business_description: str | None = Field(default=None, max_length=2000)
    business_email: EmailStr | None = None
    business_phone: str | None = Field(default=None, max_length=30)
    address: str | None = Field(default=None, max_length=500)
    city: str | None = Field(default=None, max_length=100)
    state: str | None = Field(default=None, max_length=100)
    country: str | None = Field(default=None, max_length=100)
    service_radius_km: int | None = Field(default=None, ge=0, le=5000)
    years_experience: int | None = Field(default=None, ge=0, le=100)
    is_accepting_bookings: bool | None = None


class VendorServiceCreate(BaseModel):
    category_id: uuid.UUID
    title: str = Field(..., min_length=2, max_length=160)
    description: str | None = Field(default=None, max_length=2000)
    price: Decimal = Field(..., ge=0)
    pricing_unit: PricingUnit = PricingUnit.PER_EVENT
    min_capacity: int | None = Field(default=None, ge=1)
    max_capacity: int | None = Field(default=None, ge=1)
    duration_hours: Decimal | None = Field(default=None, gt=0, le=720)
    is_active: bool = True

    @model_validator(mode="after")
    def check_capacity_range(self):
        if (
            self.min_capacity is not None
            and self.max_capacity is not None
            and self.min_capacity > self.max_capacity
        ):
            raise ValueError("min_capacity cannot exceed max_capacity.")
        return self


class VendorServiceUpdate(BaseModel):
    category_id: uuid.UUID | None = None
    title: str | None = Field(default=None, min_length=2, max_length=160)
    description: str | None = Field(default=None, max_length=2000)
    price: Decimal | None = Field(default=None, ge=0)
    pricing_unit: PricingUnit | None = None
    min_capacity: int | None = Field(default=None, ge=1)
    max_capacity: int | None = Field(default=None, ge=1)
    duration_hours: Decimal | None = Field(default=None, gt=0, le=720)
    is_active: bool | None = None


class VendorServiceOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    vendor_id: uuid.UUID
    category_id: uuid.UUID
    category_name: str | None = None
    title: str
    description: str | None = None
    price: Decimal
    pricing_unit: PricingUnit
    min_capacity: int | None = None
    max_capacity: int | None = None
    duration_hours: Decimal | None = None
    is_active: bool
    created_at: datetime
    updated_at: datetime


class VendorPackageCreate(BaseModel):
    category_id: uuid.UUID
    title: str = Field(..., min_length=2, max_length=160)
    description: str | None = Field(default=None, max_length=2000)
    price: Decimal = Field(..., ge=0)
    included_items: list[str] = Field(default_factory=list)
    min_guests: int | None = Field(default=None, ge=1)
    max_guests: int | None = Field(default=None, ge=1)
    duration_hours: Decimal | None = Field(default=None, gt=0, le=720)
    is_active: bool = True

    @field_validator("included_items")
    @classmethod
    def clean_included_items(cls, items: list[str]) -> list[str]:
        return [item.strip() for item in items if item and item.strip()]

    @model_validator(mode="after")
    def check_guest_range(self):
        if (
            self.min_guests is not None
            and self.max_guests is not None
            and self.min_guests > self.max_guests
        ):
            raise ValueError("min_guests cannot exceed max_guests.")
        return self


class VendorPackageUpdate(BaseModel):
    category_id: uuid.UUID | None = None
    title: str | None = Field(default=None, min_length=2, max_length=160)
    description: str | None = Field(default=None, max_length=2000)
    price: Decimal | None = Field(default=None, ge=0)
    included_items: list[str] | None = None
    min_guests: int | None = Field(default=None, ge=1)
    max_guests: int | None = Field(default=None, ge=1)
    duration_hours: Decimal | None = Field(default=None, gt=0, le=720)
    is_active: bool | None = None


class VendorPackageOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    vendor_id: uuid.UUID
    category_id: uuid.UUID
    category_name: str | None = None
    title: str
    description: str | None = None
    price: Decimal
    included_items: list[str]
    min_guests: int | None = None
    max_guests: int | None = None
    duration_hours: Decimal | None = None
    is_active: bool
    created_at: datetime
    updated_at: datetime


class VendorPortfolioImageOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    vendor_id: uuid.UUID
    title: str | None = None
    caption: str | None = None
    mime_type: str
    file_size_bytes: int
    is_cover: bool
    image_url: str
    created_at: datetime


class VendorVerificationDocumentOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    vendor_id: uuid.UUID
    document_type: VerificationDocumentType
    document_name: str
    mime_type: str
    file_size_bytes: int
    review_status: DocumentReviewStatus
    reviewer_notes: str | None = None
    reviewed_at: datetime | None = None
    download_url: str | None = None
    created_at: datetime


class VendorAvailabilityCreate(BaseModel):
    available_date: date
    start_time: time = time(0, 0)
    end_time: time = time(23, 59, 59)
    status: AvailabilityStatus = AvailabilityStatus.AVAILABLE
    notes: str | None = Field(default=None, max_length=500)

    @model_validator(mode="after")
    def validate_time_window(self):
        if self.start_time >= self.end_time:
            raise ValueError("start_time must be earlier than end_time.")
        return self


class VendorAvailabilityUpdate(BaseModel):
    start_time: time | None = None
    end_time: time | None = None
    status: AvailabilityStatus | None = None
    notes: str | None = Field(default=None, max_length=500)


class VendorAvailabilityOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    vendor_id: uuid.UUID
    available_date: date
    start_time: time
    end_time: time
    status: AvailabilityStatus
    notes: str | None = None
    created_at: datetime
    updated_at: datetime


class VendorVerificationStatusOut(BaseModel):
    verification_status: VendorVerificationStatus
    verification_notes: str | None = None
    documents_count: int
    documents: list[VendorVerificationDocumentOut]
