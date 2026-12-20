# TAG-VB — System Architecture

## 1. Overview

**TAG-VB (Trust-Aware Genetic Vendor Bundling)** is an intelligent multi-vendor event-planning platform. Instead of forcing customers to search, vet, and book event service providers individually—which leads to mismatched styles, unverified providers, and scheduling conflicts—TAG-VB treats event planning as a **trust-aware, constrained combinatorial bundling problem**.

The platform supports three primary roles:
- **Customer:** Registers, explores verified vendors, defines event requirements, receives GA-optimized vendor bundles, manages bookings, and submits post-event reviews.
- **Vendor:** Registers with personal and business details, submits verification documents, manages services/packages and availability, responds to booking requests, and tracks trust scores and performance metrics.
- **Admin:** Approves/rejects vendor applications, manages customer and vendor accounts, monitors bookings and disputes, oversees trust scores, and views platform analytics.

---

## 2. Architectural Style & Deployment Topology

TAG-VB uses a **modular layered monolith** architecture so development remains fast, cohesive, and easy to deploy without microservice overhead.

```mermaid
flowchart LR
    User["Browser (Customer / Vendor / Admin)"] -->|HTTPS| Vercel["Frontend: React + Vite (Vercel)"]
    Vercel -->|REST JSON + Bearer JWT| Render["Backend: FastAPI + SQLAlchemy (Render)"]
    Render -->|TLS PostgreSQL + Pooler| SupabaseDB["Database: Supabase PostgreSQL"]
    Render -->|Future: Signed URLs / SDK| SupabaseStorage["Storage: Supabase Storage"]
```

### Technology Stack
| Layer | Technology | Purpose | Target Host |
|---|---|---|---|
| Frontend | React.js, Vite, JavaScript, HTML5, CSS3 | SPA UI, responsive layouts, forms | Vercel |
| Frontend Networking & Routing | Axios, React Router v6+ | Centralized API client, protected routes | Vercel |
| Backend Framework | Python 3.11+, FastAPI, Uvicorn | REST API, dependency injection, OpenAPI docs | Render |
| Validation & Auth | Pydantic v2, PyJWT, Passlib/bcrypt | Request/response schemas, JWT, password hashing | Render |
| ORM & Migrations | SQLAlchemy 2.0, Alembic | Relational modeling, versioned schema migrations | Render |
| Database & Object Storage | Supabase PostgreSQL, Supabase Storage | Relational persistence & future media/document storage | Supabase |

---

## 3. High-Level Modular Architecture

### 3.1 Backend Layered Structure (`backend/app/`)
```text
backend/
├── alembic/                  # Database migration scripts & Alembic environment
│   ├── versions/             # Versioned schema migrations
│   ├── env.py                # Reads DATABASE_URL from app settings
│   └── script.py.mako
├── app/
│   ├── __init__.py
│   ├── main.py               # FastAPI app factory, CORS, exception handlers, router registration
│   ├── core/
│   │   ├── config.py         # Pydantic BaseSettings environment configuration
│   │   ├── security.py       # Password hashing (bcrypt) and JWT encode/decode
│   │   └── dependencies.py   # Reusable auth & RBAC dependencies (get_current_user, require_roles)
│   ├── db/
│   │   ├── base.py           # Declarative Base & model imports for Alembic metadata
│   │   └── session.py        # SQLAlchemy engine, SessionLocal, get_db dependency
│   ├── models/               # SQLAlchemy ORM models
│   │   ├── enums.py          # UserRole, AccountStatus, VendorVerificationStatus
│   │   ├── user.py           # User model
│   │   ├── customer_profile.py
│   │   └── vendor_profile.py
│   ├── schemas/              # Pydantic v2 request/response DTOs
│   │   ├── auth.py
│   │   ├── user.py
│   │   ├── customer.py
│   │   └── vendor.py
│   ├── services/             # Business logic layer (keeps routes thin)
│   │   ├── auth_service.py
│   │   └── profile_service.py
│   ├── api/
│   │   ├── __init__.py
│   │   └── routes/
│   │       ├── health.py     # Health & DB connectivity checks
│   │       ├── auth.py       # Register, login, token validation, /me
│   │       ├── customers.py  # Customer-only protected endpoints
│   │       ├── vendors.py    # Vendor-only protected endpoints
│   │       └── admin.py      # Admin-only protected endpoints
│   └── scripts/
│       └── seed_admin.py     # Secure CLI script to seed initial Admin account from env/args
├── tests/                    # Automated pytest integration & RBAC tests
├── alembic.ini
├── requirements.txt
└── .env.example
```

