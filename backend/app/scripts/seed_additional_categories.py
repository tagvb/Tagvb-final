"""Idempotent CLI script to seed 40 realistic vendors (5 per category across 8 categories)
with at least 3 distinct packages each, services, portfolio images, verification docs,
availability slots, completed-booking reviews, and calculated trust metrics.

Categories covered (8):
    1. Photography
    2. Security
    3. Florist
    4. Lighting & Sound
    5. Makeup & Styling
    6. Music & DJ
    7. Transportation
    8. Venue

Usage:
    cd backend
    .\\.venv\\Scripts\\python.exe -m app.scripts.seed_additional_categories
"""

from datetime import date, datetime, time, timedelta, timezone
from decimal import Decimal

from sqlalchemy import select

from app.core.config import get_settings
from app.core.security import hash_password
from app.db.seed_categories import ensure_default_categories
from app.db.session import get_session_factory
from app.models.booking import Booking, BookingItem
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
from app.scripts.seed_test_vendors import (
    TEST_ACCOUNT_PASSWORD,
    VALID_PDF_BYTES,
    _ensure_test_customer,
    _generate_png_bytes,
)
from app.services.storage_service import build_vendor_storage_path, upload_bytes
from app.services.trust_engine import calculate_and_persist_vendor_trust


def _pkg(
    title: str,
    desc: str,
    price: str,
    items: list[str],
    addons: str,
    avail_cond: str,
    min_g: int,
    max_g: int,
    hours: str,
) -> dict:
    full_desc = f"{desc} | Add-ons: {addons} | Availability: {avail_cond} [TEST DATA]"
    return {
        "title": title,
        "desc": full_desc,
        "price": price,
        "items": items,
        "min": min_g,
        "max": max_g,
        "hours": hours,
    }


