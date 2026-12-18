# Deployment Guide — Internal AI Astrology CRM Backend

This guide covers deploying the employee-operated Internal AI Astrology CRM Backend (`TELECALLER` and `ASTROLOGER` roles only; no public customer login accounts).

## 1. Prerequisites

- Docker & Docker Compose (for containerized PostgreSQL + `pgvector`, Redis, MinIO, FastAPI, and Celery worker)
- **OR** Local Python 3.11+ with PostgreSQL 16 (`pgvector`), Redis 7, and MinIO/S3
- Optional licensed credentials in `.env`:
  - `OPENAI_API_KEY` (for LLM synthesis & embeddings; deterministic rule-grounded fallback works without it)
  - `ASTROLOGY_API_USER_ID` / `ASTROLOGY_API_KEY` or `PROKERALA_CLIENT_ID` / `PROKERALA_CLIENT_SECRET` or `FREE_ASTROLOGY_API_KEY`
  - `GOOGLE_MAPS_API_KEY` / `GEONAMES_USERNAME` (falls back to built-in local gazetteer + `timezonefinder` + `zoneinfo`)
  - `SWISS_EPHEMERIS_ENABLED=true` (only after verifying Swiss Ephemeris AGPL/Commercial licensing and placing ephemeris files in `./ephemeris`)

## 2. Environment Configuration

```bash
cd astrology_crm_backend
cp .env.example .env
```

Update at minimum in production:
- `APP_ENV=production`
- `SECRET_KEY` (cryptographically random >= 32 bytes)
- `DATABASE_URL` and `DATABASE_URL_SYNC`
- `PGVECTOR_ENABLED=true` (when using `pgvector/pgvector:pg16` with `CREATE EXTENSION IF NOT EXISTS vector;`)
- `S3_ACCESS_KEY` / `S3_SECRET_KEY` / `S3_BUCKET_NAME`
- `CORS_ORIGINS` (strictly restricted to authorized internal frontend origin(s))

## 3. Docker Compose Deployment

### Start Backing Services & Application

```bash
cd astrology_crm_backend
docker compose up -d --build
```

### Enable `pgvector` and Run Alembic Migrations

```bash
docker compose exec postgres psql -U postgres -d astrology_crm -c "CREATE EXTENSION IF NOT EXISTS vector;"
docker compose exec api alembic upgrade head
```

### Provision Internal Staff Accounts (`TELECALLER` & `ASTROLOGER`)

Staff accounts are provisioned strictly via CLI (no public registration endpoint):

```bash
docker compose exec api python scripts/create_staff.py create-user \
  --employee-code TEL001 \
  --full-name "Telecaller One" \
  --email telecaller@astrocrm.local \
  --mobile "+919876543210" \
  --password "ReplaceWithStrongPassword123!" \
  --role telecaller

docker compose exec api python scripts/create_staff.py create-user \
  --employee-code AST001 \
  --full-name "Astrologer One" \
  --email astrologer@astrocrm.local \
  --mobile "+919876543211" \
  --password "ReplaceWithStrongPassword123!" \
  --role astrologer
```

## 4. Local Windows Development (Without Docker)

```powershell
cd astrology_crm_backend
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements-dev.txt
Copy-Item .env.example .env
alembic upgrade head
.\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload
```

Or run both backend and frontend via the workspace script:

```powershell
.\start_dev.ps1
```

## 5. Verification Endpoints & Documentation

- Liveness: `GET /health` and `GET /api/v1/health`
- Readiness (DB check): `GET /api/v1/ready`
- Swagger UI: `GET /api/v1/docs`
- ReDoc: `GET /api/v1/redoc`
- Postman Collection: `docs/Astrology_CRM_Backend.postman_collection.json`

## 6. Production Security & Compliance Checklist

1. Terminate TLS/HTTPS at reverse proxy (Nginx / Caddy / ALB) and block direct external access to PostgreSQL (`5432`), Redis (`6379`), and MinIO (`9000`).
2. Keep object storage buckets private; serve customer documents and generated PDFs only via authenticated backend endpoints with role/case authorization.
3. Verify Indian data privacy (DPDP Act) consent notices and retention policies before onboarding live customer PII.
4. Verify Swiss Ephemeris (`pyswisseph`) commercial license or retain `SWISS_EPHEMERIS_ENABLED=false` (`astronomy-engine` fallback).
5. Ensure no unapproved AI drafts or remedies are marked as final customer reports (`ReviewStatus.APPROVED` gate enforced server-side).
