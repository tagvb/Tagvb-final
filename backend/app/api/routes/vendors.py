import re
import uuid
from datetime import date

from fastapi import APIRouter, Depends, File, Form, Query, Response, UploadFile, status
from sqlalchemy.orm import Session

from app.core.dependencies import require_vendor
from app.db.session import get_db
from app.models.enums import VerificationDocumentType
from app.models.user import User
from app.schemas.dashboard import VendorDashboardResponse
from app.schemas.user import UserOut, VendorProfileOut
from app.schemas.vendor import (
    VendorAvailabilityCreate,
    VendorAvailabilityOut,
    VendorAvailabilityUpdate,
    VendorBusinessProfileCreate,
    VendorBusinessProfileUpdate,
    VendorPackageCreate,
    VendorPackageOut,
    VendorPackageUpdate,
    VendorPortfolioImageOut,
    VendorServiceCreate,
    VendorServiceOut,
    VendorServiceUpdate,
    VendorVerificationDocumentOut,
    VendorVerificationStatusOut,
)
from app.schemas.intelligence import VendorTrustScoreOut
from app.services import trust_engine, vendor_service

router = APIRouter()


@router.get("/dashboard", response_model=VendorDashboardResponse)
def get_vendor_dashboard(
    current_user: User = Depends(require_vendor),
    db: Session = Depends(get_db),
) -> VendorDashboardResponse:
    """Vendor-only protected dashboard endpoint with real business & catalog counts."""
    metrics = (
        vendor_service.get_vendor_dashboard_metrics(db, current_user.vendor_profile.id)
        if current_user.vendor_profile
        else {
            "services_count": 0,
            "packages_count": 0,
            "portfolio_images_count": 0,
            "verification_documents_count": 0,
            "upcoming_available_dates_count": 0,
        }
    )
    return VendorDashboardResponse(
        message="Welcome to your TAG-VB Vendor workspace.",
        user=UserOut.model_validate(current_user),
        profile=(
            VendorProfileOut.model_validate(current_user.vendor_profile)
            if current_user.vendor_profile
            else None
        ),
        **metrics,
    )


# --- Business Profile ---


@router.get("/profile", response_model=UserOut)
def get_vendor_profile(
    current_user: User = Depends(require_vendor),
    db: Session = Depends(get_db),
) -> UserOut:
    vendor_service.get_vendor_profile_or_404(db, current_user)
    return UserOut.model_validate(current_user)


@router.post("/profile", response_model=UserOut, status_code=status.HTTP_201_CREATED)
def create_vendor_profile(
    payload: VendorBusinessProfileCreate,
    current_user: User = Depends(require_vendor),
    db: Session = Depends(get_db),
) -> UserOut:
    return vendor_service.create_vendor_profile(db, current_user, payload)


@router.patch("/profile", response_model=UserOut)
@router.put("/profile", response_model=UserOut)
def update_vendor_profile(
    payload: VendorBusinessProfileUpdate,
    current_user: User = Depends(require_vendor),
    db: Session = Depends(get_db),
) -> UserOut:
    return vendor_service.update_vendor_profile(db, current_user, payload)


# --- Portfolio Images ---


@router.get("/portfolio", response_model=list[VendorPortfolioImageOut])
def list_portfolio_images(
    current_user: User = Depends(require_vendor),
    db: Session = Depends(get_db),
) -> list[VendorPortfolioImageOut]:
    vendor = vendor_service.get_vendor_profile_or_404(db, current_user)
    return vendor_service.list_portfolio_images(db, vendor)


@router.post(
    "/portfolio",
    response_model=VendorPortfolioImageOut,
    status_code=status.HTTP_201_CREATED,
)
async def upload_portfolio_image(
    file: UploadFile = File(...),
    title: str | None = Form(default=None, max_length=150),
    caption: str | None = Form(default=None, max_length=1000),
    is_cover: bool = Form(default=False),
    current_user: User = Depends(require_vendor),
    db: Session = Depends(get_db),
) -> VendorPortfolioImageOut:
    vendor = vendor_service.get_vendor_profile_or_404(db, current_user)
    return await vendor_service.upload_portfolio_image(
        db, vendor, file=file, title=title, caption=caption, is_cover=is_cover
    )


