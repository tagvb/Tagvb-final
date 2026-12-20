# TAG-VB — Database Schema & Entity-Relationship Plan

## 1. Overview

The TAG-VB database is hosted on **Supabase PostgreSQL** and managed through **SQLAlchemy 2.0** and **Alembic** migrations.

- **Implemented in Parts 2–12 (Complete Phase 1 Schema):**
  1. `users`
  2. `customer_profiles`
  3. `vendor_profiles` (with `category_id` FK)
  4. `vendor_categories` (seeded with 10 standard event categories)
  5. `vendor_services`
  6. `vendor_packages`
  7. `vendor_portfolio_images`
  8. `vendor_verification_documents`
  9. `vendor_availability`
  10. `events`
  11. `event_requirements`
  12. `trust_metrics`
  13. `vendor_compatibility`
  14. `optimization_runs`, `optimization_bundles`, `optimization_bundle_items`
  15. `bookings`, `booking_items`
  16. `reviews`, `review_moderation_logs`
  17. `notifications`
- **Phase 2 Extensions (Not Implemented):**
  - Blockchain audit logs / smart-contract hashes, chatbot conversation store, venue-manager role extensions

---

## 2. Complete Platform Entity-Relationship Diagram

```mermaid
erDiagram
    users ||--o| customer_profiles : "has customer profile"
    users ||--o| vendor_profiles : "has vendor profile"
    users ||--o{ notifications : "receives"

    vendor_categories ||--o{ vendor_services : "categorizes"
    vendor_profiles ||--o{ vendor_services : "offers"
    vendor_profiles ||--o{ vendor_availability : "declares"
    vendor_profiles ||--o| trust_metrics : "measured by"
    vendor_profiles ||--o{ reviews : "receives"

    customer_profiles ||--o{ events : "creates"
    events ||--o{ event_requirements : "requires categories"
    vendor_categories ||--o{ event_requirements : "requested in"

    events ||--o{ optimization_runs : "triggers GA"
    optimization_runs ||--o{ optimization_bundles : "produces"
    optimization_bundles ||--o{ optimization_bundle_items : "contains"
    vendor_profiles ||--o{ optimization_bundle_items : "selected in"
    vendor_services ||--o{ optimization_bundle_items : "bundled service"

    vendor_profiles ||--o{ vendor_compatibility : "vendor A"
    vendor_profiles ||--o{ vendor_compatibility : "vendor B"

    customer_profiles ||--o{ bookings : "places"
    events ||--o{ bookings : "booked for"
    optimization_bundles ||--o| bookings : "optional source bundle"
    bookings ||--o{ booking_items : "includes"
    vendor_profiles ||--o{ booking_items : "fulfilled by"
    vendor_services ||--o{ booking_items : "booked service"
    booking_items ||--o| reviews : "eligible for review"
```

---

## 3. Initial Tables Implemented in Part 2

### 3.1 `users`
Stores authentication credentials, role identity, and account status for Customers, Vendors, and Admins.

| Column | Type | Constraints | Description |
|---|---|---|---|
| `id` | `UUID` | `PK`, default `uuid4` | Unique user identifier |
| `email` | `VARCHAR(255)` | `UNIQUE`, `NOT NULL`, `INDEX` | Lowercased email address |
| `password_hash` | `VARCHAR(255)` | `NOT NULL` | Salted bcrypt password hash |
| `full_name` | `VARCHAR(150)` | `NOT NULL` | User display/legal name |
| `phone` | `VARCHAR(30)` | `NULL` | Contact phone number |
| `role` | `ENUM(user_role)` | `NOT NULL`, `INDEX` | `customer` \| `vendor` \| `admin` |
| `account_status` | `ENUM(account_status)` | `NOT NULL`, default `'active'` | `active` \| `suspended` \| `deactivated` |
| `last_login_at` | `TIMESTAMPTZ` | `NULL` | Timestamp of most recent login |
| `created_at` | `TIMESTAMPTZ` | `NOT NULL`, default `now()` | Record creation time |
| `updated_at` | `TIMESTAMPTZ` | `NOT NULL`, default `now()` | Record last update time |

---

### 3.2 `customer_profiles`
Extends `users` (`role = 'customer'`) with customer contact location and future planning preferences.

