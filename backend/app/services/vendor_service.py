import uuid
from datetime import date, time

from fastapi import HTTPException, UploadFile, status
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, joinedload

from app.core.config import get_settings
from app.models.enums import (
    AvailabilityStatus,
    DocumentReviewStatus,
    NotificationType,
    VendorVerificationStatus,
    VerificationDocumentType,
)
from app.services import notification_service
from app.models.user import User
from app.models.vendor_availability import VendorAvailability
from app.models.vendor_category import VendorCategory
from app.models.vendor_media import VendorPortfolioImage, VendorVerificationDocument
from app.models.vendor_profile import VendorProfile
from app.models.vendor_service import VendorPackage, VendorService
from app.schemas.user import UserOut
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
from app.services.serialization_helpers import (
    serialize_package,
    serialize_portfolio_image,
    serialize_service,
    serialize_verification_document,
)
from app.services.storage_service import (
    ALLOWED_DOCUMENT_TYPES,
    ALLOWED_IMAGE_TYPES,
    build_vendor_storage_path,
    delete_object,
    read_and_validate_upload,
    read_object_bytes,
    upload_bytes,
)


def get_vendor_profile_or_404(db: Session, current_user: User) -> VendorProfile:
    profile = db.execute(
        select(VendorProfile)
        .options(joinedload(VendorProfile.category))
        .where(VendorProfile.user_id == current_user.id)
    ).scalar_one_or_none()
    if profile is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Vendor business profile has not been created yet.",
        )
    return profile


def _resolve_category(
    db: Session, category_id: uuid.UUID | None, primary_category: str | None = None
) -> VendorCategory | None:
    if category_id is not None:
        category = db.execute(
            select(VendorCategory).where(
                VendorCategory.id == category_id, VendorCategory.is_active.is_(True)
            )
        ).scalar_one_or_none()
        if category is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Selected vendor category does not exist or is inactive.",
            )
        return category

    if primary_category:
        return db.execute(
            select(VendorCategory).where(
                func.lower(VendorCategory.name) == primary_category.strip().lower(),
                VendorCategory.is_active.is_(True),
            )
        ).scalar_one_or_none()

    return None


def get_vendor_dashboard_metrics(db: Session, vendor_id: uuid.UUID) -> dict[str, int]:
    today = date.today()
    services_count = db.execute(
        select(func.count(VendorService.id)).where(VendorService.vendor_id == vendor_id)
    ).scalar_one()
    packages_count = db.execute(
        select(func.count(VendorPackage.id)).where(VendorPackage.vendor_id == vendor_id)
    ).scalar_one()
    images_count = db.execute(
        select(func.count(VendorPortfolioImage.id)).where(
            VendorPortfolioImage.vendor_id == vendor_id
        )
    ).scalar_one()
    docs_count = db.execute(
        select(func.count(VendorVerificationDocument.id)).where(
            VendorVerificationDocument.vendor_id == vendor_id
        )
    ).scalar_one()
    upcoming_available = db.execute(
        select(func.count(VendorAvailability.id)).where(
            VendorAvailability.vendor_id == vendor_id,
            VendorAvailability.status == AvailabilityStatus.AVAILABLE,
            VendorAvailability.available_date >= today,
        )
    ).scalar_one()
    return {
        "services_count": services_count,
        "packages_count": packages_count,
        "portfolio_images_count": images_count,
        "verification_documents_count": docs_count,
        "upcoming_available_dates_count": upcoming_available,
    }


