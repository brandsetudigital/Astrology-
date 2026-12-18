# Implementation Status Matrix & Known Limitations

This document records the verified implementation status of every backend requirement in the Internal AI Astrology CRM Backend (`astrology_crm_backend/`), along with explicit blockers and unresolved external dependencies.

## 1. Core CRM & Platform Modules

| Domain | Status | Implementation Location | Notes |
|---|---|---|---|
| Core Config, DB, Security, RBAC | **Implemented** | `app/core/` | Argon2id (`argon2-cffi`), JWT + refresh token rotation, exactly 2 roles (`TELECALLER`, `ASTROLOGER`), structured JSON logging, audit logs. |
| Staff CLI Provisioning | **Implemented** | `scripts/create_staff.py` | Creates `TELECALLER` / `ASTROLOGER` accounts & resets passwords; no public registration. |
| Customers, Birth Profiles & Consents | **Implemented** | `app/modules/customers/`, `app/modules/birth_profiles/` | Duplicate mobile detection, versioned birth profiles, `zoneinfo` historical UTC offsets, separate `IMAGE_PROCESSING` & `DATA_PROCESSING` consents, private file uploads. |
| Customer Problems & Questions | **Implemented** | `app/modules/customer_problems/` | Factual problems & questions stored separately from astrological interpretations. |
| Case Management & Assignments | **Implemented** | `app/modules/case_management/`, `app/modules/case_assignments/` | Validated state-machine transitions, assignment & reassignment audit history, role-scoped access. |
| Calls, Follow-ups & Dashboards | **Implemented** | `app/modules/calls/`, `app/modules/follow_ups/`, `app/modules/telecaller/`, `app/modules/astrologer/` | Manual call logs, scheduled/overdue follow-ups, role-specific dashboards. |
| Celery & Background Jobs | **Implemented** | `app/workers/celery_app.py`, `app/workers/tasks.py`, `app/workers/models.py` | DB-tracked `BackgroundJob` (`GET /api/v1/jobs/{job_id}`) with Celery task wrapper. |
| Containerization | **Implemented** | `Dockerfile`, `docker-compose.yml` | PostgreSQL (`pgvector:pg16`), Redis 7, MinIO, FastAPI API, Celery worker. |

## 2. All 19 Astrology Modules + Remedies Engine

| # | Module / System | Status | Engine / Implementation | Notes & Conventions |
|---|---|---|---|---|
| 1 | Vedic / Parashari Astrology | **Implemented** | `app/modules/vedic/engine.py` | D1, Shodashavarga (D1–D60), Vimshottari Dasha, Shadbala, Ashtakavarga, Gochar, Yog & Dosha, North/South Indian SVG. |
| 2 | Jaimini Astrology | **Implemented** | `app/modules/jaimini/engine.py` | Chara Karakas, Karakamsha, Arudha Lagna, Upapada Lagna, Rashi Drishti, Chara Dasha. |
| 3 | KP Astrology | **Implemented** | `app/modules/kp/engine.py` | KP Ayanamsa, Placidus cusps, Cuspal Sub Lords, Significators, Ruling Planets, Horary 1–249. |
| 4 | Lal Kitab Astrology | **Implemented** | `app/modules/lal_kitab/engine.py` | Fixed-house chart, Pakka Ghar, Soya Hua Graha, Annual Varshphal rules. |
| 5 | Western / Hellenistic Astrology | **Implemented** | `app/modules/western/engine.py` | Tropical chart, aspects, transits, secondary progressions, Solar Return. |
| 6 | Chinese Astrology / BaZi | **Implemented** | `app/modules/chinese/engine.py` | Four Pillars (Solar Jieqi), Heavenly Stems, Earthly Branches, Five Elements, Luck Pillars. |
| 7 | Nadi Astrology | **Unavailable (Interface)** | `app/modules/vedic/router.py` (`/astrology/nadi`) | Returns `ModuleStatus.UNAVAILABLE` cleanly; requires licensed palm-leaf manuscripts and specialist access. |
| 8 | Siddhanta / Ganita Astrology | **Implemented** | `app/modules/siddhanta/engine.py` | Julian Day, Ayanamsa, obliquity, lunar phase, planetary ephemeris. |
| 9 | Samhita Astrology | **Implemented** | `app/modules/samhita/engine.py` | Planetary context + approved Brihat Samhita knowledge retrieval. |
| 10 | Jatak Shastra | **Implemented** | `app/modules/jatak/engine.py` | Natal Lagna, Moon/Sun signs, Nakshatra, dignities, strengths. |
| 11 | Prashna Shastra | **Implemented** | `app/modules/prashna/engine.py` | Question-time chart, Panchang, KP Horary support. |
| 12 | Muhurat Shastra | **Implemented** | `app/modules/muhurat/engine.py` | Date-range auspicious window selection with Panchang, Tara/Chandra Bala, Rahu Kaal exclusions. |
| 13 | Tajika / Varshphal | **Implemented** | `app/modules/varshphal/engine.py` | Exact Solar Return, Muntha, Varshesh, Tajika Yogas, Sahams. |
| 14 | Nimitta / Shakun Shastra | **Implemented** | `app/modules/samhita/engine.py` | Omen interpretation grounded in approved Nimitta knowledge chunks. |
| 15 | Swapna Shastra | **Implemented** | `app/modules/samhita/engine.py` | Symbolic dream interpretation grounded in approved Swapna knowledge chunks. |
| 16 | Kundli Milan | **Implemented** | `app/modules/vedic/engine.py` | 36-point Ashtakoot Gun Milan + Mangal Dosha & cancellation comparison. |
| 17 | Samudrik / Palmistry & Face | **Implemented (Consent-Gated)** | `app/engines/computer_vision/pipeline.py` | OpenCV quality checks + MediaPipe 21 hand landmarks & physical face landmarks; optional PyTorch crease model. |
| 18 | Vastu Shastra | **Implemented** | `app/modules/samhita/engine.py` | Directional mapping and room-zone compliance evaluation. |
| 19 | Numerology | **Implemented** | `app/modules/numerology/engine.py` | Chaldean, Pythagorean, Birth/Life Path/Name numbers, Personal Year/Month/Day, Business Name, Lo Shu Grid. |
| 20 | Personalized Remedies Engine | **Implemented** | `app/modules/remedies/service.py` | Verified rule-matched remedies, conflict detection, `hi`/`hinglish`/`en` localization, mandatory Astrologer approval. |

