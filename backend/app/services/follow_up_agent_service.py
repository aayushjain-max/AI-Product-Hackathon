import json
import logging
from typing import List, Optional, Dict, Any, Tuple
from datetime import datetime, timedelta
from sqlalchemy.orm import Session

from app.models.prospect import Prospect, PipelineStage
from app.models.commitment import Commitment, CommitmentOwner, CommitmentStatus
from app.models.recommendation import Recommendation, RecommendationFeedback, FeedbackStatus
from app.models.activity import Activity, ActivityType, ActivityStatus
from app.models.call import Call
from app.schemas.follow_up import (
    CommitmentCreate,
    CommitmentUpdate,
    CommitmentResponse,
    FollowUpRecommendationResponse,
    FollowUpQueueItem,
    FollowUpQueueResponse,
    FollowUpFeedbackRequest,
    FollowUpSnoozeRequest
)
from app.ai.follow_up_agent import follow_up_agent
from app.ai.adaptive_learning import compute_rep_preferences

logger = logging.getLogger("nexus.follow_up_service")


def parse_commitment_due_date(due_val: Any, now: Optional[datetime] = None) -> Optional[datetime]:
    """
    Parses natural language date strings or ISO strings into structured datetime objects.
    """
    if due_val is None:
        return None

    if isinstance(due_val, datetime):
        return due_val

    if not isinstance(due_val, str) or not due_val.strip():
        return None

    now = now or datetime.utcnow()
    val = due_val.strip().lower()

    # ISO Format parsing
    try:
        return datetime.fromisoformat(due_val.replace("Z", "+00:00")).replace(tzinfo=None)
    except Exception:
        pass

    # Relative text expressions
    if "today" in val or "eod" in val or "end of day" in val:
        return now.replace(hour=18, minute=0, second=0, microsecond=0)
    elif "tomorrow" in val or "24 hour" in val or "24h" in val:
        return now + timedelta(days=1)
    elif "in 2 days" in val or "48 hour" in val or "48h" in val or "2 days" in val:
        return now + timedelta(days=2)
    elif "in 3 days" in val or "3 days" in val or "72 hour" in val:
        return now + timedelta(days=3)
    elif "friday" in val:
        days_ahead = (4 - now.weekday()) % 7
        if days_ahead == 0:
            days_ahead = 7
        return now + timedelta(days=days_ahead)
    elif "next week" in val or "in a week" in val or "7 days" in val:
        return now + timedelta(days=7)
    elif "next month" in val:
        return now + timedelta(days=30)
    elif "q1" in val or "q2" in val or "q3" in val or "q4" in val:
        return now + timedelta(days=60)
    elif "asap" in val or "immediate" in val:
        return now + timedelta(days=1)

    return None