ADDITIONAL_VENDOR_SPECS: list[dict] = [
    # ================= 1. PHOTOGRAPHY (5 vendors) =================
    {
        "category_slug": "photography",
        "email": "test.photo.lumiere@tagvb-demo.com",
        "owner_name": "Arvind Krishnan",
        "phone": "+919840110001",
        "business_name": "Lumiere Candid Studios",
        "description": "Award-winning Chennai wedding and event photography studio specializing in candid storytelling and 4K cinema films. (T. Nagar, Chennai) [TEST DATA]",
        "city": "Chennai",
        "state": "Tamil Nadu",
        "radius_km": 80,
        "years": 9,
        "verification": VendorVerificationStatus.APPROVED,
        "account_status": AccountStatus.ACTIVE,
        "docs": 2,
        "with_image": True,
        "palette": ((45, 55, 95), (120, 140, 210)),
        "avail_mode": "open_30d",
        "reviews": [
            (5, "Magical candid frames", "Captured every emotion effortlessly and delivered edited photos within 5 days. [TEST DATA]"),
            (5, "Punctual & creative team", "Great drone shots and seamless coordination with our decor team. [TEST DATA]"),
        ],
        "services": [
            {"title": "Event Photography Coverage (Per Event)", "desc": "Traditional + candid photography with edited digital gallery. [TEST DATA]", "price": "28000.00", "unit": PricingUnit.PER_EVENT, "min": 20, "max": 800, "hours": "8.0"},
        ],
        "packages": [
            _pkg("Basic Photography", "Single-session event coverage with high-res edited stills.", "24000.00",
                 ["1 Lead Photographer", "250 Edited Digital Photos", "Online Cloud Gallery", "4-Hour Event Coverage"],
                 "Extra Hour: INR 3,500; Printed Photobook (40 pages): INR 6,500", "Advance booking 7 days prior", 20, 200, "4.0"),
            _pkg("Candid Photography", "Dedicated candid + traditional photographers for vibrant celebrations.", "48000.00",
                 ["1 Candid Photographer", "1 Traditional Photographer", "500 Edited Photos", "3-Minute Highlight Reel"],
                 "Drone Coverage: INR 9,000; Same-Day Edit Slideshow: INR 5,000", "Available across Chennai & ECR", 50, 500, "8.0"),
            _pkg("Premium Wedding Photography", "Full-day multi-camera cinema, candid, and heirloom album suite.", "95000.00",
                 ["2 Candid Photographers", "2 Cinematographers", "4K Drone Coverage", "40-Sheet Flush Mount Album", "Full Feature Film"],
                 "Pre-Wedding Shoot: INR 18,000; LED Photo Booth: INR 12,000", "Requires 14-day advance slot confirmation", 100, 1200, "14.0"),
        ],
    },
    {
        "category_slug": "photography",
        "email": "test.photo.shuttercraft@tagvb-demo.com",
        "owner_name": "Divya Natarajan",
        "phone": "+919840110002",
        "business_name": "ShutterCraft Chennai",
        "description": "Corporate, birthday, and intimate family photography specialists based in Adyar, Chennai. [TEST DATA]",
        "city": "Chennai",
        "state": "Tamil Nadu",
        "radius_km": 60,
        "years": 6,
        "verification": VendorVerificationStatus.APPROVED,
        "account_status": AccountStatus.ACTIVE,
        "docs": 2,
        "with_image": True,
        "palette": ((70, 90, 110), (150, 180, 200)),
        "avail_mode": "open_30d",
        "reviews": [
            (4, "Crisp corporate portraits", "Very organized coverage for our 180-guest annual gala. [TEST DATA]"),
        ],
        "services": [
            {"title": "Half-Day Event Shoot", "desc": "High-resolution digital photography for birthdays and corporate mixers. [TEST DATA]", "price": "18500.00", "unit": PricingUnit.PER_EVENT, "min": 15, "max": 400, "hours": "5.0"},
        ],
        "packages": [
            _pkg("Basic Event Coverage", "Essential photography for intimate gatherings and birthdays.", "16000.00",
                 ["1 Senior Photographer", "180 Color-Corrected Photos", "USB + Cloud Delivery", "4-Hour Shoot"],
                 "Instant Polaroid Prints (50): INR 4,000; Extra Photographer: INR 7,500", "Open all days with 48h notice", 15, 150, "4.0"),
            _pkg("Candid Celebration Package", "Candid stills + short vertical reels for social sharing.", "34000.00",
                 ["1 Candid + 1 Traditional Shooter", "350 Edited Images", "2 Instagram Reels", "6-Hour Shoot"],
                 "4K Event Film: INR 12,000; Studio Lighting Rig: INR 4,500", "Available in Chennai metro limits", 30, 350, "6.0"),
            _pkg("Premium Gala & Wedding Suite", "Dual-team photography and cinematic video with same-week delivery.", "72000.00",
                 ["2 Photographers", "2 Videographers", "600+ Edited Photos", "15-Min Cinematic Film", "Premium Photo Album"],
                 "Live Streaming Setup: INR 10,000; Drone Aerials: INR 8,500", "Includes backup camera kit", 80, 700, "10.0"),
        ],
    },
    {
        "category_slug": "photography",
        "email": "test.photo.pixelprism@tagvb-demo.com",
        "owner_name": "Karthik Balasubramanian",
        "phone": "+919840110003",
        "business_name": "PixelPrism Visuals",
        "description": "Budget-friendly event photography & videography in Velachery serving birthdays, engagements, and college fests. [TEST DATA]",
        "city": "Chennai",
        "state": "Tamil Nadu",
        "radius_km": 50,
        "years": 5,
        "verification": VendorVerificationStatus.APPROVED,
        "account_status": AccountStatus.ACTIVE,
        "docs": 2,
        "with_image": True,
        "palette": ((95, 65, 120), (190, 145, 220)),
        "avail_mode": "open_30d",
        "reviews": [
            (4, "Great value for money", "Delivered crisp photos on time for our engagement ceremony. [TEST DATA]"),
            (5, "Friendly crew", "Made everyone comfortable during group portraits. [TEST DATA]"),
        ],
        "services": [
            {"title": "Standard Photography + Video", "desc": "Balanced photo and HD video coverage for mid-size events. [TEST DATA]", "price": "22000.00", "unit": PricingUnit.PER_EVENT, "min": 20, "max": 350, "hours": "6.0"},
        ],
        "packages": [
            _pkg("Basic Snap Package", "Affordable single-camera coverage for small parties.", "12500.00",
                 ["1 Photographer", "150 Edited Photos", "Digital Download Link", "3-Hour Coverage"],
                 "HD Video Recording: INR 6,000; Extra Hour: INR 2,500", "Weekdays & weekends", 10, 120, "3.0"),
            _pkg("Candid & Reel Combo", "Candid photography paired with cinematic highlight reel.", "29000.00",
                 ["1 Candid Shooter", "1 Gimbal Videographer", "300 Edited Photos", "Highlight Video"],
                 "Printed 30-Page Album: INR 5,500; LED Flash Ring: INR 2,000", "48-hour advance booking", 30, 300, "6.0"),
            _pkg("Premium Wedding & Reception", "Full coverage for traditional South Indian weddings.", "64000.00",
                 ["2 Photographers", "2 Videographers", "Traditional + Candid Stills", "4K Highlight + Full Video"],
                 "Drone Shoot: INR 8,000; Pre-Wedding Outdoor Session: INR 14,000", "Covers Chennai & Chengalpattu", 80, 600, "12.0"),
        ],
    },
    {
        "category_slug": "photography",
        "email": "test.photo.ecrframes@tagvb-demo.com",
        "owner_name": "Neha Sundaram",
        "phone": "+919840110004",
        "business_name": "ECR Coastal Frames",
        "description": "Destination beach-wedding and outdoor resort photographers along ECR & Mahabalipuram. [TEST DATA]",
        "city": "Chengalpattu",
        "state": "Tamil Nadu",
        "radius_km": 90,
        "years": 8,
        "verification": VendorVerificationStatus.APPROVED,
        "account_status": AccountStatus.ACTIVE,
        "docs": 2,
        "with_image": True,
        "palette": ((30, 110, 130), (120, 210, 220)),
        "avail_mode": "open_30d",
        "reviews": [
            (5, "Stunning sunset portraits", "Knew every golden-hour spot along ECR. [TEST DATA]"),
        ],
        "services": [
            {"title": "Outdoor Resort Photography", "desc": "Natural-light specialist team for outdoor and beach venues. [TEST DATA]", "price": "36000.00", "unit": PricingUnit.PER_EVENT, "min": 25, "max": 500, "hours": "8.0"},
        ],
        "packages": [
            _pkg("Basic Outdoor Session", "Golden-hour portrait and small-gathering shoot.", "21000.00",
                 ["1 Lead Photographer", "200 Edited Photos", "Weather-Sealed Gear", "4-Hour Shoot"],
                 "Drone Beach Shots: INR 7,500; Hair/Makeup Touchup Assistant: INR 3,000", "Subject to daylight hours", 15, 150, "4.0"),
            _pkg("Candid Resort Celebration", "Multi-angle candid photography for sangeet & sundowners.", "45000.00",
                 ["2 Candid Photographers", "450 Edited Photos", "5-Min Film", "Online Gallery"],
                 "Same-Day Teaser: INR 6,000; Printed Coffee Table Book: INR 8,000", "Includes ECR travel", 40, 400, "8.0"),
            _pkg("Premium Destination Wedding", "Two-day editorial photography & cinema team.", "110000.00",
                 ["3 Photographers", "2 Cinematographers", "4K Drone", "2 Luxury Albums", "Full Documentary Edit"],
                 "360 Spin Booth: INR 15,000; Extra Event Day: INR 35,000", "14-day advance notice required", 80, 800, "16.0"),
        ],
    },
    {
        "category_slug": "photography",
        "email": "test.photo.monochrome@tagvb-demo.com",
        "owner_name": "Raghavendra Rao",
        "phone": "+919840110005",
        "business_name": "Monochrome Lens Collective",
        "description": "Boutique editorial photography studio awaiting admin verification in Anna Nagar, Chennai. [TEST DATA]",
        "city": "Chennai",
        "state": "Tamil Nadu",
        "radius_km": 45,
        "years": 3,
        "verification": VendorVerificationStatus.PENDING,
        "account_status": AccountStatus.ACTIVE,
        "docs": 1,
        "with_image": True,
        "palette": ((60, 60, 65), (150, 150, 160)),
        "avail_mode": "open_30d",
        "reviews": [],
        "services": [
            {"title": "Editorial Event Stills", "desc": "Documentary style event photography. [TEST DATA]", "price": "20000.00", "unit": PricingUnit.PER_EVENT, "min": 20, "max": 250, "hours": "5.0"},
        ],
        "packages": [
            _pkg("Basic Editorial Shoot", "Single photographer documentary coverage.", "18000.00",
                 ["1 Photographer", "180 Photos", "Digital Gallery"], "Extra Hour: INR 3,000", "Pending verification", 15, 120, "4.0"),
            _pkg("Candid Story Package", "Candid photography with short teaser video.", "36000.00",
                 ["1 Photographer", "1 Videographer", "350 Photos", "3-Min Teaser"], "Album: INR 7,000", "Pending verification", 30, 250, "7.0"),
            _pkg("Premium Wedding Collective", "Full-day editorial wedding coverage.", "78000.00",
                 ["2 Photographers", "2 Videographers", "4K Cinema Edit"], "Drone: INR 9,000", "Pending verification", 60, 500, "12.0"),
        ],
    },

    # ================= 2. SECURITY (5 vendors) =================
    {
        "category_slug": "security",
        "email": "test.sec.aegis@tagvb-demo.com",
        "owner_name": "Major (Retd.) S. Raghavan",
        "phone": "+919840120001",
        "business_name": "Aegis Event Protection Services",
        "description": "Licensed event security, crowd management, and VIP escort force operating across Chennai. [TEST DATA]",
        "city": "Chennai",
        "state": "Tamil Nadu",
        "radius_km": 75,
        "years": 12,
        "verification": VendorVerificationStatus.APPROVED,
        "account_status": AccountStatus.ACTIVE,
        "docs": 2,
        "with_image": True,
        "palette": ((25, 40, 65), (70, 100, 145)),
        "avail_mode": "open_30d",
        "reviews": [
            (5, "Disciplined and courteous", "Handled 600+ wedding guests and valet parking smoothly without friction. [TEST DATA]"),
            (5, "Top-notch VIP coordination", "Walkie-talkie network and entry screening were seamless. [TEST DATA]"),
        ],
        "services": [
            {"title": "Uniformed Event Guard Squad", "desc": "PSARA-licensed uniformed guards for entry & perimeter control. [TEST DATA]", "price": "12000.00", "unit": PricingUnit.PER_EVENT, "min": 30, "max": 1000, "hours": "8.0"},
        ],
        "packages": [
            _pkg("Basic Guard Team", "4 uniformed security guards for gate and parking management.", "11000.00",
                 ["4 Trained Guards", "Entry Guest List Check", "Parking Flow Control", "8-Hour Shift"],
                 "Extra Guard: INR 2,200; Handheld Metal Detectors (2): INR 1,500", "Available 24/7 with 48h notice", 30, 250, "8.0"),
            _pkg("Event Security", "8-member security squad with walkie-talkies and supervisor.", "22000.00",
                 ["7 Uniformed Guards", "1 Site Supervisor", "6 Walkie-Talkies", "Bag & Gate Screening"],
                 "Female Security Officer: INR 2,800; CCTV Mobile Unit: INR 7,500", "Covers Chennai & suburbs", 100, 650, "10.0"),
            _pkg("VIP Security", "Executive close-protection bouncers, metal detector arch, and command team.", "44000.00",
                 ["8 Black-Suit Bouncers", "4 Perimeter Guards", "1 Chief Security Officer", "Walk-Through Metal Detector Arch", "VIP Escort Protocol"],
                 "Additional Bouncer: INR 3,500; K9 Sweep: INR 12,000", "Requires venue layout 3 days prior", 150, 1500, "12.0"),
        ],
    },
    {
        "category_slug": "security",
        "email": "test.sec.coromandel@tagvb-demo.com",
        "owner_name": "Vijaya Kumar",
        "phone": "+919840120002",
        "business_name": "Coromandel Guard & Crowd Force",
        "description": "Reliable venue security, female marshals, and parking marshals in Guindy, Chennai. [TEST DATA]",
        "city": "Chennai",
        "state": "Tamil Nadu",
        "radius_km": 60,
        "years": 8,
        "verification": VendorVerificationStatus.APPROVED,
        "account_status": AccountStatus.ACTIVE,
        "docs": 2,
        "with_image": True,
        "palette": ((35, 55, 50), (85, 130, 115)),
        "avail_mode": "open_30d",
        "reviews": [
            (4, "Well-coordinated parking", "Managed 90 cars in a tight banquet lane efficiently. [TEST DATA]"),
        ],
        "services": [
            {"title": "Gate & Valet Marshals", "desc": "Trained marshals for guest reception and parking safety. [TEST DATA]", "price": "9500.00", "unit": PricingUnit.PER_EVENT, "min": 25, "max": 700, "hours": "8.0"},
        ],
        "packages": [
            _pkg("Basic Guard Team", "3 guards + 1 parking marshal for private functions.", "9000.00",
                 ["3 Uniformed Guards", "1 Parking Marshal", "Torch & Whistle Kit", "6-Hour Shift"],
                 "Extra Shift Hour: INR 1,500; Traffic Cones Set: INR 1,000", "Open all week", 20, 200, "6.0"),
            _pkg("Event Security", "6-guard event team with 2 female security marshals.", "18500.00",
                 ["4 Male Guards", "2 Female Marshals", "4 Walkie-Talkies", "Stage & Gift-Room Watch"],
                 "Bouncer Upgrade (per person): INR 3,000; Barricade Tape & Stanchions: INR 2,500", "48h advance notice", 80, 500, "8.0"),
            _pkg("VIP Security", "12-person bouncer & executive protection deployment.", "36000.00",
                 ["6 Executive Bouncers", "6 Perimeter Guards", "1 Shift Commander", "VIP Arrival Corridor"],
                 "Drone Anti-Intrusion Watch: INR 8,000; Extra Bouncer: INR 3,200", "Includes pre-event site recce", 150, 1000, "12.0"),
        ],
    },
    {
        "category_slug": "security",
        "email": "test.sec.fortress@tagvb-demo.com",
        "owner_name": "Prakash Rajendran",
        "phone": "+919840120003",
        "business_name": "Fortress Bouncers & Marshals",
        "description": "High-profile concert, sangeet, and corporate summit security specialists based in OMR, Chennai. [TEST DATA]",
        "city": "Chennai",
        "state": "Tamil Nadu",
        "radius_km": 70,
        "years": 7,
        "verification": VendorVerificationStatus.APPROVED,
        "account_status": AccountStatus.ACTIVE,
        "docs": 2,
        "with_image": True,
        "palette": ((45, 35, 55), (110, 85, 130)),
        "avail_mode": "open_30d",
        "reviews": [
            (5, "Zero unauthorized entry", "Strict yet polite wristband verification for our 450-guest sangeet. [TEST DATA]"),
        ],
        "services": [
            {"title": "Bouncer & Wristband Access Team", "desc": "Trained bouncers for private parties and corporate events. [TEST DATA]", "price": "15000.00", "unit": PricingUnit.PER_EVENT, "min": 50, "max": 900, "hours": "8.0"},
        ],
        "packages": [
            _pkg("Basic Guard Team", "4 smart-casual guards for indoor parties and receptions.", "13500.00",
                 ["4 Smart-Casual Guards", "Guest-List Verification", "6-Hour Coverage"],
                 "Extra Guard: INR 2,500; Stanchion Queue Posts (6): INR 2,000", "Available across Chennai", 40, 250, "6.0"),
            _pkg("Event Security", "8-member stage, bar, and entrance security team.", "26000.00",
                 ["4 Bouncers", "4 Uniformed Guards", "Comms Headsets", "Emergency First-Aid Kit"],
                 "Fire Safety Marshal: INR 3,500; Extra Hour: INR 3,000", "Includes incident log", 100, 600, "8.0"),
            _pkg("VIP Security", "Full celebrity & VIP convoy protection with 14 personnel.", "52000.00",
                 ["10 Black-Suit Bouncers", "4 Perimeter Guards", "2 Metal Detectors", "VIP Green-Room Guarding"],
                 "Escort SUV Coordination: INR 9,000; Paramedic Standby: INR 6,000", "7-day prior booking", 150, 1200, "12.0"),
        ],
    },
    {
        "category_slug": "security",
        "email": "test.sec.sentinel@tagvb-demo.com",
        "owner_name": "Senthil Murugan",
        "phone": "+919840120004",
        "business_name": "Sentinel Patrol Chennai",
        "description": "Newly onboarded neighborhood security agency without verification docs or reviews yet (low trust test). [TEST DATA]",
        "city": "Chennai",
        "state": "Tamil Nadu",
        "radius_km": 35,
        "years": 2,
        "verification": VendorVerificationStatus.APPROVED,
        "account_status": AccountStatus.ACTIVE,
        "docs": 0,
        "with_image": True,
        "palette": ((75, 75, 75), (140, 140, 140)),
        "avail_mode": "none",
        "reviews": [],
        "services": [
            {"title": "Basic Event Watchmen", "desc": "Entry-level watchmen for small halls. [TEST DATA]", "price": "7500.00", "unit": PricingUnit.PER_EVENT, "min": 20, "max": 250, "hours": "6.0"},
        ],
        "packages": [
            _pkg("Basic Guard Team", "2 watchmen for gate monitoring.", "7000.00",
                 ["2 Guards", "6-Hour Shift"], "Extra Guard: INR 1,800", "Unverified schedule", 20, 150, "6.0"),
            _pkg("Event Security", "4 watchmen for hall perimeter.", "13000.00",
                 ["4 Guards", "8-Hour Shift"], "Walkie Pair: INR 1,200", "Unverified schedule", 50, 300, "8.0"),
            _pkg("VIP Security", "6-guard team with supervisor.", "21000.00",
                 ["6 Guards", "1 Supervisor", "10-Hour Shift"], "Metal Detector: INR 1,500", "Unverified schedule", 80, 450, "10.0"),
        ],
    },
    {
        "category_slug": "security",
        "email": "test.sec.vanguard@tagvb-demo.com",
        "owner_name": "Harishankar P.",
        "phone": "+919840120005",
        "business_name": "Vanguard Shield Force",
        "description": "Event security provider currently under admin verification review in Porur, Chennai. [TEST DATA]",
        "city": "Chennai",
        "state": "Tamil Nadu",
        "radius_km": 50,
        "years": 4,
        "verification": VendorVerificationStatus.PENDING,
        "account_status": AccountStatus.ACTIVE,
        "docs": 1,
        "with_image": True,
        "palette": ((50, 65, 85), (120, 140, 175)),
        "avail_mode": "open_30d",
        "reviews": [],
        "services": [
            {"title": "Hall Security Unit", "desc": "Uniformed guards for receptions. [TEST DATA]", "price": "10500.00", "unit": PricingUnit.PER_EVENT, "min": 30, "max": 400, "hours": "8.0"},
        ],
        "packages": [
            _pkg("Basic Guard Team", "3 guards for reception entrance.", "10000.00",
                 ["3 Guards", "6-Hour Shift"], "Extra Guard: INR 2,000", "Pending approval", 30, 200, "6.0"),
            _pkg("Event Security", "6 guards + walkie-talkies.", "19500.00",
                 ["6 Guards", "4 Walkie-Talkies", "8-Hour Shift"], "Female Marshal: INR 2,500", "Pending approval", 80, 450, "8.0"),
            _pkg("VIP Security", "10-guard executive team.", "35000.00",
                 ["6 Bouncers", "4 Guards", "12-Hour Shift"], "Metal Arch: INR 6,000", "Pending approval", 120, 800, "12.0"),
        ],
    },

    # ================= 3. FLORIST (5 vendors) =================
    {
        "category_slug": "florist",
        "email": "test.florist.lotus@tagvb-demo.com",
        "owner_name": "Kalyani Venkataraman",
        "phone": "+919840130001",
        "business_name": "Lotus & Jasmine Floristry",
        "description": "Traditional South Indian garland makers and contemporary floral stage stylists in Mylapore, Chennai. [TEST DATA]",
        "city": "Chennai",
        "state": "Tamil Nadu",
        "radius_km": 65,
        "years": 11,
        "verification": VendorVerificationStatus.APPROVED,
        "account_status": AccountStatus.ACTIVE,
        "docs": 2,
        "with_image": True,
        "palette": ((180, 75, 110), (245, 175, 195)),
        "avail_mode": "open_30d",
        "reviews": [
            (5, "Fragrant fresh flowers", "The jasmine curtain backdrop stayed fresh all evening. [TEST DATA]"),
            (5, "Stunning bridal garlands", "Custom rose-petal and tuberose garlands were delivered right at 5:30 AM. [TEST DATA]"),
        ],
        "services": [
            {"title": "Fresh Floral Stage & Garlands", "desc": "Custom fresh-flower stage arrangements and wedding garlands. [TEST DATA]", "price": "24000.00", "unit": PricingUnit.PER_EVENT, "min": 25, "max": 800, "hours": "8.0"},
        ],
        "packages": [
            _pkg("Basic Floral Decor", "Fresh entrance arch, welcome bouquets, and table centerpieces.", "14500.00",
                 ["Fresh Marigold & Rose Entrance Arch", "6 Table Centerpieces", "2 Welcome Bouquets", "Setup & Dismantle"],
                 "2 Wedding Garlands: INR 4,500; Petal Shower Cones (50): INR 2,000", "Requires 72h prior order", 20, 200, "6.0"),
            _pkg("Wedding Floral Setup", "Full mandap/stage fresh florals with jasmine curtains and aisle pillars.", "38000.00",
                 ["Fresh Floral Stage Backdrop", "8 Floral Aisle Pillars", "2 Custom Muhurtham Garlands", "Varmala Petals"],
                 "Car Bonnet Floral Decor: INR 5,500; Extra Garland Pair: INR 4,500", "Koyambedu fresh morning stock", 80, 500, "10.0"),
            _pkg("Premium Floral Styling", "Imported orchids, hydrangeas, ceiling floral chandeliers, and photo-wall.", "78000.00",
                 ["Exotic Orchid & Rose Stage", "Suspended Floral Chandeliers", "Floral Photo Booth Wall", "15 Dining Centerpieces", "4 Designer Garlands"],
                 "Dry-Ice Floral Mist Entry: INR 8,500; Bridesmaid Wrist Corsages (10): INR 3,500", "7-day advance booking", 120, 1000, "12.0"),
        ],
    },
    {
        "category_slug": "florist",
        "email": "test.florist.petalcraft@tagvb-demo.com",
        "owner_name": "Anitha Rajkumar",
        "phone": "+919840130002",
        "business_name": "PetalCraft Bespoke Blooms",
        "description": "Pastel English roses, baby's breath, and minimalist modern floral styling in Nungambakkam, Chennai. [TEST DATA]",
        "city": "Chennai",
        "state": "Tamil Nadu",
        "radius_km": 55,
        "years": 7,
        "verification": VendorVerificationStatus.APPROVED,
        "account_status": AccountStatus.ACTIVE,
        "docs": 2,
        "with_image": True,
        "palette": ((210, 130, 145), (250, 215, 220)),
        "avail_mode": "open_30d",
        "reviews": [
            (5, "Pastel perfection", "Exactly matched our blush-pink engagement mood board. [TEST DATA]"),
        ],
        "services": [
            {"title": "Bespoke Pastel Floral Design", "desc": "Curated pastel floral installations for engagements and receptions. [TEST DATA]", "price": "32000.00", "unit": PricingUnit.PER_EVENT, "min": 30, "max": 600, "hours": "8.0"},
        ],
        "packages": [
            _pkg("Basic Floral Decor", "Chic pastel floral arch and welcome easel arrangement.", "18000.00",
                 ["Pastel Rose Entrance Frame", "Welcome Sign Floral Cluster", "4 Lounge Centerpieces"],
                 "Bridal Bouquet: INR 3,800; Boutonniere Set (6): INR 2,400", "Available across Chennai", 20, 180, "5.0"),
            _pkg("Wedding Floral Setup", "Full reception backdrop with baby's breath and eucalyptus.", "44000.00",
                 ["16ft Pastel Floral Backdrop", "Sweetheart Table Arrangement", "10 Guest Table Centerpieces", "2 Garlands"],
                 "Hanging Fairy-Light & Floral Canopy: INR 14,000; Cake Table Florals: INR 3,000", "5-day prior confirmation", 60, 450, "8.0"),
            _pkg("Premium Floral Styling", "Luxury botanical installation with imported lilies and floral tunnel.", "88000.00",
                 ["24ft Botanical Stage", "Walk-Through Floral Tunnel", "Imported Lilies & Hydrangeas", "20 Centerpieces"],
                 "Scented Candle & Glass Cylinder Styling: INR 9,500", "10-day advance booking", 100, 900, "12.0"),
        ],
    },
    {
        "category_slug": "florist",
        "email": "test.florist.marigoldlane@tagvb-demo.com",
        "owner_name": "Suresh Babu",
        "phone": "+919840130003",
        "business_name": "Marigold Lane Flowers",
        "description": "Value-packed traditional marigold, tuberose, and banana-leaf floral decorators in Chromepet, Chennai. [TEST DATA]",
        "city": "Chennai",
        "state": "Tamil Nadu",
        "radius_km": 60,
        "years": 10,
        "verification": VendorVerificationStatus.APPROVED,
        "account_status": AccountStatus.ACTIVE,
        "docs": 2,
        "with_image": True,
        "palette": ((215, 130, 25), (245, 200, 80)),
        "avail_mode": "open_30d",
        "reviews": [
            (4, "Bright and festive", "Very affordable traditional floral setup for our housewarming and naming ceremony. [TEST DATA]"),
        ],
        "services": [
            {"title": "Traditional Marigold & Mango-Leaf Decor", "desc": "Classic festive flower strings and temple-style garlands. [TEST DATA]", "price": "12000.00", "unit": PricingUnit.PER_EVENT, "min": 20, "max": 500, "hours": "6.0"},
        ],
        "packages": [
            _pkg("Basic Floral Decor", "Marigold strings, mango-leaf torans, and 2 standard garlands.", "9500.00",
                 ["Entrance Marigold & Mango Toran", "20 Jasmine-Marigold Strings", "2 Standard Garlands"],
                 "Extra Garland Pair: INR 2,500; Brass Urli with Petals: INR 1,800", "48h prior notice", 20, 180, "5.0"),
            _pkg("Wedding Floral Setup", "Full traditional stage flower wall, pillars, and 4 garlands.", "25000.00",
                 ["12ft Marigold & Rose Flower Wall", "6 Pillar Wraps", "4 Traditional Garlands", "Loose Petals (5 kg)"],
                 "Car Flower Decoration: INR 4,000; Nadaswaram Welcome Petals: INR 1,500", "Covers South & Central Chennai", 60, 450, "8.0"),
            _pkg("Premium Floral Styling", "Grand temple-style floral mandap with lotus and jasmine curtains.", "52000.00",
                 ["Full Mandap Fresh Floral Canopy", "Lotus & Tuberose Strings", "6 Designer Garlands", "12 Urli Bowls"],
                 "Custom Name Floral Cutout: INR 6,000", "5-day advance order", 100, 800, "12.0"),
        ],
    },
    {
        "category_slug": "florist",
        "email": "test.florist.veranda@tagvb-demo.com",
        "owner_name": "Nandini Sekhar",
        "phone": "+919840130004",
        "business_name": "Veranda Botanicals ECR",
        "description": "Eco-friendly tropical foliage and orchid arrangements for coastal resorts along ECR & Kanchipuram. [TEST DATA]",
        "city": "Kanchipuram",
        "state": "Tamil Nadu",
        "radius_km": 85,
        "years": 6,
        "verification": VendorVerificationStatus.APPROVED,
        "account_status": AccountStatus.ACTIVE,
        "docs": 2,
        "with_image": True,
        "palette": ((45, 115, 70), (140, 200, 145)),
        "avail_mode": "open_30d",
        "reviews": [
            (5, "Zero plastic foam, gorgeous blooms", "Loved their sustainable potted-plant and fresh-orchid aisle concept. [TEST DATA]"),
        ],
        "services": [
            {"title": "Tropical & Eco Floral Styling", "desc": "Plastic-free fresh floral and palm styling. [TEST DATA]", "price": "26000.00", "unit": PricingUnit.PER_EVENT, "min": 25, "max": 450, "hours": "8.0"},
        ],
        "packages": [
            _pkg("Basic Floral Decor", "Tropical palm & bird-of-paradise entrance + 5 table arrangements.", "16500.00",
                 ["Tropical Entrance Arrangement", "5 Table Planters", "Reusable Brass Vases"],
                 "2 Eco-Wrapped Garlands: INR 3,500", "Includes ECR & Kanchipuram", 20, 160, "6.0"),
            _pkg("Wedding Floral Setup", "Sustainable outdoor mandap florals with potted ferns and roses.", "41000.00",
                 ["Outdoor Arch Florals", "Potted Fern Aisle", "8 Dining Centerpieces", "2 Garlands"],
                 "Table Runner Greenery (10 tables): INR 7,000", "4-day advance notice", 50, 400, "8.0"),
            _pkg("Premium Floral Styling", "Full resort botanical takeover with orchids and hanging greenery.", "79000.00",
                 ["20ft Tropical Stage", "Overhead Greenery Rig", "15 Orchid Centerpieces", "4 Garlands"],
                 "Return-Gift Mini Succulents (100): INR 12,000", "7-day advance booking", 100, 700, "12.0"),
        ],
    },
    {
        "category_slug": "florist",
        "email": "test.florist.crimson@tagvb-demo.com",
        "owner_name": "Deepak V.",
        "phone": "+919840130005",
        "business_name": "Crimson Bloom Studio",
        "description": "Rejected/deactivated test florist account to verify exclusion from discovery and GA. [TEST DATA]",
        "city": "Chennai",
        "state": "Tamil Nadu",
        "radius_km": 40,
        "years": 2,
        "verification": VendorVerificationStatus.REJECTED,
        "account_status": AccountStatus.DEACTIVATED,
        "rejection_note": "Submitted trade license expired; please upload renewed certificate. [TEST DATA]",
        "docs": 1,
        "with_image": True,
        "palette": ((120, 40, 40), (190, 95, 95)),
        "avail_mode": "none",
        "reviews": [],
        "services": [
            {"title": "Standard Flower Arrangements", "desc": "Basic flower bouquets and stage garlands. [TEST DATA]", "price": "11000.00", "unit": PricingUnit.PER_EVENT, "min": 20, "max": 250, "hours": "6.0"},
        ],
        "packages": [
            _pkg("Basic Floral Decor", "Simple stage garland and entrance arch.", "10000.00",
                 ["Entrance Arch", "2 Garlands"], "Extra Bouquet: INR 1,500", "Account deactivated", 20, 150, "5.0"),
            _pkg("Wedding Floral Setup", "Stage floral backdrop.", "22000.00",
                 ["Stage Backdrop", "4 Centerpieces"], "Car Decor: INR 3,500", "Account deactivated", 50, 300, "8.0"),
            _pkg("Premium Floral Styling", "Full hall flowers.", "42000.00",
                 ["Full Stage", "10 Centerpieces"], "Orchid Upgrade: INR 8,000", "Account deactivated", 100, 500, "10.0"),
        ],
    },

    # ================= 4. LIGHTING & SOUND (5 vendors) =================
    {
        "category_slug": "lighting-sound",
        "email": "test.ls.decibel@tagvb-demo.com",
        "owner_name": "Vikram Rajagopal",
        "phone": "+919840140001",
        "business_name": "Decibel Pro Audio & Lighting",
        "description": "JBL line-array sound systems, DMX intelligent stage lighting, and LED walls in Guindy, Chennai. [TEST DATA]",
        "city": "Chennai",
        "state": "Tamil Nadu",
        "radius_km": 80,
        "years": 10,
        "verification": VendorVerificationStatus.APPROVED,
        "account_status": AccountStatus.ACTIVE,
        "docs": 2,
        "with_image": True,
        "palette": ((25, 25, 70), (110, 60, 195)),
        "avail_mode": "open_30d",
        "reviews": [
            (5, "Crystal-clear acoustics", "Zero microphone feedback during speeches and punchy bass for the sangeet. [TEST DATA]"),
            (5, "Awesome DMX light show", "Synced warm amber uplighting for dinner and club beams for dance. [TEST DATA]"),
        ],
        "services": [
            {"title": "Event PA & Stage Lighting Rig", "desc": "Complete audio and truss lighting with on-site sound engineer. [TEST DATA]", "price": "26000.00", "unit": PricingUnit.PER_EVENT, "min": 40, "max": 1000, "hours": "8.0"},
        ],
        "packages": [
            _pkg("Basic PA", "Dual active speakers, wireless mics, and warm stage wash lights.", "14000.00",
                 ["2 JBL 15-inch Active Tops", "2 Shure Wireless Mics", "6-Channel Mixer", "4 LED Par Wash Lights", "1 Sound Technician"],
                 "Extra Wireless Mic: INR 1,500; Podium Mic: INR 1,200", "Available across Chennai", 30, 200, "6.0"),
            _pkg("Stage Lighting", "Concert-grade truss lighting, moving heads, haze, and 4-speaker PA.", "34000.00",
                 ["4 Top Speakers + 2 Subwoofers", "8 Moving-Head Sharpy Beams", "12 RGBW Par Uplights", "20ft Goalpost Truss", "DMX Lighting Operator"],
                 "Cold Sparklers (4 units): INR 6,000; Follow-Spot Light: INR 4,500", "Requires 3-phase or 15kVA power", 80, 600, "8.0"),
            _pkg("Full Event Production", "Line-array audio, P3 LED video wall, and synchronized concert lighting.", "76000.00",
                 ["8-Box Line Array + 4 Dual Subs", "12x8ft P3 LED Video Wall", "16 Moving Heads + Blinders", "Digital Console + 2 Engineers"],
                 "Silent DG Generator Backup (62kVA): INR 14,000; Laser Show: INR 9,500", "7-day advance booking", 150, 1500, "12.0"),
        ],
    },
    {
        "category_slug": "lighting-sound",
        "email": "test.ls.aurora@tagvb-demo.com",
        "owner_name": "Meera Krishnan",
        "phone": "+919840140002",
        "business_name": "Aurora Stagecraft Chennai",
        "description": "Warm architectural uplighting, fairy-light canopies, and crisp acoustic PA in Alwarpet, Chennai. [TEST DATA]",
        "city": "Chennai",
        "state": "Tamil Nadu",
        "radius_km": 60,
        "years": 7,
        "verification": VendorVerificationStatus.APPROVED,
        "account_status": AccountStatus.ACTIVE,
        "docs": 2,
        "with_image": True,
        "palette": ((140, 80, 35), (245, 195, 100)),
        "avail_mode": "open_30d",
        "reviews": [
            (4, "Dreamy fairy-light canopy", "Transformed our open lawn into a warm starry ceiling. [TEST DATA]"),
        ],
        "services": [
            {"title": "Ambient Lighting & Acoustic Sound", "desc": "Architectural uplighting and clean speech/music PA. [TEST DATA]", "price": "21000.00", "unit": PricingUnit.PER_EVENT, "min": 25, "max": 600, "hours": "8.0"},
        ],
        "packages": [
            _pkg("Basic PA", "Compact Bose/QSC acoustic PA for speeches and background music.", "12000.00",
                 ["2 Compact Column Speakers", "2 Wireless Mics", "Laptop/Bluetooth Audio Feed", "1 Operator"],
                 "Warm Edison Bulb String (100ft): INR 4,000", "48h advance notice", 20, 150, "5.0"),
            _pkg("Stage Lighting", "Architectural venue uplighting, fairy-light canopy, and stage PA.", "29000.00",
                 ["16 Wireless Battery Uplights", "Fairy-Light Ceiling Canopy", "4-Speaker PA + 2 Mics", "Lighting Tech"],
                 "Monogram Gobo Projection: INR 4,500; Haze Machine: INR 2,500", "Covers Chennai & ECR", 50, 450, "8.0"),
            _pkg("Full Event Production", "Complete indoor/outdoor lighting architecture + 4000W sound rig.", "62000.00",
                 ["24 Uplights + 8 Sharpy Beams", "3000sqft Fairy-Light Grid", "6-Speaker + 2 Sub Audio", "LED Backdrop Screen (10x8ft)"],
                 "Soundproof Generator (30kVA): INR 10,000", "5-day advance booking", 120, 900, "10.0"),
        ],
    },
    {
        "category_slug": "lighting-sound",
        "email": "test.ls.sonicspark@tagvb-demo.com",
        "owner_name": "Gautam Chandrasekhar",
        "phone": "+919840140003",
        "business_name": "SonicSpark AV Solutions",
        "description": "Corporate conference AV, projector walls, lapel mics, and seminar sound in Perungudi OMR, Chennai. [TEST DATA]",
        "city": "Chennai",
        "state": "Tamil Nadu",
        "radius_km": 65,
        "years": 8,
        "verification": VendorVerificationStatus.APPROVED,
        "account_status": AccountStatus.ACTIVE,
        "docs": 2,
        "with_image": True,
        "palette": ((30, 80, 120), (85, 175, 225)),
        "avail_mode": "open_30d",
        "reviews": [
            (5, "Zero AV glitches", "Handled 6 panel mics and dual 4K screens smoothly for our tech summit. [TEST DATA]"),
        ],
        "services": [
            {"title": "Corporate Conference AV Rig", "desc": "Projectors, lapel mics, and PA tuned for speech clarity. [TEST DATA]", "price": "24000.00", "unit": PricingUnit.PER_EVENT, "min": 30, "max": 700, "hours": "8.0"},
        ],
        "packages": [
            _pkg("Basic PA", "Seminar PA with 2 handheld + 2 lapel mics and tripod screen.", "13500.00",
                 ["2 PA Speakers", "2 Lapel + 2 Handheld Mics", "8x6ft Projector Screen + HD Projector"],
                 "Clicker & Confidence Monitor: INR 3,000", "Available 7 days a week", 20, 180, "6.0"),
            _pkg("Stage Lighting", "Conference stage wash, lectern spotlights, and 4-speaker audio.", "31000.00",
                 ["4 PA Speakers", "6 Wireless Mics", "8 Warm White Stage Fresnels", "12 Uplights", "AV Engineer"],
                 "Live Zoom/YouTube Broadcast Kit: INR 8,500", "48h advance notice", 60, 450, "8.0"),
            _pkg("Full Event Production", "Dual-screen LED backdrop, full concert audio, and stage lighting.", "68000.00",
                 ["12x8ft LED Wall", "Line-Array PA", "12 Moving Heads + Wash Lights", "8 Wireless Mics", "2 AV Engineers"],
                 "Simultaneous Translation Booths: INR 18,000", "7-day advance booking", 120, 1000, "10.0"),
        ],
    },
    {
        "category_slug": "lighting-sound",
        "email": "test.ls.prismbeat@tagvb-demo.com",
        "owner_name": "Naveen Kumar",
        "phone": "+919840140004",
        "business_name": "PrismBeat Lighting & Audio",
        "description": "Fully booked / unavailable for the next 60 days (tests availability conflict exclusion in GA). [TEST DATA]",
        "city": "Chennai",
        "state": "Tamil Nadu",
        "radius_km": 60,
        "years": 6,
        "verification": VendorVerificationStatus.APPROVED,
        "account_status": AccountStatus.ACTIVE,
        "docs": 2,
        "with_image": True,
        "palette": ((115, 45, 95), (210, 110, 175)),
        "avail_mode": "blocked_30d",
        "reviews": [
            (4, "Solid club lighting", "Great laser and haze effects for our college fest. [TEST DATA]"),
        ],
        "services": [
            {"title": "Club & Concert Lighting Rig", "desc": "High-output lighting and bass-heavy PA. [TEST DATA]", "price": "25000.00", "unit": PricingUnit.PER_EVENT, "min": 50, "max": 800, "hours": "8.0"},
        ],
        "packages": [
            _pkg("Basic PA", "Dual speaker + subwoofer PA for 150 guests.", "14500.00",
                 ["2 Tops + 1 Sub", "2 Wireless Mics", "Technician"], "Extra Sub: INR 3,500", "Currently blocked for seasonal tour", 30, 200, "6.0"),
            _pkg("Stage Lighting", "Truss + 8 moving heads + smoke machine.", "32000.00",
                 ["8 Moving Heads", "4-Speaker PA", "DMX Controller"], "CO2 Jet: INR 7,000", "Currently blocked for seasonal tour", 80, 500, "8.0"),
            _pkg("Full Event Production", "LED wall + full stage lighting + line array.", "70000.00",
                 ["LED Wall", "Line Array PA", "16 Lights"], "Cold Pyro (6): INR 8,500", "Currently blocked for seasonal tour", 150, 1000, "12.0"),
        ],
    },
    {
        "category_slug": "lighting-sound",
        "email": "test.ls.voltstage@tagvb-demo.com",
        "owner_name": "Arjun Menon",
        "phone": "+919840140005",
        "business_name": "VoltStage Productions",
        "description": "Stage sound and truss lighting vendor awaiting verification approval in Tambaram, Chennai. [TEST DATA]",
        "city": "Chennai",
        "state": "Tamil Nadu",
        "radius_km": 50,
        "years": 3,
        "verification": VendorVerificationStatus.PENDING,
        "account_status": AccountStatus.ACTIVE,
        "docs": 1,
        "with_image": True,
        "palette": ((40, 70, 95), (95, 155, 195)),
        "avail_mode": "open_30d",
        "reviews": [],
        "services": [
            {"title": "Standard PA & Uplights", "desc": "Audio + par lights for mid-size events. [TEST DATA]", "price": "16000.00", "unit": PricingUnit.PER_EVENT, "min": 30, "max": 400, "hours": "6.0"},
        ],
        "packages": [
            _pkg("Basic PA", "2 speakers + 2 mics.", "11500.00", ["2 Speakers", "2 Mics"], "Extra Mic: INR 1,200", "Pending verification", 20, 150, "5.0"),
            _pkg("Stage Lighting", "12 LED pars + 4 moving heads + PA.", "27000.00", ["4 Moving Heads", "12 LED Pars", "PA"], "Haze: INR 2,000", "Pending verification", 60, 400, "8.0"),
            _pkg("Full Event Production", "Full truss + LED screen + PA.", "58000.00", ["LED Screen", "Full Truss", "Line Array"], "DG Set: INR 12,000", "Pending verification", 120, 800, "10.0"),
        ],
    },

    # ================= 5. MAKEUP & STYLING (5 vendors) =================
    {
        "category_slug": "makeup-styling",
        "email": "test.makeup.glamour@tagvb-demo.com",
        "owner_name": "Shruti Venkatesh",
        "phone": "+919840150001",
        "business_name": "Glamour Aura Bridal Studio",
        "description": "Celebrity HD & airbrush bridal makeup, saree draping, and hairstyling studio in Boat Club Road, Chennai. [TEST DATA]",
        "city": "Chennai",
        "state": "Tamil Nadu",
        "radius_km": 60,
        "years": 9,
        "verification": VendorVerificationStatus.APPROVED,
        "account_status": AccountStatus.ACTIVE,
        "docs": 2,
        "with_image": True,
        "palette": ((170, 85, 120), (240, 170, 200)),
        "avail_mode": "open_30d",
        "reviews": [
            (5, "Flawless 14-hour finish", "Airbrush look stayed fresh through the humid outdoor muhurtham and reception. [TEST DATA]"),
            (5, "Gentle and punctual", "Arrived at 4:30 AM sharp with complete sterilized MAC/Huda kit. [TEST DATA]"),
        ],
        "services": [
            {"title": "HD Bridal Makeup & Hair", "desc": "On-venue bridal makeup, hairstyling, and saree draping. [TEST DATA]", "price": "22000.00", "unit": PricingUnit.PER_EVENT, "min": 1, "max": 1000, "hours": "4.0"},
        ],
        "packages": [
            _pkg("Basic Makeup", "Party & bridesmaid HD makeup with hairstyling and saree/dupatta pinning.", "9500.00",
                 ["HD Party Makeup (1 Person)", "Blowout / Braided Hairstyling", "Saree Draping", "False Lashes"],
                 "Additional Family Member: INR 4,500; Real Flower Hair Venis: INR 1,200", "Available for venue travel", 1, 500, "3.0"),
            _pkg("Bridal Package", "Signature HD bridal makeup, traditional/modern hairdo, and box-folding saree drape.", "24000.00",
                 ["Senior Artist HD Bridal Makeup", "Bridal Hair Styling & Extensions Setup", "Silk Saree Box-Folding & Draping", "1 Touch-Up Kit"],
                 "Groom Grooming & Hair: INR 4,500; Trial Session: INR 3,500", "Early-morning slots available", 1, 1000, "4.5"),
            _pkg("Premium Styling", "Dual-look (Muhurtham + Reception) airbrush makeup + 2 bridesmaid looks.", "46000.00",
                 ["Waterproof Airbrush Bridal Makeup (2 Looks)", "2 Bridesmaid / Mother HD Looks", "Groom Touch-Up", "Designer Hair Accessories"],
                 "Additional Bridesmaid: INR 4,000; Outstation Travel: INR 5,000", "7-day advance slot lock", 1, 1500, "10.0"),
        ],
    },
    {
        "category_slug": "makeup-styling",
        "email": "test.makeup.velvetbrush@tagvb-demo.com",
        "owner_name": "Kavya Subramanian",
        "phone": "+919840150002",
        "business_name": "VelvetBrush Artistry",
        "description": "Natural skin-finish HD makeup and contemporary South Indian bridal styling in Anna Nagar, Chennai. [TEST DATA]",
        "city": "Chennai",
        "state": "Tamil Nadu",
        "radius_km": 55,
        "years": 6,
        "verification": VendorVerificationStatus.APPROVED,
        "account_status": AccountStatus.ACTIVE,
        "docs": 2,
        "with_image": True,
        "palette": ((195, 110, 95), (245, 195, 175)),
        "avail_mode": "open_30d",
        "reviews": [
            (5, "Natural, non-cakey look", "Highlighted my skin tone beautifully without heavy white cast in flash photos. [TEST DATA]"),
        ],
        "services": [
            {"title": "Natural Skin-Finish Bridal Look", "desc": "Lightweight HD makeup tailored for humid Chennai weather. [TEST DATA]", "price": "18000.00", "unit": PricingUnit.PER_EVENT, "min": 1, "max": 800, "hours": "3.5"},
        ],
        "packages": [
            _pkg("Basic Makeup", "Engagement or sangeet glam makeup + hair styling.", "8500.00",
                 ["HD Glam Makeup", "Soft Curls / Sleek Bun", "Outfit Pinning"],
                 "Mother/Sister Makeup: INR 4,000; Hair Extensions Rental: INR 1,500", "Open all week", 1, 400, "2.5"),
            _pkg("Bridal Package", "Complete bridal HD makeup, jadai/bun styling, and saree drape.", "19500.00",
                 ["HD Bridal Makeup", "Traditional Jadai / Floral Bun", "Silk Saree Draping", "Lashes & Lens Application"],
                 "Reception Changeover Look: INR 12,000; Groom Touch-Up: INR 3,500", "48h advance notice", 1, 800, "4.0"),
            _pkg("Premium Styling", "Airbrush bridal + 3 family members + full-day on-site touch-up.", "39000.00",
                 ["Airbrush Bridal Makeup", "3 Family Party Looks", "On-Site Touch-Up Assistant (6 hrs)", "3 Saree Drapes"],
                 "Pre-Wedding Shoot Look: INR 7,500", "5-day advance booking", 1, 1200, "8.0"),
        ],
    },
    {
        "category_slug": "makeup-styling",
        "email": "test.makeup.rosegold@tagvb-demo.com",
        "owner_name": "Priyanka Nair",
        "phone": "+919840150003",
        "business_name": "RoseGold Studio Chennai",
        "description": "Affordable bridal, party, and corporate photoshoot makeup & grooming team in Velachery, Chennai. [TEST DATA]",
        "city": "Chennai",
        "state": "Tamil Nadu",
        "radius_km": 50,
        "years": 5,
        "verification": VendorVerificationStatus.APPROVED,
        "account_status": AccountStatus.ACTIVE,
        "docs": 2,
        "with_image": True,
        "palette": ((185, 120, 125), (240, 200, 195)),
        "avail_mode": "open_30d",
        "reviews": [
            (4, "Great team for family guests", "Styled 5 of our family members quickly and everyone looked gorgeous. [TEST DATA]"),
        ],
        "services": [
            {"title": "Party & Group Makeup Squad", "desc": "Multi-artist team for brides, families, and event hosts. [TEST DATA]", "price": "15000.00", "unit": PricingUnit.PER_EVENT, "min": 1, "max": 600, "hours": "4.0"},
        ],
        "packages": [
            _pkg("Basic Makeup", "Single party/guest HD makeup & simple hairdo.", "6500.00",
                 ["HD Makeup", "Simple Hair Styling", "Saree/Dupatta Pinning"],
                 "Extra Person: INR 3,500", "24h advance notice", 1, 300, "2.0"),
            _pkg("Bridal Package", "Bridal HD makeup, hairdo, and saree draping.", "16000.00",
                 ["Bridal HD Makeup", "Bridal Hair & Veil/Dupatta Setting", "Saree Draping"],
                 "Groom Grooming: INR 3,000; Airbrush Upgrade: INR 4,000", "Covers Chennai metro", 1, 600, "3.5"),
            _pkg("Premium Styling", "Bridal + 4 family looks with dedicated draping assistant.", "32000.00",
                 ["Bridal Airbrush Look", "4 Family HD Looks", "Dedicated Saree Draper", "Touch-Up Kit"],
                 "Extra Artist: INR 5,000", "4-day advance booking", 1, 1000, "6.0"),
        ],
    },
    {
        "category_slug": "makeup-styling",
        "email": "test.makeup.royalatelier@tagvb-demo.com",
        "owner_name": "Lavanya Devi",
        "phone": "+919840150004",
        "business_name": "Royal Atelier Hair & Makeup",
        "description": "Luxury editorial bridal makeup & jewelry styling serving Chennai, ECR, and Chengalpattu resorts. [TEST DATA]",
        "city": "Chengalpattu",
        "state": "Tamil Nadu",
        "radius_km": 90,
        "years": 10,
        "verification": VendorVerificationStatus.APPROVED,
        "account_status": AccountStatus.ACTIVE,
        "docs": 2,
        "with_image": True,
        "palette": ((145, 70, 95), (225, 155, 180)),
        "avail_mode": "open_30d",
        "reviews": [
            (5, "Editorial bridal perfection", "Temple jewelry placement and hair styling looked straight out of a magazine. [TEST DATA]"),
        ],
        "services": [
            {"title": "Luxury Bridal & Jewelry Styling", "desc": "Complete bridal makeup, hair, and temple jewelry setting. [TEST DATA]", "price": "28000.00", "unit": PricingUnit.PER_EVENT, "min": 1, "max": 1000, "hours": "5.0"},
        ],
        "packages": [
            _pkg("Basic Makeup", "Editorial guest/sangeet look with hair & outfit styling.", "11000.00",
                 ["Luxury Brand HD Makeup", "Designer Hairdo", "Jewelry Setting"],
                 "Extra Guest Look: INR 5,000", "Includes ECR travel", 1, 400, "3.0"),
            _pkg("Bridal Package", "Signature airbrush bridal look + temple jewelry & saree styling.", "28000.00",
                 ["Airbrush Bridal Makeup", "Temple Jewelry & Netti Chutti Setting", "Kanjivaram Saree Box Drape"],
                 "Bridal Trial: INR 4,500; Groom Styling: INR 5,000", "5-day advance notice", 1, 1000, "4.5"),
            _pkg("Premium Styling", "3-event destination bridal styling (Haldi, Muhurtham, Reception).", "55000.00",
                 ["3 Distinct Bridal Looks", "2 Family Looks per Event", "All-Day Stylist Standby"],
                 "Bridal Mehendi Coordination: INR 8,000", "10-day advance booking", 1, 1500, "14.0"),
        ],
    },
    {
        "category_slug": "makeup-styling",
        "email": "test.makeup.blushcraft@tagvb-demo.com",
        "owner_name": "Roshni K.",
        "phone": "+919840150005",
        "business_name": "BlushCraft Makeover Lounge",
        "description": "Rejected/deactivated test makeup vendor to verify exclusion from discovery and GA. [TEST DATA]",
        "city": "Chennai",
        "state": "Tamil Nadu",
        "radius_km": 40,
        "years": 2,
        "verification": VendorVerificationStatus.REJECTED,
        "account_status": AccountStatus.DEACTIVATED,
        "rejection_note": "Portfolio ownership could not be verified. [TEST DATA]",
        "docs": 1,
        "with_image": True,
        "palette": ((120, 60, 80), (180, 120, 140)),
        "avail_mode": "none",
        "reviews": [],
        "services": [
            {"title": "Party Makeup", "desc": "Standard party makeup service. [TEST DATA]", "price": "7000.00", "unit": PricingUnit.PER_EVENT, "min": 1, "max": 200, "hours": "3.0"},
        ],
        "packages": [
            _pkg("Basic Makeup", "Party makeup.", "6000.00", ["HD Makeup", "Hairdo"], "Extra: INR 2,500", "Deactivated", 1, 150, "2.0"),
            _pkg("Bridal Package", "Bridal makeup.", "14000.00", ["Bridal Makeup", "Saree Drape"], "Trial: INR 2,500", "Deactivated", 1, 300, "3.5"),
            _pkg("Premium Styling", "Bridal + 2 family looks.", "26000.00", ["Bridal", "2 Family"], "Extra: INR 3,500", "Deactivated", 1, 500, "6.0"),
        ],
    },

    # ================= 6. MUSIC & DJ (5 vendors) =================
    {
        "category_slug": "music-dj",
        "email": "test.music.bassline@tagvb-demo.com",
        "owner_name": "DJ Siddharth Menon",
        "phone": "+919840160001",
        "business_name": "Bassline Collective DJ & Live",
        "description": "High-energy wedding sangeet DJs, percussionists, and corporate gala entertainment in Nungambakkam, Chennai. [TEST DATA]",
        "city": "Chennai",
        "state": "Tamil Nadu",
        "radius_km": 75,
        "years": 8,
        "verification": VendorVerificationStatus.APPROVED,
        "account_status": AccountStatus.ACTIVE,
        "docs": 2,
        "with_image": True,
        "palette": ((45, 25, 95), (155, 65, 225)),
        "avail_mode": "open_30d",
        "reviews": [
            (5, "Packed dance floor till midnight", "Seamless Bollywood, Tamil kuthu, and EDM transitions! [TEST DATA]"),
            (5, "Great live dhol add-on", "The DJ + dhol combo made the baraat unforgettable. [TEST DATA]"),
        ],
        "services": [
            {"title": "Event DJ & Console Setup", "desc": "Pro DJ with Pioneer CDJ console and curated event playlists. [TEST DATA]", "price": "18000.00", "unit": PricingUnit.PER_EVENT, "min": 30, "max": 800, "hours": "5.0"},
        ],
        "packages": [
            _pkg("Basic DJ", "Professional DJ with Pioneer console for birthdays and cocktail nights.", "15000.00",
                 ["1 Pro DJ", "Pioneer CDJ Controller", "Custom Playlist Consultation", "4-Hour Performance"],
                 "Extra Hour: INR 3,000; Emcee / Anchor: INR 7,500", "Available all week", 25, 250, "4.0"),
            _pkg("DJ with Sound", "Club DJ + 4000W JBL sound system, wireless mic, and LED DJ facade.", "29000.00",
                 ["1 Pro DJ", "2 JBL Tops + 2 Subwoofers", "LED DJ Booth Facade", "4 Dance-Floor Wash Lights", "5-Hour Performance"],
                 "Live Dhol Player (2 hrs): INR 6,500; Fog Machine: INR 2,500", "Covers Chennai & ECR", 50, 600, "5.0"),
            _pkg("Premium Live Music", "4-piece live fusion band + headline DJ + full sound & dance-floor FX.", "68000.00",
                 ["4-Piece Live Fusion Band", "Headline Club DJ", "Full PA + Subwoofers", "2 Cold Pyro Sparklers", "6-Hour Entertainment"],
                 "Saxophonist Soloist: INR 12,000; LED Dance Floor (16x16ft): INR 22,000", "7-day advance booking", 100, 1200, "6.0"),
        ],
    },
    {
        "category_slug": "music-dj",
        "email": "test.music.carnaticfusion@tagvb-demo.com",
        "owner_name": "Harishankar Iyer",
        "phone": "+919840160002",
        "business_name": "Madras Fusion & Rhythm",
        "description": "Classical-meets-contemporary live bands, nadaswaram ensembles, and reception DJs in Mylapore, Chennai. [TEST DATA]",
        "city": "Chennai",
        "state": "Tamil Nadu",
        "radius_km": 65,
        "years": 11,
        "verification": VendorVerificationStatus.APPROVED,
        "account_status": AccountStatus.ACTIVE,
        "docs": 2,
        "with_image": True,
        "palette": ((125, 65, 25), (225, 165, 85)),
        "avail_mode": "open_30d",
        "reviews": [
            (5, "Soulful reception music", "Their violin + acoustic guitar + tabla trio set an unforgettable dinner mood. [TEST DATA]"),
        ],
        "services": [
            {"title": "Live Acoustic & Fusion Ensemble", "desc": "Instrumental and vocal ensemble for weddings and galas. [TEST DATA]", "price": "26000.00", "unit": PricingUnit.PER_EVENT, "min": 30, "max": 700, "hours": "4.0"},
        ],
        "packages": [
            _pkg("Basic DJ", "Curated lounge & reception DJ for background and light dancing.", "14000.00",
                 ["1 DJ", "Console + Stand", "3.5-Hour Set"],
                 "Acoustic Solo Guitarist (2 hrs): INR 8,000", "48h advance notice", 20, 200, "3.5"),
            _pkg("DJ with Sound", "Reception DJ + acoustic PA + 1 wireless mic for announcements.", "26500.00",
                 ["1 DJ", "4-Speaker PA Rig", "2 Wireless Mics", "5-Hour Set"],
                 "Traditional Nadaswaram & Thavil Pair: INR 11,000", "Available across Chennai", 40, 500, "5.0"),
            _pkg("Premium Live Music", "5-piece Carnatic-Rock fusion band + DJ afterparty with full PA.", "62000.00",
                 ["5-Piece Fusion Band (Vocal, Violin, Flute, Guitar, Percussion)", "Afterparty DJ", "Full Band Audio Mix", "5-Hour Show"],
                 "Bilingual Emcee: INR 8,000; Extra Band Hour: INR 9,000", "5-day advance booking", 80, 1000, "5.0"),
        ],
    },
    {
        "category_slug": "music-dj",
        "email": "test.music.groovestation@tagvb-demo.com",
        "owner_name": "DJ Rohan Thomas",
        "phone": "+919840160003",
        "business_name": "GrooveStation Events & DJ",
        "description": "Budget-friendly birthday, college fest, and corporate mixer DJs in Adyar, Chennai. [TEST DATA]",
        "city": "Chennai",
        "state": "Tamil Nadu",
        "radius_km": 55,
        "years": 6,
        "verification": VendorVerificationStatus.APPROVED,
        "account_status": AccountStatus.ACTIVE,
        "docs": 2,
        "with_image": True,
        "palette": ((25, 95, 115), (90, 195, 210)),
        "avail_mode": "open_30d",
        "reviews": [
            (4, "Super responsive to song requests", "Kept kids and adults dancing at our 50th anniversary party. [TEST DATA]"),
        ],
        "services": [
            {"title": "Party DJ & Sound Combo", "desc": "All-in-one DJ + sound rig for mid-size parties. [TEST DATA]", "price": "19500.00", "unit": PricingUnit.PER_EVENT, "min": 25, "max": 450, "hours": "4.0"},
        ],
        "packages": [
            _pkg("Basic DJ", "DJ + controller for house parties or venues with in-house sound.", "11500.00",
                 ["1 DJ", "Controller & Laptop", "4-Hour Set"],
                 "Portable Speaker Pair: INR 5,500", "Weekends & weekdays", 15, 150, "4.0"),
            _pkg("DJ with Sound", "Complete DJ + dual 15-inch speakers + 1 sub + party lights.", "22000.00",
                 ["1 DJ", "2 Tops + 1 Subwoofer", "4 Party LED Lights", "4.5-Hour Set"],
                 "Karaoke Screen & Mic Kit: INR 4,000; Bubble Machine: INR 1,500", "48h advance notice", 40, 400, "4.5"),
            _pkg("Premium Live Music", "Live acoustic duo + DJ + full sound & truss light bar.", "46000.00",
                 ["Live Acoustic Duo (2 hrs)", "Pro DJ (3 hrs)", "4-Speaker + 2-Sub PA", "T-Bar Party Lights"],
                 "Emcee Host: INR 6,500", "4-day advance booking", 80, 650, "5.0"),
        ],
    },
    {
        "category_slug": "music-dj",
        "email": "test.music.echobeats@tagvb-demo.com",
        "owner_name": "Sathish Kumar",
        "phone": "+919840160004",
        "business_name": "EchoBeats DJ Crew",
        "description": "Unverified new DJ collective without docs or reviews yet (tests trust < 0.60 gate in GA). [TEST DATA]",
        "city": "Chennai",
        "state": "Tamil Nadu",
        "radius_km": 40,
        "years": 1,
        "verification": VendorVerificationStatus.APPROVED,
        "account_status": AccountStatus.ACTIVE,
        "docs": 0,
        "with_image": True,
        "palette": ((70, 70, 80), (130, 130, 145)),
        "avail_mode": "none",
        "reviews": [],
        "services": [
            {"title": "Budget Party DJ", "desc": "Entry-level DJ for small halls. [TEST DATA]", "price": "9500.00", "unit": PricingUnit.PER_EVENT, "min": 20, "max": 200, "hours": "4.0"},
        ],
        "packages": [
            _pkg("Basic DJ", "DJ console only.", "8500.00", ["1 DJ", "Controller"], "Extra Hour: INR 1,500", "Unverified schedule", 20, 150, "4.0"),
            _pkg("DJ with Sound", "DJ + 2 speakers.", "16000.00", ["1 DJ", "2 Speakers"], "Lights: INR 2,500", "Unverified schedule", 40, 250, "4.0"),
            _pkg("Premium Live Music", "DJ + percussionist.", "28000.00", ["1 DJ", "1 Percussionist", "PA"], "Fog: INR 1,500", "Unverified schedule", 60, 400, "5.0"),
        ],
    },
    {
        "category_slug": "music-dj",
        "email": "test.music.pulsewave@tagvb-demo.com",
        "owner_name": "Kiran Rao",
        "phone": "+919840160005",
        "business_name": "PulseWave Live & DJ",
        "description": "Pending verification music and DJ service in Velachery, Chennai. [TEST DATA]",
        "city": "Chennai",
        "state": "Tamil Nadu",
        "radius_km": 55,
        "years": 4,
        "verification": VendorVerificationStatus.PENDING,
        "account_status": AccountStatus.ACTIVE,
        "docs": 1,
        "with_image": True,
        "palette": ((85, 35, 105), (170, 95, 195)),
        "avail_mode": "open_30d",
        "reviews": [],
        "services": [
            {"title": "Wedding Sangeet DJ", "desc": "Sangeet DJ and sound setup. [TEST DATA]", "price": "20000.00", "unit": PricingUnit.PER_EVENT, "min": 40, "max": 500, "hours": "5.0"},
        ],
        "packages": [
            _pkg("Basic DJ", "DJ console.", "13000.00", ["1 DJ", "4-Hour Set"], "Mic: INR 1,000", "Pending verification", 30, 200, "4.0"),
            _pkg("DJ with Sound", "DJ + sound rig.", "24000.00", ["1 DJ", "4-Speaker PA"], "Lights: INR 3,500", "Pending verification", 60, 400, "5.0"),
            _pkg("Premium Live Music", "Live band + DJ.", "54000.00", ["3-Piece Band", "DJ", "PA"], "Dhol: INR 5,000", "Pending verification", 100, 700, "6.0"),
        ],
    },

    # ================= 7. TRANSPORTATION (5 vendors) =================
    {
        "category_slug": "transportation",
        "email": "test.trans.coromandelfleet@tagvb-demo.com",
        "owner_name": "Srinivasan R.",
        "phone": "+919840170001",
        "business_name": "Coromandel Royal Fleet",
        "description": "Chauffeur-driven luxury sedans, Tempo Travellers, and AC coaches for wedding guests in Guindy, Chennai. [TEST DATA]",
        "city": "Chennai",
        "state": "Tamil Nadu",
        "radius_km": 120,
        "years": 14,
        "verification": VendorVerificationStatus.APPROVED,
        "account_status": AccountStatus.ACTIVE,
        "docs": 2,
        "with_image": True,
        "palette": ((30, 50, 75), (95, 130, 175)),
        "avail_mode": "open_30d",
        "reviews": [
            (5, "Spotless fleet & polite chauffeurs", "All 4 Tempo Travellers arrived 20 minutes early at Chennai Airport. [TEST DATA]"),
            (5, "Smooth bridal car service", "Decorated Mercedes E-Class was immaculate. [TEST DATA]"),
        ],
        "services": [
            {"title": "Event Guest Shuttle Fleet", "desc": "Dedicated AC fleet for airport pickups and venue transfers. [TEST DATA]", "price": "16000.00", "unit": PricingUnit.PER_EVENT, "min": 10, "max": 1000, "hours": "10.0"},
        ],
        "packages": [
            _pkg("Sedan", "2 AC executive sedans (Dzire/City) with uniformed chauffeurs for 8 hours / 80 km.", "9000.00",
                 ["2 AC Executive Sedans", "Uniformed Chauffeurs", "8 Hours / 80 km Included", "Bottled Water & Tissues"],
                 "Extra Hour: INR 450/car; Airport Toll & Parking: At actuals", "24/7 dispatch across Chennai", 5, 150, "8.0"),
            _pkg("Tempo Traveller", "2 x 17-seater Pushback AC Tempo Travellers for family & guest transfers.", "21000.00",
                 ["2 x 17-Seater AC Tempo Travellers", "Luggage Carrier", "10 Hours / 100 km Included", "GPS Live Tracking"],
                 "Additional 17-Seater Traveller: INR 9,500; 26-Seater Mini Bus Upgrade: INR 4,500", "48h advance booking", 20, 450, "10.0"),
            _pkg("Luxury Fleet", "Bridal Mercedes/BMW sedan + 2 Innova Hycross + 2 AC Coaches for VIPs & guests.", "58000.00",
                 ["1 Mercedes E-Class / BMW 5-Series", "2 Toyota Innova Hycross", "2 x 35-Seater AC Luxury Coaches", "Dedicated Fleet Coordinator"],
                 "Floral Bridal Car Ribbon Decor: INR 3,500; Outstation Mahabalipuram Permit: INR 4,000", "5-day advance booking", 80, 1200, "12.0"),
        ],
    },
    {
        "category_slug": "transportation",
        "email": "test.trans.marina@tagvb-demo.com",
        "owner_name": "Mohammed Yusuf",
        "phone": "+919840170002",
        "business_name": "Marina Executive Travels",
        "description": "Reliable corporate & wedding guest shuttles, Innovas, and 20-seater coaches in Egmore, Chennai. [TEST DATA]",
        "city": "Chennai",
        "state": "Tamil Nadu",
        "radius_km": 100,
        "years": 10,
        "verification": VendorVerificationStatus.APPROVED,
        "account_status": AccountStatus.ACTIVE,
        "docs": 2,
        "with_image": True,
        "palette": ((40, 80, 95), (110, 175, 195)),
        "avail_mode": "open_30d",
        "reviews": [
            (4, "Punctual hotel-to-venue loops", "Ran 6 seamless shuttle loops between ITC Grand Chola and the mandapam. [TEST DATA]"),
        ],
        "services": [
            {"title": "Hotel-to-Venue Shuttle Service", "desc": "Continuous loop transfers for outstation guests. [TEST DATA]", "price": "14000.00", "unit": PricingUnit.PER_EVENT, "min": 15, "max": 800, "hours": "8.0"},
        ],
        "packages": [
            _pkg("Sedan", "2 Honda City / Ciaz AC sedans for VIP pickup & drop.", "10500.00",
                 ["2 Premium Sedans", "Uniformed Drivers", "8 Hours / 80 km"],
                 "Extra km: INR 22/km; Night Batta (after 11 PM): INR 600", "Available all days", 10, 200, "8.0"),
            _pkg("Tempo Traveller", "1 x 20-seater AC Tempo Traveller + 1 Innova Crysta for group transit.", "19500.00",
                 ["1 x 20-Seater AC Traveller", "1 Toyota Innova Crysta", "10 Hours / 100 km"],
                 "Extra Traveller: INR 9,000", "24h advance notice", 25, 500, "10.0"),
            _pkg("Luxury Fleet", "2 Audi/BMW sedans + 3 Innovas + 1 40-seater Volvo coach.", "64000.00",
                 ["2 Luxury Sedans", "3 Innova Crystas", "1 x 40-Seater AC Coach", "12 Hours / 120 km"],
                 "Airport Meet & Greet Host: INR 3,000", "5-day advance booking", 100, 1000, "12.0"),
        ],
    },
    {
        "category_slug": "transportation",
        "email": "test.trans.coastal@tagvb-demo.com",
        "owner_name": "Bala Murugan",
        "phone": "+919840170003",
        "business_name": "Coastal Transit & Shuttles",
        "description": "Budget-friendly sedans, Travellers, and mini-buses across Tambaram, Velachery, and OMR, Chennai. [TEST DATA]",
        "city": "Chennai",
        "state": "Tamil Nadu",
        "radius_km": 90,
        "years": 7,
        "verification": VendorVerificationStatus.APPROVED,
        "account_status": AccountStatus.ACTIVE,
        "docs": 2,
        "with_image": True,
        "palette": ((55, 95, 65), (130, 185, 140)),
        "avail_mode": "open_30d",
        "reviews": [
            (4, "Clean vehicles, fair pricing", "No hidden driver charges and very accommodating with schedule delays. [TEST DATA]"),
        ],
        "services": [
            {"title": "Guest Coach & Traveller Hire", "desc": "Clean AC Travellers and buses for wedding parties. [TEST DATA]", "price": "12000.00", "unit": PricingUnit.PER_EVENT, "min": 15, "max": 600, "hours": "8.0"},
        ],
        "packages": [
            _pkg("Sedan", "2 Swift Dzire / Etios AC sedans for family errands and pickups.", "7500.00",
                 ["2 AC Sedans", "8 Hours / 80 km", "Experienced City Drivers"],
                 "Extra Hour: INR 350/car", "Open all week", 10, 150, "8.0"),
            _pkg("Tempo Traveller", "2 x 14-seater AC Tempo Travellers for group shuttles.", "17500.00",
                 ["2 x 14-Seater AC Travellers", "8 Hours / 100 km", "Music System"],
                 "Upgrade to 26-Seater Mini Bus: INR 4,000", "48h advance notice", 25, 400, "8.0"),
            _pkg("Luxury Fleet", "1 Camry/Accord bridal car + 2 Innovas + 2 x 26-seater AC buses.", "46000.00",
                 ["1 Executive Bridal Sedan", "2 Toyota Innovas", "2 x 26-Seater AC Mini Buses", "12 Hours"],
                 "Vintage Car Option: INR 15,000", "4-day advance booking", 60, 800, "12.0"),
        ],
    },
    {
        "category_slug": "transportation",
        "email": "test.trans.pallava@tagvb-demo.com",
        "owner_name": "Dinesh Karthik",
        "phone": "+919840170004",
        "business_name": "Pallava Heritage Vintage & Fleet",
        "description": "Classic vintage bridal cars, luxury SUVs, and resort coaches serving ECR, Mahabalipuram & Chengalpattu. [TEST DATA]",
        "city": "Chengalpattu",
        "state": "Tamil Nadu",
        "radius_km": 100,
        "years": 9,
        "verification": VendorVerificationStatus.APPROVED,
        "account_status": AccountStatus.ACTIVE,
        "docs": 2,
        "with_image": True,
        "palette": ((110, 75, 45), (200, 160, 110)),
        "avail_mode": "open_30d",
        "reviews": [
            (5, "Showstopper vintage entry", "The restored 1960s convertible made our venue entrance iconic. [TEST DATA]"),
        ],
        "services": [
            {"title": "Bridal Luxury & Guest Fleet", "desc": "Signature bridal entry vehicles and guest coaches. [TEST DATA]", "price": "22000.00", "unit": PricingUnit.PER_EVENT, "min": 15, "max": 700, "hours": "8.0"},
        ],
        "packages": [
            _pkg("Sedan", "2 Skoda/VW AC sedans for bridal family & VIP guests.", "11500.00",
                 ["2 European Sedans", "8 Hours / 80 km", "Uniformed Chauffeurs"],
                 "Ribbon & Fresh Flower Car Trim: INR 2,500", "Includes ECR & Chengalpattu", 10, 200, "8.0"),
            _pkg("Tempo Traveller", "2 x 17-seater Luxury Maharaja-seat Tempo Travellers.", "23000.00",
                 ["2 x 17-Seater Luxury Travellers", "Recliner Seats", "10 Hours / 120 km"],
                 "Onboard Snack & Water Hampers: INR 2,500", "48h advance booking", 30, 450, "10.0"),
            _pkg("Luxury Fleet", "Vintage Convertible Bridal Car + 2 Luxury SUVs + 2 AC Coaches.", "72000.00",
                 ["1 Restored Vintage Bridal Car (4 hrs)", "2 Luxury SUVs", "2 x 35-Seater AC Coaches", "Coordinator"],
                 "Extra Vintage Display Hour: INR 4,500", "7-day advance booking", 80, 1000, "12.0"),
        ],
    },
    {
        "category_slug": "transportation",
        "email": "test.trans.metro@tagvb-demo.com",
        "owner_name": "Suresh P.",
        "phone": "+919840170005",
        "business_name": "MetroWheels Event Logistics",
        "description": "Rejected/deactivated test transportation vendor to verify exclusion from discovery and GA. [TEST DATA]",
        "city": "Chennai",
        "state": "Tamil Nadu",
        "radius_km": 50,
        "years": 3,
        "verification": VendorVerificationStatus.REJECTED,
        "account_status": AccountStatus.DEACTIVATED,
        "rejection_note": "Commercial permit insurance expired. [TEST DATA]",
        "docs": 1,
        "with_image": True,
        "palette": ((95, 50, 50), (160, 100, 100)),
        "avail_mode": "none",
        "reviews": [],
        "services": [
            {"title": "Event Shuttle", "desc": "Shuttle cabs. [TEST DATA]", "price": "9000.00", "unit": PricingUnit.PER_EVENT, "min": 10, "max": 200, "hours": "8.0"},
        ],
        "packages": [
            _pkg("Sedan", "2 sedans.", "8000.00", ["2 Sedans"], "Extra hr: INR 400", "Deactivated", 10, 150, "8.0"),
            _pkg("Tempo Traveller", "1 Traveller.", "14000.00", ["1 Traveller"], "Extra km: INR 25", "Deactivated", 20, 300, "8.0"),
            _pkg("Luxury Fleet", "Luxury car + bus.", "42000.00", ["1 Luxury Car", "1 Bus"], "Decor: INR 2,500", "Deactivated", 50, 600, "12.0"),
        ],
    },

    # ================= 8. VENUE (5 vendors) =================
    {
        "category_slug": "venue",
        "email": "test.venue.rajapalace@tagvb-demo.com",
        "owner_name": "Natarajan Chettiar",
        "phone": "+919840180001",
        "business_name": "Raja Palace Convention Centre",
        "description": "Grand pillarless AC banquet hall and lush courtyard in Adyar, Chennai with bridal suites and valet parking. [TEST DATA]",
        "city": "Chennai",
        "state": "Tamil Nadu",
        "radius_km": 20,
        "years": 15,
        "verification": VendorVerificationStatus.APPROVED,
        "account_status": AccountStatus.ACTIVE,
        "docs": 2,
        "with_image": True,
        "palette": ((135, 95, 35), (225, 185, 95)),
        "avail_mode": "open_30d",
        "reviews": [
            (5, "Regal pillarless hall", "Accommodated 550 guests comfortably with dedicated dining hall on the ground floor. [TEST DATA]"),
            (5, "Immaculate AC and backup power", "Zero hiccups during peak summer afternoon reception. [TEST DATA]"),
        ],
        "services": [
            {"title": "Full Banquet & Dining Venue Rental", "desc": "Main AC hall, dining hall, and 2 bridal rooms. [TEST DATA]", "price": "95000.00", "unit": PricingUnit.PER_EVENT, "min": 100, "max": 900, "hours": "12.0"},
        ],
        "packages": [
            _pkg("Small Function Hall", "Intimate first-floor AC mini hall for engagements, naming ceremonies & birthdays.", "42000.00",
                 ["2,500 sqft AC Mini Hall", "Seating for 150 Guests", "1 Green Room", "20-Car Parking"],
                 "Extra Hour: INR 5,000; Valet Attendants (3): INR 4,500", "Available for morning/evening slots", 30, 180, "6.0"),
            _pkg("Banquet Hall", "Spacious pillarless AC banquet hall with separate buffet dining wing.", "85000.00",
                 ["7,500 sqft Pillarless AC Hall", "Separate 300-Seater Dining Hall", "2 AC Bridal Suites", "60-Car Parking", "100% DG Backup"],
                 "Valet Parking Team (6): INR 7,500; Overnight Room Block (4 rooms): INR 16,000", "Open all days with 7-day lock", 100, 550, "10.0"),
            _pkg("Premium Event Venue", "Full convention complex including main hall, open-air lawn, and 6 guest rooms.", "145000.00",
                 ["12,000 sqft Grand Hall + Lawn", "500-Seater Dining Hall", "6 Luxury Guest Rooms", "120-Car Valet Parking", "Stage & Kitchen Access"],
                 "Extended 24-Hour Wedding Block: INR 45,000; Cold Storage Room: INR 5,000", "Requires 14-day advance deposit", 200, 1200, "14.0"),
        ],
    },
    {
        "category_slug": "venue",
        "email": "test.venue.baybreeze@tagvb-demo.com",
        "owner_name": "Sanjay Krishnan",
        "phone": "+919840180002",
        "business_name": "BayBreeze Lawn & Banquet ECR",
        "description": "Sea-breeze coastal lawn and glass-walled AC pavilion along ECR, Chennai for sunset weddings and corporate offsites. [TEST DATA]",
        "city": "Chennai",
        "state": "Tamil Nadu",
        "radius_km": 25,
        "years": 8,
        "verification": VendorVerificationStatus.APPROVED,
        "account_status": AccountStatus.ACTIVE,
        "docs": 2,
        "with_image": True,
        "palette": ((30, 105, 135), (120, 200, 225)),
        "avail_mode": "open_30d",
        "reviews": [
            (5, "Breathtaking sea breeze", "Glass pavilion + outdoor lawn combo gave our guests both AC comfort and coastal views. [TEST DATA]"),
        ],
        "services": [
            {"title": "Coastal Lawn & Glass Pavilion", "desc": "Combined indoor AC pavilion and sea-facing lawn. [TEST DATA]", "price": "78000.00", "unit": PricingUnit.PER_EVENT, "min": 60, "max": 700, "hours": "10.0"},
        ],
        "packages": [
            _pkg("Small Function Hall", "Indoor glass sunroom for intimate brunches, showers & offsites.", "38000.00",
                 ["2,200 sqft Glass AC Sunroom", "Seating up to 120", "Pantry Access", "25-Car Parking"],
                 "Outdoor Lawn Cocktail Extension (3 hrs): INR 15,000", "Open weekdays & weekends", 25, 140, "6.0"),
            _pkg("Banquet Hall", "Main glass-walled AC pavilion with landscaped courtyard.", "74000.00",
                 ["5,500 sqft Glass AC Pavilion", "Landscaped Cocktail Courtyard", "2 Bridal Changing Rooms", "50-Car Parking"],
                 "Waterproof Clear-Top Tent Cover: INR 25,000; Poolside Lounge: INR 12,000", "5-day advance booking", 80, 450, "10.0"),
            _pkg("Premium Event Venue", "Entire coastal estate: sea-view lawn, AC pavilion, and 5 sea-facing suites.", "132000.00",
                 ["15,000 sqft Sea-View Lawn + AC Pavilion", "5 Sea-Facing Suites", "Catering Prep Kitchen", "100-Car Valet"],
                 "Bonfire & Acoustic Lounge Setup: INR 8,500", "10-day advance booking", 150, 900, "14.0"),
        ],
    },
    {
        "category_slug": "venue",
        "email": "test.venue.urbanloft@tagvb-demo.com",
        "owner_name": "Meenakshi Sundaram",
        "phone": "+919840180003",
        "business_name": "UrbanLoft Boutique Venue",
        "description": "Modern boutique AC hall in Anna Nagar, Chennai tailored for 30–250 guest birthdays, conferences, and engagements. [TEST DATA]",
        "city": "Chennai",
        "state": "Tamil Nadu",
        "radius_km": 15,
        "years": 6,
        "verification": VendorVerificationStatus.APPROVED,
        "account_status": AccountStatus.ACTIVE,
        "docs": 2,
        "with_image": True,
        "palette": ((75, 85, 105), (165, 175, 195)),
        "avail_mode": "open_30d",
        "reviews": [
            (4, "Chic modern interiors", "Minimalist lighting and clean restrooms; perfect for our 120-guest engagement. [TEST DATA]"),
        ],
        "services": [
            {"title": "Boutique Hall Rental", "desc": "Contemporary AC hall with built-in projector and lounge seating. [TEST DATA]", "price": "32000.00", "unit": PricingUnit.PER_EVENT, "min": 20, "max": 260, "hours": "6.0"},
        ],
        "packages": [
            _pkg("Small Function Hall", "Cozy 1,600 sqft AC lounge for birthdays, baby showers & workshops.", "22000.00",
                 ["1,600 sqft AC Hall", "80 Theatre / 60 Banquet Seating", "Built-in Projector & Screen", "Wi-Fi & Green Room"],
                 "Extra Hour: INR 3,500; Coffee/Tea Dispenser Station: INR 2,500", "Available 7 days a week", 15, 90, "5.0"),
            _pkg("Banquet Hall", "Full-floor boutique banquet with buffet gallery and stage platform.", "44000.00",
                 ["3,800 sqft AC Hall", "220-Guest Seating", "Raised Stage Platform", "35-Car Parking", "Power Backup"],
                 "Valet Parking (3 attendants): INR 4,000; Late-Night Extension (till 12 AM): INR 6,000", "48h advance notice", 50, 260, "8.0"),
            _pkg("Premium Event Venue", "Full-day private takeover with rooftop terrace access and 2 suites.", "69000.00",
                 ["Main AC Hall + Rooftop Terrace", "2 VIP Suites", "Custom Mood Lighting", "Dedicated Venue Manager"],
                 "Rooftop Bar Counter Setup: INR 7,500", "5-day advance booking", 80, 320, "12.0"),
        ],
    },
    {
        "category_slug": "venue",
        "email": "test.venue.templetree@tagvb-demo.com",
        "owner_name": "Raghuram V.",
        "phone": "+919840180004",
        "business_name": "TempleTree Heritage Mandapam",
        "description": "Traditional mandapam currently blocked for renovation over next 60 days (tests unavailability exclusion in GA). [TEST DATA]",
        "city": "Chennai",
        "state": "Tamil Nadu",
        "radius_km": 15,
        "years": 12,
        "verification": VendorVerificationStatus.APPROVED,
        "account_status": AccountStatus.ACTIVE,
        "docs": 2,
        "with_image": True,
        "palette": ((125, 80, 50), (200, 150, 105)),
        "avail_mode": "blocked_30d",
        "reviews": [
            (4, "Classic mandapam architecture", "Great acoustics and spacious dining hall. [TEST DATA]"),
        ],
        "services": [
            {"title": "Heritage Mandapam Rental", "desc": "Traditional wedding hall. [TEST DATA]", "price": "65000.00", "unit": PricingUnit.PER_EVENT, "min": 80, "max": 600, "hours": "12.0"},
        ],
        "packages": [
            _pkg("Small Function Hall", "Mini courtyard hall.", "34000.00", ["2,000 sqft Hall", "1 Green Room"], "Valet: INR 3,500", "Blocked for seasonal maintenance", 30, 180, "6.0"),
            _pkg("Banquet Hall", "Main AC mandapam + dining.", "68000.00", ["6,000 sqft Mandapam", "Dining Hall"], "Extra Room: INR 3,000", "Blocked for seasonal maintenance", 100, 500, "10.0"),
            _pkg("Premium Event Venue", "24-hour full mandapam + rooms.", "110000.00", ["Full Mandapam", "6 Rooms", "Valet"], "Kitchen Gas: INR 4,000", "Blocked for seasonal maintenance", 150, 800, "24.0"),
        ],
    },
    {
        "category_slug": "venue",
        "email": "test.venue.crownplaza@tagvb-demo.com",
        "owner_name": "Praveen M.",
        "phone": "+919840180005",
        "business_name": "CrownPlaza Banquet Suites",
        "description": "Rejected/deactivated test venue account to verify exclusion from discovery and GA. [TEST DATA]",
        "city": "Chennai",
        "state": "Tamil Nadu",
        "radius_km": 20,
        "years": 3,
        "verification": VendorVerificationStatus.REJECTED,
        "account_status": AccountStatus.DEACTIVATED,
        "rejection_note": "Fire NOC renewal pending from municipal authority. [TEST DATA]",
        "docs": 1,
        "with_image": True,
        "palette": ((100, 45, 55), (170, 95, 110)),
        "avail_mode": "none",
        "reviews": [],
        "services": [
            {"title": "Banquet Suite Rental", "desc": "Indoor hall. [TEST DATA]", "price": "50000.00", "unit": PricingUnit.PER_EVENT, "min": 50, "max": 400, "hours": "8.0"},
        ],
        "packages": [
            _pkg("Small Function Hall", "Mini hall.", "28000.00", ["Mini Hall"], "Valet: INR 3,000", "Deactivated", 25, 150, "6.0"),
            _pkg("Banquet Hall", "Main hall.", "55000.00", ["Main Hall", "Dining"], "Rooms: INR 6,000", "Deactivated", 80, 400, "10.0"),
            _pkg("Premium Event Venue", "Full venue.", "92000.00", ["Full Venue", "4 Rooms"], "AV: INR 8,000", "Deactivated", 120, 600, "12.0"),
        ],
    },
]


