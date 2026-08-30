from typing import List, Optional, Dict, Any
from datetime import datetime
import json
from pydantic import BaseModel
from fastapi import APIRouter, Depends, HTTPException, status, Header
from sqlalchemy.orm import Session

from app.database import get_db
from app.models.user import User
from app.models.call import Call
from app.models.activity import Activity, ActivityType
from app.models.prospect import Prospect, PipelineStage, PriorityLevel
from app.models.recommendation import Recommendation, RecommendationFeedback
from app.models.ai_insight import AIInsight
from app.models.email_sync import EmailThread
from app.schemas.ai import (
    ConversationAnalysisAIResult,
    CallAnalysisAIResult,
    LeadPriorityAIResult,
    NextActionAIResult,
    ProspectSummaryAIResult,
    StaleReasonResult,
    IntelligenceFeedResponse,
    IntelligenceFeedItem,
    AnalyzeConversationRequest,
    AnalyzeCallRequest,
    LeadScoreRequest,
    NextActionRequest,
    SummarizeProspectRequest,
    GenerateDraftRequest,
    CreateDraftInProviderRequest,
    SubmitFeedbackRequest,
    RepPreferenceProfile
)
from app.services.auth_service import get_current_user
from app.services.conversation_analysis_service import analyze_conversation
from app.ai.client import ai_client
from app.ai.priority import calculate_lead_priority
from app.ai.next_action import suggest_next_action
from app.ai.summary import summarize_prospect, update_prospect_rolling_memory
from app.ai.stale_engine import analyze_stale_reason
from app.ai.adaptive_learning import compute_rep_preferences
from app.services.call_service import get_call_by_id, apply_ai_analysis_to_call
from app.services.prospect_service import get_prospect_by_id
from app.services.stale_service import get_or_evaluate_stale_reason
from app.services.email_service import create_email_draft_service
from app.services.feedback_service import record_recommendation_feedback, get_rep_preference_profile

router = APIRouter(prefix="/ai", tags=["AI Intelligence Engine"])


class SetRepSentimentRequest(BaseModel):
    prospect_id: int
    sentiment: str  # "positive", "neutral", "negative"


class GenerateAIEmailPromptRequest(BaseModel):
    prospect_id: int
    prompt: str
    tone: Optional[str] = "professional"
    model: Optional[str] = None
    allow_fallback: Optional[bool] = False


from app.tasks.process_call import _save_extracted_commitments
from app.ai.follow_up_agent import follow_up_agent


