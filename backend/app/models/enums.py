from enum import Enum


class UserRole(str, Enum):
    CUSTOMER = "customer"
    VENDOR = "vendor"
    ADMIN = "admin"


class AccountStatus(str, Enum):
    ACTIVE = "active"
    SUSPENDED = "suspended"
    DEACTIVATED = "deactivated"


class VendorVerificationStatus(str, Enum):
    PENDING = "pending"
    UNDER_REVIEW = "under_review"
    APPROVED = "approved"
    REJECTED = "rejected"


class PricingUnit(str, Enum):
    PER_EVENT = "per_event"
    PER_GUEST = "per_guest"
    PER_HOUR = "per_hour"
    CUSTOM = "custom"


class AvailabilityStatus(str, Enum):
    AVAILABLE = "available"
    UNAVAILABLE = "unavailable"
    BOOKED = "booked"


class VerificationDocumentType(str, Enum):
    BUSINESS_LICENSE = "business_license"
    TAX_ID = "tax_id"
    IDENTITY_PROOF = "identity_proof"
    INSURANCE = "insurance"
    OTHER = "other"


class DocumentReviewStatus(str, Enum):
    PENDING = "pending"
    APPROVED = "approved"
    REJECTED = "rejected"


class EventStatus(str, Enum):
    DRAFT = "draft"
    PLANNING = "planning"
    OPTIMIZED = "optimized"
    ARCHIVED = "archived"


class OptimizationStatus(str, Enum):
    COMPLETED = "completed"
    NO_FEASIBLE_BUNDLE = "no_feasible_bundle"
    FAILED = "failed"


class BookingType(str, Enum):
    INDIVIDUAL = "individual"
    BUNDLE = "bundle"


class BookingStatus(str, Enum):
    PENDING = "pending"
    PARTIALLY_ACCEPTED = "partially_accepted"
    CONFIRMED = "confirmed"
    REJECTED = "rejected"
    COMPLETED = "completed"
    CANCELLED = "cancelled"


class BookingItemStatus(str, Enum):
    PENDING = "pending"
    ACCEPTED = "accepted"
    REJECTED = "rejected"
    COMPLETED = "completed"
    CANCELLED = "cancelled"


class ReviewModerationStatus(str, Enum):
    PUBLISHED = "published"
    FLAGGED = "flagged"
    HIDDEN = "hidden"


class NotificationType(str, Enum):
    REGISTRATION = "registration"
    VERIFICATION = "verification"
    BOOKING = "booking"
    REVIEW = "review"
    SYSTEM = "system"
