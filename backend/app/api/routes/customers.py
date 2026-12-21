import uuid
from datetime import date
from decimal import Decimal

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.core.dependencies import require_customer
from app.db.session import get_db
from app.models.user import User
from app.schemas.common import PaginatedResponse
from app.schemas.customer import (
    CustomerProfileUpdateRequest,
    CustomerVendorCardOut,
    CustomerVendorDetailOut,
)
from app.schemas.dashboard import CustomerDashboardResponse
from app.schemas.user import CustomerProfileOut, UserOut
from app.schemas.vendor import VendorCategoryOut
from app.services import customer_service

router = APIRouter()


@router.get("/dashboard", response_model=CustomerDashboardResponse)
def get_customer_dashboard(
    current_user: User = Depends(require_customer),
    db: Session = Depends(get_db),
) -> CustomerDashboardResponse:
    """Customer-only protected dashboard endpoint with live directory counts."""
    approved_vendors_count, categories_count = customer_service.get_customer_dashboard_counts(db)
    return CustomerDashboardResponse(
        message="Welcome to your TAG-VB Customer workspace.",
        user=UserOut.model_validate(current_user),
        profile=(
            CustomerProfileOut.model_validate(current_user.customer_profile)
            if current_user.customer_profile
            else None
        ),
        approved_vendors_count=approved_vendors_count,
        categories_count=categories_count,
    )


@router.get("/profile", response_model=UserOut)
def get_customer_profile(current_user: User = Depends(require_customer)) -> UserOut:
    """Fetch the authenticated customer's own account and profile."""
    return UserOut.model_validate(current_user)


@router.patch("/profile", response_model=UserOut)
def update_customer_profile(
    payload: CustomerProfileUpdateRequest,
    current_user: User = Depends(require_customer),
    db: Session = Depends(get_db),
) -> UserOut:
    """Update the authenticated customer's own profile details."""
    updated = customer_service.update_customer_profile(db, current_user, payload)
    return UserOut.model_validate(updated)


@router.get("/categories", response_model=list[VendorCategoryOut])
def get_vendor_categories(
    _: User = Depends(require_customer),
    db: Session = Depends(get_db),
) -> list[VendorCategoryOut]:
    """List active service categories with approved vendor counts."""
    return customer_service.list_categories_with_vendor_counts(db)


@router.get("/vendors", response_model=PaginatedResponse[CustomerVendorCardOut])
def explore_vendors(
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=12, ge=1, le=100),
    search: str | None = Query(default=None, max_length=150),
    category_id: uuid.UUID | None = Query(default=None),
    category: str | None = Query(default=None, max_length=100),
    location: str | None = Query(default=None, max_length=100),
    min_price: Decimal | None = Query(default=None, ge=0),
    max_price: Decimal | None = Query(default=None, ge=0),
    min_rating: Decimal | None = Query(default=None, ge=0, le=5),
    available_date: date | None = Query(default=None),
    sort_by: str | None = Query(default=None, max_length=30),
    _: User = Depends(require_customer),
    db: Session = Depends(get_db),
) -> PaginatedResponse[CustomerVendorCardOut]:
    """Search, filter, and paginate approved & active vendors for Customer exploration."""
    return customer_service.list_approved_vendors(
        db,
        page=page,
        page_size=page_size,
        search=search,
        category_id=category_id,
        category=category,
        location=location,
        min_price=min_price,
        max_price=max_price,
        min_rating=min_rating,
        available_date=available_date,
        sort_by=sort_by,
    )


@router.get("/vendors/{vendor_id}", response_model=CustomerVendorDetailOut)
def get_vendor_detail(
    vendor_id: uuid.UUID,
    _: User = Depends(require_customer),
    db: Session = Depends(get_db),
) -> CustomerVendorDetailOut:
    """View detailed profile, services, packages, portfolio, and availability of an approved vendor."""
    return customer_service.get_approved_vendor_detail(db, vendor_id)