@router.post("/generate-email")
async def generate_email_from_prompt(
    payload: GenerateAIEmailPromptRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
    x_ai_model: Optional[str] = Header(None, alias="X-AI-Model")
):
    """
    Generates a personalized, context-aware email draft using natural-language instructions and real CRM prospect context.
    """
    prospect = get_prospect_by_id(db, prospect_id=payload.prospect_id)
    if not prospect or prospect.organization_id != current_user.organization_id:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Prospect not found"
        )

    # Fetch recent communications, activities, and calls for grounding
    activities = db.query(Activity).filter(Activity.prospect_id == prospect.id).order_by(Activity.created_at.desc()).limit(5).all()
    act_summaries = [f"- {getattr(a.type, 'value', str(a.type)).upper()}: {a.title} ({a.description or ''})" for a in activities]
    
    calls = db.query(Call).filter(Call.prospect_id == prospect.id).order_by(Call.recorded_at.desc()).limit(2).all()
    call_summaries = [f"- Call: {c.title} — Summary: {c.ai_summary or ''} (Key Objections: {c.key_objections or 'None'})" for c in calls]

    rep_prefs = compute_rep_preferences(db, current_user.id)
    if isinstance(rep_prefs, dict):
        rep_style = rep_prefs.get("preferred_tone") or "consultative"
    elif rep_prefs:
        rep_style = getattr(rep_prefs, "preferred_tone", None) or getattr(rep_prefs, "preferred_style", "consultative")
    else:
        rep_style = "consultative"

    system_prompt = f"""
    You are an expert enterprise sales AI assistant writing an email on behalf of sales representative {current_user.full_name}.
    
    PROSPECT CONTEXT:
    Name: {prospect.first_name} {prospect.last_name}
    Title: {prospect.title or 'Executive'}
    Company: {prospect.company}
    Industry: {prospect.industry or 'Technology'}
    Pipeline Stage: {prospect.stage.value.replace('_', ' ').title()}
    Deal Value: ${prospect.deal_value:,.0f}
    Next Recommended Action: {prospect.next_action or prospect.next_action_recommendation or 'Follow up'}
    Notes: {prospect.notes or 'None'}

    RECENT ACTIVITIES:
    {chr(10).join(act_summaries) if act_summaries else "No recent activities recorded."}

    RECENT CALLS:
    {chr(10).join(call_summaries) if call_summaries else "No recent calls recorded."}

    USER INSTRUCTION / PROMPT:
    "{payload.prompt}"

    TONE & STYLE:
    Tone requested: {payload.tone}
    Representative preferred communication style: {rep_style}

    RULES:
    1. Output valid JSON with two fields: "subject" (concise, high-open-rate subject line) and "body" (the complete, professional, ready-to-edit email draft).
    2. Incorporate the prospect's actual context, previous touchpoints, and the user's specific instruction.
    3. Do NOT include markdown code fences in the JSON values. Make the body plain text with standard paragraph line breaks.
    4. Sign off with {current_user.full_name}.
    """

    selected_model = payload.model or x_ai_model
    allow_fallback = bool(payload.allow_fallback)

    try:
        res, mode, model, fallback_reason, conf = await ai_client.generate_json(
            system_prompt,
            selected_model=selected_model,
            allow_fallback=allow_fallback
        )
    except Exception as e:
        if not allow_fallback and selected_model and selected_model.lower() not in ["heuristic", "deterministic", "rule"]:
            err_msg = str(e)
            status_code = status.HTTP_400_BAD_REQUEST if "key is not configured" in err_msg.lower() else status.HTTP_502_BAD_GATEWAY
            raise HTTPException(status_code=status_code, detail=err_msg)
        res, mode, model, fallback_reason, conf = {}, "heuristic", "crm-deterministic-engine", str(e), None

    if mode == "llm" and res and isinstance(res, dict) and "subject" in res and "body" in res:
        return {
            "subject": res["subject"],
            "body": res["body"],
            "analysis_mode": "llm",
            "model": model,
            "prospect_name": f"{prospect.first_name} {prospect.last_name}",
            "company": prospect.company
        }

    if not allow_fallback and selected_model and selected_model.lower() not in ["heuristic", "deterministic", "rule"]:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=f"Email generation failed for model '{model}': {fallback_reason or 'No valid response from LLM'}"
        )

    # Deterministic heuristic fallback draft based on instruction and context
    first_name = prospect.first_name or "there"
    company = prospect.company or "your team"
    subj = f"Following up regarding {company} & Next Steps"
    
    prompt_lower = payload.prompt.lower()
    if "pricing" in prompt_lower or "proposal" in prompt_lower:
        subj = f"Proposal & Pricing Review for {company}"
        body = f"Hi {first_name},\n\nI hope you're having a great week. Following up on our recent discussion regarding {company}, I wanted to see if you've had a chance to review the commercial proposal we shared.\n\nWe would be glad to walk through the pricing options and tailor anything to align with your budget and timeline requirements.\n\nWould you have 15 minutes this Thursday or Friday for a quick sync?\n\nBest regards,\n{current_user.full_name}"
    elif "meeting" in prompt_lower or "call" in prompt_lower or "20-minute" in prompt_lower or "schedule" in prompt_lower:
        subj = f"Quick sync regarding {company}"
        body = f"Hi {first_name},\n\nI wanted to follow up and see if you are available for a brief meeting next week to continue our discussion regarding {company}.\n\nPlease let me know what day and time works best on your calendar.\n\nBest regards,\n{current_user.full_name}"
    else:
        body = f"Hi {first_name},\n\nI wanted to reach out regarding {company} in connection with {payload.prompt.strip()}.\n\nPlease let me know if you have any questions or if we can coordinate next steps.\n\nBest regards,\n{current_user.full_name}"

    return {
        "subject": subj,
        "body": body,
        "analysis_mode": "heuristic",
        "model": "crm-deterministic-engine",
        "prospect_name": f"{prospect.first_name} {prospect.last_name}",
        "company": prospect.company
    }


