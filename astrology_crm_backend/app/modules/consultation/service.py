"""Astrologer review, approval (preserving AI drafts), consultation notes, and completion."""

import uuid
from datetime import UTC, datetime
from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.enums import CaseStatus, ReviewStatus
from app.core.exceptions import NotFoundError, ValidationError
from app.engines.combined_analysis.models import CombinedAnalysis
from app.modules.birth_profiles.models import CustomerBirthProfile
from app.modules.case_management.models import CaseStatusHistory
from app.modules.consultation.models import (
    AstrologerReview,
    ConsultationNote,
    ConsultationScript,
)
from app.modules.customer_problems.models import CustomerProblem
from app.modules.remedies.models import CustomerRemedy
from app.modules.users.models import User
from app.utils.access import ensure_case_access, ensure_customer_access
from app.utils.audit import record_audit_log

# Fields that Astrologers may manually refine in consultation prose (never planetary longitudes!)
_ALLOWED_MANUAL_FIELDS = {
    "combined_summary",
    "practical_next_steps",
    "past_period_analysis",
    "present_period_analysis",
    "future_traditional_themes",
    "common_findings",
    "conflicting_findings",
}


async def _get_target_analysis(
    db: AsyncSession, case_id: uuid.UUID, analysis_id: uuid.UUID | None
) -> CombinedAnalysis:
    stmt = select(CombinedAnalysis).where(CombinedAnalysis.case_id == case_id)
    if analysis_id is not None:
        stmt = stmt.where(CombinedAnalysis.id == analysis_id)
    else:
        stmt = stmt.order_by(CombinedAnalysis.analysis_version.desc()).limit(1)
    row = (await db.execute(stmt)).scalar_one_or_none()
    if row is None:
        raise NotFoundError(
            detail="No combined analysis found for this case",
            error_code="COMBINED_ANALYSIS_NOT_FOUND",
        )
    return row


async def submit_astrologer_review(
    db: AsyncSession,
    *,
    case_id: uuid.UUID,
    actor: User,
    decision: ReviewStatus,
    analysis_id: uuid.UUID | None = None,
    manual_corrections: dict[str, Any] | None = None,
    review_notes: str | None = None,
    ip_address: str | None = None,
) -> dict[str, Any]:
    """Record Astrologer review and manual edits separately while preserving original AI output."""
    case = await ensure_case_access(db, case_id, actor)
    analysis = await _get_target_analysis(db, case.id, analysis_id)

    if manual_corrections:
        disallowed = set(manual_corrections.keys()) - _ALLOWED_MANUAL_FIELDS
        if disallowed:
            raise ValidationError(
                detail=f"Cannot modify immutable calculated fields: {sorted(disallowed)}",
                error_code="IMMUTABLE_CALCULATION_FIELDS",
            )

    # Preserve original AI snapshot before applying approved manual text corrections
    original_snapshot = dict(analysis.response_payload)
    review_row = AstrologerReview(
        case_id=case.id,
        combined_analysis_id=analysis.id,
        reviewer_id=actor.id,
        decision=decision,
        original_ai_snapshot=original_snapshot,
        manual_corrections=manual_corrections,
        review_notes=review_notes,
        reviewed_at=datetime.now(UTC),
    )
    db.add(review_row)

    updated_payload = dict(analysis.response_payload)
    if manual_corrections:
        updated_payload["manual_corrections"] = manual_corrections
        for k, v in manual_corrections.items():
            updated_payload[k] = v
    updated_payload["review_status"] = decision.value
    if decision == ReviewStatus.APPROVED:
        updated_payload["approved_by"] = str(actor.id)
        analysis.approved_by = actor.id
        analysis.approved_at = datetime.now(UTC)

    analysis.review_status = decision
    analysis.response_payload = updated_payload

    await record_audit_log(
        db,
        actor_user_id=actor.id,
        action="consultation.analysis_reviewed",
        resource_type="combined_analysis",
        resource_id=analysis.id,
        ip_address=ip_address,
        details={"case_id": str(case.id), "decision": decision.value},
    )
    await db.commit()
    await db.refresh(review_row)
    return {
        "review_id": str(review_row.id),
        "case_id": str(case.id),
        "combined_analysis_id": str(analysis.id),
        "decision": decision.value,
        "approved_by": str(analysis.approved_by) if analysis.approved_by else None,
        "reviewed_at": review_row.reviewed_at.isoformat(),
    }


