# TAG-VB — API Documentation (Parts 1–3)

Base URL (local development): `http://localhost:8000`  
API Prefix: `/api/v1`  
Interactive Swagger UI: `http://localhost:8000/docs`

---

## 1. Authentication & Security Headers

Protected endpoints require an `Authorization` header with a JWT Bearer token:

```http
Authorization: Bearer <access_token>
```

Error responses use standard JSON payloads:
```json
{
  "detail": "Human-readable error description"
}
```

---

## 2. Implemented Endpoints (Parts 2–3)

### 2.1 Health Endpoints

| Method | Path | Auth | Description |
|---|---|---|---|
| `GET` | `/api/v1/health` | Public | Returns service liveness and database connectivity status |

#### `GET /api/v1/health`
Response `200 OK`:
```json
{
  "status": "ok",
  "service": "tag-vb-api",
  "database": "connected"
}
```

---

### 2.2 Authentication & Current User Endpoints (`/api/v1/auth`)

| Method | Path | Auth | Roles | Description |
|---|---|---|---|---|
| `POST` | `/api/v1/auth/register/customer` | Public | — | Register a Customer account + `customer_profiles` row |
| `POST` | `/api/v1/auth/register/vendor` | Public | — | Register a Vendor account + `vendor_profiles` row |
| `POST` | `/api/v1/auth/login` | Public | — | Authenticate email & password, return JWT access token |
| `GET` | `/api/v1/auth/me` | Bearer | Any active | Fetch authenticated user + role profile |
| `PATCH` | `/api/v1/auth/me` | Bearer | Any active | Update basic profile information for current user |

#### `POST /api/v1/auth/register/customer`
Request body:
```json
{
  "full_name": "Aarav Sharma",
  "email": "aarav@example.com",
  "phone": "+919876543210",
  "password": "StrongPassword123!",
  "city": "Coimbatore",
  "state": "Tamil Nadu",
  "country": "India"
}
```
Responses:
- `201 Created`: Returns `{ "access_token": "...", "token_type": "bearer", "user": { ... } }`
- `409 Conflict`: Email already registered
- `422 Unprocessable Entity`: Validation failure

#### `POST /api/v1/auth/register/vendor`
Request body:
```json
{
  "full_name": "Priya Nair",
  "email": "priya.events@example.com",
  "phone": "+919812345678",
  "password": "StrongPassword123!",
  "business_name": "Royal Spice Catering",
  "primary_category": "Catering",
  "business_description": "Full-service wedding and corporate catering.",
  "business_phone": "+919812345678",
  "business_email": "contact@royalspice.example.com",
  "city": "Coimbatore",
  "state": "Tamil Nadu",
  "country": "India",
  "years_experience": 6
}
```
Responses:
- `201 Created`: Returns `{ "access_token": "...", "token_type": "bearer", "user": { ... } }` (vendor profile has `verification_status: "pending"`)
- `409 Conflict`: Email already registered
- `422 Unprocessable Entity`: Validation failure

#### `POST /api/v1/auth/login`
Request body:
```json
{
  "email": "aarav@example.com",
  "password": "StrongPassword123!"
}
```
Responses:
- `200 OK`: `{ "access_token": "...", "token_type": "bearer", "user": { ... } }`
- `401 Unauthorized`: Invalid email or password
- `403 Forbidden`: Account is suspended or deactivated

#### `GET /api/v1/auth/me`
Responses:
- `200 OK`: Returns user metadata plus `customer_profile` or `vendor_profile` (when applicable)
- `401 Unauthorized`: Missing, expired, or invalid JWT

#### `PATCH /api/v1/auth/me`
Updates `full_name`, `phone`, and role-specific basic profile fields (`city`, `state`, `country`, `address`, or vendor `business_name`, `business_description`, `primary_category`, `business_phone`, `business_email`, `service_radius_km`, `years_experience`).
- `200 OK`: Updated user + profile object
- `401 Unauthorized` / `422 Unprocessable Entity`

---

### 2.3 Customer Endpoints (`/api/v1/customers`, Role: `customer`)

| Method | Path | Description |
|---|---|---|
| `GET` | `/api/v1/customers/dashboard` | Customer workspace summary & approved vendor/category counts |
| `GET` | `/api/v1/customers/profile` | Retrieve authenticated customer's own profile |
| `PATCH` | `/api/v1/customers/profile` | Update authenticated customer's own profile |
| `GET` | `/api/v1/customers/categories` | List active service categories with approved vendor counts |
| `GET` | `/api/v1/customers/vendors` | Paginated search & filtering across approved, active vendors (`search`, `category_id`, `category`, `location`, `min_price`, `max_price`, `min_rating`, `available_date`, `page`, `page_size`) |
| `GET` | `/api/v1/customers/vendors/{vendor_id}` | Full vendor profile, services, packages, portfolio, and upcoming availability (404 if unapproved/inactive) |

