# AGENTS.md — `ideologyby_osho` Vedic Astrology AI eBook & Consultation Platform

## 1. Repository Structure
- `astrology_crm_backend/` — FastAPI + SQLAlchemy + Alembic backend (SQLite local `local_crm.db` / PostgreSQL production, Swiss Ephemeris / AstrologyAPI / Local Astronomy Engine, OpenAI synthesis with deterministic fallback, `fpdf2` + `uharfbuzz` Unicode Devanagari PDF & Jinja2 HTML templates).
- `astrology_crm_frontend/` — React 18 + TypeScript + Vite SPA (`ideologyby_osho`), styled with Midnight Navy (`#0B1026`), Royal Purple (`#321B69`), Premium Gold (`#D4AF37`), Cosmic Blue (`#172554`), and Off White (`#F8F9FC`) + Light/Dark theme support, Recharts analytics, and `/api` proxy to `127.0.0.1:8000`.
- `start_dev.ps1` — Launches FastAPI (`8000`) and Vite (`3000`) dev servers locally on Windows without Docker/Redis.

## 2. Architecture & Integrity Rules
1. **Never fabricate astronomical positions, degrees, Dashas, or Kundli charts using an LLM.** All astronomical data must come from `app/engines/astronomy/` or verified providers (`astrologyapi`, `prokerala`, `free_astrology_api`).
2. **Never fabricate dashboard revenue, orders, testimonials, or fake metrics.** Use real backend API responses; clearly mark unimplemented commerce/delivery modules until their backend tables and provider credentials are approved.
3. **Unknown / approximate birth time handling:** Never invent a Lagna or exact degree when `birth_time_accuracy == "unknown"`. Surface uncertainty flags clearly in both API and UI.
4. **Medical & Predictive Guardrails:** Never diagnose diseases, replace medical care, or guarantee marriage dates, financial returns, or lifespan.
5. **Security:** Never hardcode API keys or expose `.env` credentials; always enforce JWT + backend RBAC + server-side signature verification before unlocking paid content.
6. **Non-destructive evolution:** Always extend existing models/APIs with Alembic migrations; never drop customer tables or delete customer records without explicit approval.

## 3. Existing vs Planned Module Map
- **Implemented Backend + Frontend:** Auth (`/auth/*`), Telecaller & Astrologer Dashboards, Customers 360° & Birth Profiles + Geocoding/Timezone (`/customers/*`, `/locations/*`), Cases & Assignments (`/cases/*`), Calls & Follow-Ups (`/calls`, `/follow-ups`), 19 Astrology Systems (`/astrology/*`, `/cases/{id}/results`), Sampoorna Jeevan Vishleshan (`/cases/{id}/life-analysis/*`), Remedies & Consultation Scripts (`/cases/{id}/remedies/*`, `/consultation-script`), PDF Generation & Download (`/cases/{id}/generate-kundli-report`, `/generate-life-report`, `/reports/*`), Operational Providers & Knowledge Base (`/integrations/*`, `/knowledge/*`).
- **Pending Backend Phases (Requires User Approval Before DB Migrations & Paid Keys):**
  - Expanded RBAC roles (`super_admin`, `customer`)
  - Configurable Packages (3-Month ₹499, 6-Month ₹999, 1-Year ₹1,999)
  - Dynamic Month-by-Month (3/6/12 distinct chapters) Report Engine & Chapter CRUD
  - eBook Templates Admin CRUD (logo/fonts/colors/sections)
  - Razorpay Orders, Payments, Webhooks, Invoices & Watermarked Pre-Payment Preview Gate
  - Official WhatsApp Business API & Email Delivery + Expiring Signed URLs
  - Public Customer Storefront & Checkout Website

## 4. Development & Test Commands
- **Backend tests & lint:**
  ```powershell
  cd astrology_crm_backend
  .\.venv\Scripts\python.exe -m ruff check app tests scripts
  .\.venv\Scripts\python.exe -m pytest -v
  ```
- **Frontend typecheck & production build:**
  ```powershell
  cd astrology_crm_frontend
  npm run build
  ```
- **Run both servers:**
  ```powershell
  .\start_dev.ps1
  ```

## Staff eBook preview development

- Keep one route per screen and extend the existing wizard and report endpoints.
- Use local astronomy for monthly snapshots. Require customer access and current data-processing consent before calculation.
- Treat browser-local package preferences as presentation settings. Orders must use server-side prices and verified payment before delivery.
- Test consent revocation, role boundaries, month-end dates, and DST against isolated fixtures. Use synthetic birth data in development.
- Obtain explicit authorization before paid provider activation, production deployment, destructive operations, or major database changes.

