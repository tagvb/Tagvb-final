"""Idempotent CLI script to seed realistic vendors, services, packages, media,
availability, sample completed bookings/reviews, and trust metrics for TAG-VB.

Usage:
    cd backend
    .\\.venv\\Scripts\\python.exe -m app.scripts.seed_test_vendors
"""

import struct
import uuid
import zlib
from datetime import date, datetime, time, timedelta, timezone
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.security import hash_password
from app.db.seed_categories import ensure_default_categories
from app.db.session import get_session_factory
from app.models.booking import Booking, BookingItem
from app.models.customer_profile import CustomerProfile
from app.models.enums import (
    AccountStatus,
    AvailabilityStatus,
    BookingItemStatus,
    BookingStatus,
    BookingType,
    DocumentReviewStatus,
    PricingUnit,
    ReviewModerationStatus,
    UserRole,
    VendorVerificationStatus,
    VerificationDocumentType,
)
from app.models.review import Review
from app.models.user import User
from app.models.vendor_availability import VendorAvailability
from app.models.vendor_category import VendorCategory
from app.models.vendor_media import VendorPortfolioImage, VendorVerificationDocument
from app.models.vendor_profile import VendorProfile
from app.models.vendor_service import VendorPackage, VendorService
from app.services.storage_service import build_vendor_storage_path, upload_bytes
from app.services.trust_engine import calculate_and_persist_vendor_trust

TEST_ACCOUNT_PASSWORD = "TestVendor123!"
TEST_CUSTOMER_EMAIL = "test.customer@tagvb-demo.com"
PARTY_HALLS_CAT_ID = uuid.UUID("11111111-1111-4111-8111-111111111111")

VALID_PDF_BYTES = (
    b"%PDF-1.4\n1 0 obj\n<< /Type /Catalog >>\nendobj\n"
    b"trailer\n<< /Root 1 0 R >>\n%%EOF\n"
)


def _generate_png_bytes(rgb_top: tuple[int, int, int], rgb_bottom: tuple[int, int, int]) -> bytes:
    """Generate a valid 160x100 gradient PNG image using stdlib zlib (zero external deps)."""
    width, height = 160, 100
    rows = []
    for y in range(height):
        t = y / max(1, height - 1)
        r = int(rgb_top[0] * (1 - t) + rgb_bottom[0] * t)
        g = int(rgb_top[1] * (1 - t) + rgb_bottom[1] * t)
        b = int(rgb_top[2] * (1 - t) + rgb_bottom[2] * t)
        rows.append(b"\x00" + bytes((r, g, b)) * width)
    raw = b"".join(rows)

    def chunk(tag: bytes, data: bytes) -> bytes:
        return (
            struct.pack("!I", len(data))
            + tag
            + data
            + struct.pack("!I", zlib.crc32(tag + data) & 0xFFFFFFFF)
        )

    ihdr = struct.pack("!IIBBBBB", width, height, 8, 2, 0, 0, 0)
    return (
        b"\x89PNG\r\n\x1a\n"
        + chunk(b"IHDR", ihdr)
        + chunk(b"IDAT", zlib.compress(raw, level=6))
        + chunk(b"IEND", b"")
    )


def _ensure_party_halls_category(db: Session) -> dict[str, VendorCategory]:
    ensure_default_categories(db)
    party_halls = db.execute(
        select(VendorCategory).where(VendorCategory.slug == "party-halls")
    ).scalar_one_or_none()
    if party_halls is None:
        party_halls = VendorCategory(
            id=PARTY_HALLS_CAT_ID,
            name="Party Halls",
            slug="party-halls",
            description="Small, medium, and large event & banquet halls with guest facilities.",
            is_active=True,
        )
        db.add(party_halls)
        db.commit()

    cats = db.execute(select(VendorCategory)).scalars().all()
    return {c.slug: c for c in cats}


def _ensure_test_customer(db: Session) -> CustomerProfile:
    existing = db.execute(
        select(User).where(User.email == TEST_CUSTOMER_EMAIL)
    ).scalar_one_or_none()
    if existing and existing.customer_profile:
        return existing.customer_profile

    user = User(
        email=TEST_CUSTOMER_EMAIL,
        password_hash=hash_password(TEST_ACCOUNT_PASSWORD),
        full_name="Riya Menon",
        phone="+919800001000",
        role=UserRole.CUSTOMER,
        account_status=AccountStatus.ACTIVE,
    )
    profile = CustomerProfile(
        user=user,
        city="Coimbatore",
        state="Tamil Nadu",
        country="India",
        preferred_budget_min=Decimal("50000.00"),
        preferred_budget_max=Decimal("300000.00"),
        preferences_notes="Seeded customer account used for sample completed bookings and reviews.",
    )
    db.add(user)
    db.add(profile)
    db.commit()
    db.refresh(profile)
    return profile