def create_vendor_profile(
    db: Session, current_user: User, payload: VendorBusinessProfileCreate
) -> UserOut:
    existing = db.execute(
        select(VendorProfile.id).where(VendorProfile.user_id == current_user.id)
    ).scalar_one_or_none()
    if existing is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Vendor business profile already exists. Use PATCH to update it.",
        )

    category = _resolve_category(db, payload.category_id, payload.primary_category)
    profile = VendorProfile(
        user_id=current_user.id,
        category_id=category.id if category else None,
        business_name=payload.business_name,
        primary_category=category.name if category else payload.primary_category,
        business_description=payload.business_description.strip()
        if payload.business_description
        else None,
        business_email=str(payload.business_email).strip().lower()
        if payload.business_email
        else current_user.email,
        business_phone=payload.business_phone.strip()
        if payload.business_phone
        else current_user.phone,
        address=payload.address.strip() if payload.address else None,
        city=payload.city.strip() if payload.city else None,
        state=payload.state.strip() if payload.state else None,
        country=payload.country.strip() if payload.country else None,
        service_radius_km=payload.service_radius_km,
        years_experience=payload.years_experience,
        is_accepting_bookings=payload.is_accepting_bookings,
        verification_status=VendorVerificationStatus.PENDING,
    )
    db.add(profile)
    db.commit()

    refreshed = db.execute(
        select(User).options(joinedload(User.vendor_profile)).where(User.id == current_user.id)
    ).scalar_one()
    return UserOut.model_validate(refreshed)


def update_vendor_profile(
    db: Session, current_user: User, payload: VendorBusinessProfileUpdate
) -> UserOut:
    profile = get_vendor_profile_or_404(db, current_user)

    if payload.full_name is not None:
        cleaned_name = payload.full_name.strip()
        if not cleaned_name:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail="full_name cannot be blank.",
            )
        current_user.full_name = cleaned_name
    if payload.phone is not None:
        current_user.phone = payload.phone.strip() or None

    if payload.business_name is not None:
        cleaned_biz = payload.business_name.strip()
        if not cleaned_biz:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail="business_name cannot be blank.",
            )
        profile.business_name = cleaned_biz

    if payload.category_id is not None or payload.primary_category is not None:
        category = _resolve_category(db, payload.category_id, payload.primary_category)
        if category is not None:
            profile.category_id = category.id
            profile.primary_category = category.name
        elif payload.primary_category is not None:
            profile.primary_category = payload.primary_category.strip() or None

    for field in ("business_description", "business_phone", "address", "city", "state", "country"):
        val = getattr(payload, field)
        if val is not None:
            setattr(profile, field, val.strip() or None)

    if payload.business_email is not None:
        profile.business_email = str(payload.business_email).strip().lower()
    if payload.service_radius_km is not None:
        profile.service_radius_km = payload.service_radius_km
    if payload.years_experience is not None:
        profile.years_experience = payload.years_experience
    if payload.is_accepting_bookings is not None:
        profile.is_accepting_bookings = payload.is_accepting_bookings

    db.commit()
    refreshed = db.execute(
        select(User).options(joinedload(User.vendor_profile)).where(User.id == current_user.id)
    ).scalar_one()
    return UserOut.model_validate(refreshed)


# --- Portfolio Images ---


def list_portfolio_images(db: Session, vendor: VendorProfile) -> list[VendorPortfolioImageOut]:
    rows = (
        db.execute(
            select(VendorPortfolioImage)
            .where(VendorPortfolioImage.vendor_id == vendor.id)
            .order_by(VendorPortfolioImage.is_cover.desc(), VendorPortfolioImage.created_at.desc())
        )
        .scalars()
        .all()
    )
    return [serialize_portfolio_image(img) for img in rows]


