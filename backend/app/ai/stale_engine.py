import json
from datetime import datetime, timedelta
from typing import Dict, Any, Optional, List, Tuple
from sqlalchemy.orm import Session

from app.ai.client import ai_client
from app.ai.security import format_untrusted_content
from app.ai.confidence import calculate_heuristic_confidence, calculate_composite_confidence, clamp_confidence
from app.models.prospect import Prospect, PipelineStage
from app.models.activity import Activity, ActivityType
from app.models.email_sync import EmailThread, EmailMessage, MessageDirection
from app.schemas.ai import StaleReasonResult


def evaluate_stale_triggers(
    prospect: Prospect,
    activities: List[Activity],
    threads: List[EmailThread]
) -> Tuple[bool, Optional[str], Optional[str], str, Dict[str, Any], Optional[str]]:
    """
    Deterministic rule engine that checks exact CRM activity and email timeline events.
    Returns: (is_stale, reason_code, deterministic_reason, severity, evidence, recommended_action)
    """
    now = datetime.utcnow()

    # Closed deals are never stale
    if prospect.stage in [PipelineStage.CLOSED_WON, PipelineStage.CLOSED_LOST]:
        return False, None, None, "low", {}, None

    # 1. Proposal sent with no response (High/Critical)
    if prospect.stage in [PipelineStage.PROPOSAL, PipelineStage.NEGOTIATION]:
        proposal_act = next((a for a in activities if "proposal" in a.title.lower() or "pricing" in a.title.lower() or a.type == ActivityType.PIPELINE_CHANGE), None)
        days_waiting = (now - prospect.last_contacted_at).days if prospect.last_contacted_at else ((now - proposal_act.created_at).days if proposal_act else ((now - prospect.updated_at).days if prospect.updated_at else 5))
        if days_waiting >= 3 or prospect.is_stale:
            days_count = max(3, days_waiting)
            evidence = {
                "proposal_stage_since": (prospect.last_contacted_at or (proposal_act.created_at if proposal_act else now)).isoformat(),
                "days_unanswered": days_count,
                "deal_value": prospect.deal_value,
                "stage": prospect.stage.value
            }
            return (
                True,
                "PROPOSAL_NO_RESPONSE",
                f"Proposal was sent {days_count} days ago and no response has been received.",
                "critical" if prospect.deal_value >= 40000 else "high",
                evidence,
                "Send executive proposal follow-up email addressing common procurement questions."
            )

    # 2. Unanswered Outbound Email
    unanswered_thread = next((t for t in threads if t.unanswered and t.last_message_direction == MessageDirection.OUTBOUND), None)
    if unanswered_thread:
        days_since_email = (now - unanswered_thread.last_message_at).days
        if days_since_email >= 3:
            evidence = {
                "email_subject": unanswered_thread.subject,
                "sent_at": unanswered_thread.last_message_at.isoformat(),
                "days_elapsed": days_since_email,
                "external_thread_id": unanswered_thread.external_thread_id
            }
            return (
                True,
                "UNANSWERED_OUTBOUND_EMAIL",
                f"Outbound email '{unanswered_thread.subject}' has gone unanswered for {days_since_email} days.",
                "high" if days_since_email >= 6 else "medium",
                evidence,
                "Follow up via phone call or send a brief check-in email."
            )

    # 3. Meeting / Demo completed with no follow-up within 24-48 hours
    recent_meeting = next((a for a in activities if a.type == ActivityType.MEETING and a.completed_at and (now - a.completed_at).days >= 1), None)
    if recent_meeting:
        subsequent = [a for a in activities if a.created_at > recent_meeting.completed_at and a.id != recent_meeting.id]
        if not subsequent:
            days_since_meeting = (now - recent_meeting.completed_at).days
            evidence = {
                "meeting_title": recent_meeting.title,
                "meeting_completed_at": recent_meeting.completed_at.isoformat(),
                "hours_since_meeting": days_since_meeting * 24
            }
            return (
                True,
                "POST_MEETING_FOLLOWUP_MISSING",
                f"Sales meeting '{recent_meeting.title}' was completed {days_since_meeting} day(s) ago with no recorded follow-up.",
                "high",
                evidence,
                "Deliver meeting recap notes, solution overview, and scheduled next milestone."
            )

    # 4. Overdue Task / Next Action
    if prospect.next_action_due and not prospect.next_action_completed:
        if prospect.next_action_due < now:
            overdue_days = (now - prospect.next_action_due).days
            evidence = {
                "action_title": prospect.next_action or prospect.next_action_recommendation,
                "due_date": prospect.next_action_due.isoformat(),
                "days_overdue": overdue_days + 1
            }
            return (
                True,
                "OVERDUE_TASK",
                f"Scheduled action '{prospect.next_action or 'Follow-up'}' is overdue by {overdue_days + 1} day(s).",
                "medium" if overdue_days <= 3 else "high",
                evidence,
                f"Execute overdue action: {prospect.next_action or 'Reach out to stakeholder'}."
            )

    # 5. Prospect went silent after previously engaging (>2 touches, >8 days silence)
    if len(activities) >= 2 and prospect.last_contacted_at:
        days_silent = (now - prospect.last_contacted_at).days
        if days_silent >= 8:
            evidence = {
                "total_past_touchpoints": len(activities),
                "last_contacted_at": prospect.last_contacted_at.isoformat(),
                "days_silent": days_silent
            }
            return (
                True,
                "SILENT_AFTER_ENGAGEMENT",
                f"Prospect was previously active ({len(activities)} interactions) but has been silent for {days_silent} days.",
                "high",
                evidence,
                "Initiate re-engagement touchpoint with updated ROI case study or new feature highlight."
            )

    # 6. Fallback General Inactivity
    if not prospect.last_contacted_at or (now - prospect.last_contacted_at).days >= 14:
        days_inactive = (now - prospect.last_contacted_at).days if prospect.last_contacted_at else 14
        evidence = {
            "days_inactive": days_inactive,
            "stage": prospect.stage.value
        }
        return (
            True,
            "INACTIVITY_THRESHOLD_EXCEEDED",
            f"No recorded touchpoints or timeline activity for {days_inactive} days.",
            "medium",
            evidence,
            "Check in with prospect to validate current evaluation priorities."
        )

    return False, None, None, "low", {}, None