@router.post("/analyze-conversation", response_model=ConversationAnalysisAIResult)
async def analyze_conversation_endpoint(
    payload: AnalyzeConversationRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
    x_ai_model: Optional[str] = Header(None, alias="X-AI-Model")
):
    """
    Unified generic conversation analysis for calls, emails, or document notes.
    """
    selected_model = payload.model or x_ai_model
    allow_fallback = bool(payload.allow_fallback)

    try:
        ai_result = await analyze_conversation(
            content=payload.content,
            source_type=payload.source_type,
            metadata=payload.metadata,
            selected_model=selected_model,
            allow_fallback=allow_fallback
        )
    except Exception as e:
        if not allow_fallback and selected_model and selected_model.lower() not in ["heuristic", "deterministic", "rule"]:
            err_msg = str(e)
            status_code = status.HTTP_400_BAD_REQUEST if "key is not configured" in err_msg.lower() else status.HTTP_502_BAD_GATEWAY
            raise HTTPException(status_code=status_code, detail=err_msg)
        raise

    prospect_id_target = payload.prospect_id

    if payload.call_id:
        call = get_call_by_id(db, payload.call_id)
        if call and call.organization_id == current_user.organization_id:
            apply_ai_analysis_to_call(db, call, ai_result)
            prospect_id_target = call.prospect_id
            
            insight = AIInsight(
                organization_id=current_user.organization_id,
                prospect_id=call.prospect_id,
                call_id=call.id,
                user_id=current_user.id,
                insight_type="conversation_analysis",
                insight_text=ai_result.summary,
                analysis_mode=ai_result.analysis_mode,
                model=ai_result.model or ai_result.analysis_model,
                confidence=ai_result.confidence,
                fallback_reason=ai_result.fallback_reason,
                meta_json=json.dumps({
                    "sentiment": ai_result.sentiment,
                    "sentiment_score": ai_result.sentiment_score,
                    "objections": ai_result.key_objections,
                    "action_items": ai_result.action_items,
                    "source_type": payload.source_type
                })
            )
            db.add(insight)
            db.commit()

    if prospect_id_target:
        _save_extracted_commitments(
            db=db,
            ai_res=ai_result,
            prospect_id=prospect_id_target,
            organization_id=current_user.organization_id,
            user_id=current_user.id,
            call_id=payload.call_id or 1
        )
        prospect = get_prospect_by_id(db, prospect_id=prospect_id_target)
        if prospect:
            prospect.last_contacted_at = datetime.utcnow()
            prospect.ai_sentiment = ai_result.sentiment
            if ai_result.summary:
                prospect.ai_summary = ai_result.summary
            
            prospect.deal_outcome = ai_result.deal_outcome
            prospect.change_type = ai_result.change_type
            prospect.change_magnitude = ai_result.change_magnitude
            prospect.sentiment_trend = ai_result.sentiment_trend
            prospect.evidence = json.dumps(ai_result.evidence or [])

            # Update sentiment history
            try:
                hist_sent = json.loads(prospect.sentiment_history) if prospect.sentiment_history else []
            except Exception:
                hist_sent = []
            hist_sent.append({
                "sentiment": ai_result.sentiment,
                "sentiment_score": ai_result.sentiment_score,
                "timestamp": datetime.utcnow().isoformat(),
                "source": payload.source_type
            })
            prospect.sentiment_history = json.dumps(hist_sent[-20:])

            # Map semantic intent and signals to prospect intent & pipeline stage
            is_terminal = (
                ai_result.deal_outcome in ["competitor_selected", "explicit_rejection", "soft_rejection", "budget_lost", "on_hold"] or
                ai_result.intent in ["rejection", "lost", "unsubscribe", "not_interested"] or
                ai_result.recommended_stage == PipelineStage.CLOSED_LOST
            )
            if is_terminal:
                prospect.ai_buying_intent = "rejection"
                prospect.stage = PipelineStage.CLOSED_LOST
            elif ai_result.deal_outcome in ["drastic_positive", "closed_won"] or ai_result.intent == "ready_to_buy" or any("budget approved" in s.lower() or "ready to move forward" in s.lower() for s in (ai_result.buyer_intent_signals or [])):
                prospect.ai_buying_intent = "very_high"
                if ai_result.deal_outcome == "closed_won":
                    prospect.stage = PipelineStage.CLOSED_WON
                elif ai_result.recommended_stage:
                    prospect.stage = ai_result.recommended_stage
            elif ai_result.buyer_intent_signals or ai_result.buying_signals:
                prospect.ai_buying_intent = "high"
                if ai_result.recommended_stage and ai_result.recommended_stage != PipelineStage.CLOSED_LOST:
                    prospect.stage = ai_result.recommended_stage
            elif ai_result.sentiment == "neutral" or ai_result.intent in ["exploratory", "neutral"]:
                if prospect.ai_buying_intent not in ["very_high", "high", "rejection"]:
                    prospect.ai_buying_intent = "medium"

            # Update buying intent history
            try:
                hist_intent = json.loads(prospect.buying_intent_history) if prospect.buying_intent_history else []
            except Exception:
                hist_intent = []
            hist_intent.append({
                "intent": prospect.ai_buying_intent,
                "deal_outcome": ai_result.deal_outcome,
                "timestamp": datetime.utcnow().isoformat(),
                "source": payload.source_type
            })
            prospect.buying_intent_history = json.dumps(hist_intent[-20:])

            if ai_result.action_items:
                prospect.next_action = ai_result.action_items[0]
                prospect.next_action_recommendation = ai_result.action_items[0]

            # Update rolling memory
            try:
                mem, _ = await update_prospect_rolling_memory(
                    prospect=prospect,
                    new_interaction=f"{payload.source_type.title()}: {payload.content[:1000]}",
                    source_type=payload.source_type,
                    selected_model=selected_model,
                    allow_fallback=allow_fallback
                )
                prospect.ai_memory = json.dumps(mem.model_dump())
            except Exception:
                pass

            from app.ai.priority import recalculate_prospect_score
            recalculate_prospect_score(db, prospect)
            db.commit()

            try:
                await follow_up_agent.generate_recommendation(db, prospect)
            except Exception:
                pass

    return ai_result