| Column | Type | Constraints | Description |
|---|---|---|---|
| `id` | `UUID` | `PK`, default `uuid4` | Customer profile identifier |
| `user_id` | `UUID` | `FK -> users.id (ON DELETE CASCADE)`, `UNIQUE`, `NOT NULL` | Owning user |
| `city` | `VARCHAR(100)` | `NULL` | Preferred city |
| `state` | `VARCHAR(100)` | `NULL` | State / region |
| `country` | `VARCHAR(100)` | `NULL` | Country |
| `address` | `TEXT` | `NULL` | Street address |
| `preferred_budget_min` | `NUMERIC(12, 2)` | `NULL` | Optional minimum event budget preference |
| `preferred_budget_max` | `NUMERIC(12, 2)` | `NULL` | Optional maximum event budget preference |
| `preferences_notes` | `TEXT` | `NULL` | General event preferences |
| `created_at` | `TIMESTAMPTZ` | `NOT NULL`, default `now()` | Creation timestamp |
| `updated_at` | `TIMESTAMPTZ` | `NOT NULL`, default `now()` | Update timestamp |

---

### 3.3 `vendor_profiles`
Extends `users` (`role = 'vendor'`) with business metadata, verification workflow state, and baseline trust/rating fields ready for future scoring modules.

| Column | Type | Constraints | Description |
|---|---|---|---|
| `id` | `UUID` | `PK`, default `uuid4` | Vendor profile identifier |
| `user_id` | `UUID` | `FK -> users.id (ON DELETE CASCADE)`, `UNIQUE`, `NOT NULL` | Owning user |
| `business_name` | `VARCHAR(200)` | `NOT NULL`, `INDEX` | Public business name |
| `business_description` | `TEXT` | `NULL` | Summary of services & experience |
| `primary_category` | `VARCHAR(100)` | `NULL`, `INDEX` | Initial service category label (e.g., Catering, Photography) |
| `business_email` | `VARCHAR(255)` | `NULL` | Public business contact email |
| `business_phone` | `VARCHAR(30)` | `NULL` | Public business phone |
| `address` | `TEXT` | `NULL` | Business address |
| `city` | `VARCHAR(100)` | `NULL`, `INDEX` | Primary operating city |
| `state` | `VARCHAR(100)` | `NULL` | Operating state |
| `country` | `VARCHAR(100)` | `NULL` | Operating country |
| `service_radius_km` | `INTEGER` | `NULL` | Maximum travel/service radius |
| `years_experience` | `INTEGER` | `NULL` | Years in operation |
| `verification_status` | `ENUM(vendor_verification_status)` | `NOT NULL`, default `'pending'`, `INDEX` | `pending` \| `under_review` \| `approved` \| `rejected` |
| `verification_notes` | `TEXT` | `NULL` | Admin review feedback/notes |
| `trust_score` | `NUMERIC(4, 3)` | `NOT NULL`, default `0.500` | Normalized `[0.000, 1.000]` trust score |
| `average_rating` | `NUMERIC(3, 2)` | `NOT NULL`, default `0.00` | Aggregate customer rating `[0.00, 5.00]` |
| `total_reviews` | `INTEGER` | `NOT NULL`, default `0` | Count of approved reviews |
| `is_accepting_bookings` | `BOOLEAN` | `NOT NULL`, default `TRUE` | Availability toggle |
| `created_at` | `TIMESTAMPTZ` | `NOT NULL`, default `now()` | Creation timestamp |
| `updated_at` | `TIMESTAMPTZ` | `NOT NULL`, default `now()` | Update timestamp |

---

## 4. Tables Added in Parts 4–6 (`0002_vendor_catalog_and_ops`)

- **`vendor_categories`**: `id` (`UUID` PK), `name` (`UNIQUE`), `slug` (`UNIQUE`), `description`, `is_active`, timestamps. Pre-seeded with 10 event categories.
- **`vendor_profiles` (extension)**: `category_id` (`UUID` FK -> `vendor_categories.id`, `ON DELETE SET NULL`).
- **`vendor_services`**: `id`, `vendor_id -> vendor_profiles.id (CASCADE)`, `category_id -> vendor_categories.id (RESTRICT)`, `title`, `description`, `price` (`NUMERIC(12,2)`), `pricing_unit` (`per_event | per_guest | per_hour | custom`), `min_capacity`, `max_capacity`, `duration_hours`, `is_active`, timestamps.
- **`vendor_packages`**: `id`, `vendor_id -> vendor_profiles.id (CASCADE)`, `category_id -> vendor_categories.id (RESTRICT)`, `title`, `description`, `price` (`NUMERIC(12,2)`), `included_items` (`JSON`), `min_guests`, `max_guests`, `duration_hours`, `is_active`, timestamps.
- **`vendor_portfolio_images`**: `id`, `vendor_id -> vendor_profiles.id (CASCADE)`, `title`, `caption`, `storage_bucket`, `storage_path` (`UNIQUE`), `public_url`, `mime_type`, `file_size_bytes`, `is_cover`, timestamps.
- **`vendor_verification_documents`**: `id`, `vendor_id -> vendor_profiles.id (CASCADE)`, `document_type` (`business_license | tax_id | identity_proof | insurance | other`), `document_name`, `storage_bucket`, `storage_path` (`UNIQUE`), `mime_type`, `file_size_bytes`, `review_status` (`pending | approved | rejected`), `reviewer_notes`, `reviewed_by -> users.id (SET NULL)`, `reviewed_at`, timestamps.
- **`vendor_availability`**: `id`, `vendor_id -> vendor_profiles.id (CASCADE)`, `available_date` (`DATE`), `start_time` (`TIME`), `end_time` (`TIME`), `status` (`available | unavailable | booked`), `notes`, `UNIQUE(vendor_id, available_date, start_time, end_time)`, timestamps.