async def approve_case_consultation(
    db: AsyncSession,
    *,
    case_id: uuid.UUID,
    actor: User,
    analysis_id: uuid.UUID | None = None,
    approve_draft_remedies: bool = True,
    review_notes: str | None = None,
    ip_address: str | None = None,
) -> dict[str, Any]:
    """Approve the latest combined analysis and optionally approve case remedies."""
    review_res = await submit_astrologer_review(
        db,
        case_id=case_id,
        actor=actor,
        decision=ReviewStatus.APPROVED,
        analysis_id=analysis_id,
        review_notes=review_notes or "Approved by Astrologer",
        ip_address=ip_address,
    )
    case = await ensure_case_access(db, case_id, actor)

    approved_remedy_count = 0
    if approve_draft_remedies:
        rem_rows = (
            await db.execute(
                select(CustomerRemedy).where(
                    CustomerRemedy.case_id == case.id,
                    CustomerRemedy.approval_status == ReviewStatus.DRAFT,
                )
            )
        ).scalars().all()
        now = datetime.now(UTC)
        for r in rem_rows:
            r.approval_status = ReviewStatus.APPROVED
            r.reviewed_by = actor.id
            r.reviewed_at = now
            approved_remedy_count += 1

    if case.case_status in (
        CaseStatus.ANALYSIS_COMPLETED,
        CaseStatus.REVIEW_PENDING,
        CaseStatus.ANALYSIS_IN_PROGRESS,
    ):
        prev = case.case_status
        case.case_status = CaseStatus.REMEDIES_APPROVED
        case.reviewed_at = datetime.now(UTC)
        db.add(
            CaseStatusHistory(
                case_id=case.id,
                from_status=prev,
                to_status=CaseStatus.REMEDIES_APPROVED,
                changed_by=actor.id,
                reason="Astrologer approved combined analysis and remedies",
            )
        )

    await db.commit()
    return {**review_res, "approved_remedies_count": approved_remedy_count}


async def record_consultation_note(
    db: AsyncSession,
    *,
    case_id: uuid.UUID,
    actor: User,
    summary_notes: str,
    language: str = "hinglish",
    customer_feedback: str | None = None,
    action_items: list[str] | None = None,
    duration_minutes: int | None = None,
) -> dict[str, Any]:
    """Save Astrologer consultation notes after explaining findings to the customer."""
    case = await ensure_case_access(db, case_id, actor)
    note = ConsultationNote(
        case_id=case.id,
        astrologer_id=actor.id,
        language=language,
        summary_notes=summary_notes,
        customer_feedback=customer_feedback,
        action_items=action_items or [],
        consultation_duration_minutes=duration_minutes,
    )
    db.add(note)
    await db.commit()
    await db.refresh(note)
    return {
        "id": str(note.id),
        "case_id": str(case.id),
        "astrologer_id": str(actor.id),
        "language": note.language,
        "summary_notes": note.summary_notes,
        "customer_feedback": note.customer_feedback,
        "action_items": note.action_items or [],
        "consultation_duration_minutes": note.consultation_duration_minutes,
        "consultation_datetime": note.consultation_datetime.isoformat(),
    }


async def complete_case_consultation(
    db: AsyncSession,
    *,
    case_id: uuid.UUID,
    actor: User,
    completion_notes: str | None = None,
    ip_address: str | None = None,
) -> dict[str, Any]:
    """Mark an approved consultation case as CONSULTATION_COMPLETED."""
    case = await ensure_case_access(db, case_id, actor)
    approved = (
        await db.execute(
            select(CombinedAnalysis.id).where(
                CombinedAnalysis.case_id == case.id,
                CombinedAnalysis.review_status == ReviewStatus.APPROVED,
            ).limit(1)
        )
    ).scalar_one_or_none()
    if approved is None:
        raise ValidationError(
            detail="Combined analysis must be approved by an Astrologer before completing consultation",
            error_code="APPROVAL_REQUIRED",
        )

    prev = case.case_status
    if prev != CaseStatus.CONSULTATION_COMPLETED:
        case.case_status = CaseStatus.CONSULTATION_COMPLETED
        case.consultation_completed_at = datetime.now(UTC)
        db.add(
            CaseStatusHistory(
                case_id=case.id,
                from_status=prev,
                to_status=CaseStatus.CONSULTATION_COMPLETED,
                changed_by=actor.id,
                reason=completion_notes or "Consultation completed by Astrologer",
            )
        )
    await record_audit_log(
        db,
        actor_user_id=actor.id,
        action="consultation.completed",
        resource_type="customer_case",
        resource_id=case.id,
        ip_address=ip_address,
    )
    await db.commit()
    return {"case_id": str(case.id), "case_status": case.case_status.value}


