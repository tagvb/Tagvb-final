import uuid
from datetime import date
from decimal import Decimal

from fastapi import HTTPException, status
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session, joinedload, selectinload

from app.models.customer_profile import CustomerProfile
from app.models.enums import AccountStatus, AvailabilityStatus, VendorVerificationStatus
from app.models.user import User
from app.models.vendor_availability import VendorAvailability
from app.models.vendor_category import VendorCategory
from app.models.vendor_profile import VendorProfile
from app.models.vendor_service import VendorPackage, VendorService
from app.schemas.common import PaginatedResponse
from app.schemas.customer import (
    CustomerProfileUpdateRequest,
    CustomerVendorCardOut,
    CustomerVendorDetailOut,
)
from app.schemas.vendor import (
    VendorAvailabilityOut,
    VendorCategoryOut,
)
from app.services.serialization_helpers import (
    serialize_package,
    serialize_portfolio_image,
    serialize_service,
    total_pages_for,
)


def get_customer_dashboard_counts(db: Session) -> tuple[int, int]:
    """Return (approved_active_vendors_count, active_categories_count) from DB."""
    approved_vendors = db.execute(
        select(func.count(VendorProfile.id))
        .join(User, User.id == VendorProfile.user_id)
        .where(
            VendorProfile.verification_status == VendorVerificationStatus.APPROVED,
            User.account_status == AccountStatus.ACTIVE,
        )
    ).scalar_one()

    active_categories = db.execute(
        select(func.count(VendorCategory.id)).where(VendorCategory.is_active.is_(True))
    ).scalar_one()

    return approved_vendors, active_categories


def update_customer_profile(
    db: Session, current_user: User, payload: CustomerProfileUpdateRequest
) -> User:
    if payload.full_name is not None:
        cleaned = payload.full_name.strip()
        if not cleaned:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail="full_name cannot be blank.",
            )
        current_user.full_name = cleaned

    if payload.phone is not None:
        current_user.phone = payload.phone.strip() or None

    if current_user.customer_profile is None:
        current_user.customer_profile = CustomerProfile(user_id=current_user.id)
        db.add(current_user.customer_profile)

    profile = current_user.customer_profile
    for field in ("city", "state", "country", "address", "preferences_notes"):
        val = getattr(payload, field)
        if val is not None:
            setattr(profile, field, val.strip() or None)

    if payload.preferred_budget_min is not None:
        profile.preferred_budget_min = payload.preferred_budget_min
    if payload.preferred_budget_max is not None:
        profile.preferred_budget_max = payload.preferred_budget_max

    if (
        profile.preferred_budget_min is not None
        and profile.preferred_budget_max is not None
        and profile.preferred_budget_min > profile.preferred_budget_max
    ):
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="preferred_budget_min cannot exceed preferred_budget_max.",
        )

    db.commit()
    return db.execute(
        select(User)
        .options(joinedload(User.customer_profile))
        .where(User.id == current_user.id)
    ).scalar_one()


def list_categories_with_vendor_counts(db: Session) -> list[VendorCategoryOut]:
    categories = (
        db.execute(
            select(VendorCategory)
            .where(VendorCategory.is_active.is_(True))
            .order_by(VendorCategory.name.asc())
        )
        .scalars()
        .all()
    )

    approved_vendors = (
        db.execute(
            select(VendorProfile)
            .join(User, User.id == VendorProfile.user_id)
            .options(
                selectinload(VendorProfile.services),
                selectinload(VendorProfile.packages),
            )
            .where(
                VendorProfile.verification_status == VendorVerificationStatus.APPROVED,
                User.account_status == AccountStatus.ACTIVE,
            )
        )
        .scalars()
        .all()
    )

    counts_by_cat: dict[uuid.UUID, int] = {}
    for vendor in approved_vendors:
        cat_ids: set[uuid.UUID] = set()
        if vendor.category_id is not None:
            cat_ids.add(vendor.category_id)
        for svc in vendor.services:
            if svc.is_active and svc.category_id is not None:
                cat_ids.add(svc.category_id)
        for pkg in vendor.packages:
            if pkg.is_active and pkg.category_id is not None:
                cat_ids.add(pkg.category_id)
        for cid in cat_ids:
            counts_by_cat[cid] = counts_by_cat.get(cid, 0) + 1

    return [
        VendorCategoryOut(
            id=cat.id,
            name=cat.name,
            slug=cat.slug,
            description=cat.description,
            is_active=cat.is_active,
            vendor_count=counts_by_cat.get(cat.id, 0),
        )
        for cat in categories
    ]


