import uuid
from datetime import date, datetime, time
from decimal import Decimal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from app.models.enums import BookingItemStatus, BookingStatus, BookingType


class IndividualBookingCreateRequest(BaseModel):
    vendor_id: uuid.UUID
    offering_type: str = Field(..., pattern="^(service|package)$")
    offering_id: uuid.UUID
    event_id: uuid.UUID | None = None
    event_date: date
    start_time: time = time(0, 0)
    end_time: time = time(23, 59, 59)
    event_location: str = Field(..., min_length=2, max_length=255)
    guest_count: int = Field(..., gt=0, le=100000)
    notes: str | None = Field(default=None, max_length=1000)

    @field_validator("event_date")
    @classmethod
    def check_event_date(cls, value: date) -> date:
        if value < date.today():
            raise ValueError("event_date cannot be in the past.")
        return value

    @model_validator(mode="after")
    def check_time_window(self):
        if self.start_time >= self.end_time:
            raise ValueError("start_time must be earlier than end_time.")
        return self


class BundleBookingCreateRequest(BaseModel):
    event_id: uuid.UUID
    bundle_id: uuid.UUID
    notes: str | None = Field(default=None, max_length=1000)


class BookingCancelRequest(BaseModel):
    reason: str = Field(..., min_length=5, max_length=1000)


class VendorBookingDecisionRequest(BaseModel):
    notes: str | None = Field(default=None, max_length=1000)


class BundlePeerItemOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    vendor_id: uuid.UUID
    vendor_name: str
    category_name: str
    offering_type: str
    offering_title: str
    agreed_price: Decimal
    item_status: BookingItemStatus
    is_current_vendor: bool = False


class BookingItemOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    booking_id: uuid.UUID
    vendor_id: uuid.UUID
    vendor_name: str
    category_id: uuid.UUID
    category_name: str
    offering_type: str
    offering_id: uuid.UUID
    offering_title: str
    unit_price: Decimal
    pricing_unit: str
    agreed_price: Decimal
    service_date: date
    start_time: time
    end_time: time
    item_status: BookingItemStatus
    vendor_response_notes: str | None = None
    responded_at: datetime | None = None
    completed_at: datetime | None = None
    has_review: bool = False
    customer_name: str | None = None
    event_location: str | None = None
    guest_count: int | None = None
    booking_type: BookingType | None = None
    event_name: str | None = None
    bundle_total_amount: Decimal | None = None
    bundle_items: list[BundlePeerItemOut] = Field(default_factory=list)


class BookingOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    customer_profile_id: uuid.UUID
    customer_name: str
    customer_email: str | None = None
    event_id: uuid.UUID | None = None
    event_name: str | None = None
    bundle_id: uuid.UUID | None = None
    booking_type: BookingType
    event_date: date
    start_time: time
    end_time: time
    event_location: str
    guest_count: int
    total_amount: Decimal
    status: BookingStatus
    notes: str | None = None
    cancellation_reason: str | None = None
    cancelled_at: datetime | None = None
    completed_at: datetime | None = None
    response_summary: dict[str, int] = Field(default_factory=dict)
    items: list[BookingItemOut] = Field(default_factory=list)
    created_at: datetime
    updated_at: datetime
