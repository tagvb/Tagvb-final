# TAG-VB — Trust-Aware Genetic Vendor Bundling

**TAG-VB** is an intelligent multi-vendor event-planning platform that recommends compatible, trust-aware vendor combinations using multidimensional trust scoring, pairwise compatibility analysis, a Genetic Algorithm (GA), and a dedicated tamper-evident blockchain audit ledger.

## Core Capabilities

1. **Authentication & RBAC** — JWT-based authentication with strict role separation for **Customer**, **Vendor**, and **Admin**, plus password visibility toggles and Indian city-to-state autocomplete during registration.
2. **Customer Workspace** — Dashboard, profile management, vendor discovery with category counts & filters, individual bookings, unified **My Events & Bookings** tabbed workspace, and side-by-side optimized bundle comparison.
3. **Vendor Workspace** — Business profile, Supabase Storage portfolio & verification documents, services & packages CRUD, **direct-click monthly availability calendar** (add/edit/delete slots directly on any date), and **High-Priority `BUNDLE` / Package** booking requests with full multi-vendor bundle visibility.
4. **Admin Workspace** — Platform analytics, customer/vendor management & activation, document verification review, trust-score monitoring, review moderation with audit logs, and **Audit Ledger** verification (`/admin/blockchain`).
5. **Trust Score & Compatibility Engines** — 6-factor normalized trust scoring with a strict `0.60` eligibility gate, plus pairwise & bundle compatibility scoring.
6. **Genetic Algorithm Optimization (Baseline & Fast Optimized Modes)** — Constrained multi-objective optimizer implementing:
   `F(B) = w_T*T(B) + w_Q*Q(B) + w_C*C(B) - w_P*P(B) - w_R*R(B)`
   - Preserves research baseline parameters (`population=50`, `generations=100`, `crossover=0.8`, `mutation=0.1`, `min_trust=0.60`).
   - **Fast Optimized GA** adds per-run fitness memoization (`_chromosome_key`), preloaded trust & category pre-filtering, optional convergence-based early stopping (`min_gen=30`, `patience=20`), and performance instrumentation, exposed alongside **Baseline GA** in the Event Detail UI.
7. **Dedicated Second-Supabase Blockchain Audit Ledger** — Centralized, append-only SHA-256 hash-chain ledger stored in a **separate Supabase project** (`public.blocks`) with:
   - Canonical JSON + UTC timestamp SHA-256 hashing and Genesis auto-initialization (`block_index = 0`).
   - Configurable lightweight Proof-of-Work (`LEDGER_POW_DIFFICULTY=00`, configurable to `000`) with bounded nonce attempts.
   - Optimistic concurrency retries, `optimization_run_id` idempotency, and PostgreSQL `BEFORE UPDATE OR DELETE` immutability triggers ([ledger_supabase_schema.sql](backend/sql/ledger_supabase_schema.sql)).
   - Dual hash persistence: recorded in `public.blocks` (second Supabase) and mirrored on `optimization_runs` (`blockchain_hash`, `blockchain_block_index`, `blockchain_status`) in the primary DB.
   - Admin verification endpoint (`GET /api/v1/verify-chain`) and paginated inspector (`GET /api/v1/blockchain/blocks`).
8. **Multilingual Booking Help Chatbot & Themes** — Floating rule-based booking assistant supporting **8 Indian languages** (English, Hindi, Tamil, Telugu, Kannada, Malayalam, Bengali, Marathi) and **Warm Ivory & Bronze** (Light) / **Charcoal Bronze** (Dark) themes.

---

## Tech Stack

- **Frontend:** React 18, Vite, JavaScript, CSS3, Axios, React Router v6 (Target: Vercel)
- **Backend:** Python 3.11+, FastAPI, SQLAlchemy 2.0, Pydantic v2, PyJWT, bcrypt, Alembic, `httpx` (Target: Render)
- **Primary Database & Storage:** Supabase PostgreSQL + Supabase Storage
- **Audit Ledger Database:** Separate Supabase PostgreSQL project accessed via PostgREST (`LEDGER_SUPABASE_URL`)

---

## Documentation

- [System Architecture](docs/architecture.md)
- [Database Schema & ER Plan](docs/database-schema.md)
- [API Documentation](docs/api-documentation.md)
- [Second-Supabase Ledger SQL](backend/sql/ledger_supabase_schema.sql)

---

## Project Structure