def save_extracted_commitments(
    db: Session,
    ai_res: Any,
    prospect_id: int,
    organization_id: int,
    user_id: Optional[int] = None,
    source_type: str = "call",
    source_id: Optional[str] = None,
    source_timestamp: Optional[datetime] = None,
    call_id: Optional[int] = None,
    activity_id: Optional[int] = None
) -> List[Commitment]:
    """
    Extracts and stores explicit commitments into the database from calls, emails, or meetings.
    Supports structured extraction from LLMs and rule-based heuristic extraction.
    """
    now = datetime.utcnow()
    is_llm_mode = getattr(ai_res, "analysis_mode", "") == "llm"
    fallback_used = not is_llm_mode or bool(getattr(ai_res, "fallback_reason", None))
    extraction_source = "llm" if is_llm_mode and not fallback_used else "fallback"

    commits_to_create = []

    # 1. Structured extraction
    raw_structured = getattr(ai_res, "structured_commitments", None) or []
    if isinstance(raw_structured, list) and len(raw_structured) > 0:
        for item in raw_structured:
            if isinstance(item, dict):
                commits_to_create.append({
                    "action": item.get("action") or item.get("title") or "Follow-up commitment",
                    "owner": item.get("owner", "sales_rep"),
                    "due_date_str": item.get("due_date_str") or item.get("due_date"),
                    "confidence": float(item["confidence"]) if item.get("confidence") is not None else getattr(ai_res, "confidence", None),
                    "evidence": item.get("evidence"),
                    "extraction_source": item.get("extraction_source") or extraction_source
                })

    # 2. String list fallback if structured was empty
    if not commits_to_create:
        raw_list = getattr(ai_res, "commitments", None) or getattr(ai_res, "important_commitments", None) or []
        if isinstance(raw_list, list) and len(raw_list) > 0:
            for c_str in raw_list:
                if not isinstance(c_str, str) or not c_str.strip():
                    continue
                c_clean = c_str.strip()
                c_lower = c_clean.lower()
                detected_date_str = None
                if "tomorrow" in c_lower or "24h" in c_lower:
                    detected_date_str = "tomorrow"
                elif "next week" in c_lower:
                    detected_date_str = "next week"
                elif "friday" in c_lower:
                    detected_date_str = "friday"
                elif "48 hour" in c_lower or "2 days" in c_lower:
                    detected_date_str = "in 48 hours"
                elif "3 days" in c_lower:
                    detected_date_str = "in 3 days"

                fallback_conf = getattr(ai_res, "confidence", None)
                commits_to_create.append({
                    "action": c_clean,
                    "owner": "prospect" if ("prospect" in c_lower or "client" in c_lower or "they will" in c_lower or "customer" in c_lower) else "sales_rep",
                    "due_date_str": detected_date_str,
                    "confidence": fallback_conf,
                    "evidence": c_clean,
                    "extraction_source": "fallback"
                })

    created_commitments: List[Commitment] = []

    for item in commits_to_create:
        action_text = str(item.get("action", "Follow-up commitment")).strip()
        if not action_text:
            continue

        owner_str = str(item.get("owner", "sales_rep")).lower()
        owner_enum = CommitmentOwner.PROSPECT if "prospect" in owner_str or "client" in owner_str else CommitmentOwner.SALES_REP
        due_date = parse_commitment_due_date(item.get("due_date_str"), now)
        source_mode = item.get("extraction_source") or extraction_source
        confidence_val = item.get("confidence")
        if confidence_val is not None:
            try:
                confidence_val = float(confidence_val)
            except (ValueError, TypeError):
                confidence_val = None

        # Determine initial status based on due date
        status_val = CommitmentStatus.PENDING
        if due_date:
            if due_date < now:
                status_val = CommitmentStatus.OVERDUE
            elif (due_date - now).total_seconds() <= 86400:
                status_val = CommitmentStatus.DUE_SOON

        # Avoid exact duplicate pending commitments for the same action
        existing = db.query(Commitment).filter(
            Commitment.prospect_id == prospect_id,
            Commitment.action == action_text,
            Commitment.status.in_([CommitmentStatus.PENDING, CommitmentStatus.DUE_SOON, CommitmentStatus.OVERDUE])
        ).first()

        if not existing:
            commit = Commitment(
                organization_id=organization_id,
                prospect_id=prospect_id,
                user_id=user_id,
                call_id=call_id,
                activity_id=activity_id,
                title=action_text,
                action=action_text,
                owner=owner_enum.value if hasattr(owner_enum, 'value') else str(owner_enum),
                source=source_type,
                source_type=source_type,
                extraction_source=source_mode,
                source_id=str(source_id) if source_id else None,
                source_timestamp=source_timestamp or now,
                due_date=due_date,
                status=status_val.value if hasattr(status_val, 'value') else str(status_val),
                confidence=confidence_val,
                evidence=item.get("evidence") or action_text
            )
            db.add(commit)
            created_commitments.append(commit)

    if created_commitments:
        db.commit()
        for c in created_commitments:
            db.refresh(c)

    return created_commitments