### 3.2 Frontend Modular Structure (`frontend/src/`)
```text
frontend/
├── public/
├── src/
│   ├── api/
│   │   └── client.js         # Centralized Axios instance, JWT request interceptor, 401 handler
│   ├── components/
│   │   ├── layout/
│   │   │   ├── AppLayout.jsx # Header, navigation, role badge, logout control
│   │   │   └── Navbar.jsx
│   │   └── routing/
│   │       ├── ProtectedRoute.jsx   # Authenticated route guard + role enforcement
│   │       └── PublicOnlyRoute.jsx  # Redirects logged-in users to their role dashboard
│   ├── context/
│   │   └── AuthContext.jsx   # Global auth state, token persistence, user hydration, login/logout
│   ├── pages/
│   │   ├── HomePage.jsx
│   │   ├── LoginPage.jsx
│   │   ├── RegisterPage.jsx
│   │   ├── UnauthorizedPage.jsx
│   │   ├── customer/
│   │   │   └── CustomerDashboardPage.jsx
│   │   ├── vendor/
│   │   │   └── VendorDashboardPage.jsx
│   │   └── admin/
│   │       └── AdminDashboardPage.jsx
│   ├── services/
│   │   └── authService.js    # API calls for auth & profile management
│   ├── styles/
│   │   └── global.css        # Design tokens, typography, layout, form & card styles
│   ├── App.jsx               # Route definitions
│   └── main.jsx              # React root mount
├── index.html
├── package.json
├── vite.config.js
├── vercel.json               # SPA rewrite rule for React Router on Vercel
└── .env.example
```

---

## 4. User Roles and Permissions (RBAC)

Every authenticated user has a single primary `role` in the `users` table (`customer`, `vendor`, `admin`) and an `account_status` (`active`, `suspended`, `deactivated`).

| Capability | Customer | Vendor | Admin |
|---|---|---|---|
| Register account (self-service) | Yes | Yes | No (seeded / admin-provisioned) |
| Login / Logout / View & update own profile | Yes | Yes | Yes |
| Customer workspace (`/api/v1/customers/*`, `/customer/*`) | Yes | No (403) | No (403)* |
| Vendor workspace (`/api/v1/vendors/*`, `/vendor/*`) | No (403) | Yes | No (403)* |
| Admin workspace (`/api/v1/admin/*`, `/admin/*`) | No (403) | No (403) | Yes |

\* In Parts 1–3, role routes strictly enforce exact role isolation (`Customer` -> customer routes, `Vendor` -> vendor routes, `Admin` -> admin routes) as specified. Admin management endpoints for viewing/approving vendors and managing customers are exposed under `/api/v1/admin/*`.

### Account Status vs. Vendor Verification Status
- `users.account_status` (`active`, `suspended`, `deactivated`): Controls whether the user can authenticate and use the platform. Both newly registered Customers and Vendors start as `active` so Vendors can log in to check their verification status and upload verification documents (Requirement 1.2.1).
- `vendor_profiles.verification_status` (`pending`, `under_review`, `approved`, `rejected`): Controls marketplace trust/approval. Newly registered Vendors start as `pending` until an Admin reviews and approves them.

---

## 5. Authentication & Authorization Flow

```mermaid
sequenceDiagram
    actor U as User (Browser)
    participant FE as React App (AuthContext + Axios)
    participant API as FastAPI Auth Router
    participant DB as Supabase PostgreSQL

    U->>FE: Submit Login (email, password)
    FE->>API: POST /api/v1/auth/login
    API->>DB: Query User by normalized email
    DB-->>API: User record (password_hash, role, account_status)
    API->>API: Verify bcrypt hash & check account_status == active
    API->>API: Mint HS256 JWT (sub=user.id, role=user.role, exp)
    API-->>FE: 200 OK { access_token, token_type, user }
    FE->>FE: Store JWT + hydrate AuthContext + redirect by role
    U->>FE: Navigate to Role Dashboard
    FE->>API: GET /api/v1/{role}/dashboard (Authorization: Bearer <JWT>)
    API->>API: Validate JWT signature, exp, user existence, status & role
    API-->>FE: 200 OK (or 401/403 if unauthorized/wrong role)
```