async def upload_portfolio_image(
    db: Session,
    vendor: VendorProfile,
    file: UploadFile,
    title: str | None = None,
    caption: str | None = None,
    is_cover: bool = False,
) -> VendorPortfolioImageOut:
    settings = get_settings()
    content, detected_mime, safe_name = await read_and_validate_upload(
        file, ALLOWED_IMAGE_TYPES, settings.MAX_IMAGE_UPLOAD_MB
    )

    bucket = settings.SUPABASE_PORTFOLIO_BUCKET
    storage_path = build_vendor_storage_path(vendor.id, "portfolio", safe_name)
    public_url = upload_bytes(bucket, storage_path, content, detected_mime)

    existing_count = db.execute(
        select(func.count(VendorPortfolioImage.id)).where(
            VendorPortfolioImage.vendor_id == vendor.id
        )
    ).scalar_one()
    effective_cover = is_cover or existing_count == 0

    if effective_cover:
        existing_covers = (
            db.execute(
                select(VendorPortfolioImage).where(
                    VendorPortfolioImage.vendor_id == vendor.id,
                    VendorPortfolioImage.is_cover.is_(True),
                )
            )
            .scalars()
            .all()
        )
        for img in existing_covers:
            img.is_cover = False

    record = VendorPortfolioImage(
        vendor_id=vendor.id,
        title=title.strip() if title else None,
        caption=caption.strip() if caption else None,
        storage_bucket=bucket,
        storage_path=storage_path,
        public_url=public_url,
        mime_type=detected_mime,
        file_size_bytes=len(content),
        is_cover=effective_cover,
    )
    db.add(record)
    db.commit()
    db.refresh(record)
    return serialize_portfolio_image(record)


def set_cover_portfolio_image(
    db: Session, vendor: VendorProfile, image_id: uuid.UUID
) -> VendorPortfolioImageOut:
    target = db.execute(
        select(VendorPortfolioImage).where(
            VendorPortfolioImage.id == image_id,
            VendorPortfolioImage.vendor_id == vendor.id,
        )
    ).scalar_one_or_none()
    if target is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Portfolio image not found."
        )

    all_images = (
        db.execute(
            select(VendorPortfolioImage).where(VendorPortfolioImage.vendor_id == vendor.id)
        )
        .scalars()
        .all()
    )
    for img in all_images:
        img.is_cover = img.id == target.id

    db.commit()
    db.refresh(target)
    return serialize_portfolio_image(target)


def delete_portfolio_image(db: Session, vendor: VendorProfile, image_id: uuid.UUID) -> None:
    target = db.execute(
        select(VendorPortfolioImage).where(
            VendorPortfolioImage.id == image_id,
            VendorPortfolioImage.vendor_id == vendor.id,
        )
    ).scalar_one_or_none()
    if target is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Portfolio image not found."
        )

    bucket, storage_path = target.storage_bucket, target.storage_path
    db.delete(target)
    db.commit()
    delete_object(bucket, storage_path)


# --- Verification Documents & Status ---


def get_verification_status(db: Session, vendor: VendorProfile) -> VendorVerificationStatusOut:
    docs = (
        db.execute(
            select(VendorVerificationDocument)
            .where(VendorVerificationDocument.vendor_id == vendor.id)
            .order_by(VendorVerificationDocument.created_at.desc())
        )
        .scalars()
        .all()
    )
    return VendorVerificationStatusOut(
        verification_status=vendor.verification_status,
        verification_notes=vendor.verification_notes,
        documents_count=len(docs),
        documents=[serialize_verification_document(doc) for doc in docs],
    )


async def upload_verification_document(
    db: Session,
    vendor: VendorProfile,
    file: UploadFile,
    document_type: VerificationDocumentType,
    document_name: str | None = None,
) -> VendorVerificationDocumentOut:
    settings = get_settings()
    content, detected_mime, safe_name = await read_and_validate_upload(
        file, ALLOWED_DOCUMENT_TYPES, settings.MAX_DOC_UPLOAD_MB
    )

    bucket = settings.SUPABASE_DOCS_BUCKET
    storage_path = build_vendor_storage_path(vendor.id, "verification", safe_name)
    upload_bytes(bucket, storage_path, content, detected_mime)

    doc = VendorVerificationDocument(
        vendor_id=vendor.id,
        document_type=document_type,
        document_name=(document_name.strip() if document_name else safe_name)[:200],
        storage_bucket=bucket,
        storage_path=storage_path,
        mime_type=detected_mime,
        file_size_bytes=len(content),
        review_status=DocumentReviewStatus.PENDING,
    )
    db.add(doc)

    # Re-enter review queue if previously rejected
    if vendor.verification_status == VendorVerificationStatus.REJECTED:
        vendor.verification_status = VendorVerificationStatus.PENDING

    notification_service.notify_admins(
        db,
        notification_type=NotificationType.VERIFICATION,
        title="New Verification Document Submitted",
        message=f"{vendor.business_name} uploaded '{doc.document_name}' ({document_type.value}) for verification review.",
        related_entity_type="vendor",
        related_entity_id=vendor.user_id,
        link_path=f"/admin/vendors/{vendor.user_id}",
    )

    db.commit()
    db.refresh(doc)
    return serialize_verification_document(doc)