def _build_vendor_card(vendor: VendorProfile) -> CustomerVendorCardOut:
    today = date.today()
    active_services = [s for s in vendor.services if s.is_active]
    active_packages = [p for p in vendor.packages if p.is_active]
    prices = [s.price for s in active_services] + [p.price for p in active_packages]

    upcoming_available = [
        slot
        for slot in vendor.availability_slots
        if slot.status == AvailabilityStatus.AVAILABLE and slot.available_date >= today
    ]

    cover_img = next((img for img in vendor.portfolio_images if img.is_cover), None)
    if cover_img is None and vendor.portfolio_images:
        cover_img = vendor.portfolio_images[0]

    cat_out = (
        VendorCategoryOut(
            id=vendor.category.id,
            name=vendor.category.name,
            slug=vendor.category.slug,
            description=vendor.category.description,
            is_active=vendor.category.is_active,
            vendor_count=0,
        )
        if vendor.category
        else None
    )

    return CustomerVendorCardOut(
        id=vendor.id,
        user_id=vendor.user_id,
        business_name=vendor.business_name,
        business_description=vendor.business_description,
        category=cat_out,
        primary_category=vendor.category.name if vendor.category else vendor.primary_category,
        city=vendor.city,
        state=vendor.state,
        country=vendor.country,
        years_experience=vendor.years_experience,
        service_radius_km=vendor.service_radius_km,
        is_accepting_bookings=vendor.is_accepting_bookings,
        trust_score=vendor.trust_score,
        average_rating=vendor.average_rating if vendor.total_reviews > 0 else None,
        total_reviews=vendor.total_reviews,
        min_price=min(prices) if prices else None,
        max_price=max(prices) if prices else None,
        services_count=len(active_services),
        packages_count=len(active_packages),
        available_dates_count=len(upcoming_available),
        cover_image_url=serialize_portfolio_image(cover_img).image_url if cover_img else None,
    )