@router.post("/analyze-call", response_model=CallAnalysisAIResult)
async def analyze_transcript(
    payload: AnalyzeCallRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
    x_ai_model: Optional[str] = Header(None, alias="X-AI-Model")
):
    """
    Call transcript analysis (forwards to analyze_conversation).
    """
    selected_model = payload.model or x_ai_model
    allow_fallback = bool(payload.allow_fallback)

    try:
        ai_result = await analyze_conversation(
            payload.transcript,
            source_type="call",
            selected_model=selected_model,
            allow_fallback=allow_fallback
        )
    except Exception as e:
        if not allow_fallback and selected_model and selected_model.lower() not in ["heuristic", "deterministic", "rule"]:
            err_msg = str(e)
            status_code = status.HTTP_400_BAD_REQUEST if "key is not configured" in err_msg.lower() else status.HTTP_502_BAD_GATEWAY
            raise HTTPException(status_code=status_code, detail=err_msg)
        raise

    prospect_id_target = payload.prospect_id

    if payload.call_id:
        call = get_call_by_id(db, payload.call_id)
        if call and call.organization_id == current_user.organization_id:
            apply_ai_analysis_to_call(db, call, ai_result)
            prospect_id_target = call.prospect_id
            
            insight = AIInsight(
                organization_id=current_user.organization_id,
                prospect_id=call.prospect_id,
                call_id=call.id,
                user_id=current_user.id,
                insight_type="call_analysis",
                insight_text=ai_result.summary,
                analysis_mode=ai_result.analysis_mode,
                model=ai_result.model or ai_result.analysis_model,
                confidence=ai_result.confidence,
                fallback_reason=ai_result.fallback_reason,
                meta_json=json.dumps({
                    "sentiment": ai_result.sentiment,
                    "sentiment_score": ai_result.sentiment_score,
                    "objections": ai_result.key_objections,
                    "action_items": ai_result.action_items
                })
            )
            db.add(insight)
            db.commit()

    if prospect_id_target:
        _save_extracted_commitments(
            db=db,
            ai_res=ai_result,
            prospect_id=prospect_id_target,
            organization_id=current_user.organization_id,
            user_id=current_user.id,
            call_id=payload.call_id or 1
        )
        prospect = get_prospect_by_id(db, prospect_id=prospect_id_target)
        if prospect:
            from app.ai.priority import recalculate_prospect_score
            recalculate_prospect_score(db, prospect)
            db.commit()
            try:
                await follow_up_agent.generate_recommendation(db, prospect)
            except Exception:
                pass

    return ai_result