def read_vendor_own_document(
    db: Session, vendor: VendorProfile, document_id: uuid.UUID
) -> tuple[bytes, str, str]:
    doc = db.execute(
        select(VendorVerificationDocument).where(
            VendorVerificationDocument.id == document_id,
            VendorVerificationDocument.vendor_id == vendor.id,
        )
    ).scalar_one_or_none()
    if doc is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Verification document not found.",
        )
    content = read_object_bytes(doc.storage_bucket, doc.storage_path)
    return content, doc.mime_type, doc.document_name


# --- Services CRUD ---


def list_vendor_services(db: Session, vendor: VendorProfile) -> list[VendorServiceOut]:
    rows = (
        db.execute(
            select(VendorService)
            .options(joinedload(VendorService.category))
            .where(VendorService.vendor_id == vendor.id)
            .order_by(VendorService.created_at.desc())
        )
        .scalars()
        .all()
    )
    return [serialize_service(row) for row in rows]


def create_vendor_service(
    db: Session, vendor: VendorProfile, payload: VendorServiceCreate
) -> VendorServiceOut:
    _resolve_category(db, payload.category_id)
    service = VendorService(
        vendor_id=vendor.id,
        category_id=payload.category_id,
        title=payload.title.strip(),
        description=payload.description.strip() if payload.description else None,
        price=payload.price,
        pricing_unit=payload.pricing_unit,
        min_capacity=payload.min_capacity,
        max_capacity=payload.max_capacity,
        duration_hours=payload.duration_hours,
        is_active=payload.is_active,
    )
    db.add(service)
    db.commit()
    hydrated = db.execute(
        select(VendorService)
        .options(joinedload(VendorService.category))
        .where(VendorService.id == service.id)
    ).scalar_one()
    return serialize_service(hydrated)


def update_vendor_service(
    db: Session,
    vendor: VendorProfile,
    service_id: uuid.UUID,
    payload: VendorServiceUpdate,
) -> VendorServiceOut:
    service = db.execute(
        select(VendorService)
        .options(joinedload(VendorService.category))
        .where(VendorService.id == service_id, VendorService.vendor_id == vendor.id)
    ).scalar_one_or_none()
    if service is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Service not found.")

    if payload.category_id is not None:
        _resolve_category(db, payload.category_id)
        service.category_id = payload.category_id
    if payload.title is not None:
        cleaned = payload.title.strip()
        if not cleaned:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail="title cannot be blank.",
            )
        service.title = cleaned
    if payload.description is not None:
        service.description = payload.description.strip() or None
    if payload.price is not None:
        service.price = payload.price
    if payload.pricing_unit is not None:
        service.pricing_unit = payload.pricing_unit
    if payload.min_capacity is not None:
        service.min_capacity = payload.min_capacity
    if payload.max_capacity is not None:
        service.max_capacity = payload.max_capacity
    if payload.duration_hours is not None:
        service.duration_hours = payload.duration_hours
    if payload.is_active is not None:
        service.is_active = payload.is_active

    if (
        service.min_capacity is not None
        and service.max_capacity is not None
        and service.min_capacity > service.max_capacity
    ):
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="min_capacity cannot exceed max_capacity.",
        )

    db.commit()
    hydrated = db.execute(
        select(VendorService)
        .options(joinedload(VendorService.category))
        .where(VendorService.id == service.id)
    ).scalar_one()
    return serialize_service(hydrated)


