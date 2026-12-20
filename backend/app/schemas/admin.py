import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict, EmailStr, Field

from app.models.enums import (
    AccountStatus,
    DocumentReviewStatus,
    UserRole,
    VendorVerificationStatus,
)
from app.schemas.user import CustomerProfileOut, VendorProfileOut
from app.schemas.vendor import (
    VendorAvailabilityOut,
    VendorCategoryOut,
    VendorPackageOut,
    VendorPortfolioImageOut,
    VendorServiceOut,
    VendorVerificationDocumentOut,
)


class AdminAccountStatusUpdateRequest(BaseModel):
    account_status: AccountStatus


class AdminVendorApproveRequest(BaseModel):
    verification_notes: str | None = Field(default=None, max_length=1000)


class AdminVendorRejectRequest(BaseModel):
    reason: str = Field(..., min_length=5, max_length=1000)


class AdminDocumentReviewRequest(BaseModel):
    review_status: DocumentReviewStatus
    reviewer_notes: str | None = Field(default=None, max_length=1000)


class AdminProfileUpdateRequest(BaseModel):
    full_name: str | None = Field(default=None, min_length=2, max_length=150)
    phone: str | None = Field(default=None, max_length=30)


class AdminCustomerSummaryOut(BaseModel):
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


class AdminCustomerDetailOut(AdminCustomerSummaryOut):
    pass


class AdminVendorSummaryOut(BaseModel):
    id: uuid.UUID
    email: EmailStr
    full_name: str
    phone: str | None = None
    account_status: AccountStatus
    last_login_at: datetime | None = None
    created_at: datetime
    vendor_profile: VendorProfileOut
    category: VendorCategoryOut | None = None
    documents_count: int = 0
    services_count: int = 0
    packages_count: int = 0


class AdminVendorDetailOut(AdminVendorSummaryOut):
    portfolio_images: list[VendorPortfolioImageOut] = Field(default_factory=list)
    verification_documents: list[VendorVerificationDocumentOut] = Field(default_factory=list)
    services: list[VendorServiceOut] = Field(default_factory=list)
    packages: list[VendorPackageOut] = Field(default_factory=list)
    availability_slots: list[VendorAvailabilityOut] = Field(default_factory=list)
    verification_status: VendorVerificationStatus