VENDOR_SPECS: list[dict] = [
    # ================= CATERING (6 vendors) =================
    {
        "email": "test.catering.annapoorna@tagvb-demo.com",
        "owner_name": "Sundararajan K.",
        "phone": "+919842201001",
        "business_name": "Annapoorna Pure Veg Caterers",
        "category_slug": "catering",
        "description": "Traditional South Indian vegetarian banquets, live dosa & chaat counters, and eco-friendly banana leaf service.",
        "city": "Coimbatore",
        "state": "Tamil Nadu",
        "radius_km": 120,
        "years": 12,
        "verification": VendorVerificationStatus.APPROVED,
        "account_status": AccountStatus.ACTIVE,
        "docs": 2,
        "with_image": True,
        "palette": ((22, 163, 74), (20, 83, 45)),
        "avail_mode": "open_30d",
        "reviews": [(5, "Authentic Sadya & spotless service", "Everything arrived piping hot for 250 guests."), (5, "Best veg buffet in Coimbatore", "Live counter staff were super courteous.")],
        "services": [
            {"title": "Executive Veg Buffet", "desc": "14-item vegetarian buffet with welcome drink, 2 sweets, and live counter. Optional add-on: Live Jalebi Counter (+Rs. 6,500).", "price": "480.00", "unit": PricingUnit.PER_GUEST, "min": 40, "max": 600, "hours": "5.0"},
        ],
        "packages": [
            {"title": "Classic South Indian Leaf Feast (150 Guests)", "desc": "Complete traditional 18-course banana leaf meal for weddings & engagements.", "price": "68000.00", "items": ["Welcome Filter Coffee & Badam Milk", "18-Course Banana Leaf Meal", "2 Traditional Sweets", "Optional Add-on: Mineral Water & Ice Cream (+Rs. 8,000)"], "min": 80, "max": 350, "hours": "5.0"},
            {"title": "Grand Vegetarian Gala Package (300+ Guests)", "desc": "Multi-cuisine veg buffet with chaat, pasta, and dessert stations.", "price": "135000.00", "items": ["3 Welcome Mocktails", "Live Chaat & Dosa Counters", "North & South Indian Main Course", "3 Artisanal Desserts", "Optional Add-on: Midnight Coffee Bar (+Rs. 12,000)"], "min": 200, "max": 800, "hours": "6.0"},
        ],
    },
    {
        "email": "test.catering.royalspice@tagvb-demo.com",
        "owner_name": "Imran Ali",
        "phone": "+919842201002",
        "business_name": "Royal Spice Multi-Cuisine",
        "category_slug": "catering",
        "description": "Mughlai, Chettinad, and Continental non-vegetarian & vegetarian buffets with live grill stations.",
        "city": "Coimbatore",
        "state": "Tamil Nadu",
        "radius_km": 150,
        "years": 9,
        "verification": VendorVerificationStatus.APPROVED,
        "account_status": AccountStatus.ACTIVE,
        "docs": 2,
        "with_image": True,
        "palette": ((220, 38, 38), (127, 29, 29)),
        "avail_mode": "open_30d",
        "reviews": [(5, "Incredible dum biryani", "Guests raved about the live kebab grill."), (4, "Great variety & portioning", "Very professional service team.")],
        "services": [
            {"title": "Non-Veg Signature Buffet", "desc": "4 starters, wood-fired dum biryani, 6 mains, and desserts. Optional add-on: Live Tandoor Grill (+Rs. 11,000).", "price": "650.00", "unit": PricingUnit.PER_GUEST, "min": 50, "max": 500, "hours": "5.5"},
        ],
        "packages": [
            {"title": "Silver Non-Veg Celebration (100 Guests)", "desc": "Balanced veg & non-veg buffet tailored for birthdays and receptions.", "price": "58000.00", "items": ["2 Veg + 2 Non-Veg Starters", "Mutton & Chicken Biryani", "4 Curries & Assorted Breads", "Optional Add-on: Mocktail Bar (+Rs. 9,500)"], "min": 50, "max": 200, "hours": "5.0"},
            {"title": "Royal Banquet Feast (250 Guests)", "desc": "Full luxury catering with live grill, pasta bar, and uniformed servers.", "price": "155000.00", "items": ["Live Kebab & Grill Station", "Dual Veg/Non-Veg Buffet", "6 Uniformed Servers", "Optional Add-on: Chocolate Fountain (+Rs. 14,000)"], "min": 150, "max": 600, "hours": "6.5"},
        ],
    },
    {
        "email": "test.catering.fiesta@tagvb-demo.com",
        "owner_name": "Kavitha Prasad",
        "phone": "+919842201003",
        "business_name": "Fiesta Snacks & Live Counters",
        "category_slug": "catering",
        "description": "High-tea, gourmet finger foods, mocktail bars, and customized snack menus for intimate gatherings.",
        "city": "Coimbatore",
        "state": "Tamil Nadu",
        "radius_km": 80,
        "years": 5,
        "verification": VendorVerificationStatus.APPROVED,
        "account_status": AccountStatus.ACTIVE,
        "docs": 1,
        "with_image": True,
        "palette": ((234, 88, 12), (154, 52, 18)),
        "avail_mode": "open_30d",
        "reviews": [(4, "Fun chaat & mocktail bar", "Ideal for our 80-guest engagement evening.")],
        "services": [
            {"title": "High-Tea & Gourmet Snacks", "desc": "Assorted sandwiches, samosas, pastries, and masala chai. Optional add-on: Fresh Juice Bar (+Rs. 4,500).", "price": "280.00", "unit": PricingUnit.PER_GUEST, "min": 25, "max": 200, "hours": "3.0"},
        ],
        "packages": [
            {"title": "Birthday Snacks & Beverages Pack", "desc": "Kid-friendly & adult snack stations with mocktails.", "price": "24000.00", "items": ["4 Finger Food Starters", "Mini Pizza & Pasta Station", "2 Fresh Mocktails", "Optional Add-on: Cotton Candy Cart (+Rs. 3,500)"], "min": 25, "max": 120, "hours": "3.5"},
            {"title": "Corporate Hi-Tea & Lunch Combo", "desc": "Customized executive snack boxes plus hot buffet lunch.", "price": "42000.00", "items": ["Morning Tea/Coffee & Cookies", "Executive Buffet Lunch", "Evening Snacks", "Optional Add-on: Espresso Machine (+Rs. 6,000)"], "min": 30, "max": 180, "hours": "6.0"},
        ],
    },
    {
        "email": "test.catering.madras@tagvb-demo.com",
        "owner_name": "Venkat Subramanian",
        "phone": "+919840001004",
        "business_name": "Madras Heritage Feast",
        "category_slug": "catering",
        "description": "Customized coastal & traditional menus operating out of Chennai with full-state travel support.",
        "city": "Chennai",
        "state": "Tamil Nadu",
        "radius_km": 250,
        "years": 10,
        "verification": VendorVerificationStatus.APPROVED,
        "account_status": AccountStatus.ACTIVE,
        "docs": 2,
        "with_image": True,
        "palette": ((180, 83, 9), (120, 53, 15)),
        "avail_mode": "open_30d",
        "reviews": [(5, "Reliable outstation catering", "Delivered seamless service.")],
        "services": [
            {"title": "Customized Tasting & Menu Setup", "desc": "Bespoke curated menu with chef supervision.", "price": "72000.00", "unit": PricingUnit.PER_EVENT, "min": 60, "max": 450, "hours": "6.0"},
        ],
        "packages": [
            {"title": "Chennai Coastal Banquet", "desc": "Regional specialty buffet with seafood & veg counters.", "price": "95000.00", "items": ["4 Coastal Starters", "Appam & Stew Counter", "Full Buffet & Desserts", "Optional Add-on: Outstation Travel (+Rs. 12,000)"], "min": 80, "max": 350, "hours": "6.0"},
            {"title": "Grand Customized Wedding Menu", "desc": "3-meal coverage for full-day celebrations.", "price": "185000.00", "items": ["Breakfast, Lunch & Dinner", "Live Counters", "Beverage Bar"], "min": 150, "max": 600, "hours": "12.0"},
        ],
    },
    {
        "email": "test.catering.budgetbites@tagvb-demo.com",
        "owner_name": "Mani R.",
        "phone": "+919842201005",
        "business_name": "Budget Bites Catering",
        "category_slug": "catering",
        "description": "Low-cost catering option with minimal profile verification and no published reviews (tests trust < 0.60 gate).",
        "city": "Coimbatore",
        "state": "Tamil Nadu",
        "radius_km": None,
        "years": None,
        "verification": VendorVerificationStatus.APPROVED,
        "account_status": AccountStatus.ACTIVE,
        "docs": 0,
        "with_image": False,
        "palette": ((100, 116, 139), (51, 65, 85)),
        "avail_mode": "none",
        "reviews": [],
        "services": [
            {"title": "Economy Meal Box", "desc": "Basic packed meal box.", "price": "180.00", "unit": PricingUnit.PER_GUEST, "min": 20, "max": 300, "hours": "2.0"},
        ],
        "packages": [
            {"title": "Basic Thali Pack (100 Guests)", "desc": "Minimalist economy catering.", "price": "18000.00", "items": ["Rice, Sambar, Poriyal, Sweet"], "min": 50, "max": 200, "hours": "3.0"},
            {"title": "Snack Box Combo", "desc": "Tea & samosa pack.", "price": "9500.00", "items": ["Tea, Samosa, Biscuit"], "min": 30, "max": 150, "hours": "2.0"},
        ],
    },
    {
        "email": "test.catering.goldenspoon@tagvb-demo.com",
        "owner_name": "Deepa Lakshmi",
        "phone": "+919842201006",
        "business_name": "Golden Spoon Events",
        "category_slug": "catering",
        "description": "Newly registered fusion catering kitchen awaiting admin verification.",
        "city": "Coimbatore",
        "state": "Tamil Nadu",
        "radius_km": 60,
        "years": 3,
        "verification": VendorVerificationStatus.PENDING,
        "account_status": AccountStatus.ACTIVE,
        "docs": 1,
        "with_image": True,
        "palette": ((202, 138, 4), (113, 63, 18)),
        "avail_mode": "open_30d",
        "reviews": [],
        "services": [
            {"title": "Fusion Salad & Pasta Bar", "desc": "Contemporary veg buffet.", "price": "38000.00", "unit": PricingUnit.PER_EVENT, "min": 30, "max": 200, "hours": "4.0"},
        ],
        "packages": [
            {"title": "Cocktail & Tapas Evening", "desc": "Artisanal bites & mocktails.", "price": "45000.00", "items": ["6 Tapas Items", "Mocktail Counter"], "min": 40, "max": 150, "hours": "4.0"},
            {"title": "Signature Dinner Buffet", "desc": "12-dish dinner service.", "price": "62000.00", "items": ["Starters, Mains, Desserts"], "min": 50, "max": 250, "hours": "5.0"},
        ],
    },
    # ================= PARTY HALLS (6 vendors) =================
    {
        "email": "test.halls.emerald@tagvb-demo.com",
        "owner_name": "Anand Raj",
        "phone": "+919842202001",
        "business_name": "Emerald Courtyard Hall",
        "category_slug": "party-halls",
        "description": "Air-conditioned medium banquet hall with valet parking, bridal suite, and acoustic ceiling.",
        "city": "Coimbatore",
        "state": "Tamil Nadu",
        "radius_km": 50,
        "years": 8,
        "verification": VendorVerificationStatus.APPROVED,
        "account_status": AccountStatus.ACTIVE,
        "docs": 2,
        "with_image": True,
        "palette": ((5, 150, 105), (6, 78, 59)),
        "avail_mode": "open_30d",
        "reviews": [(5, "Clean AC hall & easy parking", "Hosted 180 guests comfortably."), (5, "Great acoustics and lighting", "Management was very cooperative.")],
        "services": [
            {"title": "Half-Day Hall Rental (Morning/Evening)", "desc": "AC hall with basic chairs, tables, and backup generator. Optional add-on: Valet Parking Team (+Rs. 5,000).", "price": "38000.00", "unit": PricingUnit.PER_EVENT, "min": 40, "max": 260, "hours": "5.0"},
        ],
        "packages": [
            {"title": "Medium Banquet Full-Day Package", "desc": "12-hour exclusive access with dining hall and 2 green rooms.", "price": "62000.00", "items": ["Main AC Hall (260 cap)", "Separate Dining Area", "2 Bridal/VIP Suites", "Power Backup & Cleaning", "Optional Add-on: LED Stage Screen (+Rs. 12,000)"], "min": 60, "max": 260, "hours": "12.0"},
            {"title": "Corporate Conference Hall Setup", "desc": "Theater/round-table seating with projector and high-speed Wi-Fi.", "price": "45000.00", "items": ["Projector & Dual Mic", "High-Speed Wi-Fi", "Reception Desk"], "min": 30, "max": 200, "hours": "8.0"},
        ],
    },
    {
        "email": "test.halls.grandpavilion@tagvb-demo.com",
        "owner_name": "Vikramaditya S.",
        "phone": "+919842202002",
        "business_name": "Grand Pavilion Convention",
        "category_slug": "party-halls",
        "description": "Large pillarless convention hall & outdoor lawn for grand weddings, receptions, and 800-guest galas.",
        "city": "Coimbatore",
        "state": "Tamil Nadu",
        "radius_km": 100,
        "years": 15,
        "verification": VendorVerificationStatus.APPROVED,
        "account_status": AccountStatus.ACTIVE,
        "docs": 2,
        "with_image": True,
        "palette": ((67, 56, 202), (30, 27, 75)),
        "avail_mode": "open_30d",
        "reviews": [(5, "Spectacular large venue", "Handled 600 guests effortlessly.")],
        "services": [
            {"title": "Main Convention Hall Rental", "desc": "Pillarless 12,000 sq.ft AC hall with 150-car parking.", "price": "115000.00", "unit": PricingUnit.PER_EVENT, "min": 150, "max": 850, "hours": "12.0"},
        ],
        "packages": [
            {"title": "Grand Wedding & Lawn Combo", "desc": "Full convention hall plus landscaped outdoor lawn.", "price": "175000.00", "items": ["12,000 sq.ft AC Hall", "Outdoor Reception Lawn", "4 Guest Suites", "Valet & Security Staff", "Optional Add-on: Cold Pyros & Entry Lighting (+Rs. 15,000)"], "min": 250, "max": 850, "hours": "16.0"},
            {"title": "Reception Evening Exclusive", "desc": "8-hour evening slot with dining hall and stage truss.", "price": "98000.00", "items": ["Main Hall + Dining", "Stage Truss Rigging", "Backup Generator"], "min": 150, "max": 600, "hours": "8.0"},
        ],
    },
    {
        "email": "test.halls.cozy@tagvb-demo.com",
        "owner_name": "Sneha Nair",
        "phone": "+919842202003",
        "business_name": "Cozy Celebration Studio",
        "category_slug": "party-halls",
        "description": "Boutique small party hall ideal for birthdays, baby showers, and intimate family dinners (max 75 guests).",
        "city": "Coimbatore",
        "state": "Tamil Nadu",
        "radius_km": 40,
        "years": 4,
        "verification": VendorVerificationStatus.APPROVED,
        "account_status": AccountStatus.ACTIVE,
        "docs": 1,
        "with_image": True,
        "palette": ((219, 39, 119), (131, 24, 67)),
        "avail_mode": "open_30d",
        "reviews": [(4, "Perfect for small birthdays", "Cozy ambience for 50 people.")],
        "services": [
            {"title": "Intimate Party Hall (4 Hours)", "desc": "Boutique AC lounge for up to 75 guests.", "price": "16000.00", "unit": PricingUnit.PER_EVENT, "min": 10, "max": 75, "hours": "4.0"},
        ],
        "packages": [
            {"title": "Birthday Lounge & Music Pack", "desc": "Hall + Bluetooth PA + cake table setup.", "price": "22000.00", "items": ["AC Lounge (max 75 guests)", "PA Sound System", "Cake & Gift Table", "Optional Add-on: Extra 2 Hours (+Rs. 5,000)"], "min": 15, "max": 75, "hours": "5.0"},
            {"title": "Full-Day Micro-Event Suite", "desc": "Morning to evening access for naming ceremonies.", "price": "29000.00", "items": ["8-Hour Hall Access", "1 Changing Room", "Dining Counters"], "min": 20, "max": 75, "hours": "8.0"},
        ],
    },
    {
        "email": "test.halls.marinabay@tagvb-demo.com",
        "owner_name": "Karthikeyan V.",
        "phone": "+919840002004",
        "business_name": "Marina Bay Banquet",
        "category_slug": "party-halls",
        "description": "Modern sea-breeze banquet space in Chennai for medium-to-large social and corporate events.",
        "city": "Chennai",
        "state": "Tamil Nadu",
        "radius_km": 60,
        "years": 7,
        "verification": VendorVerificationStatus.APPROVED,
        "account_status": AccountStatus.ACTIVE,
        "docs": 2,
        "with_image": True,
        "palette": ((2, 132, 199), (12, 74, 110)),
        "avail_mode": "open_30d",
        "reviews": [(4, "Clean modern hall in Chennai", "Smooth coordination.")],
        "services": [
            {"title": "Chennai Banquet Hall Slot", "desc": "AC banquet hall with AV readiness.", "price": "68000.00", "unit": PricingUnit.PER_EVENT, "min": 80, "max": 400, "hours": "8.0"},
        ],
        "packages": [
            {"title": "Terrace & Banquet Combo", "desc": "Indoor hall plus rooftop cocktail terrace.", "price": "92000.00", "items": ["Indoor Hall", "Rooftop Terrace", "Valet Service"], "min": 80, "max": 350, "hours": "8.0"},
            {"title": "Corporate Townhall Pack", "desc": "Full AV + stage + breakout room.", "price": "78000.00", "items": ["Stage & Podium", "Dual Screens", "Breakout Lounge"], "min": 50, "max": 300, "hours": "8.0"},
        ],
    },
    {
        "email": "test.halls.sunsetlawn@tagvb-demo.com",
        "owner_name": "Pradeep M.",
        "phone": "+919842202005",
        "business_name": "Sunset Lawn & Hall",
        "category_slug": "party-halls",
        "description": "Scenic garden party hall (marked unavailable on next 30 days to test GA availability filtering).",
        "city": "Coimbatore",
        "state": "Tamil Nadu",
        "radius_km": 50,
        "years": 6,
        "verification": VendorVerificationStatus.APPROVED,
        "account_status": AccountStatus.ACTIVE,
        "docs": 2,
        "with_image": True,
        "palette": ((245, 158, 11), (146, 64, 14)),
        "avail_mode": "blocked_30d",
        "reviews": [(4, "Lovely garden setting", "Great sunset views.")],
        "services": [
            {"title": "Garden Lawn Evening", "desc": "Open-air lawn for up to 350 guests.", "price": "45000.00", "unit": PricingUnit.PER_EVENT, "min": 50, "max": 350, "hours": "6.0"},
        ],
        "packages": [
            {"title": "Lawn & Indoor Backup Pack", "desc": "Outdoor lawn with indoor rain-backup hall.", "price": "70000.00", "items": ["Garden Lawn", "Backup AC Hall", "Parking"], "min": 80, "max": 350, "hours": "8.0"},
            {"title": "Weekend Garden Party", "desc": "Full-day lawn reservation.", "price": "82000.00", "items": ["12-Hour Lawn Access", "2 Rooms"], "min": 100, "max": 350, "hours": "12.0"},
        ],
    },
    {
        "email": "test.halls.sapphire@tagvb-demo.com",
        "owner_name": "Ramesh B.",
        "phone": "+919842202006",
        "business_name": "Sapphire Banquets",
        "category_slug": "party-halls",
        "description": "Rejected & deactivated test hall account for Admin moderation testing.",
        "city": "Coimbatore",
        "state": "Tamil Nadu",
        "radius_km": 30,
        "years": 2,
        "verification": VendorVerificationStatus.REJECTED,
        "rejection_note": "Fire safety NOC document expired; please re-upload valid certificate.",
        "account_status": AccountStatus.DEACTIVATED,
        "docs": 1,
        "with_image": False,
        "palette": ((71, 85, 105), (30, 41, 59)),
        "avail_mode": "none",
        "reviews": [],
        "services": [
            {"title": "Standard Hall", "desc": "Basic hall.", "price": "30000.00", "unit": PricingUnit.PER_EVENT, "min": 40, "max": 200, "hours": "6.0"},
        ],
        "packages": [
            {"title": "Basic Event Hall", "desc": "Hall only.", "price": "35000.00", "items": ["Hall & Chairs"], "min": 40, "max": 200, "hours": "6.0"},
            {"title": "Evening Hall", "desc": "Evening slot.", "price": "32000.00", "items": ["Evening Hall"], "min": 40, "max": 200, "hours": "5.0"},
        ],
    },
    # ================= DECORATION (6 vendors) =================
    {
        "email": "test.decor.marigold@tagvb-demo.com",
        "owner_name": "Lakshmi Narayanan",
        "phone": "+919842203001",
        "business_name": "Marigold & Mandap Decor",
        "category_slug": "decoration",
        "description": "Traditional wedding mandaps, engagement floral backdrops, and fresh jasmine/marigold installations.",
        "city": "Coimbatore",
        "state": "Tamil Nadu",
        "radius_km": 140,
        "years": 11,
        "verification": VendorVerificationStatus.APPROVED,
        "account_status": AccountStatus.ACTIVE,
        "docs": 2,
        "with_image": True,
        "palette": ((249, 115, 22), (154, 52, 18)),
        "avail_mode": "open_30d",
        "reviews": [(5, "Breathtaking floral mandap", "Fresh flowers stayed vibrant all day."), (5, "On-time setup before muhurtham", "Zero stress.")],
        "services": [
            {"title": "Engagement Floral Stage Backdrop", "desc": "16ft custom floral arch, couple seating, and warm fairy lights. Optional add-on: Entrance Welcome Arch (+Rs. 7,500).", "price": "32000.00", "unit": PricingUnit.PER_EVENT, "min": 30, "max": 500, "hours": "8.0"},
        ],
        "packages": [
            {"title": "Traditional Wedding Mandap Package", "desc": "Complete temple/floral mandap, aisle pillars, and entrance torans.", "price": "68000.00", "items": ["Fresh Flower Mandap", "6 Aisle Floral Pillars", "Entrance Arch & Welcome Board", "Optional Add-on: Car Flower Decor (+Rs. 4,500)"], "min": 80, "max": 800, "hours": "12.0"},
            {"title": "Royal Reception Stage & Walkway", "desc": "Luxury pastel drapes, chandeliers, and 30ft floral walkway.", "price": "95000.00", "items": ["24ft Reception Stage", "Crystal Chandeliers", "Walkway & Photo Booth", "Optional Add-on: Dry Ice Fog Effect (+Rs. 8,000)"], "min": 100, "max": 800, "hours": "10.0"},
        ],
    },
    {
        "email": "test.decor.sparkle@tagvb-demo.com",
        "owner_name": "Pooja Sharma",
        "phone": "+919842203002",
        "business_name": "Sparkle Theme & Birthday Co.",
        "category_slug": "decoration",
        "description": "Custom birthday themes, organic balloon garlands, neon signage, and milestone party styling.",
        "city": "Coimbatore",
        "state": "Tamil Nadu",
        "radius_km": 90,
        "years": 6,
        "verification": VendorVerificationStatus.APPROVED,
        "account_status": AccountStatus.ACTIVE,
        "docs": 2,
        "with_image": True,
        "palette": ((168, 85, 247), (88, 28, 135)),
        "avail_mode": "open_30d",
        "reviews": [(5, "Kids loved the jungle theme!", "Very creative and punctual.")],
        "services": [
            {"title": "Organic Balloon Arch & Neon Backdrop", "desc": "8ft shimmer wall with custom balloon garland and neon sign. Optional add-on: Dessert Plinths (+Rs. 3,000).", "price": "14000.00", "unit": PricingUnit.PER_EVENT, "min": 10, "max": 250, "hours": "5.0"},
        ],
        "packages": [
            {"title": "Themed Birthday Wonderland", "desc": "Full 3D theme cutout stage, cake table styling, and table centerpieces.", "price": "26000.00", "items": ["Custom 3D Theme Backdrop", "200-Balloon Organic Garland", "Cake Pedestal & Centerpieces", "Optional Add-on: Magic Show / Mascot (+Rs. 6,000)"], "min": 20, "max": 200, "hours": "6.0"},
            {"title": "Milestone Anniversary / Baby Shower", "desc": "Pastel floral & balloon setup with Polaroid photo corner.", "price": "38000.00", "items": ["14ft Pastel Backdrop", "Lounge Seating & Rugs", "Photo Corner Props"], "min": 30, "max": 300, "hours": "7.0"},
        ],
    },
    {
        "email": "test.decor.apex@tagvb-demo.com",
        "owner_name": "Siddharth Rao",
        "phone": "+919842203003",
        "business_name": "Apex Corporate Stageworks",
        "category_slug": "decoration",
        "description": "Corporate branding stages, conference trussing, product launch arches, and minimalist executive decor.",
        "city": "Coimbatore",
        "state": "Tamil Nadu",
        "radius_km": 150,
        "years": 9,
        "verification": VendorVerificationStatus.APPROVED,
        "account_status": AccountStatus.ACTIVE,
        "docs": 2,
        "with_image": True,
        "palette": ((14, 116, 144), (22, 78, 99)),
        "avail_mode": "open_30d",
        "reviews": [(4, "Sharp corporate branding", "Clean stage finishing for our annual summit.")],
        "services": [
            {"title": "Corporate Stage & Podium Branding", "desc": "20ft printed flex/fabric stage with branded podium.", "price": "28000.00", "unit": PricingUnit.PER_EVENT, "min": 30, "max": 600, "hours": "8.0"},
        ],
        "packages": [
            {"title": "Annual Gala & Awards Stage", "desc": "Truss stage, red carpet entry, and table centerpieces.", "price": "55000.00", "items": ["24ft Truss Stage", "Red Carpet & Stanchions", "20 Table Centerpieces", "Optional Add-on: Media Wall Step-and-Repeat (+Rs. 9,000)"], "min": 80, "max": 600, "hours": "10.0"},
            {"title": "Product Launch Experience", "desc": "3D illuminated brand logo, registration kiosk, and lounge pods.", "price": "82000.00", "items": ["Illuminated Brand Arch", "Registration Desk", "VIP Lounge Pods"], "min": 50, "max": 500, "hours": "10.0"},
        ],
    },
    {
        "email": "test.decor.royalflorals@tagvb-demo.com",
        "owner_name": "Meenakshi T.",
        "phone": "+919840003004",
        "business_name": "Royal Florals Chennai",
        "category_slug": "decoration",
        "description": "Destination & Chennai-based luxury floral styling for traditional and contemporary events.",
        "city": "Chennai",
        "state": "Tamil Nadu",
        "radius_km": 220,
        "years": 8,
        "verification": VendorVerificationStatus.APPROVED,
        "account_status": AccountStatus.ACTIVE,
        "docs": 2,
        "with_image": True,
        "palette": ((225, 29, 72), (136, 19, 55)),
        "avail_mode": "open_30d",
        "reviews": [(5, "Exotic orchid arrangements", "Truly elevated our reception.")],
        "services": [
            {"title": "Exotic Floral Centerpieces (15 Tables)", "desc": "Fresh orchids and roses in crystal vases.", "price": "36000.00", "unit": PricingUnit.PER_EVENT, "min": 40, "max": 400, "hours": "6.0"},
        ],
        "packages": [
            {"title": "Chennai Heritage Wedding Decor", "desc": "Full traditional brass & floral wedding styling.", "price": "74000.00", "items": ["Brass Urli & Lamps", "Fresh Floral Mandap", "Entrance Kolam & Toran"], "min": 80, "max": 500, "hours": "12.0"},
            {"title": "Pastel Contemporary Reception", "desc": "Imported blooms with suspended ceiling florals.", "price": "98000.00", "items": ["Suspended Floral Ceiling", "Couple Sofa & Backdrop", "Aisle Candles"], "min": 100, "max": 600, "hours": "10.0"},
        ],
    },
    {
        "email": "test.decor.quickballoon@tagvb-demo.com",
        "owner_name": "Arun K.",
        "phone": "+919842203005",
        "business_name": "QuickBalloon Decor",
        "category_slug": "decoration",
        "description": "Unreviewed budget balloon decorator with incomplete docs (tests trust < 0.60 gate).",
        "city": "Coimbatore",
        "state": "Tamil Nadu",
        "radius_km": None,
        "years": None,
        "verification": VendorVerificationStatus.APPROVED,
        "account_status": AccountStatus.ACTIVE,
        "docs": 0,
        "with_image": False,
        "palette": ((148, 163, 184), (71, 85, 105)),
        "avail_mode": "none",
        "reviews": [],
        "services": [
            {"title": "Simple Balloon Bunch", "desc": "Basic latex balloon clusters.", "price": "5000.00", "unit": PricingUnit.PER_EVENT, "min": 10, "max": 100, "hours": "2.0"},
        ],
        "packages": [
            {"title": "Home Birthday Balloons", "desc": "100 balloons + Happy Birthday banner.", "price": "6500.00", "items": ["100 Balloons", "Paper Banner"], "min": 10, "max": 80, "hours": "2.0"},
            {"title": "Basic Gate Arch", "desc": "Balloon gate arch.", "price": "8000.00", "items": ["Gate Arch"], "min": 10, "max": 120, "hours": "3.0"},
        ],
    },
    {
        "email": "test.decor.velvet@tagvb-demo.com",
        "owner_name": "Nithya S.",
        "phone": "+919842203006",
        "business_name": "Velvet Drapes Studio",
        "category_slug": "decoration",
        "description": "Boutique theme decorator awaiting admin verification approval.",
        "city": "Coimbatore",
        "state": "Tamil Nadu",
        "radius_km": 70,
        "years": 4,
        "verification": VendorVerificationStatus.PENDING,
        "account_status": AccountStatus.ACTIVE,
        "docs": 1,
        "with_image": True,
        "palette": ((124, 58, 237), (67, 56, 202)),
        "avail_mode": "open_30d",
        "reviews": [],
        "services": [
            {"title": "Velvet Drape Photobooth", "desc": "Custom velvet backdrop.", "price": "18000.00", "unit": PricingUnit.PER_EVENT, "min": 20, "max": 250, "hours": "5.0"},
        ],
        "packages": [
            {"title": "Sangeet Boho Lounge", "desc": "Moroccan lanterns, rugs, and drapes.", "price": "42000.00", "items": ["Boho Canopy", "Floor Seating", "Fairy Lights"], "min": 40, "max": 250, "hours": "6.0"},
            {"title": "Elegant Engagement Stage", "desc": "Draped stage with LED uplighting.", "price": "35000.00", "items": ["Stage Draping", "Uplights", "Sofa"], "min": 40, "max": 300, "hours": "6.0"},
        ],
    },
]