def _serialize_consultation_script(row: ConsultationScript) -> dict[str, Any]:
    return {
        "id": str(row.id),
        "case_id": str(row.case_id),
        "customer_id": str(row.customer_id),
        "life_analysis_run_id": str(row.life_analysis_run_id) if row.life_analysis_run_id else None,
        "calculation_run_id": str(row.calculation_run_id) if row.calculation_run_id else None,
        "language": row.language,
        "situation_summary": row.situation_summary,
        "reported_problems": row.reported_problems,
        "calculation_findings": row.calculation_findings,
        "traditional_interpretations": row.traditional_interpretations,
        "method_differences": row.method_differences,
        "confirmation_questions": row.confirmation_questions,
        "missing_information": row.missing_information,
        "explanation_order": row.explanation_order,
        "approved_remedies": row.approved_remedies,
        "practical_guidance": row.practical_guidance,
        "follow_up_points": row.follow_up_points,
        "customer_friendly_script": row.customer_friendly_script,
        "review_status": row.review_status.value,
        "reviewed_by": str(row.reviewed_by) if row.reviewed_by else None,
        "approved_by": str(row.approved_by) if row.approved_by else None,
        "approved_at": row.approved_at.isoformat() if row.approved_at else None,
        "created_at": row.created_at.isoformat(),
    }