async def get_prioritized_follow_up_queue(
    db: Session,
    organization_id: int,
    user_id: Optional[int] = None,
    limit: int = 50
) -> FollowUpQueueResponse:
    """
    Generates and returns the continuously prioritized Follow-Up Queue across active prospects.
    Prioritizes prospects with active/overdue commitments and high-velocity opportunities.
    Sorted strictly by follow_up_urgency_score (Critical -> High -> Medium -> Low).
    """
    now = datetime.utcnow()

    # 1. Prospects with active commitments (overdue, due soon, pending)
    commit_prospect_ids = [
        r[0] for r in db.query(Commitment.prospect_id).filter(
            Commitment.organization_id == organization_id,
            Commitment.status.in_([CommitmentStatus.OVERDUE, CommitmentStatus.DUE_SOON, CommitmentStatus.PENDING])
        ).distinct().all()
    ]

    # 2. Query top active candidates
    base_query = db.query(Prospect).filter(
        Prospect.organization_id == organization_id,
        Prospect.stage.notin_([PipelineStage.CLOSED_WON, PipelineStage.CLOSED_LOST])
    )
    if user_id:
        base_query = base_query.filter((Prospect.owner_id == user_id) | (Prospect.owner_id == None))

    candidates: List[Prospect] = []
    if commit_prospect_ids:
        commit_prospects = base_query.filter(Prospect.id.in_(commit_prospect_ids)).all()
        candidates.extend(commit_prospects)

    seen_ids = {p.id for p in candidates}
    other_candidates = base_query.filter(~Prospect.id.in_(seen_ids) if seen_ids else True).order_by(
        Prospect.is_stale.desc(),
        Prospect.score.desc(),
        Prospect.deal_value.desc()
    ).limit(max(30, limit)).all()

    candidates.extend(other_candidates)
    prospects = candidates

    rep_prefs = compute_rep_preferences(db, user_id) if user_id else None

    items: List[FollowUpQueueItem] = []
    critical_count = 0
    high_count = 0
    overdue_commitments_count = 0
    due_today_count = 0
    snoozed_count = 0

    for p in prospects:
        try:
            # Check existing recommendation state in DB first
            rec_db = db.query(Recommendation).filter(
                Recommendation.prospect_id == p.id,
                Recommendation.is_active == True
            ).first()

            # Handle Snooze State & Expiration
            if rec_db and rec_db.status == "snoozed":
                if rec_db.snoozed_until and rec_db.snoozed_until > now:
                    # Recommendation is actively snoozed; exclude from active queue
                    snoozed_count += 1
                    continue
                else:
                    # Snooze has expired! Auto-reactivate and re-evaluate
                    rec_db.status = "pending"
                    rec_db.snoozed_until = None
                    db.commit()

            # Handle Completed / Dismissed State: Do not resurrect without qualifying new events
            if rec_db and rec_db.status in ["completed", "dismissed"]:
                # Check for new qualifying events since completion
                has_overdue_commits = db.query(Commitment).filter(
                    Commitment.prospect_id == p.id,
                    Commitment.status.in_([CommitmentStatus.OVERDUE, CommitmentStatus.DUE_SOON, CommitmentStatus.PENDING])
                ).first() is not None

                ref_time = rec_db.created_at or (now - timedelta(days=1))
                has_new_activity = db.query(Activity).filter(
                    Activity.prospect_id == p.id,
                    Activity.created_at > ref_time
                ).first() is not None

                has_new_call = db.query(Call).filter(
                    Call.prospect_id == p.id,
                    Call.recorded_at > ref_time
                ).first() is not None

                if not has_overdue_commits and not has_new_activity and not has_new_call:
                    continue  # Do not resurrect completed/dismissed recommendation

            # Generate or refresh recommendation
            rec_res = await follow_up_agent.generate_recommendation(
                db=db,
                prospect=p,
                rep_preferences=rep_prefs
            )

            # Ensure snoozed items are not accidentally included
            if rec_res.is_snoozed or (rec_res.status == "snoozed" and rec_res.snoozed_until):
                snoozed_count += 1
                continue

            queue_item = FollowUpQueueItem(**rec_res.model_dump())
            items.append(queue_item)

            if queue_item.priority == "critical":
                critical_count += 1
            elif queue_item.priority == "high":
                high_count += 1

            for c in queue_item.detected_commitments:
                if c.is_overdue:
                    overdue_commitments_count += 1
                elif c.status == CommitmentStatus.DUE_SOON:
                    due_today_count += 1

        except Exception as e:
            logger.error("Failed to generate follow-up recommendation for prospect %d: %s", p.id, e)

    # Sort queue by Urgency Score descending
    items.sort(key=lambda x: (x.follow_up_urgency_score, x.deal_value), reverse=True)

    return FollowUpQueueResponse(
        items=items[:limit],
        total=len(items),
        critical_count=critical_count,
        high_count=high_count,
        overdue_commitments_count=overdue_commitments_count,
        due_today_count=due_today_count,
        snoozed_count=snoozed_count
    )


async def get_prospect_follow_up_recommendation(
    db: Session,
    prospect_id: int,
    organization_id: int,
    user_id: Optional[int] = None,
    force_refresh: bool = False
) -> FollowUpRecommendationResponse:
    """
    Evaluates and returns the latest Follow-Up Recommendation and commitments for a specific prospect.
    """
    prospect = db.query(Prospect).filter(
        Prospect.id == prospect_id,
        Prospect.organization_id == organization_id
    ).first()
    if not prospect:
        raise ValueError(f"Prospect {prospect_id} not found")

    rep_prefs = compute_rep_preferences(db, user_id) if user_id else None
    return await follow_up_agent.generate_recommendation(db=db, prospect=prospect, rep_preferences=rep_prefs, force_refresh=force_refresh)


