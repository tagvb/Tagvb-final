from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models.enums import AccountStatus, UserRole, VendorVerificationStatus
from app.models.user import User
from app.models.vendor_category import VendorCategory
from app.models.vendor_profile import VendorProfile
from app.models.vendor_service import VendorPackage, VendorService
from app.schemas.dashboard import AdminPlatformStats


def get_admin_platform_stats(db: Session) -> AdminPlatformStats:
    """Compute real-time platform-wide statistics from PostgreSQL."""
    total_users = db.execute(select(func.count(User.id))).scalar_one()
    total_customers = db.execute(
        select(func.count(User.id)).where(User.role == UserRole.CUSTOMER)
    ).scalar_one()
    total_vendors = db.execute(
        select(func.count(User.id)).where(User.role == UserRole.VENDOR)
    ).scalar_one()
    total_admins = db.execute(
        select(func.count(User.id)).where(User.role == UserRole.ADMIN)
    ).scalar_one()

    pending_vendors = db.execute(
        select(func.count(VendorProfile.id)).where(
            VendorProfile.verification_status == VendorVerificationStatus.PENDING
        )
    ).scalar_one()
    under_review_vendors = db.execute(
        select(func.count(VendorProfile.id)).where(
            VendorProfile.verification_status == VendorVerificationStatus.UNDER_REVIEW
        )
    ).scalar_one()
    approved_vendors = db.execute(
        select(func.count(VendorProfile.id)).where(
            VendorProfile.verification_status == VendorVerificationStatus.APPROVED
        )
    ).scalar_one()
    rejected_vendors = db.execute(
        select(func.count(VendorProfile.id)).where(
            VendorProfile.verification_status == VendorVerificationStatus.REJECTED
        )
    ).scalar_one()

    active_customers = db.execute(
        select(func.count(User.id)).where(
            User.role == UserRole.CUSTOMER,
            User.account_status == AccountStatus.ACTIVE,
        )
    ).scalar_one()
    active_vendors = db.execute(
        select(func.count(User.id)).where(
            User.role == UserRole.VENDOR,
            User.account_status == AccountStatus.ACTIVE,
        )
    ).scalar_one()

    total_categories = db.execute(
        select(func.count(VendorCategory.id)).where(VendorCategory.is_active.is_(True))
    ).scalar_one()
    total_services = db.execute(select(func.count(VendorService.id))).scalar_one()
    total_packages = db.execute(select(func.count(VendorPackage.id))).scalar_one()

    return AdminPlatformStats(
        total_users=total_users,
        total_customers=total_customers,
        total_vendors=total_vendors,
        total_admins=total_admins,
        pending_vendor_verifications=pending_vendors,
        under_review_vendors=under_review_vendors,
        approved_vendors=approved_vendors,
        rejected_vendors=rejected_vendors,
        active_customers=active_customers,
        active_vendors=active_vendors,
        total_categories=total_categories,
        total_services=total_services,
        total_packages=total_packages,
    )