async def generate_consultation_script_for_case(
    db: AsyncSession,
    *,
    case_id: uuid.UUID,
    actor: User,
    language: str | None = None,
    ip_address: str | None = None,
) -> dict[str, Any]:
    """Build Section 14 Internal Astrologer Consultation Assistant briefing + customer phone script (DRAFT)."""
    from app.modules.life_analysis.models import LifeAnalysisRun
    from app.modules.vedic.service import get_case_astrology_results

    case = await ensure_case_access(db, case_id, actor)
    customer = await ensure_customer_access(db, case.customer_id, actor)
    eff_lang = (language or case.consultation_language or customer.preferred_language or "hinglish").lower()
    is_hi = eff_lang in ("hi", "hindi")

    latest_life = (
        await db.execute(
            select(LifeAnalysisRun)
            .where(LifeAnalysisRun.case_id == case.id)
            .order_by(LifeAnalysisRun.version.desc())
            .limit(1)
        )
    ).scalar_one_or_none()

    calc_res = await get_case_astrology_results(db, case_id=case.id, actor=actor)
    vedic = (calc_res.get("individual_module_results") or {}).get("vedic", {}).get("data") or {}
    dasha = vedic.get("vimshottari_dasha") or {}
    cur_maha = (dasha.get("current_mahadasha") or {}).get("lord") or "Unknown"
    cur_antar = (dasha.get("current_antardasha") or {}).get("lord") or "Unknown"
    lagna = vedic.get("lagna") or "Omitted"
    rashi = vedic.get("janam_rashi") or "Unknown"
    nak = vedic.get("janam_nakshatra") or "Unknown"

    problems = (
        await db.execute(select(CustomerProblem).where(CustomerProblem.customer_id == customer.id))
    ).scalars().all()
    rep_probs = [
        {"category": p.category.value, "title": p.problem_title, "question": p.customer_question}
        for p in problems
    ]

    remedy_rows = (
        await db.execute(
            select(CustomerRemedy).where(
                CustomerRemedy.case_id == case.id,
                CustomerRemedy.approval_status != ReviewStatus.REJECTED,
            )
        )
    ).scalars().all()
    rem_list = [
        {
            "id": str(r.id),
            "remedy_name": r.remedy_name,
            "approval_status": r.approval_status.value,
            "precautions": r.precautions,
        }
        for r in remedy_rows
    ]

    life_payload = latest_life.response_payload if latest_life else {}
    missing_info = list(life_payload.get("missing_inputs") or [])
    method_diffs = list(life_payload.get("conflicting_findings") or [])

    if is_hi:
        situation_summary = (
            f"ग्राहक {customer.full_name} (जन्म: {customer.date_of_birth}, स्थान: {customer.birth_place or 'अज्ञात'}) ने "
            f"{len(rep_probs)} विषय पर परामर्श माँगा है। वर्तमान में {cur_maha} महादशा व {cur_antar} अंतरदशा सक्रिय है।"
        )
        calc_findings = [
            f"लग्न: {lagna} | जन्म राशि: {rashi} | नक्षत्र: {nak}",
            f"सक्रिय विंशोत्तरी दशा: {cur_maha} / {cur_antar}",
        ]
        trad_interps = [
            "दशा एवं गोचर के अनुसार धैर्य, नियमित प्रयास और प्राथमिकता-निर्धारण से चरणबद्ध सुधार संभावित है।",
            "कोई भी पूर्व अनदेखी व्यक्तिगत घटना (दुर्घटना/हानि/रोग) अपनी ओर से क्लेम न करें।",
        ]
        confirm_qs = [
            "क्या आपकी जन्म तिथि व जन्म समय का स्रोत अस्पताल रिकॉर्ड या पारिवारिक स्मृति है?",
            "पिछली अंतरदशा में आपके कार्यक्षेत्र या परिवार में क्या मुख्य वास्तविक बदलाव हुए थे?",
        ]
        expl_order = [
            "1. ग्राहक की वर्तमान स्थिति को सहानुभूति के साथ सुनें व तथ्यों की पुष्टि करें।",
            "2. कुंडली के प्रमुख बिंदुओं (लग्न, राशि, सक्रिय दशा) को सरल शब्दों में समझाएं।",
            "3. समस्या-आधारित व्यावहारिक 30-90 दिवसीय कार्ययोजना बताएं।",
            "4. अनुमोदित, निःशुल्क/सरल पारंपरिक उपाय बिना किसी भय या खरीद दबाव के समझाएं।",
            "5. अगले फॉलो-अप की तिथि व समीक्षा बिंदु तय करें।",
        ]
        prac_guidance = [
            "व्यावहारिक कदमों को हमेशा पारंपरिक उपायों के साथ मुख्य आधार बताएं।",
            "ग्राहक को महंगे रत्न या डर आधारित अनुष्ठान खरीदने के लिए कभी दबाव न डालें।",
        ]
        follow_up = ["30 दिनों बाद कार्ययोजना व मंत्र/अनुशासन की नियमितता की समीक्षा करें।"]
        spoken_script = (
            f"नमस्ते {customer.full_name} जी। आपकी जन्म कुंडली के अनुसार लग्न {lagna}, जन्म राशि {rashi} तथा नक्षत्र {nak} है, "
            f"और वर्तमान में {cur_maha} महादशा में {cur_antar} अंतरदशा चल रही है। "
            f"यह समय किसी डर का नहीं बल्कि सही दिशा, अनुशासन और धैर्य से आगे बढ़ने का है। "
            f"आइए पहले आपके मुख्य प्रश्न की पुष्टि करते हैं, फिर अगले 30–90 दिनों के व्यावहारिक कदम और सरल पारंपरिक उपाय साझा करते हैं।"
        )
    else:
        situation_summary = (
            f"Customer {customer.full_name} (DOB: {customer.date_of_birth}, Place: {customer.birth_place or 'N/A'}) raised "
            f"{len(rep_probs)} topic(s). Active Vimshottari period: {cur_maha} Mahadasha / {cur_antar} Antardasha."
        )
        calc_findings = [f"Lagna: {lagna} | Janam Rashi: {rashi} | Nakshatra: {nak}", f"Active Dasha: {cur_maha} / {cur_antar}"]
        trad_interps = [
            "Supportive, calm consultation framing: never claim unconfirmed past tragedies or guaranteed event dates."
        ]
        confirm_qs = [
            "Confirm exact source of birth time (hospital record vs approximate family recall).",
            "Confirm key actual transitions over the last 12-18 months.",
        ]
        expl_order = [
            "1. Empathetically acknowledge customer-reported problems and confirm facts.",
            "2. Explain natal Lagna/Rashi and active Dasha plainly without jargon.",
            "3. Walk through practical 30/90-day action steps first.",
            "4. Present Astrologer-approved simple traditional remedies without pressure or fear.",
            "5. Agree on follow-up timeline.",
        ]
        prac_guidance = ["Never pressure the customer to buy expensive gemstones/rituals; emphasize practical effort."]
        follow_up = ["Check in at 30 days on practical execution and comfort with suggested routine."]
        spoken_script = (
            f"Namaste {customer.full_name}. Aapki Janam Kundli ke hisab se Lagna {lagna}, Rashi {rashi}, aur Nakshatra {nak} hai, "
            f"aur abhi {cur_maha} Mahadasha / {cur_antar} Antardasha chal rahi hai. "
            f"Yeh samay ghabrane ka nahi, balki disciplined action plan aur simple balanced routine follow karne ka hai."
        )

    latest_bp = (
        await db.execute(
            select(CustomerBirthProfile)
            .where(CustomerBirthProfile.customer_id == customer.id)
            .order_by(CustomerBirthProfile.version.desc())
            .limit(1)
        )
    ).scalar_one_or_none()

    row = ConsultationScript(
        case_id=case.id,
        customer_id=customer.id,
        life_analysis_run_id=latest_life.id if latest_life else None,
        birth_profile_version=latest_bp.version if latest_bp else 1,
        calculation_run_id=uuid.UUID(calc_res["calculation_run_id"]) if calc_res.get("calculation_run_id") else None,
        language=eff_lang,
        situation_summary=situation_summary,
        reported_problems=rep_probs,
        calculation_findings=calc_findings,
        traditional_interpretations=trad_interps,
        method_differences=method_diffs,
        confirmation_questions=confirm_qs,
        missing_information=missing_info,
        explanation_order=expl_order,
        approved_remedies=rem_list,
        practical_guidance=prac_guidance,
        follow_up_points=follow_up,
        customer_friendly_script=spoken_script,
        review_status=ReviewStatus.DRAFT,
        reviewed_by=actor.id,
    )
    db.add(row)
    await record_audit_log(
        db,
        actor_user_id=actor.id,
        action="consultation.script_generated",
        resource_type="consultation_script",
        resource_id=row.id,
        ip_address=ip_address,
        details={"case_id": str(case.id), "language": eff_lang},
    )
    await db.commit()
    await db.refresh(row)
    return _serialize_consultation_script(row)


