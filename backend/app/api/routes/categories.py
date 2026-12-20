from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.core.dependencies import get_current_user
from app.db.session import get_db
from app.models.user import User
from app.schemas.vendor import VendorCategoryOut
from app.services.customer_service import list_categories_with_vendor_counts

router = APIRouter()


@router.get("", response_model=list[VendorCategoryOut])
def list_categories(
    _: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[VendorCategoryOut]:
    """List active vendor categories with counts of approved active vendors."""
    return list_categories_with_vendor_counts(db)