async def analyze_stale_reason(
    prospect: Prospect,
    activities: List[Activity],
    threads: Optional[List[EmailThread]] = None
) -> StaleReasonResult:
    """
    Evaluates whether a prospect is stale using deterministic triggers,
    and enriches the explanation with the LLM when available.
    Confidence is derived from verified evidence items.
    """
    threads_list = threads or []
    is_stale, code, det_reason, severity, evidence, action = evaluate_stale_triggers(prospect, activities, threads_list)

    if not is_stale:
        dyn_conf = calculate_heuristic_confidence(
            categories_matched=len(activities),
            signal_count=len(threads_list),
            content_length=100
        )
        return StaleReasonResult(
            is_stale=False,
            reason_code=None,
            reason="Account is actively progressing with healthy engagement cadence.",
            severity="low",
            evidence={},
            recommended_action=None,
            analysis_mode="heuristic",
            model="crm-deterministic-engine",
            confidence=dyn_conf,
            timestamp=datetime.utcnow().isoformat()
        )

    evidence_str = format_untrusted_content(json.dumps(evidence), label="stale account evidence")

    # LLM Enrichment with deterministic evidence context
    prompt = f"""
    Explain why this sales prospect has become stale and generate a rescue recommendation:
    Prospect: {prospect.first_name} {prospect.last_name} ({prospect.title or 'Stakeholder'})
    Company: {prospect.company}
    Stage: {prospect.stage.value}
    Deal Value: ${prospect.deal_value}
    Deterministic Stale Trigger: {code}
    Baseline Reason: {det_reason}
    Evidence:
    {evidence_str}
    Baseline Action: {action}

    Output JSON with:
    - reason (concise, professional 1-2 sentence explanation of why this lead is stale and the business risk)
    - recommended_action (actionable advice for the sales rep to re-engage today)
    - severity ('critical', 'high', 'medium', 'low')
    - confidence (float 0.0 to 1.0)
    """

    res, mode, model, fallback_reason, raw_conf = await ai_client.generate_json(prompt)
    if mode == "llm" and res and "reason" in res:
        try:
            comp_conf = calculate_composite_confidence(
                llm_reported_conf=raw_conf or res.get("confidence"),
                evidence_count=len(evidence),
                content_length=len(str(evidence))
            )
            return StaleReasonResult(
                is_stale=True,
                reason_code=code,
                reason=res.get("reason", det_reason),
                severity=res.get("severity", severity),
                evidence=evidence,
                recommended_action=res.get("recommended_action", action),
                analysis_mode="llm",
                model=model,
                fallback_reason=None,
                confidence=comp_conf,
                timestamp=datetime.utcnow().isoformat(),
                triggered_at=datetime.utcnow().isoformat()
            )
        except Exception:
            pass

    dyn_conf = calculate_heuristic_confidence(
        categories_matched=len(evidence),
        signal_count=len(activities) + len(threads_list),
        content_length=len(str(evidence)),
        is_direct_intent_match=True
    )

    return StaleReasonResult(
        is_stale=True,
        reason_code=code,
        reason=det_reason,
        severity=severity,
        evidence=evidence,
        recommended_action=action,
        analysis_mode="heuristic",
        model="crm-deterministic-engine",
        fallback_reason=fallback_reason,
        confidence=dyn_conf,
        timestamp=datetime.utcnow().isoformat(),
        triggered_at=datetime.utcnow().isoformat()
    )