def list_commitments_service(
    db: Session,
    organization_id: int,
    prospect_id: Optional[int] = None,
    status_filter: Optional[str] = None
) -> List[CommitmentResponse]:
    """
    Lists commitments for an organization, optionally filtered by prospect and status.
    """
    now = datetime.utcnow()
    query = db.query(Commitment).filter(Commitment.organization_id == organization_id)
    if prospect_id:
        query = query.filter(Commitment.prospect_id == prospect_id)
    if status_filter:
        query = query.filter(Commitment.status == status_filter)

    commits = query.order_by(Commitment.due_date.asc(), Commitment.created_at.desc()).all()
    
    # Refresh statuses if overdue
    updated = False
    for c in commits:
        if c.status not in [CommitmentStatus.COMPLETED, CommitmentStatus.CANCELLED] and c.due_date:
            if c.due_date < now and c.status != CommitmentStatus.OVERDUE:
                c.status = CommitmentStatus.OVERDUE
                updated = True
            elif (c.due_date - now).total_seconds() <= 86400 and c.status != CommitmentStatus.DUE_SOON and c.due_date >= now:
                c.status = CommitmentStatus.DUE_SOON
                updated = True
    if updated:
        db.commit()

    return [
        CommitmentResponse(
            id=c.id,
            organization_id=c.organization_id,
            prospect_id=c.prospect_id,
            user_id=c.user_id,
            call_id=c.call_id,
            activity_id=c.activity_id,
            title=c.title,
            action=c.action,
            owner=c.owner,
            source_type=c.source_type,
            extraction_source=getattr(c, "extraction_source", "legacy") or "legacy",
            source_id=c.source_id,
            source_timestamp=c.source_timestamp,
            due_date=c.due_date,
            status=c.status,
            confidence=c.confidence,
            evidence=c.evidence,
            completed_at=c.completed_at,
            created_at=c.created_at,
            updated_at=c.updated_at,
            is_overdue=c.status in [CommitmentStatus.OVERDUE, "overdue"]
        )
        for c in commits
    ]


def create_commitment_service(
    db: Session,
    commitment_in: CommitmentCreate,
    organization_id: int,
    user_id: int
) -> CommitmentResponse:
    """
    Manually or programmatically creates a new commitment.
    """
    prospect = db.query(Prospect).filter(
        Prospect.id == commitment_in.prospect_id,
        Prospect.organization_id == organization_id
    ).first()
    if not prospect:
        raise ValueError("Prospect not found")

    commit = Commitment(
        organization_id=organization_id,
        prospect_id=commitment_in.prospect_id,
        user_id=user_id,
        call_id=commitment_in.call_id,
        activity_id=commitment_in.activity_id,
        title=commitment_in.title,
        action=commitment_in.action,
        owner=commitment_in.owner.value if hasattr(commitment_in.owner, 'value') else str(commitment_in.owner),
        source=commitment_in.source_type,
        source_type=commitment_in.source_type,
        extraction_source=commitment_in.extraction_source or "manual",
        source_id=commitment_in.source_id,
        source_timestamp=commitment_in.source_timestamp or datetime.utcnow(),
        due_date=commitment_in.due_date,
        status=commitment_in.status,
        confidence=commitment_in.confidence,
        evidence=commitment_in.evidence
    )
    db.add(commit)
    db.commit()
    db.refresh(commit)

    return CommitmentResponse(
        id=commit.id,
        organization_id=commit.organization_id,
        prospect_id=commit.prospect_id,
        user_id=commit.user_id,
        call_id=commit.call_id,
        activity_id=commit.activity_id,
        title=commit.title,
        action=commit.action,
        owner=commit.owner,
        source_type=commit.source_type,
        extraction_source=commit.extraction_source or "manual",
        source_id=commit.source_id,
        source_timestamp=commit.source_timestamp,
        due_date=commit.due_date,
        status=commit.status,
        confidence=commit.confidence,
        evidence=commit.evidence,
        completed_at=commit.completed_at,
        created_at=commit.created_at,
        updated_at=commit.updated_at,
        is_overdue=commit.status == CommitmentStatus.OVERDUE
    )


