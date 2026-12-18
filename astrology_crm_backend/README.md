# Internal AI Astrology CRM Backend

Employee-operated All-in-One AI Astrology CRM & Multi-System Consultation Management Backend (`TELECALLER` and `ASTROLOGER` roles only; no public customer accounts or frontend).

## Implemented Architecture & Scope

- **Core Infrastructure**: Pydantic Settings, async SQLAlchemy 2.0 + cross-dialect `UUIDType`, `JSONBType`, and `EmbeddingVectorType` (`pgvector` on PostgreSQL, `JSON` on SQLite), Argon2id + JWT authentication with refresh token rotation, structured JSON logging, RBAC, and audit logs.
- **Staff Accounts & Auth**: `POST /api/v1/auth/login`, `/refresh`, `/logout`, `/change-password`, `GET /me`, plus CLI provisioning (`scripts/create_staff.py`).
- **Customers, Consent & Cases**: `POST/GET/PATCH /api/v1/customers`, duplicate detection, versioned `customer_birth_profiles`, `customer_problems`, explicit `customer_consents` (including separate `image_processing` consent), private document uploads (`/documents`), `/cases`, `/assign`, `/reassign`, status workflow, `/calls`, `/follow-ups`, and role dashboards.
- **Third-Party Astrology Integrations (`app/integrations/astrology/`)**:
  - Common `AstrologyProvider` interface, capability matrix, compatible fallback router, rate limiter, exponential-backoff retries, DB response caching, and `api_usage_logs` cost/latency tracking.
  - **AstrologyAPI** (`astrologyapi.com`, HTTP Basic Auth)
  - **Prokerala** (`api.prokerala.com`, OAuth2 Client Credentials + token caching)
  - **Free Astrology API** (`freeastrologyapi.com`, `x-api-key`)
  - **Swiss Ephemeris / Local Astronomy Engine** (`pyswisseph` if enabled/installed, `astronomy-engine` fallback)
- **Geocoding & Historical Timezone (`app/integrations/geocoding/`, `timezone/`)**: `GET /api/v1/locations/search`, `POST /api/v1/locations/resolve`, `POST /api/v1/locations/timezone` using Google Geocoding API / GeoNames / local gazetteer + `timezonefinder` + Python `zoneinfo` historical offsets & DST warnings.
- **19 Astrology Modules & Kundli Engine**:
  - Vedic/Parashari (D1, Shodashavarga, Vimshottari Dasha, Shadbala, Ashtakavarga, Gochar, Panchang, Yog/Dosha, North & South Indian SVG charts), KP, Jaimini, Lal Kitab, Western, Chinese BaZi, Siddhanta, Samhita, Jatak, Prashna, Muhurat, Tajika Varshphal, Nimitta, Swapna, Kundli Milan, Vastu, Numerology (Chaldean, Pythagorean, Mulank, Bhagyank, Namank, Personal Year/Month/Day, Lo Shu Grid, Business Name, Alternative Spellings), Samudrik/Hastrekha (OpenCV + MediaPipe + consent gate; optional PyTorch crease model), and Nadi (explicit `UNAVAILABLE` interface until licensed manuscripts are provided).
  - Normalized Kundli calculation caching (`astrology_calculations`) to prevent redundant paid API calls.
- **Knowledge Database & RAG (`app/engines/knowledge_engine/`)**: Authorized sources (`knowledge_sources`), PDF/text ingestion with prompt-injection sanitization, chapter/verse chunking, embeddings (`pgvector`), approval gate, and hybrid semantic + keyword search (`/api/v1/knowledge/*`).
- **Combined Analysis, AI Q&A & Remedies (`app/engines/combined_analysis/`, `ai_assistant/`, `app/modules/remedies/`)**:
  - `POST /api/v1/cases/{case_id}/generate-analysis`, `POST /api/v1/cases/{case_id}/ai/ask`, `GET /api/v1/cases/{case_id}/ai/history` (PII scrubbed before OpenAI calls; deterministic rule-grounded fallback when `OPENAI_API_KEY` is unset).
  - Verified Remedies Engine (`POST /astrology/remedies`, `POST/GET /cases/{case_id}/generate-remedies` & `/remedies/generate`, `/remedies`, `PATCH /cases/{case_id}/remedies/{remedy_id}`, `POST /remedies/{remedy_id}/approve|reject`) with conflict checking, Hindi localization, and mandatory Astrologer approval.