@router.post("/lead-score", response_model=LeadPriorityAIResult)
async def get_lead_score(
    payload: LeadScoreRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
    x_ai_model: Optional[str] = Header(None, alias="X-AI-Model")
):
    prospect = get_prospect_by_id(db, prospect_id=payload.prospect_id)
    if not prospect or prospect.organization_id != current_user.organization_id:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Prospect not found"
        )
    call_count = db.query(Call).filter(Call.prospect_id == prospect.id).count()
    act_count = db.query(Activity).filter(Activity.prospect_id == prospect.id).count()

    selected_model = payload.model or x_ai_model
    allow_fallback = bool(payload.allow_fallback)

    try:
        result = await calculate_lead_priority(
            prospect,
            call_count,
            act_count,
            selected_model=selected_model,
            allow_fallback=allow_fallback
        )
    except Exception as e:
        if not allow_fallback and selected_model and selected_model.lower() not in ["heuristic", "deterministic", "rule"]:
            err_msg = str(e)
            status_code = status.HTTP_400_BAD_REQUEST if "key is not configured" in err_msg.lower() else status.HTTP_502_BAD_GATEWAY
            raise HTTPException(status_code=status_code, detail=err_msg)
        raise

    # Persist updated score
    prospect.score = result.score
    prospect.priority = result.priority
    db.commit()

    return result


@router.post("/next-action", response_model=NextActionAIResult)
async def get_next_action(
    payload: NextActionRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
    x_ai_model: Optional[str] = Header(None, alias="X-AI-Model")
):
    prospect = get_prospect_by_id(db, prospect_id=payload.prospect_id)
    if not prospect or prospect.organization_id != current_user.organization_id:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Prospect not found"
        )

    rep_prefs = compute_rep_preferences(db, current_user.id)
    
    threads = db.query(EmailThread).filter(EmailThread.prospect_id == prospect.id).order_by(EmailThread.last_message_at.desc()).limit(2).all()
    thread_snippets = [f"Thread: {t.subject} — {t.snippet}" for t in threads]

    # Get latest call transcript snippet if available
    latest_call = db.query(Call).filter(Call.prospect_id == prospect.id).order_by(Call.recorded_at.desc()).first()
    latest_conv = f"Call Transcript: {latest_call.transcript[:600]}" if latest_call and latest_call.transcript else None

    selected_model = payload.model or x_ai_model
    allow_fallback = bool(payload.allow_fallback)

    try:
        result = await suggest_next_action(
            prospect=prospect,
            rep_preferences=rep_prefs,
            recent_threads=thread_snippets,
            latest_conversation=latest_conv,
            selected_model=selected_model,
            allow_fallback=allow_fallback
        )
    except Exception as e:
        if not allow_fallback and selected_model and selected_model.lower() not in ["heuristic", "deterministic", "rule"]:
            err_msg = str(e)
            status_code = status.HTTP_400_BAD_REQUEST if "key is not configured" in err_msg.lower() else status.HTTP_502_BAD_GATEWAY
            raise HTTPException(status_code=status_code, detail=err_msg)
        raise

    # Persist recommendation record
    prospect.next_action_recommendation = result.action_title
    prospect.next_action = result.action_title
    prospect.next_action_priority = result.urgency

    rec = Recommendation(
        organization_id=current_user.organization_id,
        prospect_id=prospect.id,
        user_id=current_user.id,
        recommendation_type="follow_up_email" if result.recommended_channel == "email" else result.recommended_channel,
        action_title=result.action_title,
        action_description=result.rationale,
        urgency=result.urgency,
        recommended_channel=result.recommended_channel,
        suggested_subject=result.draft_subject,
        suggested_body=result.draft_body,
        analysis_mode=result.analysis_mode,
        model=result.model or result.analysis_model,
        confidence=result.confidence,
        fallback_reason=result.fallback_reason
    )
    db.add(rec)
    db.commit()
    db.refresh(rec)

    result.recommendation_id = rec.id
    return result