def delete_vendor_service(db: Session, vendor: VendorProfile, service_id: uuid.UUID) -> None:
    service = db.execute(
        select(VendorService).where(
            VendorService.id == service_id, VendorService.vendor_id == vendor.id
        )
    ).scalar_one_or_none()
    if service is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Service not found.")
    db.delete(service)
    db.commit()


# --- Packages CRUD ---


def list_vendor_packages(db: Session, vendor: VendorProfile) -> list[VendorPackageOut]:
    rows = (
        db.execute(
            select(VendorPackage)
            .options(joinedload(VendorPackage.category))
            .where(VendorPackage.vendor_id == vendor.id)
            .order_by(VendorPackage.created_at.desc())
        )
        .scalars()
        .all()
    )
    return [serialize_package(row) for row in rows]


def create_vendor_package(
    db: Session, vendor: VendorProfile, payload: VendorPackageCreate
) -> VendorPackageOut:
    _resolve_category(db, payload.category_id)
    package = VendorPackage(
        vendor_id=vendor.id,
        category_id=payload.category_id,
        title=payload.title.strip(),
        description=payload.description.strip() if payload.description else None,
        price=payload.price,
        included_items=payload.included_items,
        min_guests=payload.min_guests,
        max_guests=payload.max_guests,
        duration_hours=payload.duration_hours,
        is_active=payload.is_active,
    )
    db.add(package)
    db.commit()
    hydrated = db.execute(
        select(VendorPackage)
        .options(joinedload(VendorPackage.category))
        .where(VendorPackage.id == package.id)
    ).scalar_one()
    return serialize_package(hydrated)


def update_vendor_package(
    db: Session,
    vendor: VendorProfile,
    package_id: uuid.UUID,
    payload: VendorPackageUpdate,
) -> VendorPackageOut:
    package = db.execute(
        select(VendorPackage)
        .options(joinedload(VendorPackage.category))
        .where(VendorPackage.id == package_id, VendorPackage.vendor_id == vendor.id)
    ).scalar_one_or_none()
    if package is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Package not found.")

    if payload.category_id is not None:
        _resolve_category(db, payload.category_id)
        package.category_id = payload.category_id
    if payload.title is not None:
        cleaned = payload.title.strip()
        if not cleaned:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail="title cannot be blank.",
            )
        package.title = cleaned
    if payload.description is not None:
        package.description = payload.description.strip() or None
    if payload.price is not None:
        package.price = payload.price
    if payload.included_items is not None:
        package.included_items = [item.strip() for item in payload.included_items if item and item.strip()]
    if payload.min_guests is not None:
        package.min_guests = payload.min_guests
    if payload.max_guests is not None:
        package.max_guests = payload.max_guests
    if payload.duration_hours is not None:
        package.duration_hours = payload.duration_hours
    if payload.is_active is not None:
        package.is_active = payload.is_active

    if (
        package.min_guests is not None
        and package.max_guests is not None
        and package.min_guests > package.max_guests
    ):
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="min_guests cannot exceed max_guests.",
        )

    db.commit()
    hydrated = db.execute(
        select(VendorPackage)
        .options(joinedload(VendorPackage.category))
        .where(VendorPackage.id == package.id)
    ).scalar_one()
    return serialize_package(hydrated)


def delete_vendor_package(db: Session, vendor: VendorProfile, package_id: uuid.UUID) -> None:
    package = db.execute(
        select(VendorPackage).where(
            VendorPackage.id == package_id, VendorPackage.vendor_id == vendor.id
        )
    ).scalar_one_or_none()
    if package is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Package not found.")
    db.delete(package)
    db.commit()


# --- Availability Management ---


