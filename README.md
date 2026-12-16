# NeuroAI Tech Solutions LLC — Backend & PostgreSQL 18 Database

Modular-monolith backend API and PostgreSQL 18 database powering **NeuroAI Tech Solutions LLC** and its two divisions:

- **NeuroAI Solutions** — Editable corporate CMS, services, industries, portfolio case studies, and client contact inquiry triage.
- **NeuroAI Institute of Technology** — Online LMS course catalog (`recorded`, `live`, `hybrid`), ordered modules & lessons, downloadable materials, enrollments, payments, and learning progress.

> **Current Implementation Scope:** Complete 26-table PostgreSQL 18 schema + Alembic migrations, all 26 SQLAlchemy 2.0 ORM models, core security/logging/exception infrastructure, **Password + Email OTP and Revocable Session/JWT Authentication**, **Role-Based Access Control (RBAC)**, **full Admin Dashboard API (`/api/v1/admin/*`)**, **Student sign-up and Student Portal API (`/api/v1/student/*`)**, idempotent super-admin bootstrap seeding, and an async `pytest` verification suite. Public read endpoints, student video/download links, and Stripe Checkout/Webhook handlers plug directly into the existing modular structure without schema changes.

---

## Table of Contents

1. [Architecture Overview](#1-architecture-overview)
2. [Technology Stack](#2-technology-stack)
3. [Repository Structure & File Explanation](#3-repository-structure--file-explanation)
4. [Database Architecture (26 Tables)](#4-database-architecture-26-tables)
5. [Security & RBAC Model](#5-security--rbac-model)
6. [Step-by-Step Local Setup](#6-step-by-step-local-setup)
7. [API Conventions & Endpoint Reference](#7-api-conventions--endpoint-reference)
8. [Testing & Verification Guide](#8-testing--verification-guide)
9. [Migrations & Extending the Backend](#9-migrations--extending-the-backend)
10. [Troubleshooting](#10-troubleshooting)

---

## 1. Architecture Overview

The backend is structured as a **clean modular monolith** with strict unidirectional dependencies:

```text
HTTP Request
   │
   ▼
Middleware (RequestContextMiddleware: X-Request-ID, JSON logging, Security Headers, CORS)
   │
   ▼
API Router (app/api/v1/*) + Dependencies (app/api/deps.py: JWT + Session Check + RBAC Guard)
   │
   ▼
Pydantic v2 Schemas (app/schemas/*: camelCase JSON, extra="forbid" strict validation)
   │
   ▼
Domain Services (app/services/*: business rules, HTML sanitization, append-only audit logs)
   │
   ▼
SQLAlchemy 2.0 ORM (app/models/*) ──► AsyncPG Pool (app/db/session.py) ──► PostgreSQL 18
```

Key architectural principles:
- **Zero hardcoding:** All secrets, database URLs, pool settings, OTP TTLs, rate limits, and pagination caps are loaded and validated via environment variables (`pydantic-settings`).
- **Database-enforced invariants:** Critical integrity rules (case-insensitive unique emails, single open OTP per destination/purpose, deferrable lesson ordering, cross-course composite foreign keys, least-privilege append-only audit logs) are enforced inside PostgreSQL 18 itself.
- **Least-privilege DB separation:** Alembic migrations and bootstrap scripts authenticate as `neuro_owner` (DDL owner); the running FastAPI service authenticates as `neuro_app` (DML only, no DDL, no `UPDATE`/`DELETE` on `audit_logs`).

---

## 2. Technology Stack

| Layer | Technology | Purpose |
| :--- | :--- | :--- |
| **Runtime** | Python 3.12+ | Modern typing (`StrEnum`, `X \| Y`), `asyncio` |
| **Web Framework** | FastAPI + Uvicorn | Async REST API + automatic OpenAPI 3 documentation |
| **Database** | PostgreSQL 18 (`citext`, `btree_gist`) | Native `uuidv7()`, column-scoped `ON DELETE SET NULL`, deferrable exclusion constraints |
| **ORM & Driver** | SQLAlchemy 2.x + `asyncpg` | Fully async ORM with connection pooling and graceful `engine.dispose()` |
| **Migrations** | Alembic | Versioned async migrations applying canonical PostgreSQL DDL |
| **Validation & Config** | Pydantic v2 + `pydantic-settings` | Strict camelCase contracts (`extra="forbid"`) & validated `.env` settings |
| **Auth & HTTP** | PyJWT + `httpx` | Short-lived HS256 JWT access tokens, revocable DB sessions, timeout-bounded provider HTTP |
| **Testing & Lint** | `pytest` + `pytest-asyncio` + `ruff` | Async API/security tests and static linting |

---

## 3. Repository Structure & File Explanation

```text
NeuroAI-Website/
├── README.md                                  # Project documentation & setup guide
├── database/
│   ├── neuroai_schema.sql                     # Canonical PostgreSQL 18 DDL (26 tables, triggers, grants)
│   └── verify_schema.sql                      # 24-rule SQL invariant & privilege test suite (auto-rollback)
└── backend/
    ├── pyproject.toml                         # Dependencies, build config, pytest & ruff settings
    ├── .env.example                           # Generic environment variable template (copy to .env)
    ├── .gitignore                             # Excludes .venv, .env, caches, build artifacts
    ├── alembic.ini                            # Alembic CLI configuration
    ├── alembic/
    │   ├── env.py                             # AsyncPG migration runner bound to Settings & Base.metadata
    │   ├── script.py.mako                     # Template for future migration revisions
    │   └── versions/
    │       ├── 0001_initial_schema.py         # Applies database/neuroai_schema.sql
    │       └── 0002_neuroai_schema.py         # Moves the backend objects into the neuroai schema
    ├── scripts/
    │   ├── seed_admin.py                      # Idempotent bootstrap for initial super_admin, settings & pages
    │   └── seed_demo.py                       # Optional demo data for the admin dashboard
    ├── app/
    │   ├── main.py                            # FastAPI factory, asyncpg lifespan, CORS, middleware, handlers
    │   ├── core/
    │   │   ├── config.py                      # pydantic-settings schema & cross-field environment validation
    │   │   ├── permissions.py                 # Fixed roles (student/admin/super_admin) & resource:action RBAC map
    │   │   ├── security.py                    # Salted HMAC-SHA256 OTP, constant-time verify, JWT, session hash, TOTP
    │   │   ├── sanitizer.py                   # Server-side allow-list HTML sanitizer preventing stored XSS
    │   │   ├── exceptions.py                  # Domain errors & global handlers (SQLSTATE -> safe HTTP 409/422)
    │   │   ├── logging.py                     # Structured JSON logging with per-request correlation ID
    │   │   └── middleware.py                  # X-Request-ID tracking, latency logging, HTTP security headers
    │   ├── db/
    │   │   ├── base.py                        # SQLAlchemy DeclarativeBase, naming conventions, CITEXT type
    │   │   └── session.py                     # Pooled async engine, session factory, get_db dependency, health probe
    │   ├── models/
    │   │   ├── __init__.py                    # Re-exports all 26 models onto Base.metadata
    │   │   ├── user.py                        # users, otp_challenges, sessions, staff_totp_credentials, staff_recovery_codes
    │   │   ├── cms.py                         # media_assets, pages, faqs, team_members, site_settings
    │   │   ├── solutions.py                   # services, industries, portfolio_projects, portfolio_project_services, contact_inquiries
    │   │   ├── lms.py                         # course_categories, courses, course_modules, lessons, learning_materials
    │   │   ├── commerce.py                    # payments, stripe_webhook_events, enrollments, lesson_progress
    │   │   └── ops.py                         # notifications, audit_logs
    │   ├── schemas/
    │   │   ├── common.py                      # CamelModel, StrictInputModel, PaginatedResponse, regex patterns
    │   │   ├── auth.py                        # OTP request/verify, refresh, user profile, token pair schemas
    │   │   ├── admin_cms.py                   # Media assets, pages, FAQs, team members, site settings schemas
    │   │   ├── admin_solutions.py             # Services, industries, portfolio projects, inquiries schemas
    │   │   ├── admin_lms.py                   # Categories, courses, modules, lessons, reorder, materials schemas
    │   │   └── admin_ops.py                   # Dashboard KPIs, users/staff, enrollments, payments, audit logs
    │   ├── services/
    │   │   ├── audit_service.py               # Append-only AuditLog writer inside caller's DB transaction
    │   │   ├── otp_delivery.py                # OtpDeliveryProvider protocol (dev Console & prod Postmark HTTP)
    │   │   ├── auth_service.py                # OTP rate limits, verification, session creation, refresh rotation, logout
    │   │   ├── admin_cms_service.py           # Media confirm, page draft/publish, FAQs, team, site settings
    │   │   ├── admin_solutions_service.py     # Services, industries, portfolio M2M sync, inquiry triage
    │   │   ├── admin_lms_service.py           # Categories, course publish/archive/soft-delete, modules, lesson reorder, materials
    │   │   └── admin_ops_service.py           # Dashboard KPIs, staff invite, suspend/role/anonymize, manual enrollment, payments, audit logs
    │   └── api/
    │       ├── deps.py                        # Bearer JWT + live session auth, require_staff, require_permission, pagination, IP extractor
    │       └── v1/
    │           ├── __init__.py                # Aggregates health, auth, and admin routers under /api/v1
    │           ├── health.py                  # GET /api/v1/health
    │           ├── auth.py                    # /api/v1/auth/* endpoints
    │           └── admin/
    │               ├── __init__.py            # Mounts /admin closed-by-default with require_staff
    │               ├── dashboard.py           # GET /api/v1/admin/dashboard
    │               ├── cms.py                 # Media assets, pages, FAQs, team members, site settings routes
    │               ├── solutions.py           # Services, industries, portfolio projects, inquiries routes
    │               ├── lms.py                 # Categories, courses, modules, lessons, materials routes
    │               └── ops.py                 # Users/staff, enrollments, payments, audit logs routes
    └── tests/
        ├── conftest.py                        # Deterministic test settings, in-memory OTP capture, AsyncClient builder
        ├── test_security_and_rbac.py          # Crypto primitives, TOTP replay, XSS sanitizer, RBAC, 26-table parity, SQL splitter
        ├── test_auth_otp_api.py               # Full OTP lifecycle, anti-enumeration, cooldown 429, attempt lockout, refresh rotation, logout
        └── test_admin_api.py                  # Closed-by-default RBAC, CMS publish, XSS sanitization, course publish guards, 409 IntegrityError
```

---

## 4. Database Architecture (26 Tables)

Alembic revision `0001_initial_schema` applies the 26 tables defined in `database/neuroai_schema.sql`. Revision `0002_neuroai_schema` moves them into the `neuroai` schema. Revision `0003_account_credentials` splits account names and adds password hashes. For existing accounts, the first word of the stored name becomes the first name and the remainder becomes the last name. Single-word names retain an empty last name.

| Domain Group | Tables | Key Structural Guarantees |
| :--- | :--- | :--- |
| **Users & Auth (5)** | `users`, `otp_challenges`, `sessions`, `staff_totp_credentials`, `staff_recovery_codes` | Case-insensitive `citext` unique email; partial unique verified phone; at most 1 open OTP challenge per `(destination, purpose)`; `attempt_count BETWEEN 0 AND 5`; `idle_expires_at <= absolute_expires_at`. |
| **Media & CMS (5)** | `media_assets`, `pages`, `faqs`, `team_members`, `site_settings` | Separate `draft_content` and `published_content` JSONB objects (`published_content` paired with `published_at`); 100 MB file cap; dotted lowercase setting keys. |
| **NeuroAI Solutions (5)** | `services`, `industries`, `portfolio_projects`, `portfolio_project_services`, `contact_inquiries` | M2M project-to-service join table; inquiry `closed_at` required if and only if `status = 'closed'`. |
| **NeuroAI Institute LMS (5)** | `course_categories`, `courses`, `course_modules`, `lessons`, `learning_materials` | Publishing incomplete courses or unready video lessons is blocked by DB `CHECK`s; composite FK `(module_id, course_id)` prevents cross-course module links (`ON DELETE SET NULL (module_id)`); deferrable GiST exclusion constraints allow atomic lesson position swaps. |
| **Payments & Access (4)** | `payments`, `stripe_webhook_events`, `enrollments`, `lesson_progress` | Unique `stripe_event_id` deduplication; 1 pending payment per `(user, course)`; composite FK `enrollments(payment_id, user_id, course_id) -> payments(id, user_id, course_id)` binds purchase access to the exact buyer/course; dual composite FKs on `lesson_progress` make cross-course progress structurally impossible. |
| **Operations (2)** | `notifications`, `audit_logs` | `CHECK (NOT (payload ? 'code'))` blocks plaintext OTP persistence; `neuro_app` only receives `SELECT, INSERT` on `audit_logs` (purging occurs exclusively via `SECURITY DEFINER` function `neuroai.purge_audit_logs(interval)`). |

Every mutable table uses a `BEFORE UPDATE` trigger executing `neuroai.set_updated_at()`, and primary keys default to PostgreSQL 18 native `uuidv7()`.

---

## 5. Security & RBAC Model

### Password, Email OTP & Session Lifecycle
1. **Request (`POST /api/v1/auth/otp/request`):** Enforces DB-backed resend cooldown, per-destination hourly/daily limits, and per-IP hourly limits. Voids any open challenge, generates a cryptographic 6-digit code, stores `code_salt` + `HMAC-SHA256(secret, salt|email|purpose|code)`, and returns an identical generic `200 OK` message whether or not the account exists (prevents account enumeration).
2. **Verify (`POST /api/v1/auth/otp/verify`)** takes `email`, `code`, and `password`. An account with no password, including a newly registered student or seeded admin, sets it after the code is verified. Subsequent sign-ins require the same password and a fresh code. Invalid passwords count toward the challenge attempt limit. Passwords are stored as salted scrypt hashes. Successful verification consumes the challenge, activates pending accounts, and creates a revocable session.
3. **Authenticate:** Every protected endpoint validates the JWT signature/issuer/audience/expiry **and** verifies the backing `sessions` row is active, unrevoked, and unexpired, and that the user's status is `active` with an unchanged role.
4. **Refresh & Logout:** `POST /api/v1/auth/refresh` atomically rotates the refresh token hash and slides `idle_expires_at` (capped at `absolute_expires_at`). `POST /api/v1/auth/logout`, suspension, role changes, or account anonymization immediately revoke sessions.

### Role-Based Access Control Matrix

| Capability / Area | `student` | `admin` | `super_admin` |
| :--- | :---: | :---: | :---: |
| `/api/v1/auth/*` (OTP login, refresh, logout, `/me`) | Yes | Yes | Yes |
| Admin Dashboard KPIs (`dashboard:read`) | No (`403`) | Yes | Yes |
| CMS Pages, FAQs, Team Members, Media Assets (`cms:read/write`) | No (`403`) | Yes | Yes |
| Services, Industries, Portfolio, Contact Inquiries (`solutions/inquiry:*`) | No (`403`) | Yes | Yes |
| Course Categories, Courses, Modules, Lessons, Materials (`course:*`) | No (`403`) | Yes | Yes |
| View/Suspend/Anonymize Students, Manage Enrollments & Payments | No (`403`) | Yes | Yes |
| Read Site Settings (`settings:read`) | No (`403`) | Yes | Yes |
| Update Site Settings (`settings:write`) | No (`403`) | No (`403`) | **Yes** |
| Invite Staff, Change Roles, Modify Staff Accounts (`staff:manage`) | No (`403`) | No (`403`) | **Yes** |
| Read Append-Only Audit Logs (`audit:read`) | No (`403`) | No (`403`) | **Yes** |

---

## 6. Step-by-Step Local Setup

### Prerequisites
- **Python 3.12+** and [`uv`](https://docs.astral.sh/uv/) (or `pip`)
- **PostgreSQL 18** (`psql` CLI and server running on port `5432`)

### Step 1: Start PostgreSQL 18

For Docker, configure `backend/.env` as described in Step 2 and run `docker compose up -d --wait` from `backend/`. The PostgreSQL container creates the `neuroai_dev` database, roles, and extensions when it first initializes its data volume.

For an existing PostgreSQL 18 server, use the following manual setup.

Choose a database name (default `neuroai_dev`) and two strong passwords (avoid URL-reserved characters like `@`, `:`, `/`, `#`, `?`, `%`, or URL-encode them in `.env`):

```bash
# Ensure PostgreSQL 18 is running (Debian/Ubuntu example)
sudo pg_ctlcluster 18 main start
pg_lsclusters

# Create least-privilege roles, database, and required extensions
sudo -u postgres psql -v ON_ERROR_STOP=1 <<'SQL'
CREATE ROLE neuro_owner LOGIN PASSWORD '<OWNER_PASSWORD>';
CREATE ROLE neuro_app   LOGIN PASSWORD '<APP_PASSWORD>';

CREATE DATABASE neuroai_dev OWNER neuro_owner;

\connect neuroai_dev
CREATE EXTENSION IF NOT EXISTS citext;
CREATE EXTENSION IF NOT EXISTS btree_gist;
SQL
```

Verify TCP connectivity for both roles:
```bash
PGPASSWORD='<OWNER_PASSWORD>' psql -h 127.0.0.1 -p 5432 -U neuro_owner -d neuroai_dev -c "SELECT current_user, version();"
PGPASSWORD='<APP_PASSWORD>'   psql -h 127.0.0.1 -p 5432 -U neuro_app   -d neuroai_dev -c "SELECT current_user, current_database();"
```

### Step 2: Configure `backend/.env`

Never hardcode credentials in Python or SQL files. All configuration lives in `backend/.env`:

```bash
cd backend
cp .env.example .env

# Generate three independent 256-bit (64-hex) secrets
python3.12 -c "import secrets; print('\n'.join(f'{k}={secrets.token_hex(32)}' for k in ('JWT_SECRET_KEY','OTP_HMAC_SECRET_KEY','SESSION_HMAC_SECRET_KEY')))"
```

Edit `backend/.env` and set the required values:

| Environment Variable | Purpose & Value to Set |
| :--- | :--- |
| `APP_ENV` | `"development"` locally (enables `/docs` and prints `[DEV ONLY] OTP` codes in Uvicorn terminal); `"production"` disables `/docs` and rejects console OTP or placeholder secrets. |
| `DATABASE_URL` | `postgresql+asyncpg://neuro_app:<APP_PASSWORD>@127.0.0.1:5432/neuroai_dev` (runtime app connection). |
| `DATABASE_MIGRATION_URL` | `postgresql+asyncpg://neuro_owner:<OWNER_PASSWORD>@127.0.0.1:5432/neuroai_dev` (Alembic & seed script). |
| `DB_AUTO_MIGRATE` | Defaults to `true` so startup applies pending Alembic migrations. Set to `false` if your deployment runs migrations separately. |
| `JWT_SECRET_KEY` | Paste generated 64-hex secret #1 (minimum 32 chars). |
| `OTP_HMAC_SECRET_KEY` | Paste generated 64-hex secret #2 (minimum 32 chars). |
| `SESSION_HMAC_SECRET_KEY` | Paste generated 64-hex secret #3 (minimum 32 chars). |
| `OTP_DELIVERY_PROVIDER` | `"mailpit"` for the local web inbox, `"console"` for terminal output, or `"postmark"` for live email delivery (requires `POSTMARK_SERVER_TOKEN` and `POSTMARK_FROM_EMAIL`). |
| `OTP_RESEND_COOLDOWN_SECONDS` | Default `60` (set lower e.g. `5` locally if testing repeated logins quickly). |
| `SEED_SUPER_ADMIN_EMAIL` | Email address for the initial `super_admin` created by `scripts/seed_admin.py`. |
| `SEED_SUPER_ADMIN_FIRST_NAME` and `SEED_SUPER_ADMIN_LAST_NAME` | First and last names for the initial `super_admin`. |

### Step 3: Create Virtual Environment & Install Dependencies

```bash
cd backend
uv venv --python 3.12 .venv
uv pip install --python .venv/bin/python -e ".[dev]"
```

### Step 4: Automatic schema setup

The API and initial admin seed apply pending Alembic migrations using `DATABASE_MIGRATION_URL`. This creates all tables on a fresh database and upgrades an existing database in place. The runtime API still connects with the limited `DATABASE_URL` credentials.

To run migrations separately, set `DB_AUTO_MIGRATE=false` and run `.venv/bin/alembic upgrade head` from `backend/`. The current revision is `0003_account_credentials`.

### Step 5: Seed Initial Super Admin, Default Settings & Starter Pages

```bash
cd backend
.venv/bin/python -m scripts.seed_admin
```
Safe to run multiple times (`ON CONFLICT DO NOTHING`). Creates the initial active `super_admin` from `.env`, default `site_settings` (`contact.email`, `contact.phone`, `auth.sms_enabled`, `social.linkedin`), and draft starter `pages` (`company-story`, `founder-bio`, `privacy-policy`, `terms-of-service`, `refund-policy`).

Optional demo data for the admin dashboard (7 courses with modules and lessons, 48 students on `demo.neuroai.example`, payments, enrollments, progress and inquiries over the last six months). It refuses to run twice:

```bash
.venv/bin/python -m scripts.seed_demo
```

### Step 6: Start the API Server

```bash
cd backend
.venv/bin/uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload
```
Interactive OpenAPI docs (non-production only): `http://127.0.0.1:8000/docs`

---

## 7. API Conventions & Endpoint Reference

### Request & Response Conventions
- **Base prefix:** `/api/v1`
- **Field naming:** `camelCase` JSON (automatically mapped to/from `snake_case` in Python).
- **Strict validation:** Unknown fields are rejected with `422 VALIDATION_ERROR`.
- **Pagination:** `?page=1&pageSize=20` returns `{"items": [...], "pagination": {"page", "pageSize", "totalItems", "totalPages"}}`.
- **Standard error envelope:**
  ```json
  {
    "error": {
      "code": "CONFLICT",
      "message": "Human-readable message without internal stack traces.",
      "details": null,
      "requestId": "c8b4e3..."
    }
  }
  ```

### Implemented Endpoints (62 Routes)

| Group | Method & Path | Access |
| :--- | :--- | :--- |
| **Health** | `GET /api/v1/health` | Public |
| **Auth** | `POST /api/v1/auth/register` (student sign-up: creates a pending student, then sends a sign-in code) | Public |
| | `POST /api/v1/auth/otp/request` | Public |
| | `POST /api/v1/auth/otp/verify` | Public |
| | `POST /api/v1/auth/refresh` | Public |
| | `POST /api/v1/auth/logout` | Authenticated |
| | `GET /api/v1/auth/me` | Authenticated |
| **Student Portal** | `GET/PATCH /api/v1/student/profile` | **`student` only** |
| | `GET /api/v1/student/dashboard`, `GET /api/v1/student/enrollments?status=` | **`student` only** |
| | `GET /api/v1/student/courses/{course_id}` (course player outline, needs active enrollment) | **`student` only** |
| | `GET /api/v1/student/courses/{course_id}/lessons/{lesson_id}` | **`student` only** |
| | `PUT .../lessons/{lesson_id}/progress` (video; auto-completes at 90%), `POST .../lessons/{lesson_id}/complete` | **`student` only** |
| | `GET /api/v1/student/payments` | **`student` only** |
| **Dashboard** | `GET /api/v1/admin/dashboard` (KPI counters), `GET /api/v1/admin/dashboard/analytics?months=6` (monthly revenue/enrollments/signups, status breakdowns, top courses, completion rate) | `admin`, `super_admin` |
| **Admin CMS** | `GET/POST /api/v1/admin/media-assets`, `POST /{id}/confirm`, `DELETE /{id}` | `admin`, `super_admin` |
| | `GET/POST /api/v1/admin/pages`, `GET/PATCH/DELETE /{id}`, `POST /{id}/publish` | `admin`, `super_admin` |
| | `GET/POST /api/v1/admin/faqs`, `PATCH/DELETE /{id}` | `admin`, `super_admin` |
| | `GET/POST /api/v1/admin/team-members`, `PATCH/DELETE /{id}` | `admin`, `super_admin` |
| | `GET /api/v1/admin/site-settings` | `admin`, `super_admin` |
| | `PUT /api/v1/admin/site-settings/{setting_key}` | **`super_admin` only** |
| **Admin Solutions** | `GET/POST /api/v1/admin/services`, `PATCH/DELETE /{id}` | `admin`, `super_admin` |
| | `GET/POST /api/v1/admin/industries`, `PATCH/DELETE /{id}` | `admin`, `super_admin` |
| | `GET/POST /api/v1/admin/portfolio-projects`, `PATCH/DELETE /{id}` | `admin`, `super_admin` |
| | `GET /api/v1/admin/inquiries`, `GET/PATCH /{id}` | `admin`, `super_admin` |
| **Admin LMS** | `GET/POST /api/v1/admin/course-categories`, `PATCH/DELETE /{id}` | `admin`, `super_admin` |
| | `GET/POST /api/v1/admin/courses`, `GET/PATCH/DELETE /{id}`, `POST /{id}/publish`, `POST /{id}/archive` | `admin`, `super_admin` |
| | `GET/POST /api/v1/admin/courses/{course_id}/modules`, `PATCH/DELETE /{module_id}` | `admin`, `super_admin` |
| | `GET/POST /api/v1/admin/courses/{course_id}/lessons`, `PUT /reorder`, `PATCH/DELETE /{lesson_id}` | `admin`, `super_admin` |
| | `GET/POST /api/v1/admin/lessons/{lesson_id}/materials`, `DELETE /{material_id}` | `admin`, `super_admin` |
| **Admin Ops** | `GET /api/v1/admin/users`, `GET /{id}`, `PATCH /{id}/status`, `POST /{id}/anonymize` | `admin`, `super_admin` |
| | `POST /api/v1/admin/users/staff`, `PATCH /api/v1/admin/users/{id}/role` | **`super_admin` only** |
| | `GET /api/v1/admin/enrollments`, `POST /manual`, `POST /{id}/revoke` | `admin`, `super_admin` |
| | `GET /api/v1/admin/payments`, `GET /{id}`, `POST /{id}/resolve-review` | `admin`, `super_admin` |
| | `GET /api/v1/admin/audit-logs` | **`super_admin` only** |

---

## 8. Testing & Verification Guide

### 8.1 Automated Async Test Suite (`pytest`)
```bash
cd backend
.venv/bin/pytest -v
```
The student portal integration tests in `tests/test_student_api.py` run against `TEST_DATABASE_URL` inside a transaction that is always rolled back, and are skipped when that database is unreachable. To run them against the local dev database: `TEST_DATABASE_URL="$(grep -E '^DATABASE_URL=' .env | cut -d= -f2- | tr -d '"')" .venv/bin/pytest tests/test_student_api.py`.

Validates OTP cryptographic binding, lockout, single-use replay protection, cooldown `429`, JWT/refresh rotation, logout revocation, TOTP replay protection, XSS sanitization, RBAC boundaries, CMS/LMS business rules, safe `IntegrityError` handling, and 26-table ORM/SQL schema parity.

### 8.2 Database Constraint & Least-Privilege Suite (`verify_schema.sql`)
Executes inside a rolled-back transaction (leaves database state untouched):
```bash
PGPASSWORD='<OWNER_PASSWORD>' psql -h 127.0.0.1 -v ON_ERROR_STOP=1 -U neuro_owner -d neuroai_dev -f database/verify_schema.sql
```
Verify `neuro_app` cannot execute DDL or tamper with `audit_logs`:
```bash
# Both commands must fail with "ERROR: permission denied"
PGPASSWORD='<APP_PASSWORD>' psql -h 127.0.0.1 -U neuro_app -d neuroai_dev -c "CREATE TABLE neuroai._deny_test (id int);"
PGPASSWORD='<APP_PASSWORD>' psql -h 127.0.0.1 -U neuro_app -d neuroai_dev -c "DELETE FROM neuroai.audit_logs;"
```

### 8.3 Live API Smoke Test (`curl`)

Set `APP_ENV="development"` and `OTP_DELIVERY_PROVIDER="mailpit"` in `backend/.env`. From `backend/`, start the inbox with `docker compose up -d --wait mailpit`, run the admin seed from Step 5, and start Uvicorn. Open the [Mailpit inbox](http://127.0.0.1:8025) to read the OTP after requesting it.

```bash
BASE="http://127.0.0.1:8000/api/v1"
ADMIN_EMAIL="owner@neuroai.example" # Match SEED_SUPER_ADMIN_EMAIL in backend/.env

# 1. Health check
curl -s "$BASE/health"

# 2. Request OTP and read the six-digit code in Mailpit
curl -s -X POST "$BASE/auth/otp/request" \
  -H "Content-Type: application/json" \
  -d "{\"email\":\"$ADMIN_EMAIL\"}"

# 3. Exchange the OTP and password for accessToken & refreshToken
OTP_CODE="<6-DIGIT-CODE-FROM-MAILPIT>"
read -r -s -p "Admin password: " ADMIN_PASSWORD
TOKENS=$(printf '%s\n' "$ADMIN_PASSWORD" | python3.12 -c '
import json, sys
print(json.dumps({"email": sys.argv[1], "code": sys.argv[2], "password": sys.stdin.readline().removesuffix("\n")}))
' "$ADMIN_EMAIL" "$OTP_CODE" | curl -s -X POST "$BASE/auth/otp/verify" \
  -H "Content-Type: application/json" --data-binary @-)
unset ADMIN_PASSWORD
ACCESS_TOKEN=$(echo "$TOKENS" | python3.12 -c "import sys, json; print(json.load(sys.stdin)['accessToken'])")

# 4. Call protected Admin endpoints
curl -s "$BASE/admin/dashboard" -H "Authorization: Bearer $ACCESS_TOKEN"
curl -s "$BASE/admin/audit-logs" -H "Authorization: Bearer $ACCESS_TOKEN"

# 5. Logout & confirm immediate revocation (subsequent /auth/me returns 401)
curl -s -X POST "$BASE/auth/logout" -H "Authorization: Bearer $ACCESS_TOKEN"
curl -i -s "$BASE/auth/me" -H "Authorization: Bearer $ACCESS_TOKEN"
```

---

## 9. Migrations & Extending the Backend

### Migration Rules
- Never edit an already-released Alembic revision.
- Generate new migrations with `.venv/bin/alembic revision -m "describe change"` and **review manually**—Alembic autogenerate does not track PostgreSQL triggers, `SECURITY DEFINER` functions, or role `GRANT`s.
- Use expand-then-contract for breaking column changes so deployments remain rollback-safe.

### Adding Future Modules
The database schema and ORM models already include every table required for upcoming sprints. Next modules plug straight into `backend/app/`:
- **Public CMS & Lead Capture:** Add `app/api/v1/public.py` + `app/services/public_service.py` (reads published `pages`, `services`, `industries`, `portfolio_projects`, `faqs`, `team_members`, `courses`; inserts into `contact_inquiries`).
- **Student media access:** Bunny Stream playback tokens for video lessons and 5-minute signed R2 download links for `learning_materials`, added to `app/api/v1/student.py` once the storage adapters exist.
- **Stripe Checkout & Webhooks:** Add `app/api/v1/payments.py` + `app/services/stripe_service.py` (creates Checkout sessions from server-side `courses.price_cents`, verifies `Stripe-Signature` on raw body, records `stripe_webhook_events.stripe_event_id` idempotently, and grants/revokes `enrollments` atomically).

---

## 10. Troubleshooting

| Issue | Resolution |
| :--- | :--- |
| `password authentication failed` | Verify `DATABASE_URL` (`neuro_app`) and `DATABASE_MIGRATION_URL` (`neuro_owner`) passwords in `backend/.env` match PostgreSQL roles. |
| `Connection refused` on `127.0.0.1:5432` | Start PostgreSQL 18 (`sudo pg_ctlcluster 18 main start`) and verify port via `pg_lsclusters`. |
| `permission denied to create extension` | Connect as `postgres` superuser and run `CREATE EXTENSION IF NOT EXISTS citext; CREATE EXTENSION IF NOT EXISTS btree_gist;` inside the target DB. |
| `429 RATE_LIMITED` during local testing | Triggered by `OTP_RESEND_COOLDOWN_SECONDS` (default 60s). Wait for `Retry-After` or reduce the cooldown in `backend/.env` for local development. |
| `422 VALIDATION_ERROR` ("Extra inputs are not permitted") | Inputs use strict `camelCase` validation (`extra="forbid"`). Check field spelling against `/docs`. |
| `POST /admin/courses/{id}/publish` returns `422` | Ensure `categoryId`, `description`, and `priceCents >= 50` are set, live/hybrid courses have `liveSchedule` + `https://` `liveJoinUrl`, and recorded/hybrid courses have at least one published lesson. |