@router.post("/summarize", response_model=ProspectSummaryAIResult)
async def get_prospect_summary(
    payload: SummarizeProspectRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
    x_ai_model: Optional[str] = Header(None, alias="X-AI-Model")
):
    prospect = get_prospect_by_id(db, prospect_id=payload.prospect_id)
    if not prospect or prospect.organization_id != current_user.organization_id:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Prospect not found"
        )
    
    selected_model = payload.model or x_ai_model
    allow_fallback = bool(payload.allow_fallback)

    try:
        result = await summarize_prospect(
            prospect,
            selected_model=selected_model,
            allow_fallback=allow_fallback
        )
    except Exception as e:
        if not allow_fallback and selected_model and selected_model.lower() not in ["heuristic", "deterministic", "rule"]:
            err_msg = str(e)
            status_code = status.HTTP_400_BAD_REQUEST if "key is not configured" in err_msg.lower() else status.HTTP_502_BAD_GATEWAY
            raise HTTPException(status_code=status_code, detail=err_msg)
        raise

    if result.structured_memory:
        prospect.ai_memory = json.dumps(result.structured_memory.model_dump())
    prospect.ai_summary = result.executive_summary
    db.commit()

    return result


@router.post("/set-rep-sentiment")
def set_rep_sentiment(
    payload: SetRepSentimentRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """
    Sets rep's sentiment assessment without silently overwriting AI sentiment.
    Flags sentiment_conflict if AI and rep assessments diverge.
    """
    prospect = get_prospect_by_id(db, prospect_id=payload.prospect_id)
    if not prospect or prospect.organization_id != current_user.organization_id:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Prospect not found"
        )
    
    prospect.rep_sentiment = payload.sentiment.lower()
    if prospect.ai_sentiment and prospect.ai_sentiment.lower() != payload.sentiment.lower():
        prospect.sentiment_conflict = True
    else:
        prospect.sentiment_conflict = False

    db.commit()
    return {
        "status": "updated",
        "prospect_id": prospect.id,
        "ai_sentiment": prospect.ai_sentiment,
        "rep_sentiment": prospect.rep_sentiment,
        "sentiment_conflict": prospect.sentiment_conflict
    }


@router.get("/stale-reason/{prospect_id}", response_model=StaleReasonResult)
async def get_stale_reason(
    prospect_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """
    Evaluates and explains why a specific prospect is stale with structured evidence.
    """
    try:
        result = await get_or_evaluate_stale_reason(db, prospect_id, current_user.organization_id)
        return result
    except ValueError:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Prospect not found"
        )


