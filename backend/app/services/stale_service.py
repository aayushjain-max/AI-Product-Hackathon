import json
import logging
from typing import List, Dict, Any, Optional
from datetime import datetime
from sqlalchemy.orm import Session

from app.models.prospect import Prospect, PipelineStage
from app.models.activity import Activity
from app.models.email_sync import EmailThread
from app.models.stale_event import StaleEvent
from app.ai.stale_engine import analyze_stale_reason, evaluate_stale_triggers
from app.schemas.ai import StaleReasonResult

logger = logging.getLogger("nexus.stale_service")


async def get_or_evaluate_stale_reason(db: Session, prospect_id: int, organization_id: int) -> StaleReasonResult:
    """
    Retrieves or evaluates why a specific prospect is stale with evidence and LLM reasoning.
    """
    prospect = db.query(Prospect).filter(
        Prospect.id == prospect_id,
        Prospect.organization_id == organization_id
    ).first()
    if not prospect:
        raise ValueError(f"Prospect {prospect_id} not found")

    activities = db.query(Activity).filter(Activity.prospect_id == prospect.id).order_by(Activity.created_at.desc()).all()
    threads = db.query(EmailThread).filter(EmailThread.prospect_id == prospect.id).all()

    result = await analyze_stale_reason(prospect, activities, threads)

    # Persist or update stale event & prospect state
    prospect.is_stale = result.is_stale
    if result.is_stale:
        prospect.stale_reason_code = result.reason_code
        prospect.stale_reason = result.reason
        prospect.stale_severity = result.severity
        prospect.stale_evidence = json.dumps(result.evidence)
        prospect.stale_triggered_at = datetime.utcnow()

        # Log stale event record
        active_event = db.query(StaleEvent).filter(
            StaleEvent.prospect_id == prospect.id,
            StaleEvent.is_active == True
        ).first()

        if active_event:
            active_event.reason_code = result.reason_code or active_event.reason_code
            active_event.reason = result.reason or active_event.reason
            active_event.severity = result.severity
            active_event.evidence = json.dumps(result.evidence)
            active_event.recommended_action = result.recommended_action
            active_event.analysis_mode = result.analysis_mode
            active_event.model = result.model
        else:
            new_event = StaleEvent(
                organization_id=organization_id,
                prospect_id=prospect.id,
                reason_code=result.reason_code or "GENERAL_INACTIVITY",
                reason=result.reason or "No recent activity",
                severity=result.severity,
                is_active=True,
                evidence=json.dumps(result.evidence),
                recommended_action=result.recommended_action,
                analysis_mode=result.analysis_mode,
                model=result.model
            )
            db.add(new_event)
    else:
        prospect.stale_reason_code = None
        prospect.stale_reason = None
        # Mark active events as resolved
        active_events = db.query(StaleEvent).filter(
            StaleEvent.prospect_id == prospect.id,
            StaleEvent.is_active == True
        ).all()
        for ev in active_events:
            ev.is_active = False
            ev.resolved_at = datetime.utcnow()

    db.commit()
    return result


async def evaluate_all_stale_leads_for_org(db: Session, organization_id: int) -> Dict[str, Any]:
    """
    Evaluates stale status for all active prospects in an organization.
    """
    prospects = db.query(Prospect).filter(
        Prospect.organization_id == organization_id,
        Prospect.stage.notin_([PipelineStage.CLOSED_WON, PipelineStage.CLOSED_LOST])
    ).all()

    stale_count = 0
    breakdown: Dict[str, int] = {}

    for p in prospects:
        activities = db.query(Activity).filter(Activity.prospect_id == p.id).all()
        threads = db.query(EmailThread).filter(EmailThread.prospect_id == p.id).all()
        is_stale, code, reason, severity, evidence, action = evaluate_stale_triggers(p, activities, threads)

        p.is_stale = is_stale
        if is_stale:
            stale_count += 1
            p.stale_reason_code = code
            p.stale_reason = reason
            p.stale_severity = severity
            p.stale_evidence = json.dumps(evidence)
            breakdown[code or "OTHER"] = breakdown.get(code or "OTHER", 0) + 1
        else:
            p.stale_reason_code = None
            p.stale_reason = None

    db.commit()
    return {
        "total_evaluated": len(prospects),
        "stale_leads_count": stale_count,
        "reason_breakdown": breakdown
    }