```text
.
├── .env.example
├── .gitignore
├── README.md
├── start-local.ps1 / start-local.bat
├── stop-local.ps1 / stop-local.bat
├── docs/
│   ├── api-documentation.md
│   ├── architecture.md
│   └── database-schema.md
├── backend/
│   ├── alembic/
│   ├── alembic.ini
│   ├── sql/
│   │   └── ledger_supabase_schema.sql
│   ├── app/
│   │   ├── api/routes/          # Includes blockchain.py (/verify-chain, /blockchain/blocks)
│   │   ├── core/                # config.py, security.py, dependencies.py
│   │   ├── db/
│   │   ├── models/
│   │   ├── schemas/
│   │   ├── scripts/
│   │   └── services/            # Includes ga_optimizer.py, blockchain_service.py, ledger_db.py
│   ├── tests/
│   ├── requirements.txt
│   └── .env.example
└── frontend/
    ├── src/
    │   ├── api/
    │   ├── components/          # Includes BookingHelpChatbot.jsx, Navbar.jsx, Icons.jsx
    │   ├── context/             # AuthContext.jsx, ThemeContext.jsx, ToastContext.jsx
    │   ├── data/                # indianCities.js
    │   ├── pages/               # Customer, Vendor, Admin (including AdminBlockchainPage.jsx)
    │   ├── services/            # Includes blockchainService.js
    │   └── styles/global.css
    ├── index.html
    ├── package.json
    ├── vercel.json
    ├── vite.config.js
    └── .env.example
```

---

## Local Setup & Quick Start

### Prerequisites
- Python 3.11+
- Node.js 20+ and npm 10+
- Primary Supabase project (PostgreSQL URI + Storage buckets)
- Second Supabase project for the GA Audit Ledger (`public.blocks`)

### 1. Configure Backend (`backend/.env`)

```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

Create `backend/.env` with your primary Supabase and second-Supabase ledger credentials:

```env
DATABASE_URL=postgresql://postgres.<project-ref>:<your-db-password>@aws-0-<region>.pooler.supabase.com:6543/postgres?sslmode=require
DB_SSL_REQUIRE=true
JWT_SECRET_KEY=replace-with-a-random-secret-at-least-32-characters
CORS_ORIGINS=http://localhost:5173,http://127.0.0.1:5173
ADMIN_EMAIL=admin@tagvb.com
ADMIN_PASSWORD=ChangeMeStrongAdminPass123!

# Primary Supabase Storage
SUPABASE_URL=https://<your-primary-project-ref>.supabase.co
SUPABASE_SERVICE_ROLE_KEY=<your-primary-service-role-key>
SUPABASE_PORTFOLIO_BUCKET=tagvb-portfolio-images
SUPABASE_DOCS_BUCKET=tagvb-verification-docs
STORAGE_BACKEND=auto

# Second Supabase Project — Dedicated GA Audit Blockchain Ledger
LEDGER_SUPABASE_URL=https://<your-ledger-project-ref>.supabase.co
LEDGER_SUPABASE_SERVICE_ROLE_KEY=<your-ledger-service-role-key>
LEDGER_POW_DIFFICULTY=00
```

### 2. Initialize Databases

1. **Primary DB migrations & Admin seed:**
   ```powershell
   cd backend
   .\.venv\Scripts\alembic.exe upgrade head
   .\.venv\Scripts\python.exe -m app.scripts.seed_admin
   ```
2. **Second Supabase (Ledger DB):**
   Open the **SQL Editor** in your second Supabase project and run [backend/sql/ledger_supabase_schema.sql](backend/sql/ledger_supabase_schema.sql) manually.

### 3. Configure Frontend (`frontend/.env`)

```powershell
cd frontend
npm install
```

Create `frontend/.env`:
```env
VITE_API_URL=http://127.0.0.1:8000
```

### 4. Start & Stop Locally (PowerShell)

From the repository root:
```powershell
.\start-local.ps1   # Starts FastAPI (:8000) and Vite (:5173) in the background
.\stop-local.ps1    # Stops both processes cleanly
```
*(You can also double-click `start-local.bat` / `stop-local.bat`.)*
- Frontend: `http://127.0.0.1:5173/`
- Backend Health: `http://127.0.0.1:8000/api/v1/health`
- Swagger UI: `http://127.0.0.1:8000/docs`

---

## Running Automated Tests & Production Build

```powershell
# Backend suite (mocked ledger tests + GA, RBAC, booking, review tests)
cd backend
.\.venv\Scripts\pytest.exe -v

# Optional: include live second-Supabase connectivity test
$env:RUN_LIVE_LEDGER_TEST="1"
.\.venv\Scripts\pytest.exe tests/test_blockchain_ledger.py -v

# Frontend production build check
cd ..\frontend
npm run build
```
