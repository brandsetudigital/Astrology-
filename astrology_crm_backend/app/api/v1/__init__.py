"""API v1 router aggregating all CRM, Astrology, Integration, RAG, Remedies, Review, and Report routers."""

from fastapi import APIRouter

from app.api.v1.endpoints.system import router as system_router
from app.engines.ai_assistant.router import router as ai_assistant_router
from app.engines.knowledge_engine.router import router as knowledge_router
from app.integrations.astrology.router import router as integrations_router
from app.integrations.geocoding.router import router as locations_router
from app.modules.astrologer.router import router as astrologer_router
from app.modules.auth.router import router as auth_router
from app.modules.calls.router import router as calls_router
from app.modules.case_management.router import router as cases_router
from app.modules.commerce.router import router as commerce_router
from app.modules.consultation.router import router as consultation_router
from app.modules.customers.router import router as customers_router
from app.modules.ebooks.router import router as ebooks_router
from app.modules.follow_ups.router import router as follow_ups_router
from app.modules.life_analysis.router import router as life_analysis_router
from app.modules.remedies.router import router as remedies_router
from app.modules.reports.router import router as reports_router
from app.modules.samudrik.router import router as samudrik_router
from app.modules.telecaller.router import router as telecaller_router
from app.modules.vedic.report_preview import router as ebook_previews_router
from app.modules.vedic.router import router as astrology_router

api_v1_router = APIRouter()
api_v1_router.include_router(system_router)
api_v1_router.include_router(auth_router)
api_v1_router.include_router(customers_router)
api_v1_router.include_router(cases_router)
api_v1_router.include_router(calls_router)
api_v1_router.include_router(follow_ups_router)
api_v1_router.include_router(telecaller_router)
api_v1_router.include_router(astrologer_router)
api_v1_router.include_router(locations_router)
api_v1_router.include_router(astrology_router)
api_v1_router.include_router(samudrik_router)
api_v1_router.include_router(ai_assistant_router)
api_v1_router.include_router(knowledge_router)
api_v1_router.include_router(remedies_router)
api_v1_router.include_router(consultation_router)
api_v1_router.include_router(life_analysis_router)
api_v1_router.include_router(reports_router)
api_v1_router.include_router(ebooks_router)
api_v1_router.include_router(commerce_router)
api_v1_router.include_router(ebook_previews_router)
api_v1_router.include_router(integrations_router)
