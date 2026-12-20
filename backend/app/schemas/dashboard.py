from pydantic import BaseModel

from app.schemas.user import CustomerProfileOut, UserOut, VendorProfileOut


class CustomerDashboardResponse(BaseModel):
    message: str
    user: UserOut
    profile: CustomerProfileOut | None = None
    approved_vendors_count: int = 0
    categories_count: int = 0


class VendorDashboardResponse(BaseModel):
    message: str
    user: UserOut
    profile: VendorProfileOut | None = None
    services_count: int = 0
    packages_count: int = 0
    portfolio_images_count: int = 0
    verification_documents_count: int = 0
    upcoming_available_dates_count: int = 0


class AdminPlatformStats(BaseModel):
    total_users: int
    total_customers: int
    total_vendors: int
    total_admins: int
    pending_vendor_verifications: int
    under_review_vendors: int = 0
    approved_vendors: int = 0
    rejected_vendors: int = 0
    active_customers: int = 0
    active_vendors: int = 0
    total_categories: int = 0
    total_services: int = 0
    total_packages: int = 0


class AdminDashboardResponse(BaseModel):
    message: str
    user: UserOut
    stats: AdminPlatformStats
