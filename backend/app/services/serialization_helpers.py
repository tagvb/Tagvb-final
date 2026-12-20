import math

from app.core.config import get_settings
from app.models.vendor_media import VendorPortfolioImage, VendorVerificationDocument
from app.models.vendor_service import VendorPackage, VendorService
from app.schemas.vendor import (
    VendorPackageOut,
    VendorPortfolioImageOut,
    VendorServiceOut,
    VendorVerificationDocumentOut,
)
from app.services.storage_service import create_signed_access_url


def total_pages_for(total: int, page_size: int) -> int:
    if total <= 0:
        return 1
    return math.ceil(total / page_size)


def serialize_portfolio_image(image: VendorPortfolioImage) -> VendorPortfolioImageOut:
    settings = get_settings()
    url = image.public_url or create_signed_access_url(
        image.storage_bucket, image.storage_path, settings.API_V1_PREFIX
    )
    return VendorPortfolioImageOut(
        id=image.id,
        vendor_id=image.vendor_id,
        title=image.title,
        caption=image.caption,
        mime_type=image.mime_type,
        file_size_bytes=image.file_size_bytes,
        is_cover=image.is_cover,
        image_url=url,
        created_at=image.created_at,
    )


def serialize_verification_document(
    doc: VendorVerificationDocument, include_download_url: bool = True
) -> VendorVerificationDocumentOut:
    settings = get_settings()
    url = (
        create_signed_access_url(doc.storage_bucket, doc.storage_path, settings.API_V1_PREFIX)
        if include_download_url
        else None
    )
    return VendorVerificationDocumentOut(
        id=doc.id,
        vendor_id=doc.vendor_id,
        document_type=doc.document_type,
        document_name=doc.document_name,
        mime_type=doc.mime_type,
        file_size_bytes=doc.file_size_bytes,
        review_status=doc.review_status,
        reviewer_notes=doc.reviewer_notes,
        reviewed_at=doc.reviewed_at,
        download_url=url,
        created_at=doc.created_at,
    )


def serialize_service(service: VendorService) -> VendorServiceOut:
    return VendorServiceOut(
        id=service.id,
        vendor_id=service.vendor_id,
        category_id=service.category_id,
        category_name=service.category.name if service.category else None,
        title=service.title,
        description=service.description,
        price=service.price,
        pricing_unit=service.pricing_unit,
        min_capacity=service.min_capacity,
        max_capacity=service.max_capacity,
        duration_hours=service.duration_hours,
        is_active=service.is_active,
        created_at=service.created_at,
        updated_at=service.updated_at,
    )


def serialize_package(package: VendorPackage) -> VendorPackageOut:
    return VendorPackageOut(
        id=package.id,
        vendor_id=package.vendor_id,
        category_id=package.category_id,
        category_name=package.category.name if package.category else None,
        title=package.title,
        description=package.description,
        price=package.price,
        included_items=list(package.included_items or []),
        min_guests=package.min_guests,
        max_guests=package.max_guests,
        duration_hours=package.duration_hours,
        is_active=package.is_active,
        created_at=package.created_at,
        updated_at=package.updated_at,
    )
