import json
from typing import Optional, List
from datetime import datetime
from sqlalchemy.orm import Session
from app.models.call import Call, CallSentiment
from app.models.activity import Activity, ActivityType, ActivityStatus
from app.models.prospect import Prospect, PipelineStage
from app.schemas.call import CallCreate, CallUpdate
from app.schemas.ai import CallAnalysisAIResult


def get_all_calls(db: Session, limit: int = 50, organization_id: Optional[int] = 1) -> List[Call]:
    query = db.query(Call)
    if organization_id is not None:
        query = query.filter(Call.organization_id == organization_id)
    return query.order_by(Call.recorded_at.desc()).limit(limit).all()


def get_calls_for_prospect(db: Session, prospect_id: int, organization_id: Optional[int] = None) -> List[Call]:
    query = db.query(Call).filter(Call.prospect_id == prospect_id)
    if organization_id is not None:
        query = query.filter(Call.organization_id == organization_id)
    return query.order_by(Call.recorded_at.desc()).all()


def get_call_by_id(db: Session, call_id: int, organization_id: Optional[int] = None) -> Optional[Call]:
    query = db.query(Call).filter(Call.id == call_id)
    if organization_id is not None:
        query = query.filter(Call.organization_id == organization_id)
    return query.first()


def create_call(db: Session, call_in: CallCreate, user_id: int, organization_id: int = 1) -> Call:
    from app.ai.priority import recalculate_prospect_score

    call_data = call_in.model_dump()
    call_data["user_id"] = user_id
    call_data["organization_id"] = organization_id
    if not call_data.get("recorded_at"):
        call_data["recorded_at"] = datetime.utcnow()

    db_call = Call(**call_data)
    db.add(db_call)

    # Automatically log a corresponding Activity
    prospect = db.query(Prospect).filter(Prospect.id == call_in.prospect_id).first()
    if prospect:
        prospect.last_contacted_at = datetime.utcnow()
        activity = Activity(
            organization_id=organization_id,
            prospect_id=prospect.id,
            user_id=user_id,
            type=ActivityType.CALL,
            status=ActivityStatus.COMPLETED,
            title=f"Call: {db_call.title}",
            description=db_call.ai_summary or f"Call duration: {db_call.duration_seconds}s",
            completed_at=datetime.utcnow()
        )
        db.add(activity)
        db.flush()
        recalculate_prospect_score(db, prospect)

    db.commit()
    db.refresh(db_call)
    return db_call


def update_call(db: Session, call: Call, call_in: CallUpdate) -> Call:
    update_data = call_in.model_dump(exclude_unset=True)
    for field, value in update_data.items():
        setattr(call, field, value)
    db.commit()
    db.refresh(call)
    return call


