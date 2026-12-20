import uuid

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.vendor_category import VendorCategory

DEFAULT_CATEGORIES: list[dict[str, str]] = [
    {
        "id": "11111111-1111-4111-8111-111111111101",
        "name": "Catering",
        "slug": "catering",
        "description": "Full-service event catering, buffets, live counters, and beverages.",
    },
    {
        "id": "11111111-1111-4111-8111-111111111102",
        "name": "Photography",
        "slug": "photography",
        "description": "Candid, traditional, and aerial photography & videography services.",
    },
    {
        "id": "11111111-1111-4111-8111-111111111103",
        "name": "Decoration",
        "slug": "decoration",
        "description": "Stage setup, floral arrangements, theme design, and mandap decor.",
    },
    {
        "id": "11111111-1111-4111-8111-111111111104",
        "name": "Venue",
        "slug": "venue",
        "description": "Banquet halls, outdoor lawns, convention centers, and resort spaces.",
    },
    {
        "id": "11111111-1111-4111-8111-111111111105",
        "name": "Music & DJ",
        "slug": "music-dj",
        "description": "Live bands, DJs, emcees, and entertainment artists.",
    },
    {
        "id": "11111111-1111-4111-8111-111111111106",
        "name": "Lighting & Sound",
        "slug": "lighting-sound",
        "description": "Professional PA systems, stage lighting, LED walls, and AV production.",
    },
    {
        "id": "11111111-1111-4111-8111-111111111107",
        "name": "Security",
        "slug": "security",
        "description": "Event bouncers, crowd management, VIP protection, and access control.",
    },
    {
        "id": "11111111-1111-4111-8111-111111111108",
        "name": "Transportation",
        "slug": "transportation",
        "description": "Guest shuttles, luxury wedding cars, and logistics fleets.",
    },
    {
        "id": "11111111-1111-4111-8111-111111111109",
        "name": "Makeup & Styling",
        "slug": "makeup-styling",
        "description": "Bridal makeup, hairstyling, and event wardrobe styling.",
    },
    {
        "id": "11111111-1111-4111-8111-111111111110",
        "name": "Florist",
        "slug": "florist",
        "description": "Fresh flower garlands, centerpieces, and custom floral installations.",
    },
]


def ensure_default_categories(db: Session) -> None:
    """Idempotently seed standard event vendor categories if not already present."""
    existing_slugs = set(db.execute(select(VendorCategory.slug)).scalars().all())
    added = False
    for item in DEFAULT_CATEGORIES:
        if item["slug"] not in existing_slugs:
            db.add(
                VendorCategory(
                    id=uuid.UUID(item["id"]),
                    name=item["name"],
                    slug=item["slug"],
                    description=item["description"],
                    is_active=True,
                )
            )
            added = True
    if added:
        db.commit()