def seed_additional_categories() -> dict[str, int]:
    settings = get_settings()
    session_local = get_session_factory()
    created_vendors = 0
    skipped_vendors = 0
    total_services = 0
    total_packages = 0
    total_reviews = 0

    with session_local() as db:
        ensure_default_categories(db)
        cats_by_slug = {
            c.slug: c for c in db.execute(select(VendorCategory)).scalars().all()
        }
        test_customer = _ensure_test_customer(db)
        today = date.today()

        for spec in ADDITIONAL_VENDOR_SPECS:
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
                        caption=f"Portfolio sample for {cat.name} [TEST DATA]",
                        storage_bucket=settings.SUPABASE_PORTFOLIO_BUCKET,
                        storage_path=img_path,
                        public_url=pub_url,
                        mime_type="image/png",
                        file_size_bytes=len(png_bytes),
                        is_cover=True,
                    )
                )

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
                        document_name=f"[TEST DATA] {d_name}",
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
                                "[TEST DATA] Open for event bookings"
                                if slot_status == AvailabilityStatus.AVAILABLE
                                else "[TEST DATA] Blocked / Unavailable"
                            ),
                        )
                    )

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
                        event_location=f"[TEST DATA] {spec['city']} Event Venue",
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
                            title=f"[TEST DATA] {r_title}",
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
    summary = seed_additional_categories()
    print("TAG-VB Additional 8-Category Vendor Seed Summary:", summary)