def apply_ai_analysis_to_call(db: Session, call: Call, ai_result: CallAnalysisAIResult) -> Call:
    sent_str = (ai_result.sentiment or "neutral").lower()
    if sent_str == "positive":
        sentiment_enum = CallSentiment.POSITIVE
    elif sent_str == "negative":
        sentiment_enum = CallSentiment.NEGATIVE
    elif sent_str == "mixed":
        sentiment_enum = CallSentiment.MIXED
    else:
        sentiment_enum = CallSentiment.NEUTRAL

    call.ai_summary = ai_result.summary
    call.sentiment = sentiment_enum
    call.sentiment_score = ai_result.sentiment_score
    call.talk_ratio = ai_result.talk_ratio
    call.key_objections = json.dumps(ai_result.key_objections or ai_result.objections or [])
    call.action_items = json.dumps(ai_result.action_items or [])
    call.key_topics = json.dumps(ai_result.key_topics or ai_result.topics or [])
    call.customer_pain_points = json.dumps(ai_result.customer_pain_points or ai_result.pain_points or [])
    call.buyer_intent_signals = json.dumps(ai_result.buyer_intent_signals or ai_result.buying_signals or [])
    call.recommended_next_action = ai_result.recommended_next_action or ai_result.recommended_follow_up
    
    # Quality & Defensive Review tracking
    call.transcript_quality = ai_result.source_quality or "good"
    call.requires_review = ai_result.requires_review
    call.review_reason = ai_result.review_reason

    # Provenance tracking
    call.analysis_mode = ai_result.analysis_mode
    call.model = ai_result.analysis_model or ai_result.model
    call.confidence = ai_result.confidence
    call.fallback_reason = ai_result.fallback_reason

    # Save structured commitments
    from app.tasks.process_call import _save_extracted_commitments
    _save_extracted_commitments(
        db=db,
        ai_res=ai_result,
        prospect_id=call.prospect_id,
        organization_id=call.organization_id,
        user_id=call.user_id,
        call_id=call.id
    )

    # Also update prospect next_action, stage, sentiment conflict, intent
    prospect = db.query(Prospect).filter(Prospect.id == call.prospect_id).first()
    if prospect:
        prospect.last_contacted_at = datetime.utcnow()
        if ai_result.action_items:
            prospect.next_action_recommendation = ai_result.action_items[0]
            prospect.next_action = ai_result.action_items[0]
            prospect.next_action_source = "ai"
            prospect.next_action_completed = False
        if ai_result.summary:
            prospect.ai_summary = ai_result.summary
        if ai_result.sentiment:
            prospect.ai_sentiment = ai_result.sentiment
            if prospect.rep_sentiment and prospect.rep_sentiment.lower() != ai_result.sentiment.lower():
                prospect.sentiment_conflict = True

        prospect.deal_outcome = ai_result.deal_outcome
        prospect.change_type = ai_result.change_type
        prospect.change_magnitude = ai_result.change_magnitude
        prospect.sentiment_trend = ai_result.sentiment_trend
        prospect.evidence = json.dumps(ai_result.evidence or [])

        # Update historical sentiment array
        try:
            hist_sent = json.loads(prospect.sentiment_history) if prospect.sentiment_history else []
        except Exception:
            hist_sent = []
        hist_sent.append({
            "sentiment": ai_result.sentiment,
            "sentiment_score": ai_result.sentiment_score,
            "timestamp": datetime.utcnow().isoformat(),
            "source": "call"
        })
        prospect.sentiment_history = json.dumps(hist_sent[-20:])

        # Intent & Terminal Rejection handling
        is_terminal = (
            ai_result.deal_outcome in ["competitor_selected", "explicit_rejection", "soft_rejection", "budget_lost", "on_hold"] or
            ai_result.intent in ["rejection", "lost", "unsubscribe", "not_interested"] or
            ai_result.recommended_stage == PipelineStage.CLOSED_LOST
        )
        if is_terminal:
            prospect.ai_buying_intent = "rejection"
            prospect.stage = PipelineStage.CLOSED_LOST
        elif ai_result.deal_outcome in ["drastic_positive", "closed_won"] or ai_result.intent == "ready_to_buy" or any("budget approved" in s.lower() for s in (ai_result.buyer_intent_signals or [])):
            prospect.ai_buying_intent = "very_high"
            if ai_result.deal_outcome == "closed_won":
                prospect.stage = PipelineStage.CLOSED_WON
            elif ai_result.recommended_stage:
                prospect.stage = ai_result.recommended_stage
        elif ai_result.buyer_intent_signals or ai_result.buying_signals:
            prospect.ai_buying_intent = "high"
            if ai_result.recommended_stage and ai_result.recommended_stage != PipelineStage.CLOSED_LOST:
                prospect.stage = ai_result.recommended_stage
        elif ai_result.recommended_stage:
            prospect.stage = ai_result.recommended_stage

        # Update historical buying intent array
        try:
            hist_intent = json.loads(prospect.buying_intent_history) if prospect.buying_intent_history else []
        except Exception:
            hist_intent = []
        hist_intent.append({
            "intent": prospect.ai_buying_intent,
            "deal_outcome": ai_result.deal_outcome,
            "timestamp": datetime.utcnow().isoformat(),
            "source": "call"
        })
        prospect.buying_intent_history = json.dumps(hist_intent[-20:])
        
        from app.ai.priority import recalculate_prospect_score
        recalculate_prospect_score(db, prospect)

    db.commit()
    db.refresh(call)
    return call
