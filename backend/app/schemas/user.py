import uuid
from datetime import datetime
from decimal import Decimal

from pydantic import BaseModel, ConfigDict, EmailStr, Field

from app.models.enums import AccountStatus, UserRole, VendorVerificationStatus


class CustomerProfileOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    user_id: uuid.UUID
    city: str | None = None
    state: str | None = None
    country: str | None = None
    address: str | None = None
    preferred_budget_min: Decimal | None = None
    preferred_budget_max: Decimal | None = None
    preferences_notes: str | None = None
    created_at: datetime
    updated_at: datetime


class VendorProfileOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    user_id: uuid.UUID
    category_id: uuid.UUID | None = None
    business_name: str
    business_description: str | None = None
    primary_category: str | None = None
    business_email: str | None = None
    business_phone: str | None = None
    address: str | None = None
    city: str | None = None
    state: str | None = None
    country: str | None = None
    service_radius_km: int | None = None
    years_experience: int | None = None
    verification_status: VendorVerificationStatus
    verification_notes: str | None = None
    trust_score: Decimal
    average_rating: Decimal
    total_reviews: int
    is_accepting_bookings: bool
    created_at: datetime
    updated_at: datetime


class UserOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    email: EmailStr
    full_name: str
    phone: str | None = None
    role: UserRole
    account_status: AccountStatus
    last_login_at: datetime | None = None
    created_at: datetime
    updated_at: datetime
    customer_profile: CustomerProfileOut | None = None
    vendor_profile: VendorProfileOut | None = None


class ProfileUpdateRequest(BaseModel):
    full_name: str | None = Field(default=None, min_length=2, max_length=150)
    phone: str | None = Field(default=None, max_length=30)

    # Shared location fields (applicable to customer_profile or vendor_profile)
    city: str | None = Field(default=None, max_length=100)
    state: str | None = Field(default=None, max_length=100)
    country: str | None = Field(default=None, max_length=100)
    address: str | None = Field(default=None, max_length=500)

    # Customer-specific fields
    preferred_budget_min: Decimal | None = Field(default=None, ge=0)
    preferred_budget_max: Decimal | None = Field(default=None, ge=0)
    preferences_notes: str | None = Field(default=None, max_length=1000)

    # Vendor-specific fields
    business_name: str | None = Field(default=None, min_length=2, max_length=200)
    business_description: str | None = Field(default=None, max_length=2000)
    primary_category: str | None = Field(default=None, max_length=100)
    business_email: EmailStr | None = None
    business_phone: str | None = Field(default=None, max_length=30)
    service_radius_km: int | None = Field(default=None, ge=0, le=5000)
    years_experience: int | None = Field(default=None, ge=0, le=100)
    is_accepting_bookings: bool | None = None
