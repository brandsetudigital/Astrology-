"""Question classification and 19-module applicability router."""

from typing import Any

from app.core.enums import AstrologySystem, ProblemCategory

_KEYWORD_DOMAIN_MAP: dict[ProblemCategory, tuple[str, ...]] = {
    ProblemCategory.JOB: ("job", "naukri", "career", "promotion", "interview", "salary", "work", "office", "rozgar"),
    ProblemCategory.BUSINESS: ("business", "vyapar", "company", "startup", "partner", "profit", "loss", "dukaan"),
    ProblemCategory.FINANCE: ("money", "paisa", "wealth", "debt", "karz", "loan", "finance", "income"),
    ProblemCategory.MARRIAGE: ("marriage", "shaadi", "shadi", "vivah", "husband", "wife", "spouse", "divorce", "rishta"),
    ProblemCategory.RELATIONSHIP: ("love", "relationship", "partner", "breakup", "pyar"),
    ProblemCategory.EDUCATION: ("study", "exam", "education", "padhai", "college", "degree"),
    ProblemCategory.PROPERTY: ("house", "ghar", "property", "zameen", "vastu", "plot", "flat", "home"),
    ProblemCategory.HEALTH_CONCERNS: ("health", "bimari", "illness", "medical", "sehat", "stress"),
    ProblemCategory.FOREIGN_TRAVEL: ("foreign", "abroad", "visa", "videsh", "settle"),
    ProblemCategory.GRAHA_DOSHA: ("dosha", "manglik", "kaal sarp", "pitra", "sade sati", "rahu", "shani"),
    ProblemCategory.REMEDIES: ("upay", "remedy", "remedies", "puja", "mantra", "ratna", "gemstone", "rudraksha"),
    ProblemCategory.VASTU: ("vastu", "direction", "entrance", "kitchen", "floor plan"),
    ProblemCategory.DREAM_INTERPRETATION: ("dream", "sapna", "swapna"),
    ProblemCategory.NUMEROLOGY: ("numerology", "ank", "name spelling", "lucky number", "mulank", "bhagyank"),
    ProblemCategory.PALMISTRY: ("palm", "hastrekha", "hand", "hath", "face", "samudrik"),
}


def classify_question(question: str, existing_categories: list[str] | None = None) -> dict[str, Any]:
    """Deterministically classify a consultation question into domains and timing focus."""
    q_lower = (question or "").lower()
    detected: list[str] = list(existing_categories or [])
    for cat, keywords in _KEYWORD_DOMAIN_MAP.items():
        if any(kw in q_lower for kw in keywords) and cat.value not in detected:
            detected.append(cat.value)
    if not detected:
        detected.append(ProblemCategory.GENERAL_LIFE_ANALYSIS.value)

    asks_timing = any(w in q_lower for w in ("kab", "when", "date", "month", "year", "time", "muhurat", "period"))
    asks_remedy = any(w in q_lower for w in ("upay", "remedy", "remedies", "solution", "kya kare", "kya karna"))

    return {
        "domains": detected,
        "asks_timing": asks_timing,
        "asks_remedy": asks_remedy,
        "question_clean": (question or "").strip(),
    }