def seed_test_vendors() -> dict[str, int]:
    settings = get_settings()
    session_local = get_session_factory()
    created_vendors = 0
    skipped_vendors = 0
    total_services = 0
    total_packages = 0
    total_reviews = 0

    with session_local() as db:
        cats_by_slug = _ensure_party_halls_category(db)
        test_customer = _ensure_test_customer(db)
        today = date.today()

        for spec in VENDOR_SPECS:
            email = spec["email"].lower()
            existing = db.execute(select(User).where(User.email == email)).scalar_one_or_none()
            if existing is not None:
                skipped_vendors += 1
                continue

            cat = cats_by_slug[spec["category_slug"]]
            user = User(
                email=email,
                password_hash=hash_password(TEST_ACCOUNT_PASSWORD),
                full_name=spec["owner_name"],
                phone=spec["phone"],
                role=UserRole.VENDOR,
                account_status=spec["account_status"],
            )
            vp = VendorProfile(
                user=user,
                category_id=cat.id,
                business_name=spec["business_name"],
                business_description=spec["description"],
                primary_category=cat.name,
                business_email=email,
                business_phone=spec["phone"],
                city=spec["city"],
                state=spec["state"],
                country="India",
                service_radius_km=spec["radius_km"],
                years_experience=spec["years"],
                verification_status=spec["verification"],
                verification_notes=spec.get("rejection_note"),
                is_accepting_bookings=(spec["account_status"] == AccountStatus.ACTIVE),
            )
            db.add(user)
            db.add(vp)
            db.flush()

            # Portfolio image
            if spec["with_image"]:
                png_bytes = _generate_png_bytes(*spec["palette"])
                img_path = build_vendor_storage_path(vp.id, "portfolio", "cover.png")
                pub_url = upload_bytes(
                    settings.SUPABASE_PORTFOLIO_BUCKET, img_path, png_bytes, "image/png"
                )
                db.add(
                    VendorPortfolioImage(
                        vendor_id=vp.id,
                        title=f"{spec['business_name']} Showcase",
                        caption=f"Portfolio sample for {cat.name}",
                        storage_bucket=settings.SUPABASE_PORTFOLIO_BUCKET,
                        storage_path=img_path,
                        public_url=pub_url,
                        mime_type="image/png",
                        file_size_bytes=len(png_bytes),
                        is_cover=True,
                    )
                )

            # Verification documents
            doc_types = [
                (VerificationDocumentType.BUSINESS_LICENSE, "Business Registration License.pdf"),
                (VerificationDocumentType.TAX_ID, "GST Certificate.pdf"),
            ]
            for d_idx in range(spec["docs"]):
                d_type, d_name = doc_types[d_idx % len(doc_types)]
                doc_path = build_vendor_storage_path(vp.id, "verification", f"doc_{d_idx + 1}.pdf")
                upload_bytes(
                    settings.SUPABASE_DOCS_BUCKET, doc_path, VALID_PDF_BYTES, "application/pdf"
                )
                db.add(
                    VendorVerificationDocument(
                        vendor_id=vp.id,
                        document_type=d_type,
                        document_name=f"{d_name}",
                        storage_bucket=settings.SUPABASE_DOCS_BUCKET,
                        storage_path=doc_path,
                        mime_type="application/pdf",
                        file_size_bytes=len(VALID_PDF_BYTES),
                        review_status=(
                            DocumentReviewStatus.APPROVED
                            if spec["verification"] == VendorVerificationStatus.APPROVED
                            else DocumentReviewStatus.REJECTED
                            if spec["verification"] == VendorVerificationStatus.REJECTED
                            else DocumentReviewStatus.PENDING
                        ),
                    )
                )

            # Services
            first_svc = None
            for s_spec in spec["services"]:
                svc = VendorService(
                    vendor_id=vp.id,
                    category_id=cat.id,
                    title=s_spec["title"],
                    description=s_spec["desc"],
                    price=Decimal(s_spec["price"]),
                    pricing_unit=s_spec["unit"],
                    min_capacity=s_spec["min"],
                    max_capacity=s_spec["max"],
                    duration_hours=Decimal(s_spec["hours"]),
                    is_active=True,
                )
                db.add(svc)
                db.flush()
                if first_svc is None:
                    first_svc = svc
                total_services += 1

            # Packages
            for p_spec in spec["packages"]:
                pkg = VendorPackage(
                    vendor_id=vp.id,
                    category_id=cat.id,
                    title=p_spec["title"],
                    description=p_spec["desc"],
                    price=Decimal(p_spec["price"]),
                    included_items=p_spec["items"],
                    min_guests=p_spec["min"],
                    max_guests=p_spec["max"],
                    duration_hours=Decimal(p_spec["hours"]),
                    is_active=True,
                )
                db.add(pkg)
                total_packages += 1

            # Availability slots (next 60 days every 2 days + specific offsets 7, 14, 21, 30, 45)
            if spec["avail_mode"] in ("open_30d", "blocked_30d"):
                slot_status = (
                    AvailabilityStatus.AVAILABLE
                    if spec["avail_mode"] == "open_30d"
                    else AvailabilityStatus.UNAVAILABLE
                )
                offsets = sorted(set(list(range(1, 61, 2)) + [7, 10, 14, 21, 30, 45]))
                for offset in offsets:
                    db.add(
                        VendorAvailability(
                            vendor_id=vp.id,
                            available_date=today + timedelta(days=offset),
                            start_time=time(0, 0),
                            end_time=time(23, 59, 59),
                            status=slot_status,
                            notes=(
                                "Open for event bookings"
                                if slot_status == AvailabilityStatus.AVAILABLE
                                else "Blocked / Unavailable"
                            ),
                        )
                    )

            # Sample completed bookings & authentic reviews
            if spec["reviews"] and first_svc is not None:
                ratings_sum = 0
                for r_idx, (rating, r_title, r_comment) in enumerate(spec["reviews"]):
                    past_d = today - timedelta(days=15 + r_idx * 10)
                    bk = Booking(
                        customer_profile_id=test_customer.id,
                        booking_type=BookingType.INDIVIDUAL,
                        event_date=past_d,
                        start_time=time(9, 0),
                        end_time=time(18, 0),
                        event_location=f"{spec['city']} Sample Venue",
                        guest_count=120,
                        total_amount=first_svc.price,
                        status=BookingStatus.COMPLETED,
                        completed_at=datetime.now(timezone.utc),
                    )
                    db.add(bk)
                    db.flush()

                    bk_item = BookingItem(
                        booking_id=bk.id,
                        vendor_id=vp.id,
                        category_id=cat.id,
                        offering_type="service",
                        offering_id=first_svc.id,
                        offering_title=first_svc.title,
                        unit_price=first_svc.price,
                        pricing_unit=first_svc.pricing_unit.value,
                        agreed_price=first_svc.price,
                        service_date=past_d,
                        start_time=time(9, 0),
                        end_time=time(18, 0),
                        item_status=BookingItemStatus.COMPLETED,
                        completed_at=datetime.now(timezone.utc),
                    )
                    db.add(bk_item)
                    db.flush()

                    db.add(
                        Review(
                            booking_item_id=bk_item.id,
                            booking_id=bk.id,
                            customer_profile_id=test_customer.id,
                            vendor_id=vp.id,
                            rating=rating,
                            title=f"{r_title}",
                            comment=r_comment,
                            moderation_status=ReviewModerationStatus.PUBLISHED,
                        )
                    )
                    ratings_sum += rating
                    total_reviews += 1

                vp.total_reviews = len(spec["reviews"])
                vp.average_rating = Decimal(f"{ratings_sum / len(spec['reviews']):.2f}")

            db.commit()
            calculate_and_persist_vendor_trust(db, vp.id)
            created_vendors += 1

    return {
        "created_vendors": created_vendors,
        "skipped_vendors": skipped_vendors,
        "services_created": total_services,
        "packages_created": total_packages,
        "reviews_created": total_reviews,
    }


if __name__ == "__main__":
    summary = seed_test_vendors()
    print("TAG-VB Test Vendor Seed Summary:", summary)