def _ensure_no_overlapping_slot(
    db: Session,
    vendor_id: uuid.UUID,
    target_date: date,
    start_time: time,
    end_time: time,
    exclude_slot_id: uuid.UUID | None = None,
) -> None:
    existing_slots = (
        db.execute(
            select(VendorAvailability).where(
                VendorAvailability.vendor_id == vendor_id,
                VendorAvailability.available_date == target_date,
            )
        )
        .scalars()
        .all()
    )
    for slot in existing_slots:
        if exclude_slot_id is not None and slot.id == exclude_slot_id:
            continue
        if start_time < slot.end_time and end_time > slot.start_time:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=(
                    f"Availability slot overlaps or duplicates an existing entry on {target_date} "
                    f"({slot.start_time.strftime('%H:%M')} - {slot.end_time.strftime('%H:%M')})."
                ),
            )


def list_vendor_availability(
    db: Session,
    vendor: VendorProfile,
    from_date: date | None = None,
    to_date: date | None = None,
) -> list[VendorAvailabilityOut]:
    stmt = select(VendorAvailability).where(VendorAvailability.vendor_id == vendor.id)
    if from_date is not None:
        stmt = stmt.where(VendorAvailability.available_date >= from_date)
    if to_date is not None:
        stmt = stmt.where(VendorAvailability.available_date <= to_date)
    stmt = stmt.order_by(VendorAvailability.available_date.asc(), VendorAvailability.start_time.asc())
    rows = db.execute(stmt).scalars().all()
    return [VendorAvailabilityOut.model_validate(row) for row in rows]


def create_availability_slot(
    db: Session, vendor: VendorProfile, payload: VendorAvailabilityCreate
) -> VendorAvailabilityOut:
    if payload.status == AvailabilityStatus.BOOKED:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Vendors cannot manually create 'booked' slots.",
        )

    _ensure_no_overlapping_slot(
        db, vendor.id, payload.available_date, payload.start_time, payload.end_time
    )

    slot = VendorAvailability(
        vendor_id=vendor.id,
        available_date=payload.available_date,
        start_time=payload.start_time,
        end_time=payload.end_time,
        status=payload.status,
        notes=payload.notes.strip() if payload.notes else None,
    )
    try:
        db.add(slot)
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Duplicate availability slot for this date and time range.",
        ) from exc

    db.refresh(slot)
    return VendorAvailabilityOut.model_validate(slot)


def update_availability_slot(
    db: Session,
    vendor: VendorProfile,
    slot_id: uuid.UUID,
    payload: VendorAvailabilityUpdate,
) -> VendorAvailabilityOut:
    slot = db.execute(
        select(VendorAvailability).where(
            VendorAvailability.id == slot_id,
            VendorAvailability.vendor_id == vendor.id,
        )
    ).scalar_one_or_none()
    if slot is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Availability slot not found."
        )

    if slot.status == AvailabilityStatus.BOOKED:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Booked availability slots cannot be modified.",
        )

    new_start = payload.start_time if payload.start_time is not None else slot.start_time
    new_end = payload.end_time if payload.end_time is not None else slot.end_time
    if new_start >= new_end:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="start_time must be earlier than end_time.",
        )

    if payload.start_time is not None or payload.end_time is not None:
        _ensure_no_overlapping_slot(
            db, vendor.id, slot.available_date, new_start, new_end, exclude_slot_id=slot.id
        )

    slot.start_time = new_start
    slot.end_time = new_end
    if payload.status is not None:
        if payload.status == AvailabilityStatus.BOOKED:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail="Vendors cannot manually mark slots as 'booked'.",
            )
        slot.status = payload.status
    if payload.notes is not None:
        slot.notes = payload.notes.strip() or None

    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Duplicate availability slot for this date and time range.",
        ) from exc

    db.refresh(slot)
    return VendorAvailabilityOut.model_validate(slot)


def delete_availability_slot(db: Session, vendor: VendorProfile, slot_id: uuid.UUID) -> None:
    slot = db.execute(
        select(VendorAvailability).where(
            VendorAvailability.id == slot_id,
            VendorAvailability.vendor_id == vendor.id,
        )
    ).scalar_one_or_none()
    if slot is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Availability slot not found."
        )
    if slot.status == AvailabilityStatus.BOOKED:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Booked availability slots cannot be deleted.",
        )
    db.delete(slot)
    db.commit()