### 2.4 Vendor Endpoints (`/api/v1/vendors`, Role: `vendor`)

| Method | Path | Description |
|---|---|---|
| `GET` | `/api/v1/vendors/dashboard` | Vendor workspace summary & live catalog/availability/doc counts |
| `GET` | `/api/v1/vendors/profile` | Get vendor business profile |
| `POST` | `/api/v1/vendors/profile` | Create vendor business profile (409 if already exists) |
| `PATCH` / `PUT` | `/api/v1/vendors/profile` | Update vendor business profile |
| `GET` | `/api/v1/vendors/portfolio` | List portfolio images |
| `POST` | `/api/v1/vendors/portfolio` | Upload portfolio image (JPEG/PNG/WebP, multipart) |
| `PATCH` | `/api/v1/vendors/portfolio/{image_id}/cover` | Set primary cover image |
| `DELETE` | `/api/v1/vendors/portfolio/{image_id}` | Delete portfolio image & storage object |
| `GET` | `/api/v1/vendors/verification` | View verification status, admin notes & submitted documents |
| `POST` | `/api/v1/vendors/verification/documents` | Upload private verification document (PDF/JPEG/PNG) |
| `GET` | `/api/v1/vendors/verification/documents/{document_id}/download` | Authenticated download of own verification document |
| `GET` / `POST` | `/api/v1/vendors/services` | List / create services |
| `PATCH` / `PUT` / `DELETE` | `/api/v1/vendors/services/{service_id}` | Update / delete owned service |
| `GET` / `POST` | `/api/v1/vendors/packages` | List / create packages |
| `PATCH` / `PUT` / `DELETE` | `/api/v1/vendors/packages/{package_id}` | Update / delete owned package |
| `GET` / `POST` | `/api/v1/vendors/availability` | List / create availability slots (duplicate/overlap protected) |
| `PATCH` / `PUT` / `DELETE` | `/api/v1/vendors/availability/{slot_id}` | Update / delete owned availability slot |

### 2.5 Admin Endpoints (`/api/v1/admin`, Role: `admin`)

| Method | Path | Description |
|---|---|---|
| `GET` | `/api/v1/admin/dashboard` | Live platform statistics from database |
| `GET` / `PATCH` | `/api/v1/admin/profile` | View / update admin profile |
| `GET` | `/api/v1/admin/users` | List users with optional role filter |
| `GET` | `/api/v1/admin/customers` | Paginated customer search & status filtering |
| `GET` | `/api/v1/admin/customers/{customer_user_id}` | Inspect customer details (no password exposed) |
| `PATCH` | `/api/v1/admin/customers/{customer_user_id}/status` | Activate, suspend, or deactivate customer account |
| `GET` | `/api/v1/admin/vendors` | Paginated vendor search & verification/account filters |
| `GET` | `/api/v1/admin/vendors/{vendor_user_id}` | Inspect complete vendor profile, catalog & documents |
| `POST` | `/api/v1/admin/vendors/{vendor_user_id}/approve` | Approve vendor verification application |
| `POST` | `/api/v1/admin/vendors/{vendor_user_id}/reject` | Reject vendor application with required reason |
| `PATCH` | `/api/v1/admin/vendors/{vendor_user_id}/status` | Activate, suspend, or deactivate vendor account |
| `PATCH` | `/api/v1/admin/vendors/{vendor_user_id}/documents/{document_id}` | Approve/reject individual verification document |
| `GET` | `/api/v1/admin/vendors/{vendor_user_id}/documents/{document_id}/download` | Admin-only secure document download |

### 2.6 Shared Category & Signed Storage Endpoints

| Method | Path | Auth | Description |
|---|---|---|---|
| `GET` | `/api/v1/categories` | Bearer (Any active) | List active vendor categories with approved vendor counts |
| `GET` | `/api/v1/storage/local/{bucket}/{storage_path}` | HMAC Signature | Serves signed local dev objects when `STORAGE_BACKEND=local` |

### 2.7 Events & Genetic Algorithm Optimization (`/api/v1/events`, Role: `customer`)

| Method | Path | Description |
|---|---|---|
| `POST` | `/api/v1/events` | Create an event with required vendor categories |
| `GET` | `/api/v1/events` | List authenticated customer's events |
| `GET` | `/api/v1/events/{event_id}` | Get owned event details & requirements |
| `PATCH` / `PUT` | `/api/v1/events/{event_id}` | Update owned event & optional category list |
| `DELETE` | `/api/v1/events/{event_id}` | Delete non-archived owned event |
| `GET` / `PUT` | `/api/v1/events/{event_id}/requirements` | Get / replace required vendor categories |
| `POST` | `/api/v1/events/{event_id}/optimize` | Run TAG-VB GA optimizer (`population_size=50`, `generations=100`, `crossover_prob=0.8`, `mutation_prob=0.1`, `min_trust_threshold=0.60`) and persist ranked bundles |
| `GET` | `/api/v1/events/{event_id}/optimization-runs` | List persisted optimization runs & bundles for an owned event |
| `GET` | `/api/v1/events/{event_id}/optimization-runs/{run_id}` | Retrieve a single persisted optimization run |