def select_applicable_modules(
    *,
    classification: dict[str, Any],
    analysis_mode: str = "all_applicable",
    has_birth_time: bool = True,
    has_palm_or_face_images: bool = False,
    has_image_consent: bool = False,
    has_partner_details: bool = False,
    has_vastu_inputs: bool = False,
    has_dream_description: bool = False,
    has_omen_description: bool = False,
) -> dict[AstrologySystem, dict[str, Any]]:
    """Evaluate all 19 Astrology modules and determine applicability & missing inputs."""
    domains = set(classification.get("domains", []))
    plan: dict[AstrologySystem, dict[str, Any]] = {}

    core_natal = {
        AstrologySystem.VEDIC,
        AstrologySystem.KP,
        AstrologySystem.JAIMINI,
        AstrologySystem.LAL_KITAB,
        AstrologySystem.WESTERN,
        AstrologySystem.CHINESE,
        AstrologySystem.JATAK,
        AstrologySystem.SIDDHANTA,
        AstrologySystem.SAMHITA,
        AstrologySystem.VARSHPHAL,
        AstrologySystem.NUMEROLOGY,
        AstrologySystem.PRASHNA,
    }

    for system in AstrologySystem:
        if system == AstrologySystem.NADI:
            plan[system] = {
                "run": False,
                "reason_status": "unavailable",
                "missing_inputs": ["licensed_nadi_manuscript_and_thumb_impression"],
                "note": "Nadi Astrology requires licensed palm-leaf manuscripts.",
            }
            continue

        if system == AstrologySystem.KUNDLI_MILAN:
            is_rel = bool(domains & {"marriage", "relationship"})
            if has_partner_details:
                plan[system] = {"run": True, "reason_status": "applicable", "missing_inputs": []}
            else:
                plan[system] = {
                    "run": False,
                    "reason_status": "needs_input" if is_rel else "not_applicable",
                    "missing_inputs": ["partner_birth_details"] if is_rel else [],
                    "note": "Partner birth details required for Kundli Milan." if is_rel else "Question does not involve partner compatibility.",
                }
            continue

        if system == AstrologySystem.SAMUDRIK:
            is_palm = "palmistry" in domains or has_palm_or_face_images
            if has_palm_or_face_images and has_image_consent:
                plan[system] = {"run": True, "reason_status": "applicable", "missing_inputs": []}
            elif is_palm:
                missing = []
                if not has_palm_or_face_images:
                    missing.append("palm_or_face_image")
                if not has_image_consent:
                    missing.append("image_processing_consent")
                plan[system] = {
                    "run": False,
                    "reason_status": "needs_input",
                    "missing_inputs": missing,
                    "note": "Consented palm/face images required for Samudrik analysis.",
                }
            else:
                plan[system] = {"run": False, "reason_status": "not_applicable", "missing_inputs": [], "note": "No palm/face images provided."}
            continue

        if system == AstrologySystem.VASTU:
            is_vastu = bool(domains & {"property", "vastu"})
            if has_vastu_inputs:
                plan[system] = {"run": True, "reason_status": "applicable", "missing_inputs": []}
            else:
                plan[system] = {
                    "run": False,
                    "reason_status": "needs_input" if is_vastu else "not_applicable",
                    "missing_inputs": ["property_direction"] if is_vastu else [],
                    "note": "Property direction/layout required for Vastu Shastra." if is_vastu else "Question is not property/Vastu related.",
                }
            continue

        if system == AstrologySystem.SWAPNA:
            is_dream = "dream_interpretation" in domains
            if has_dream_description:
                plan[system] = {"run": True, "reason_status": "applicable", "missing_inputs": []}
            else:
                plan[system] = {
                    "run": False,
                    "reason_status": "needs_input" if is_dream else "not_applicable",
                    "missing_inputs": ["dream_description"] if is_dream else [],
                    "note": "Dream description required for Swapna Shastra." if is_dream else "No dream description reported.",
                }
            continue

        if system == AstrologySystem.NIMITTA:
            if has_omen_description:
                plan[system] = {"run": True, "reason_status": "applicable", "missing_inputs": []}
            else:
                plan[system] = {"run": False, "reason_status": "not_applicable", "missing_inputs": [], "note": "No omen/nimitta observation provided."}
            continue

        if system == AstrologySystem.MUHURAT:
            if classification.get("asks_timing") or "muhurat" in domains:
                plan[system] = {"run": True, "reason_status": "applicable", "missing_inputs": []}
            else:
                plan[system] = {"run": False, "reason_status": "not_applicable", "missing_inputs": [], "note": "Event-specific Muhurat not requested."}
            continue

        if system in core_natal:
            if analysis_mode == "core_only" and system not in {
                AstrologySystem.VEDIC,
                AstrologySystem.KP,
                AstrologySystem.NUMEROLOGY,
            }:
                plan[system] = {"run": False, "reason_status": "not_applicable", "missing_inputs": [], "note": "Skipped in core_only mode."}
            else:
                plan[system] = {"run": True, "reason_status": "applicable", "missing_inputs": [] if has_birth_time else ["exact_birth_time"]}

    return plan