### Security Controls
1. **Password Storage:** Passwords are hashed using `bcrypt` with per-password random salt before persistence. Plain-text passwords are never stored or returned.
2. **JWT Validation:** Tokens carry `sub` (user UUID), `role`, `iat`, `exp`, and `type: "access"`. Every protected endpoint validates signature, expiration, active DB user record, and role membership.
3. **Public Admin Registration Blocked:** `POST /api/v1/auth/register/*` only permits `customer` and `vendor` registration. The initial Admin is created securely via `python -m app.scripts.seed_admin` using environment/CLI credentials.
4. **CORS:** Configured explicitly via `CORS_ORIGINS` environment variable (no wildcard `*` with credentials).

---

## 6. Conceptual Alignment with TAG-VB Methodology (Future Phases)

From the TAG-VB Research Paper (`ICSCDS_200_Camera_Ready_Paper`) and Presentation (`ICSCDS0200_TAG-VB_Presentation`):
1. **Multidimensional Trust Engine (Part 6):** Computes normalized $[0,1]$ trust score from verification proof, historical performance, service quality, reputation, reliability, and past event outcomes. Filters out vendors below the `0.60` threshold.
2. **Compatibility Analysis Matrix (Part 6):** Computes pairwise vendor compatibility across service coordination, temporal overlap, and geographic proximity.
3. **Genetic Algorithm Bundle Optimizer (Part 7):**
   $$F(B) = w_T T(B) + w_Q Q(B) + w_C C(B) - w_P P(B) - w_R R(B)$$
   Baseline configuration: `population_size = 50`, `generations = 100`, `crossover_prob = 0.8`, `mutation_prob = 0.1`, `min_trust = 0.60`, with elitism.
4. **Real-Time Scheduling & Feasibility Validation (Part 8):** Verifies start/end slot overlaps and re-checks live availability prior to booking confirmation.

---

## 7. Documented Scope Decisions & Ambiguities

1. **Venue Manager Role:** The research paper mentions a "Venue Owner / Venue Manager" interface, whereas the Requirements PDF and development specification define three primary roles (`Customer`, `Vendor`, `Admin`) and explicitly defer venue-manager functionality. Initial RBAC implements `customer`, `vendor`, and `admin` only.
2. **Blockchain & Multilingual Chatbot:** Deferred beyond initial development scope. Database tables are designed cleanly so future `blockchain_tx_hash` / `blockchain_audit_logs` columns or tables can be added via Alembic without breaking core tables.
3. **Storage:** Supabase Storage replaces Firebase/Cloudinary mentioned as options in the Requirements PDF, per the finalized project stack.

---

## 8. Development Roadmap

| Stage | Scope | Status |
|---|---|---|
| **Part 1** | Project Analysis & Architecture Planning | Completed |
| **Part 2** | Project Setup (FastAPI + React/Vite) & Initial Database (`users`, `customer_profiles`, `vendor_profiles`, Alembic) | Implemented in this phase |
| **Part 3** | Authentication & RBAC (Register, Login, JWT, Profile, Protected Routes, Admin Seed) | Implemented in this phase |
| **Part 4** | Vendor Categories, Services/Packages, Availability Calendar, Verification Document Uploads (Supabase Storage) | Planned |
| **Part 5** | Customer Vendor Discovery, Search/Filtering & Event Creation (`events`, `event_requirements`) | Planned |
| **Part 6** | Reviews, Ratings, Trust Metrics Engine & Pairwise Compatibility Matrix | Planned |
| **Part 7** | Genetic Algorithm Bundle Optimization Engine & Bundle Comparison UI | Planned |
| **Part 8** | Individual & Bundle Booking Workflow, Double-Booking Prevention & Notifications | Planned |
| **Part 9** | Admin Moderation, Trust Oversight, Platform Reports & Analytics | Planned |
| **Part 10** | Optional Future Extensions: Blockchain Verification Anchoring, Smart Contracts, AI Chatbot | Deferred |