def list_approved_vendors(
    db: Session,
    *,
    page: int = 1,
    page_size: int = 12,
    search: str | None = None,
    category_id: uuid.UUID | None = None,
    category: str | None = None,
    location: str | None = None,
    min_price: Decimal | None = None,
    max_price: Decimal | None = None,
    min_rating: Decimal | None = None,
    available_date: date | None = None,
    sort_by: str | None = None,
) -> PaginatedResponse[CustomerVendorCardOut]:
    stmt = (
        select(VendorProfile)
        .join(User, User.id == VendorProfile.user_id)
        .outerjoin(VendorCategory, VendorCategory.id == VendorProfile.category_id)
        .options(
            joinedload(VendorProfile.category),
            selectinload(VendorProfile.services).joinedload(VendorService.category),
            selectinload(VendorProfile.packages).joinedload(VendorPackage.category),
            selectinload(VendorProfile.portfolio_images),
            selectinload(VendorProfile.availability_slots),
        )
        .where(
            VendorProfile.verification_status == VendorVerificationStatus.APPROVED,
            User.account_status == AccountStatus.ACTIVE,
        )
    )

    if search:
        term = f"%{search.strip()}%"
        stmt = stmt.where(
            or_(
                VendorProfile.business_name.ilike(term),
                VendorProfile.business_description.ilike(term),
                VendorProfile.primary_category.ilike(term),
                VendorCategory.name.ilike(term),
                VendorProfile.city.ilike(term),
            )
        )

    if category_id is not None:
        stmt = stmt.where(
            or_(
                VendorProfile.category_id == category_id,
                VendorProfile.services.any(
                    (VendorService.category_id == category_id) & (VendorService.is_active.is_(True))
                ),
                VendorProfile.packages.any(
                    (VendorPackage.category_id == category_id) & (VendorPackage.is_active.is_(True))
                ),
            )
        )

    if category:
        cat_term = category.strip().lower()
        stmt = stmt.where(
            or_(
                func.lower(VendorCategory.slug) == cat_term,
                func.lower(VendorCategory.name) == cat_term,
                func.lower(VendorProfile.primary_category) == cat_term,
            )
        )

    if location:
        loc_term = f"%{location.strip()}%"
        stmt = stmt.where(
            or_(
                VendorProfile.city.ilike(loc_term),
                VendorProfile.state.ilike(loc_term),
                VendorProfile.country.ilike(loc_term),
            )
        )

    if min_rating is not None:
        stmt = stmt.where(
            VendorProfile.total_reviews > 0,
            VendorProfile.average_rating >= min_rating,
        )

    if available_date is not None:
        stmt = stmt.where(
            VendorProfile.availability_slots.any(
                (VendorAvailability.available_date == available_date)
                & (VendorAvailability.status == AvailabilityStatus.AVAILABLE)
            )
        )

    if min_price is not None or max_price is not None:
        service_cond = VendorService.is_active.is_(True)
        package_cond = VendorPackage.is_active.is_(True)
        if min_price is not None:
            service_cond = service_cond & (VendorService.price >= min_price)
            package_cond = package_cond & (VendorPackage.price >= min_price)
        if max_price is not None:
            service_cond = service_cond & (VendorService.price <= max_price)
            package_cond = package_cond & (VendorPackage.price <= max_price)
        stmt = stmt.where(
            or_(
                VendorProfile.services.any(service_cond),
                VendorProfile.packages.any(package_cond),
            )
        )

    stmt = stmt.order_by(VendorProfile.business_name.asc())
    all_matching = db.execute(stmt).scalars().unique().all()
    cards = [_build_vendor_card(v) for v in all_matching]

    if sort_by == "trust_desc":
        cards.sort(key=lambda c: float(c.trust_score or 0), reverse=True)
    elif sort_by == "rating_desc":
        cards.sort(key=lambda c: (float(c.average_rating or 0), c.total_reviews), reverse=True)
    elif sort_by == "price_asc":
        cards.sort(key=lambda c: (c.min_price is None, float(c.min_price or 0)))
    elif sort_by == "price_desc":
        cards.sort(key=lambda c: float(c.min_price or 0), reverse=True)

    total = len(cards)
    start = (page - 1) * page_size
    page_items = cards[start : start + page_size]

    return PaginatedResponse[CustomerVendorCardOut](
        items=page_items,
        total=total,
        page=page,
        page_size=page_size,
        total_pages=total_pages_for(total, page_size),
    )


def get_approved_vendor_detail(db: Session, vendor_id: uuid.UUID) -> CustomerVendorDetailOut:
    vendor = (
        db.execute(
            select(VendorProfile)
            .join(User, User.id == VendorProfile.user_id)
            .options(
                joinedload(VendorProfile.category),
                selectinload(VendorProfile.services).joinedload(VendorService.category),
                selectinload(VendorProfile.packages).joinedload(VendorPackage.category),
                selectinload(VendorProfile.portfolio_images),
                selectinload(VendorProfile.availability_slots),
            )
            .where(
                VendorProfile.id == vendor_id,
                VendorProfile.verification_status == VendorVerificationStatus.APPROVED,
                User.account_status == AccountStatus.ACTIVE,
            )
        )
        .scalars()
        .unique()
        .one_or_none()
    )
    if vendor is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Approved vendor not found.",
        )

    card = _build_vendor_card(vendor)
    today = date.today()
    active_services = [
        serialize_service(s)
        for s in sorted(vendor.services, key=lambda item: item.created_at, reverse=True)
        if s.is_active
    ]
    active_packages = [
        serialize_package(p)
        for p in sorted(vendor.packages, key=lambda item: item.created_at, reverse=True)
        if p.is_active
    ]
    images = [
        serialize_portfolio_image(img)
        for img in sorted(
            vendor.portfolio_images, key=lambda item: (not item.is_cover, item.created_at)
        )
    ]
    upcoming_slots = [
        VendorAvailabilityOut.model_validate(slot)
        for slot in sorted(
            vendor.availability_slots, key=lambda s: (s.available_date, s.start_time)
        )
        if slot.status == AvailabilityStatus.AVAILABLE and slot.available_date >= today
    ]

    return CustomerVendorDetailOut(
        **card.model_dump(),
        address=vendor.address,
        business_email=vendor.business_email,
        business_phone=vendor.business_phone,
        portfolio_images=images,
        services=active_services,
        packages=active_packages,
        upcoming_availability=upcoming_slots,
    )
