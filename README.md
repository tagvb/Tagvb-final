# TAG-VB — Trust-Aware Genetic Vendor Bundling

**TAG-VB** is an intelligent multi-vendor event-planning platform that recommends compatible, trust-aware vendor combinations using multidimensional trust scoring, pairwise compatibility analysis, and a Genetic Algorithm (GA).

This repository implements the complete **TAG-VB Phase 1 platform (Parts 1–12)**:
1. **Architecture & Schema Planning** (`docs/`)
2. **Project Setup & Database Foundation** (FastAPI + SQLAlchemy 2.0 + Alembic + Supabase PostgreSQL + React/Vite)
3. **Authentication & Role-Based Access Control (RBAC)** for **Customer**, **Vendor**, and **Admin**
4. **Customer Module** (Customer dashboard, profile management, approved vendor exploration, search/filters, vendor detail view)
5. **Vendor Module** (Vendor dashboard, business profile, Supabase Storage portfolio & verification documents, services & packages CRUD, availability calendar)
6. **Admin Module** (Live platform stats, customer management & activation, vendor verification review/approval/rejection, separate vendor account activation)
7. **Event Creation & Planning** (Events, required vendor categories, budget/guest validation, ownership enforcement)
8. **Trust Score & Compatibility Engines** (6-factor normalized trust scoring with 0.60 threshold, pairwise & bundle compatibility analysis, audit breakdowns)
9. **Genetic Algorithm Optimization** (Constrained multi-objective bundle optimizer implementing `F(B) = wT*T + wQ*Q + wC*C - wP*P - wR*R`, persisted runs, ranked comparison UI)
10. **Booking Management System** (Individual & bundle bookings, partial bundle acceptance handling, double-booking prevention, slot reservation & release, cancellations, completions)
11. **Reviews, Ratings & In-App Notifications** (Verified post-completion 1–5 star reviews, duplicate prevention, live trust-score recalculation, admin moderation audit logs, DB-backed notifications)
12. **Integration & End-to-End Verification** (Full automated backend E2E test suite + Vite production build)

> Phase 2 research enhancements (blockchain anchoring, smart contracts, multilingual chatbot, and venue-manager role) are intentionally deferred.

---

## Tech Stack

- **Frontend:** React 18, Vite, JavaScript, HTML5, CSS3, Axios, React Router v6 (Target: Vercel)
- **Backend:** Python 3.11+, FastAPI, SQLAlchemy 2.0, Pydantic v2, PyJWT, bcrypt, Alembic (Target: Render)
- **Database & Storage:** Supabase PostgreSQL (initial tables: `users`, `customer_profiles`, `vendor_profiles`) & Supabase Storage (future media/document uploads)

---

## Documentation

- [System Architecture](docs/architecture.md)
- [Database Schema & ER Plan](docs/database-schema.md)
- [API Documentation](docs/api-documentation.md)

---

## Project Structure

```text
.
├── .env.example
├── .gitignore
├── README.md
├── docs/
│   ├── api-documentation.md
│   ├── architecture.md
│   └── database-schema.md
├── backend/
│   ├── alembic/
│   ├── alembic.ini
│   ├── app/
│   │   ├── api/routes/
│   │   ├── core/
│   │   ├── db/
│   │   ├── models/
│   │   ├── schemas/
│   │   ├── scripts/
│   │   └── services/
│   ├── tests/
│   ├── requirements.txt
│   └── .env.example
└── frontend/
    ├── src/
    │   ├── api/
    │   ├── components/
    │   ├── context/
    │   ├── pages/
    │   ├── services/
    │   └── styles/
    ├── index.html
    ├── package.json
    ├── vercel.json
    ├── vite.config.js
    └── .env.example
```

---

## Local Setup & Execution Instructions

### Prerequisites
- Python 3.11+
- Node.js 20+ and npm 10+
- A Supabase project with PostgreSQL connection URI

---

### 1. Backend Setup (FastAPI + Alembic + Supabase PostgreSQL)

1. Navigate to `backend/` and create a virtual environment:
   ```powershell
   cd backend
   python -m venv .venv
   .\.venv\Scripts\Activate.ps1
   pip install -r requirements.txt
   ```
   *(On macOS/Linux: `source .venv/bin/activate`)*

2. Create `backend/.env` from `backend/.env.example` and fill in your **Supabase PostgreSQL** connection string and a strong `JWT_SECRET_KEY`:
   ```env
   DATABASE_URL=postgresql://postgres.<project-ref>:<your-db-password>@aws-0-<region>.pooler.supabase.com:6543/postgres?sslmode=require
   DB_SSL_REQUIRE=true
   JWT_SECRET_KEY=replace-with-a-random-secret-at-least-32-characters
   CORS_ORIGINS=http://localhost:5173,http://127.0.0.1:5173
   ADMIN_EMAIL=admin@tagvb.com
   ADMIN_PASSWORD=ChangeMeStrongAdminPass123!

   # Supabase Storage (create two buckets in Supabase Storage:
   #   1) tagvb-portfolio-images (Public bucket)
   #   2) tagvb-verification-docs (Private bucket)
   SUPABASE_URL=https://<your-project-ref>.supabase.co
   SUPABASE_SERVICE_ROLE_KEY=<your-supabase-service-role-key>
   SUPABASE_PORTFOLIO_BUCKET=tagvb-portfolio-images
   SUPABASE_DOCS_BUCKET=tagvb-verification-docs
   STORAGE_BACKEND=auto
   ```
   > `app/core/config.py` automatically normalizes `postgres://` and `postgresql://` URIs to `postgresql+psycopg://`.

3. Run Alembic migrations against Supabase PostgreSQL:
   ```powershell
   alembic upgrade head
   ```

4. Seed the initial Admin account securely:
   ```powershell
   python -m app.scripts.seed_admin
   ```
   *(Or pass `--email`, `--password`, `--full-name` explicitly.)*

5. Start the FastAPI development server:
   ```powershell
   uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
   ```
   - Health check: `http://localhost:8000/api/v1/health`
   - Swagger UI: `http://localhost:8000/docs`

---

### 2. Frontend Setup (React + Vite)

1. Open a new terminal in `frontend/`:
   ```powershell
   cd frontend
   npm install
   ```

2. Create `frontend/.env` from `frontend/.env.example`:
   ```env
   VITE_API_BASE_URL=http://localhost:8000/api/v1
   ```

3. Start the Vite development server:
   ```powershell
   npm run dev
   ```
   - Frontend URL: `http://localhost:5173`

---

## Running Automated Tests

Run the backend integration and RBAC test suite:
```powershell
cd backend
.\.venv\Scripts\pytest.exe -v
```