- **Sampoorna Jeevan Vishleshan — Complete Life Analysis (`app/engines/life_analysis/`, `problem_engine/`, `success_engine/`, `app/modules/life_analysis/`)**:
  - Past, Present, Future (30d, 3m, 6m, 1y, 2y, 5y, Long-term Dasha), Timing Windows, Problem-Wise Analysis (Career, Business, Finance, Marriage, Education, Property, Health disclaimer), Question-Wise Analysis, Success Guidance (9 categories + 5 action horizons), and 19-system synthesis:
  - `POST /cases/{id}/life-analysis/generate`, `GET /cases/{id}/life-analysis`, `/past`, `/present`, `/future`, `/timeline`, `/history`, `/problems/analyze`, `/problems/analysis`, `/questions/analyze`, `/questions/results`, `/success-guidance`, `/life-analysis/review`, `/life-analysis/approve`.
- **Astrologer Review, Consultation Assistant & Premium PDF Reports (`app/modules/consultation/`, `reports/`)**:
  - `POST /cases/{id}/review`, `/approve`, `/consultation`, `/complete`, plus `POST/GET/PATCH /cases/{id}/consultation-script`.
  - Report Type 1 (`basic_kundli`, 5-10 pages) & Report Type 2 (`complete_life_report`, 20+ pages in Devanagari `hi`, `hinglish`, or `en`) with 4 chart formats (North, South, East, Western Circular SVG/vector) via `POST /cases/{id}/generate-kundli-report`, `/generate-life-report`, `/generate-report`, `GET /cases/{id}/reports`, `GET /reports/templates`, `GET /reports/{id}`, `POST /reports/{id}/regenerate`, `GET /reports/{id}/download`.
- **Operational APIs & Workers**: `GET /integrations/providers`, `/integrations/capabilities`, `/integrations/usage`, `/jobs/{job_id}`, plus Celery task definitions in `app/workers/`.

## Quick Start (Local Development)

1. Create and activate the virtual environment:
   ```powershell
   python -m venv .venv
   .\.venv\Scripts\Activate.ps1
   pip install -r requirements-dev.txt
   ```
2. Configure environment:
   ```powershell
   Copy-Item .env.example .env
   ```
   Fill in optional credentials (`ASTROLOGY_API_USER_ID` / `ASTROLOGY_API_KEY`, `PROKERALA_CLIENT_ID` / `PROKERALA_CLIENT_SECRET`, `FREE_ASTROLOGY_API_KEY`, `OPENAI_API_KEY`, `GOOGLE_MAPS_API_KEY` / `GEONAMES_USERNAME`). Unconfigured optional providers do not block startup.
3. Start PostgreSQL (`pgvector/pgvector:pg16`), Redis, and MinIO via Docker Compose:
   ```powershell
   docker compose up -d postgres redis minio
   ```
4. Run Alembic migrations:
   ```powershell
   alembic upgrade head
   ```
5. Provision initial staff accounts:
   ```powershell
   python scripts/create_staff.py create-user --employee-code TEL001 --full-name "Telecaller One" --email telecaller@astrocrm.local --mobile "+919876543210" --password "StrongPassword123!" --role telecaller
   python scripts/create_staff.py create-user --employee-code AST001 --full-name "Astrologer One" --email astrologer@astrocrm.local --mobile "+919876543211" --password "StrongPassword123!" --role astrologer
   ```
6. Start FastAPI server:
   ```powershell
   uvicorn app.main:app --reload --port 8000
   ```
   Swagger UI: `http://localhost:8000/api/v1/docs`
   Postman Collection: `docs/Astrology_CRM_Backend.postman_collection.json`
   Provider Capability Matrix: `docs/PROVIDER_CAPABILITY_MATRIX.md`

7. Run automated tests & linting:
   ```powershell
   pytest -v
   ruff check app tests scripts
   ```

## Staff eBook monthly preview API

`POST /api/v1/ebook-previews` accepts a customer UUID, an ISO calendar `start_date`, and `months` equal to 3, 6 or 12. Requires an authenticated astrologer with access to the customer and active `data_processing` consent. The response includes the inclusive end date, calculation engine/version, rule version, warnings and monthly snapshots. Each snapshot includes a local-noon sample converted to UTC, active Mahadasha/Antardasha, and calculated transits. Month boundaries are anchored to the original day and clamped to each target month's last day.

The endpoint uses the local astronomical engine, sends no provider requests, writes no data, and serves the response with private no-store caching. See Swagger at `/api/v1/docs`. Browser preferences are illustrative pricing and are never a source of order amounts.

Before public launch, confirm the distribution and service obligations for the selected ephemeris. [Swiss Ephemeris licensing](https://www.astro.com/swisseph/swephprg.htm) and [Astronomy Engine MIT license](https://github.com/cosinekitty/astronomy/blob/master/LICENSE) document the respective terms.