---

## 5. Planned Schema Design for Future Modules (Parts 7–9+)

These tables are **not created yet** in Part 2, and the initial 3 tables are structured so future Alembic migrations add them via clean foreign-key relationships without altering existing keys:

1. **`vendor_categories`**: `id`, `name` (unique, e.g., Catering, Photography, Decoration, Venue, Music/DJ, Security, Transport), `slug`, `description`, `is_active`.
2. **`vendor_services`**: `id`, `vendor_id -> vendor_profiles.id`, `category_id -> vendor_categories.id`, `title`, `description`, `base_price`, `pricing_unit` (per_event / per_guest / per_hour), `min_capacity`, `max_capacity`, `duration_hours`, `image_url`, `is_active`.
3. **`vendor_documents`**: `id`, `vendor_id -> vendor_profiles.id`, `document_type`, `storage_path` (Supabase Storage), `verification_status`, `uploaded_at`, `reviewed_by -> users.id`.
4. **`vendor_availability`**: `id`, `vendor_id -> vendor_profiles.id`, `event_date`, `start_time`, `end_time`, `status` (`available` | `blocked` | `booked`), `UNIQUE(vendor_id, event_date, start_time, end_time)`.
5. **`events`**: `id`, `customer_id -> customer_profiles.id`, `event_name`, `event_date`, `start_time`, `end_time`, `location`, `city`, `guest_count`, `total_budget`, `status`.
6. **`event_requirements`**: `id`, `event_id -> events.id`, `category_id -> vendor_categories.id`, `allocated_budget`, `priority_weight`, `notes`.
7. **`trust_metrics`**: `id`, `vendor_id -> vendor_profiles.id`, `verification_score`, `historical_performance_score`, `service_quality_score`, `reputation_score`, `reliability_score`, `past_outcome_score`, `composite_trust_score`, `computed_at`.
8. **`reviews`**: `id`, `booking_item_id -> booking_items.id (UNIQUE)`, `customer_id -> customer_profiles.id`, `vendor_id -> vendor_profiles.id`, `rating` (1–5), `comment`, `is_flagged`, `created_at`.
9. **`vendor_compatibility`**: `id`, `vendor_a_id -> vendor_profiles.id`, `vendor_b_id -> vendor_profiles.id`, `service_coordination_score`, `temporal_fit_score`, `geographic_fit_score`, `overall_compatibility_score`, `CHECK (vendor_a_id < vendor_b_id)`.
10. **`optimization_runs`**: `id`, `event_id -> events.id`, `population_size`, `generations`, `crossover_prob`, `mutation_prob`, `min_trust_threshold`, `weights_json`, `status`, `created_at`.
11. **`optimization_bundles`**: `id`, `run_id -> optimization_runs.id`, `rank`, `fitness_score`, `bundle_trust_score`, `bundle_quality_score`, `bundle_compatibility_score`, `total_cost`, `risk_score`, `remaining_budget`.
12. **`optimization_bundle_items`**: `id`, `bundle_id -> optimization_bundles.id`, `vendor_id -> vendor_profiles.id`, `service_id -> vendor_services.id`, `category_id -> vendor_categories.id`, `quoted_price`.
13. **`bookings`**: `id`, `customer_id -> customer_profiles.id`, `event_id -> events.id`, `bundle_id -> optimization_bundles.id (NULL)`, `booking_type` (`individual` | `bundle`), `total_amount`, `status` (`pending` | `confirmed` | `completed` | `cancelled`), `created_at`.
14. **`booking_items`**: `id`, `booking_id -> bookings.id`, `vendor_id -> vendor_profiles.id`, `service_id -> vendor_services.id`, `agreed_price`, `service_date`, `start_time`, `end_time`, `item_status` (`pending` | `accepted` | `rejected` | `completed` | `cancelled`).
15. **`notifications`**: `id`, `user_id -> users.id`, `title`, `message`, `notification_type`, `is_read`, `related_entity_type`, `related_entity_id`, `created_at`.