async def get_latest_consultation_script(
    db: AsyncSession, *, case_id: uuid.UUID, actor: User
) -> dict[str, Any]:
    """Fetch the latest ConsultationScript for an authorized case."""
    case = await ensure_case_access(db, case_id, actor)
    row = (
        await db.execute(
            select(ConsultationScript)
            .where(ConsultationScript.case_id == case.id)
            .order_by(ConsultationScript.created_at.desc())
            .limit(1)
        )
    ).scalar_one_or_none()
    if row is None:
        raise NotFoundError(detail="Consultation script not generated yet", error_code="CONSULTATION_SCRIPT_NOT_FOUND")
    return _serialize_consultation_script(row)


async def patch_consultation_script(
    db: AsyncSession,
    *,
    case_id: uuid.UUID,
    actor: User,
    situation_summary: str | None = None,
    customer_friendly_script: str | None = None,
    follow_up_points: list[str] | None = None,
    approve: bool = False,
    ip_address: str | None = None,
) -> dict[str, Any]:
    """Edit and optionally approve the latest ConsultationScript."""
    case = await ensure_case_access(db, case_id, actor)
    row = (
        await db.execute(
            select(ConsultationScript)
            .where(ConsultationScript.case_id == case.id)
            .order_by(ConsultationScript.created_at.desc())
            .limit(1)
        )
    ).scalar_one_or_none()
    if row is None:
        raise NotFoundError(detail="Consultation script not generated yet", error_code="CONSULTATION_SCRIPT_NOT_FOUND")

    if situation_summary is not None:
        row.situation_summary = situation_summary
    if customer_friendly_script is not None:
        row.customer_friendly_script = customer_friendly_script
    if follow_up_points is not None:
        row.follow_up_points = follow_up_points
    row.reviewed_by = actor.id
    if approve:
        row.review_status = ReviewStatus.APPROVED
        row.approved_by = actor.id
        row.approved_at = datetime.now(UTC)

    await record_audit_log(
        db,
        actor_user_id=actor.id,
        action="consultation.script_updated",
        resource_type="consultation_script",
        resource_id=row.id,
        ip_address=ip_address,
        details={"case_id": str(case.id), "approved": approve},
    )
    await db.commit()
    await db.refresh(row)
    return _serialize_consultation_script(row)