@router.patch("/portfolio/{image_id}/cover", response_model=VendorPortfolioImageOut)
def set_cover_image(
    image_id: uuid.UUID,
    current_user: User = Depends(require_vendor),
    db: Session = Depends(get_db),
) -> VendorPortfolioImageOut:
    vendor = vendor_service.get_vendor_profile_or_404(db, current_user)
    return vendor_service.set_cover_portfolio_image(db, vendor, image_id)


@router.delete("/portfolio/{image_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_portfolio_image(
    image_id: uuid.UUID,
    current_user: User = Depends(require_vendor),
    db: Session = Depends(get_db),
) -> Response:
    vendor = vendor_service.get_vendor_profile_or_404(db, current_user)
    vendor_service.delete_portfolio_image(db, vendor, image_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


# --- Verification Status & Documents ---


@router.get("/verification", response_model=VendorVerificationStatusOut)
def get_verification_status(
    current_user: User = Depends(require_vendor),
    db: Session = Depends(get_db),
) -> VendorVerificationStatusOut:
    vendor = vendor_service.get_vendor_profile_or_404(db, current_user)
    return vendor_service.get_verification_status(db, vendor)


@router.get("/trust-score", response_model=VendorTrustScoreOut)
def get_own_trust_score(
    current_user: User = Depends(require_vendor),
    db: Session = Depends(get_db),
) -> VendorTrustScoreOut:
    """View own calculated trust score and factor breakdown (read-only)."""
    vendor = vendor_service.get_vendor_profile_or_404(db, current_user)
    return trust_engine.get_or_calculate_vendor_trust(db, vendor.id)


@router.post(
    "/verification/documents",
    response_model=VendorVerificationDocumentOut,
    status_code=status.HTTP_201_CREATED,
)
async def upload_verification_document(
    file: UploadFile = File(...),
    document_type: VerificationDocumentType = Form(...),
    document_name: str | None = Form(default=None, max_length=200),
    current_user: User = Depends(require_vendor),
    db: Session = Depends(get_db),
) -> VendorVerificationDocumentOut:
    vendor = vendor_service.get_vendor_profile_or_404(db, current_user)
    return await vendor_service.upload_verification_document(
        db,
        vendor,
        file=file,
        document_type=document_type,
        document_name=document_name,
    )


@router.get("/verification/documents/{document_id}/download")
def download_own_verification_document(
    document_id: uuid.UUID,
    current_user: User = Depends(require_vendor),
    db: Session = Depends(get_db),
) -> Response:
    vendor = vendor_service.get_vendor_profile_or_404(db, current_user)
    content, mime_type, doc_name = vendor_service.read_vendor_own_document(
        db, vendor, document_id
    )
    safe_filename = re.sub(r'["\\\r\n;/]+', "_", doc_name or "document")
    return Response(
        content=content,
        media_type=mime_type,
        headers={
            "Content-Disposition": f'inline; filename="{safe_filename}"',
            "X-Content-Type-Options": "nosniff",
        },
    )


# --- Services CRUD ---


@router.get("/services", response_model=list[VendorServiceOut])
def list_services(
    current_user: User = Depends(require_vendor),
    db: Session = Depends(get_db),
) -> list[VendorServiceOut]:
    vendor = vendor_service.get_vendor_profile_or_404(db, current_user)
    return vendor_service.list_vendor_services(db, vendor)


@router.post(
    "/services", response_model=VendorServiceOut, status_code=status.HTTP_201_CREATED
)
def create_service(
    payload: VendorServiceCreate,
    current_user: User = Depends(require_vendor),
    db: Session = Depends(get_db),
) -> VendorServiceOut:
    vendor = vendor_service.get_vendor_profile_or_404(db, current_user)
    return vendor_service.create_vendor_service(db, vendor, payload)


@router.patch("/services/{service_id}", response_model=VendorServiceOut)
@router.put("/services/{service_id}", response_model=VendorServiceOut)
def update_service(
    service_id: uuid.UUID,
    payload: VendorServiceUpdate,
    current_user: User = Depends(require_vendor),
    db: Session = Depends(get_db),
) -> VendorServiceOut:
    vendor = vendor_service.get_vendor_profile_or_404(db, current_user)
    return vendor_service.update_vendor_service(db, vendor, service_id, payload)


@router.delete("/services/{service_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_service(
    service_id: uuid.UUID,
    current_user: User = Depends(require_vendor),
    db: Session = Depends(get_db),
) -> Response:
    vendor = vendor_service.get_vendor_profile_or_404(db, current_user)
    vendor_service.delete_vendor_service(db, vendor, service_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


# --- Packages CRUD ---


@router.get("/packages", response_model=list[VendorPackageOut])
def list_packages(
    current_user: User = Depends(require_vendor),
    db: Session = Depends(get_db),
) -> list[VendorPackageOut]:
    vendor = vendor_service.get_vendor_profile_or_404(db, current_user)
    return vendor_service.list_vendor_packages(db, vendor)


@router.post(
    "/packages", response_model=VendorPackageOut, status_code=status.HTTP_201_CREATED
)
def create_package(
    payload: VendorPackageCreate,
    current_user: User = Depends(require_vendor),
    db: Session = Depends(get_db),
) -> VendorPackageOut:
    vendor = vendor_service.get_vendor_profile_or_404(db, current_user)
    return vendor_service.create_vendor_package(db, vendor, payload)


@router.patch("/packages/{package_id}", response_model=VendorPackageOut)
@router.put("/packages/{package_id}", response_model=VendorPackageOut)
def update_package(
    package_id: uuid.UUID,
    payload: VendorPackageUpdate,
    current_user: User = Depends(require_vendor),
    db: Session = Depends(get_db),
) -> VendorPackageOut:
    vendor = vendor_service.get_vendor_profile_or_404(db, current_user)
    return vendor_service.update_vendor_package(db, vendor, package_id, payload)


@router.delete("/packages/{package_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_package(
    package_id: uuid.UUID,
    current_user: User = Depends(require_vendor),
    db: Session = Depends(get_db),
) -> Response:
    vendor = vendor_service.get_vendor_profile_or_404(db, current_user)
    vendor_service.delete_vendor_package(db, vendor, package_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


# --- Availability Management ---


@router.get("/availability", response_model=list[VendorAvailabilityOut])
def list_availability(
    from_date: date | None = Query(default=None),
    to_date: date | None = Query(default=None),
    current_user: User = Depends(require_vendor),
    db: Session = Depends(get_db),
) -> list[VendorAvailabilityOut]:
    vendor = vendor_service.get_vendor_profile_or_404(db, current_user)
    return vendor_service.list_vendor_availability(db, vendor, from_date=from_date, to_date=to_date)


@router.post(
    "/availability",
    response_model=VendorAvailabilityOut,
    status_code=status.HTTP_201_CREATED,
)
def create_availability(
    payload: VendorAvailabilityCreate,
    current_user: User = Depends(require_vendor),
    db: Session = Depends(get_db),
) -> VendorAvailabilityOut:
    vendor = vendor_service.get_vendor_profile_or_404(db, current_user)
    return vendor_service.create_availability_slot(db, vendor, payload)


@router.patch("/availability/{slot_id}", response_model=VendorAvailabilityOut)
@router.put("/availability/{slot_id}", response_model=VendorAvailabilityOut)
def update_availability(
    slot_id: uuid.UUID,
    payload: VendorAvailabilityUpdate,
    current_user: User = Depends(require_vendor),
    db: Session = Depends(get_db),
) -> VendorAvailabilityOut:
    vendor = vendor_service.get_vendor_profile_or_404(db, current_user)
    return vendor_service.update_availability_slot(db, vendor, slot_id, payload)


@router.delete("/availability/{slot_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_availability(
    slot_id: uuid.UUID,
    current_user: User = Depends(require_vendor),
    db: Session = Depends(get_db),
) -> Response:
    vendor = vendor_service.get_vendor_profile_or_404(db, current_user)
    vendor_service.delete_availability_slot(db, vendor, slot_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