async def complete_commitment_service(
    db: Session,
    commitment_id: int,
    organization_id: int,
    user_id: int
) -> CommitmentResponse:
    """
    Marks a commitment as completed, logs completion activity, and triggers follow-up re-evaluation.
    """
    commit = db.query(Commitment).filter(
        Commitment.id == commitment_id,
        Commitment.organization_id == organization_id
    ).first()
    if not commit:
        raise ValueError(f"Commitment {commitment_id} not found")

    commit.status = CommitmentStatus.COMPLETED
    commit.completed_at = datetime.utcnow()

    # Log timeline Activity
    act = Activity(
        organization_id=organization_id,
        prospect_id=commit.prospect_id,
        user_id=user_id,
        type=ActivityType.TASK,
        status=ActivityStatus.COMPLETED,
        title=f"Completed Commitment: {commit.action}",
        description=f"Sales rep fulfilled commitment originally made in {commit.source_type}: '{commit.evidence or commit.action}'",
        source="system",
        completed_at=datetime.utcnow()
    )
    db.add(act)
    db.commit()
    db.refresh(commit)

    # Trigger re-evaluation of Follow-Up Recommendation
    try:
        prospect = db.query(Prospect).filter(Prospect.id == commit.prospect_id).first()
        if prospect:
            await follow_up_agent.generate_recommendation(db, prospect)
    except Exception as e:
        logger.warning("Re-evaluation after commitment completion failed: %s", e)

    return CommitmentResponse(
        id=commit.id,
        organization_id=commit.organization_id,
        prospect_id=commit.prospect_id,
        user_id=commit.user_id,
        call_id=commit.call_id,
        activity_id=commit.activity_id,
        title=commit.title,
        action=commit.action,
        owner=commit.owner,
        source_type=commit.source_type,
        source_id=commit.source_id,
        source_timestamp=commit.source_timestamp,
        due_date=commit.due_date,
        status=commit.status,
        confidence=commit.confidence,
        evidence=commit.evidence,
        completed_at=commit.completed_at,
        created_at=commit.created_at,
        updated_at=commit.updated_at,
        is_overdue=False
    )


def snooze_recommendation_service(
    db: Session,
    recommendation_id: int,
    days: int = 1,
    snooze_until: Optional[str] = None,
    organization_id: int = 1,
    preset: Optional[str] = None
) -> Dict[str, Any]:
    """
    Snoozes a follow-up recommendation until a future datetime.
    Supports presets: later_today (+4h), tomorrow (+1d), 3days (+3d), nextweek (+7d), custom datetime.
    """
    rec = db.query(Recommendation).filter(
        Recommendation.id == recommendation_id,
        Recommendation.organization_id == organization_id
    ).first()
    if not rec:
        raise ValueError(f"Recommendation {recommendation_id} not found")

    now = datetime.utcnow()
    if snooze_until:
        try:
            target_date = datetime.fromisoformat(snooze_until.replace("Z", "+00:00")).replace(tzinfo=None)
        except Exception:
            target_date = now + timedelta(days=days or 1)
    elif preset == "later_today":
        target_date = now + timedelta(hours=4)
    elif preset == "tomorrow":
        target_date = now + timedelta(days=1)
    elif preset == "3days":
        target_date = now + timedelta(days=3)
    elif preset == "nextweek":
        target_date = now + timedelta(days=7)
    else:
        target_date = now + timedelta(days=days or 1)

    rec.status = "snoozed"
    rec.snoozed_until = target_date
    rec.is_active = True
    db.commit()
    db.refresh(rec)

    return {
        "status": "snoozed",
        "recommendation_id": rec.id,
        "prospect_id": rec.prospect_id,
        "snoozed_until": target_date.isoformat()
    }


def dismiss_recommendation_service(
    db: Session,
    recommendation_id: int,
    organization_id: int
) -> Dict[str, Any]:
    """
    Dismisses a follow-up recommendation from the active queue.
    """
    rec = db.query(Recommendation).filter(
        Recommendation.id == recommendation_id,
        Recommendation.organization_id == organization_id
    ).first()
    if not rec:
        raise ValueError(f"Recommendation {recommendation_id} not found")

    rec.status = "dismissed"
    rec.is_active = False
    db.commit()

    return {
        "status": "dismissed",
        "recommendation_id": rec.id,
        "prospect_id": rec.prospect_id
    }