@router.post("/create-draft")
async def create_draft_endpoint(
    payload: CreateDraftInProviderRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """
    Creates an email draft in Gmail or Outlook (does NOT automatically send).
    """
    result = await create_email_draft_service(
        db=db,
        user_id=current_user.id,
        organization_id=current_user.organization_id,
        prospect_id=payload.prospect_id,
        provider=payload.provider.lower(),
        recipient_email=payload.recipient_email,
        subject=payload.subject,
        body=payload.body,
        thread_id=payload.thread_id,
        recommendation_id=payload.recommendation_id
    )
    return result


@router.post("/feedback")
def submit_feedback_endpoint(
    payload: SubmitFeedbackRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """
    Records rep interaction feedback for continuous adaptive learning.
    """
    result = record_recommendation_feedback(
        db=db,
        payload=payload,
        user_id=current_user.id,
        organization_id=current_user.organization_id
    )
    return result


@router.get("/rep-preferences", response_model=RepPreferenceProfile)
def get_rep_preferences_endpoint(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """
    Retrieves the measured adaptive preference profile for the logged in sales rep.
    """
    return get_rep_preference_profile(db, current_user.id)


@router.get("/intelligence-feed", response_model=IntelligenceFeedResponse)
def get_ai_intelligence_feed(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """
    Generates real-time AI Sales Intelligence Feed from CRM database events.
    """
    feed_items: List[IntelligenceFeedItem] = []
    now = datetime.utcnow()

    prospects = db.query(Prospect).filter(Prospect.organization_id == current_user.organization_id).all()

    for p in prospects:
        # 1. Stale Account Alert with Structured Reason
        if p.is_stale:
            feed_items.append(IntelligenceFeedItem(
                id=f"stale-{p.id}",
                type="attention_required",
                title=f"{p.company} Needs Attention",
                description=p.stale_reason or "Account is stale. Recommended follow-up needed.",
                urgency=p.stale_severity or "high",
                timestamp=p.stale_triggered_at.strftime("%b %d") if p.stale_triggered_at else "Active",
                prospect_id=p.id,
                badge="🔴 Needs Attention",
                badge_class="bg-rose-100 text-rose-800 border border-rose-200",
                action_label="Review Stale Reason",
                metadata={"deal_value": p.deal_value, "stage": p.stage.value, "stale_code": p.stale_reason_code},
                analysis_mode="llm"
            ))

        # 2. Sentiment Conflict Alert
        if p.sentiment_conflict:
            feed_items.append(IntelligenceFeedItem(
                id=f"conflict-{p.id}",
                type="attention_required",
                title=f"Sentiment Conflict: {p.company}",
                description=f"AI evaluated sentiment as {p.ai_sentiment}, while rep recorded {p.rep_sentiment}. Human assessment prioritized.",
                urgency="medium",
                timestamp="Active",
                prospect_id=p.id,
                badge="⚡ Sentiment Conflict",
                badge_class="bg-amber-100 text-amber-900 border border-amber-300",
                action_label="Review Feedback",
                metadata={"ai_sentiment": p.ai_sentiment, "rep_sentiment": p.rep_sentiment},
                analysis_mode="human_review"
            ))

        # 3. Strong Buying Intent Alert
        if p.ai_buying_intent in ["very_high", "high"] and p.stage in [PipelineStage.QUALIFIED, PipelineStage.PROPOSAL, PipelineStage.NEGOTIATION]:
            feed_items.append(IntelligenceFeedItem(
                id=f"intent-{p.id}",
                type="buying_intent",
                title=f"{p.company} Shows Strong Buying Intent",
                description=f"High-intent buyer signals validated. Recommended action: {p.next_action or p.next_action_recommendation or 'Deliver proposal'}.",
                urgency="critical" if p.ai_buying_intent == "very_high" else "high",
                timestamp="Active",
                prospect_id=p.id,
                badge="🟢 Strong Buying Intent",
                badge_class="bg-emerald-100 text-emerald-800 border border-emerald-200",
                action_label="Create AI Draft",
                metadata={"deal_value": p.deal_value, "next_action": p.next_action},
                analysis_mode="llm"
            ))

        # 4. Overdue Follow-Up Alert
        if p.next_action_due and not p.next_action_completed and p.next_action_due < now:
            overdue_days = (now - p.next_action_due).days
            feed_items.append(IntelligenceFeedItem(
                id=f"overdue-{p.id}",
                type="overdue_followup",
                title=f"Follow-up Overdue: {p.company}",
                description=f"Milestone '{p.next_action or 'Scheduled follow-up'}' was due {overdue_days + 1} day(s) ago.",
                urgency="medium",
                timestamp=f"{overdue_days + 1}d overdue",
                prospect_id=p.id,
                badge="🟡 Follow-up Overdue",
                badge_class="bg-amber-100 text-amber-800 border border-amber-200",
                action_label="Take Action",
                metadata={"next_action": p.next_action, "due_date": p.next_action_due.isoformat()},
                analysis_mode="heuristic"
            ))

    urgency_order = {"critical": 0, "high": 1, "medium": 2, "low": 3}
    feed_items.sort(key=lambda x: urgency_order.get(x.urgency, 4))

    return IntelligenceFeedResponse(
        items=feed_items[:12],
        total=len(feed_items)
    )