## 3. AI, Knowledge Base, Life Analysis & Reports

| Component | Status | Implementation Location | Notes |
|---|---|---|---|
| Knowledge Base & Hybrid RAG | **Implemented** | `app/engines/knowledge_engine/` | Source licensing metadata, PDF/text ingestion, prompt-injection sanitization, chunking, embeddings, `GET`/`POST /knowledge/search`, `GET /knowledge/rules/{rule_id}`. |
| Declarative Rule Engine | **Implemented** | `app/engines/rule_engine/service.py` | Evaluates structured JSON conditions safely (no `eval`/exec of stored code). |
| Combined Analysis & AI Assistant | **Implemented** | `app/engines/combined_analysis/`, `app/engines/ai_assistant/` | PII-scrubbed OpenAI integration with deterministic rule-grounded fallback when `OPENAI_API_KEY` is unset. |
| Sampoorna Jeevan Vishleshan | **Implemented** | `app/engines/life_analysis/`, `app/modules/life_analysis/` | Past/Present/Future (30d–5y+), Timing Windows, Problem/Question analysis, Success Guidance, Astrologer review/approve. |
| Consultation Review & PDF Reports | **Implemented** | `app/modules/consultation/`, `app/modules/reports/` | WeasyPrint HTML-to-PDF and `fpdf2`+`uharfbuzz` Devanagari vector PDFs; Telecallers blocked from unapproved drafts. |

## 4. Known Limitations & Unresolved Dependencies

1. **Swiss Ephemeris (`pyswisseph`) Licensing & Ephemeris Files**: `app/engines/astronomy/engine.py` supports `pyswisseph` with thread-safe locking (`_SWE_LOCK`) when installed and enabled, and falls back deterministically to `astronomy-engine` (`SWISS_EPHEMERIS_ENABLED=false` by default). Commercial Swiss Ephemeris licensing and `.se1` ephemeris files in `./ephemeris/` must be provisioned before enabling in production.
2. **Nadi Astrology Manuscripts**: No licensed Nadi palm-leaf dataset is bundled; `/api/v1/astrology/nadi` intentionally returns `ModuleStatus.UNAVAILABLE` rather than fabricating results.
3. **Custom Palmistry Line Segmentation Model**: `trained_models/palm_crease_unet.pt` is not bundled. Without a trained checkpoint, the CV pipeline reports OpenCV image quality and MediaPipe hand/face landmarks without fabricating palm lines.
4. **Scanned PDF OCR**: `extract_text_from_pdf` extracts embedded PDF text via `pypdf` and returns `OCR_REQUIRED` (`ocr_used=True`) for scanned image-only PDFs until an external OCR engine (e.g., Tesseract / cloud OCR) is connected.
5. **Optional External Paid Providers**: `AstrologyAPI`, `Prokerala`, `Free Astrology API`, `OpenAI`, `Google Geocoding`, `GeoNames`, telephony, and WhatsApp integrations remain dormant until valid credentials are supplied in `.env`.
6. **Database Schema Scope Note**: `migrations/env.py` imports existing `ebooks` and `commerce` ORM models from the repository for schema continuity, while all public customer endpoints and extra login roles remain disabled in `app/api/v1/__init__.py` (`TELECALLER` and `ASTROLOGER` only).