async def complete_recommendation_service(
    db: Session,
    recommendation_id: int,
    organization_id: int,
    user_id: int
) -> Dict[str, Any]:
    """
    Marks the recommendation as completed, completes ONLY related pending commitments associated
    with this recommendation (via commitments_json), and logs an activity.
    """
    rec = db.query(Recommendation).filter(
        Recommendation.id == recommendation_id,
        Recommendation.organization_id == organization_id
    ).first()
    if not rec:
        raise ValueError(f"Recommendation {recommendation_id} not found")

    rec.status = "completed"
    rec.snoozed_until = None
    
    # Complete ONLY commitments specifically associated with this recommendation
    completed_commitments = []
    if rec.commitments_json:
        try:
            target_ids = json.loads(rec.commitments_json)
            if isinstance(target_ids, list) and target_ids:
                matching_commits = db.query(Commitment).filter(
                    Commitment.id.in_(target_ids),
                    Commitment.prospect_id == rec.prospect_id,
                    Commitment.owner == CommitmentOwner.SALES_REP,
                    Commitment.status.in_([CommitmentStatus.PENDING, CommitmentStatus.OVERDUE, CommitmentStatus.DUE_SOON])
                ).all()
                for c in matching_commits:
                    c.status = CommitmentStatus.COMPLETED
                    c.completed_at = datetime.utcnow()
                    completed_commitments.append(c)
        except Exception as json_err:
            logger.warning("Failed to parse commitments_json on recommendation %d: %s", rec.id, json_err)

    # Log timeline Activity
    act = Activity(
        organization_id=organization_id,
        prospect_id=rec.prospect_id,
        user_id=user_id,
        type=ActivityType.TASK,
        status=ActivityStatus.COMPLETED,
        title=f"Completed Follow-up: {rec.action_title}",
        description=f"Action completed by sales rep: {rec.action_description or ''}",
        source="system",
        completed_at=datetime.utcnow()
    )
    db.add(act)

    prospect = db.query(Prospect).filter(Prospect.id == rec.prospect_id).first()
    if prospect:
        prospect.next_action_completed = True
        prospect.last_contacted_at = datetime.utcnow()

    db.commit()

    return {
        "status": "completed",
        "recommendation_id": rec.id,
        "prospect_id": rec.prospect_id,
        "completed_commitments_count": len(completed_commitments)
    }


def record_follow_up_feedback_service(
    db: Session,
    payload: FollowUpFeedbackRequest,
    organization_id: int,
    user_id: int
) -> Dict[str, Any]:
    """
    Records 👍/👎 feedback with category reason tags and notes for continuous adaptive learning.
    """
    rec = db.query(Recommendation).filter(
        Recommendation.id == payload.recommendation_id,
        Recommendation.organization_id == organization_id
    ).first()
    if not rec:
        raise ValueError(f"Recommendation {payload.recommendation_id} not found")

    feedback = db.query(RecommendationFeedback).filter(
        RecommendationFeedback.recommendation_id == rec.id
    ).first()

    status_enum = FeedbackStatus.ACCEPTED if payload.feedback_rating == "helpful" else FeedbackStatus.DISMISSED
    if payload.draft_edited:
        status_enum = FeedbackStatus.EDITED

    if not feedback:
        feedback = RecommendationFeedback(
            organization_id=organization_id,
            recommendation_id=rec.id,
            prospect_id=rec.prospect_id,
            user_id=user_id,
            recommendation_type=rec.recommendation_type,
            original_action=rec.action_title,
            final_action=payload.final_action or rec.action_title,
            status=status_enum,
            feedback_rating=payload.feedback_rating,
            feedback_reason=payload.feedback_reason,
            feedback_notes=payload.feedback_notes,
            draft_edited=payload.draft_edited,
            char_count_original=payload.char_count_original,
            char_count_final=payload.char_count_final
        )
        db.add(feedback)
    else:
        feedback.status = status_enum
        feedback.feedback_rating = payload.feedback_rating
        feedback.feedback_reason = payload.feedback_reason
        feedback.feedback_notes = payload.feedback_notes
        feedback.final_action = payload.final_action or feedback.final_action
        feedback.draft_edited = payload.draft_edited
        feedback.char_count_original = payload.char_count_original or feedback.char_count_original
        feedback.char_count_final = payload.char_count_final or feedback.char_count_final

    db.commit()
    db.refresh(feedback)

    return {
        "status": "feedback_recorded",
        "feedback_id": feedback.id,
        "rating": feedback.feedback_rating,
        "reason": feedback.feedback_reason,
        "recommendation_id": rec.id
    }