### 2.8 Trust Score & Compatibility Engines (`/api/v1/intelligence`, `/api/v1/vendors/trust-score`, `/api/v1/admin/trust-scores`)

| Method | Path | Auth / Role | Description |
|---|---|---|---|
| `GET` | `/api/v1/intelligence/vendors/{vendor_id}/trust` | Admin (any), Vendor (own), Customer (approved) | Retrieve 6-factor trust score & audit breakdown |
| `POST` | `/api/v1/intelligence/vendors/{vendor_id}/trust/recalculate` | Admin | Recalculate & persist vendor trust score |
| `GET` | `/api/v1/vendors/trust-score` | Vendor | Read-only view of own trust score breakdown |
| `GET` | `/api/v1/admin/trust-scores` | Admin | Monitor trust scores & breakdowns across all vendors |
| `POST` | `/api/v1/admin/trust-scores/recalculate` | Admin | Recalculate & persist trust scores for all vendors |
| `GET` | `/api/v1/intelligence/compatibility/pair` | Bearer | Evaluate & persist pairwise compatibility between 2 vendors |
| `POST` | `/api/v1/intelligence/compatibility/bundle` | Bearer | Evaluate bundle compatibility, incompatible pairs & conflict flags |

### 2.9 Bookings (`/api/v1/bookings`)

| Method | Path | Role | Description |
|---|---|---|---|
| `POST` | `/api/v1/bookings/individual` | Customer | Create booking request for one service/package |
| `POST` | `/api/v1/bookings/bundle` | Customer | Create multi-vendor booking request from a valid GA bundle |
| `GET` | `/api/v1/bookings/my` | Customer | List customer booking history |
| `GET` | `/api/v1/bookings/my/{booking_id}` | Customer | Get owned booking details & per-vendor status summary |
| `POST` | `/api/v1/bookings/my/{booking_id}/cancel` | Customer | Cancel owned booking & release reserved vendor slots |
| `GET` | `/api/v1/bookings/vendor/requests` | Vendor | List incoming booking requests assigned to vendor |
| `POST` | `/api/v1/bookings/vendor/requests/{item_id}/accept` | Vendor | Revalidate availability & accept request (reserves slot) |
| `POST` | `/api/v1/bookings/vendor/requests/{item_id}/reject` | Vendor | Reject request |
| `POST` | `/api/v1/bookings/vendor/requests/{item_id}/complete` | Vendor | Mark accepted item completed (enables customer review) |
| `GET` | `/api/v1/bookings/admin/all` | Admin | View all platform bookings (optional `?status=`) |
| `GET` | `/api/v1/bookings/admin/{booking_id}` | Admin | Admin booking detail view |
| `POST` | `/api/v1/bookings/admin/{booking_id}/cancel` | Admin | Admin booking cancellation |
| `POST` | `/api/v1/bookings/admin/items/{item_id}/complete` | Admin | Admin completion override |

### 2.10 Reviews & Ratings (`/api/v1/reviews`)

| Method | Path | Role | Description |
|---|---|---|---|
| `POST` | `/api/v1/reviews` | Customer | Submit 1–5 star review for a completed booking item (duplicate prevented) |
| `GET` | `/api/v1/reviews/vendor/{vendor_id}` | Bearer | Vendor review summary & published reviews (Admin/owner see all) |
| `GET` | `/api/v1/reviews/admin/all` | Admin | List all reviews with moderation logs |
| `PATCH` | `/api/v1/reviews/admin/{review_id}/moderate` | Admin | Publish/flag/hide review with audit log & trust recalculation |

### 2.11 In-App Notifications (`/api/v1/notifications`)

| Method | Path | Auth | Description |
|---|---|---|---|
| `GET` | `/api/v1/notifications` | Bearer | List user notifications & unread count (`?unread_only=true`) |
| `PATCH` | `/api/v1/notifications/{notification_id}/read` | Bearer | Mark single notification as read |
| `POST` | `/api/v1/notifications/read-all` | Bearer | Mark all unread notifications as read |

---

## 3. Deferred Phase 2 Extensions (Not Implemented)

- Blockchain verification anchoring & smart-contract booking execution
- Multilingual AI chatbot
- Dedicated venue-manager role
