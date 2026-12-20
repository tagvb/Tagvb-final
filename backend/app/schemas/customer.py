import uuid
from decimal import Decimal

from pydantic import BaseModel, Field, model_validator

from app.schemas.vendor import (
    VendorAvailabilityOut,
    VendorCategoryOut,
    VendorPackageOut,
    VendorPortfolioImageOut,
    VendorServiceOut,
)


class CustomerProfileUpdateRequest(BaseModel):
    full_name: str | None = Field(default=None, min_length=2, max_length=150)
    phone: str | None = Field(default=None, max_length=30)
    city: str | None = Field(default=None, max_length=100)
    state: str | None = Field(default=None, max_length=100)
    country: str | None = Field(default=None, max_length=100)
    address: str | None = Field(default=None, max_length=500)
    preferred_budget_min: Decimal | None = Field(default=None, ge=0)
    preferred_budget_max: Decimal | None = Field(default=None, ge=0)
    preferences_notes: str | None = Field(default=None, max_length=1000)

    @model_validator(mode="after")
    def validate_budget_range(self):
        if (
            self.preferred_budget_min is not None
            and self.preferred_budget_max is not None
            and self.preferred_budget_min > self.preferred_budget_max
        ):
            raise ValueError("preferred_budget_min cannot exceed preferred_budget_max.")
        return self


class CustomerVendorCardOut(BaseModel):
    id: uuid.UUID
    user_id: uuid.UUID
    business_name: str
    business_description: str | None = None
    category: VendorCategoryOut | None = None
    primary_category: str | None = None
    city: str | None = None
    state: str | None = None
    country: str | None = None
    years_experience: int | None = None
    service_radius_km: int | None = None
    is_accepting_bookings: bool
    trust_score: Decimal | None = None
    average_rating: Decimal | None = None
    total_reviews: int = 0
    min_price: Decimal | None = None
    max_price: Decimal | None = None
    services_count: int = 0
    packages_count: int = 0
    available_dates_count: int = 0
    cover_image_url: str | None = None


class CustomerVendorDetailOut(CustomerVendorCardOut):
    address: str | None = None
    business_email: str | None = None
    business_phone: str | None = None
    portfolio_images: list[VendorPortfolioImageOut] = Field(default_factory=list)
    services: list[VendorServiceOut] = Field(default_factory=list)
    packages: list[VendorPackageOut] = Field(default_factory=list)
    upcoming_availability: list[VendorAvailabilityOut] = Field(default_factory=list)
