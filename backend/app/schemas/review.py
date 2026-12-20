import uuid
from datetime import datetime
from decimal import Decimal

from pydantic import BaseModel, ConfigDict, Field

from app.models.enums import ReviewModerationStatus


class ReviewCreateRequest(BaseModel):
    booking_item_id: uuid.UUID
    rating: int = Field(..., ge=1, le=5)
    title: str | None = Field(default=None, max_length=150)
    comment: str = Field(..., min_length=5, max_length=2000)


class ReviewModerationUpdateRequest(BaseModel):
    moderation_status: ReviewModerationStatus
    reason: str = Field(..., min_length=5, max_length=1000)


class ReviewModerationLogOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    admin_user_id: uuid.UUID | None = None
    previous_status: str
    new_status: str
    reason: str | None = None
    created_at: datetime


class ReviewOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    booking_item_id: uuid.UUID
    booking_id: uuid.UUID
    vendor_id: uuid.UUID
    vendor_name: str
    customer_name: str
    rating: int
    title: str | None = None
    comment: str
    moderation_status: ReviewModerationStatus
    moderation_notes: str | None = None
    moderated_at: datetime | None = None
    moderation_logs: list[ReviewModerationLogOut] = Field(default_factory=list)
    created_at: datetime


class VendorReviewsSummaryOut(BaseModel):
    vendor_id: uuid.UUID
    business_name: str
    average_rating: Decimal | None = None
    total_published_reviews: int
    reviews: list[ReviewOut] = Field(default_factory=list)
