from typing import List, Optional
from datetime import datetime, timedelta
from app.ai.client import ai_client
from app.ai.security import format_untrusted_content
from app.ai.confidence import calculate_heuristic_confidence, calculate_composite_confidence, clamp_confidence
from app.models.prospect import Prospect, PriorityLevel, PipelineStage
from app.schemas.ai import LeadPriorityAIResult, ScoreFactor


def calculate_lead_score_heuristics(
    prospect: Prospect,
    call_count: int = 0,
    activity_count: int = 0,
    fallback_reason: Optional[str] = "LLM_API_KEY_NOT_CONFIGURED"
) -> LeadPriorityAIResult:
    """
    Two-Layer Scoring Engine (0-100) with Explainable Factor Breakdown and Authoritative Event Overrides.
    Layer 1: Normal 8-Factor additive scoring (Base, Stage, Value, Calls, Activities, Intent, Sentiment, Recency).
    Layer 2: Authoritative Event Overrides (Competitor Selected, Explicit/Soft Rejection, Budget Lost, Closed Won).
    Enforces multi-level state transitions (e.g. Critical -> Low or Low -> Critical) when decisive events occur.
    """
    factors: List[ScoreFactor] = []
    
    # 1. Base Score
    base_points = 20
    factors.append(ScoreFactor(
        name="Baseline Opportunity Score",
        points=base_points,
        reason="Initial baseline score assigned to qualified B2B enterprise leads.",
        category="base",
        impact="positive"
    ))
    total_score = base_points

    # 2. Pipeline Stage Factor
    stage_map = {
        PipelineStage.LEAD: (5, "Early discovery stage — initial contact pending"),
        PipelineStage.CONTACTED: (10, "Active contact established with stakeholder"),
        PipelineStage.QUALIFIED: (20, "Budget, authority, need, and timeline validated"),
        PipelineStage.PROPOSAL: (30, "Formal technical and commercial proposal submitted"),
        PipelineStage.NEGOTIATION: (40, "Contract terms and procurement in final review"),
        PipelineStage.CLOSED_WON: (50, "Deal successfully won and closed"),
        PipelineStage.CLOSED_LOST: (-25, "Deal marked closed lost; historical record only")
    }
    stage_pts, stage_reason = stage_map.get(prospect.stage, (5, "Standard pipeline progression"))
    factors.append(ScoreFactor(
        name=f"Pipeline Stage ({prospect.stage.value.replace('_', ' ').title()})",
        points=stage_pts,
        reason=stage_reason,
        category="pipeline_stage",
        impact="positive" if stage_pts >= 0 else "negative"
    ))
    total_score += stage_pts

    # 3. Deal Value Factor
    if prospect.deal_value >= 100000:
        deal_pts = 20
        deal_reason = f"High-tier enterprise value (${prospect.deal_value:,.0f} >= $100k)"
    elif prospect.deal_value >= 50000:
        deal_pts = 15
        deal_reason = f"Mid-to-large deal value (${prospect.deal_value:,.0f} >= $50k)"
    elif prospect.deal_value >= 20000:
        deal_pts = 10
        deal_reason = f"Mid-market contract value (${prospect.deal_value:,.0f} >= $20k)"
    elif prospect.deal_value >= 5000:
        deal_pts = 5
        deal_reason = f"Standard tier opportunity (${prospect.deal_value:,.0f})"
    else:
        deal_pts = 2
        deal_reason = "Entry-level pipeline value"
    
    factors.append(ScoreFactor(
        name="Deal Value Sizing",
        points=deal_pts,
        reason=deal_reason,
        category="deal_value",
        impact="positive"
    ))
    total_score += deal_pts

    # 4. Call Activity Factor
    if call_count > 0:
        call_pts = min(15, call_count * 5)
        factors.append(ScoreFactor(
            name=f"Call Engagement ({call_count} Logged Calls)",
            points=call_pts,
            reason=f"{call_count} voice discovery sessions logged with sales intelligence.",
            category="call_activity",
            impact="positive"
        ))
        total_score += call_pts

    # 5. Activity Engagement Factor
    if activity_count > 0:
        act_pts = min(15, activity_count * 3)
        factors.append(ScoreFactor(
            name=f"Multi-Touch Touchpoints ({activity_count} Activities)",
            points=act_pts,
            reason=f"Steady cross-channel communication timeline recorded ({activity_count} touchpoints).",
            category="engagement",
            impact="positive"
        ))
        total_score += act_pts

    # 6. Buying Intent Factor
    intent = (prospect.ai_buying_intent or "medium").lower()
    intent_map = {
        "very_high": (12, "Explicit buying signals, urgent timeline, or budget approval detected"),
        "high": (8, "Strong intent signals and active product fit validation"),
        "medium": (4, "Moderate curiosity and preliminary discovery"),
        "low": (-6, "Low buying intent or budget hesitation detected"),
        "rejection": (-20, "Explicit deal rejection or lost intent detected"),
        "lost": (-20, "Deal rejected or opportunity marked as lost"),
        "unsubscribed": (-20, "Prospect requested removal from communication"),
        "negative": (-20, "Negative purchasing intent and deal termination detected")
    }
    intent_pts, intent_reason = intent_map.get(intent, (4, "Standard intent profile"))
    factors.append(ScoreFactor(
        name=f"Buying Intent ({intent.replace('_', ' ').title()})",
        points=intent_pts,
        reason=intent_reason,
        category="buying_intent",
        impact="positive" if intent_pts >= 0 else "negative"
    ))
    total_score += intent_pts

    # 7. Sentiment Factor
    sentiment = (prospect.ai_sentiment or "neutral").lower()
    if sentiment == "positive":
        sentiment_pts = 6
        sentiment_reason = "Positive stakeholder sentiment in conversation transcripts and notes."
    elif sentiment == "negative":
        sentiment_pts = -10
        sentiment_reason = "Unresolved objections or critical concerns detected."
    else:
        sentiment_pts = 2
        sentiment_reason = "Neutral stakeholder sentiment maintained."
    
    factors.append(ScoreFactor(
        name=f"Sentiment Profile ({sentiment.title()})",
        points=sentiment_pts,
        reason=sentiment_reason,
        category="recency",
        impact="positive" if sentiment_pts >= 0 else "negative"
    ))
    total_score += sentiment_pts

    # 8. Follow-up & Recency Penalties / Bonuses
    now = datetime.utcnow()
    if prospect.last_contacted_at:
        days_since_contact = (now - prospect.last_contacted_at).days
        if days_since_contact <= 3:
            recency_pts = 6
            factors.append(ScoreFactor(
                name="Recent Engagement Bonus",
                points=recency_pts,
                reason=f"Active touchpoint logged {days_since_contact} days ago.",
                category="recency",
                impact="positive"
            ))
            total_score += recency_pts
        elif days_since_contact >= 14:
            penalty_pts = -12
            factors.append(ScoreFactor(
                name="Stale Account Penalty",
                points=penalty_pts,
                reason=f"No touchpoints recorded for {days_since_contact} days.",
                category="follow_up",
                impact="negative"
            ))
            total_score += penalty_pts
        elif days_since_contact >= 7:
            penalty_pts = -6
            factors.append(ScoreFactor(
                name="Follow-up Delay Warning",
                points=penalty_pts,
                reason=f"Last contact was {days_since_contact} days ago; follow-up recommended.",
                category="follow_up",
                impact="negative"
            ))
            total_score += penalty_pts

    # Check for overdue next action
    if prospect.next_action_due and not prospect.next_action_completed:
        if prospect.next_action_due < now:
            overdue_days = (now - prospect.next_action_due).days
            overdue_penalty = -8
            factors.append(ScoreFactor(
                name="Overdue Next Action",
                points=overdue_penalty,
                reason=f"Scheduled milestone was due {overdue_days + 1} day(s) ago.",
                category="follow_up",
                impact="negative"
            ))
            total_score += overdue_penalty

    # =========================================================================
    # LAYER 2: AUTHORITATIVE EVENT OVERRIDES (Part 3 & Part 4)
    # A decisive terminal negative event (competitor selected, explicit rejection,
    # soft rejection, budget lost, closed lost) must override normal additive scores
    # and immediately transition score to low (<=10) and priority to LOW.
    # =========================================================================
    outcome = (prospect.deal_outcome or "").lower()
    is_terminal_rejection = (
        outcome in ["competitor_selected", "explicit_rejection", "soft_rejection", "budget_lost", "on_hold"] or
        prospect.stage == PipelineStage.CLOSED_LOST or
        intent in ["rejection", "lost", "unsubscribed"]
    )
    is_terminal_win = (
        outcome in ["closed_won"] or
        prospect.stage == PipelineStage.CLOSED_WON
    )
    is_drastic_positive = (
        outcome in ["drastic_positive"] or
        intent == "ready_to_buy"
    )

    event_override_label = None

    if is_terminal_rejection:
        event_override_label = f"DECISIVE_EVENT_OVERRIDE_{outcome.upper() or 'CLOSED_LOST'}"
        normal_score = max(5, min(99, total_score))
        override_target_score = 10
        score_diff = override_target_score - normal_score
        
        factors.append(ScoreFactor(
            name="Decisive Event Override (Deal Lost / Rejection)",
            points=score_diff,
            reason=f"Decisive negative deal outcome ('{outcome or 'closed_lost'}') overrides standard deal size and activity metrics.",
            category="buying_intent",
            impact="negative"
        ))
        score = override_target_score
        priority = PriorityLevel.LOW
        rationale = f"Opportunity marked Closed Lost due to {outcome.replace('_', ' ')}. Engagement metrics overridden."
        risks = ["Account closed lost — loss intelligence recorded."]
        opportunities = ["Nurture for re-evaluation in future buying cycles."]

    elif is_terminal_win:
        event_override_label = "DECISIVE_EVENT_OVERRIDE_CLOSED_WON"
        score = 98
        priority = PriorityLevel.CRITICAL if prospect.deal_value >= 50000 else PriorityLevel.HIGH
        rationale = f"Deal successfully won and closed (${prospect.deal_value:,.0f})."
        risks = ["Implementation onboarding timeline delivery"]
        opportunities = ["Executive kickoff and customer expansion opportunities"]

    elif is_drastic_positive:
        event_override_label = "DECISIVE_EVENT_OVERRIDE_DRASTIC_POSITIVE"
        score = max(85, min(99, total_score + 25))
        priority = PriorityLevel.CRITICAL if prospect.deal_value >= 40000 else PriorityLevel.HIGH
        rationale = f"High-velocity deal with confirmed budget approval / purchase intent in {prospect.stage.value.replace('_', ' ')} stage."
        risks = ["Procurement and legal execution timing"]
        opportunities = ["Deliver contracts and fast-track closing agreement"]

    else:
        # Standard score clamping
        score = max(5, min(99, total_score))

        # Standard Priority Determination
        if score >= 80:
            priority = PriorityLevel.CRITICAL if prospect.deal_value >= 50000 else PriorityLevel.HIGH
            rationale = f"High-velocity deal with {prospect.stage.value.replace('_', ' ')} progression and strong engagement."
            risks = ["Competitor counter-proposals during final procurement review", "Internal procurement signing delays"]
            opportunities = ["Schedule executive sponsor alignment call", "Deliver ROI calculator for fast-track closing"]
        elif score >= 65:
            priority = PriorityLevel.HIGH if prospect.deal_value >= 40000 else PriorityLevel.MEDIUM
            rationale = f"Active account in {prospect.stage.value.replace('_', ' ')} stage with steady buyer signals."
            risks = ["Decision timeline slipping past current quarter", "Stakeholder scope changes"]
            opportunities = ["Demonstrate technical feature tailored to team requirements", "Share enterprise customer case studies"]
        elif score >= 45:
            priority = PriorityLevel.MEDIUM
            rationale = f"Developing opportunity in {prospect.stage.value.replace('_', ' ')} stage requiring continued nurturing."
            risks = ["Low communication response cadence", "Budget prioritization uncertainty"]
            opportunities = ["Send targeted educational content and feature recap", "Identify additional champion stakeholders"]
        else:
            priority = PriorityLevel.LOW
            rationale = f"Early or stalled lead in {prospect.stage.value.replace('_', ' ')} stage needing re-engagement."
            risks = ["Account stagnation risk without scheduled next action", "Lead churn"]
            opportunities = ["Re-qualify budget and key business priorities with updated outreach"]

    # Historical score difference calculation
    prev_score = prospect.score
    prev_prio = prospect.priority
    score_change = (score - prev_score) if prev_score is not None else 0

    # Derive dynamic confidence based on factor counts and interaction volume
    matched_cats = sum(1 for f in factors if f.impact == "positive")
    dyn_confidence = calculate_heuristic_confidence(
        categories_matched=matched_cats,
        signal_count=call_count + activity_count + len(factors),
        content_length=len(prospect.notes or "") + 100,
        is_direct_intent_match=(intent in ["very_high", "rejection"] or is_terminal_rejection or is_terminal_win)
    )
    if is_terminal_rejection or is_terminal_win:
        dyn_confidence = max(dyn_confidence, 0.90)

    return LeadPriorityAIResult(
        score=score,
        priority=priority,
        rationale=rationale,
        previous_score=prev_score,
        current_score=score,
        score_change=score_change,
        previous_priority=prev_prio,
        current_priority=priority,
        deal_outcome=prospect.deal_outcome,
        event_override=event_override_label,
        risk_factors=risks,
        growth_opportunities=opportunities,
        factors=factors,
        analysis_mode="heuristic",
        model="crm-deterministic-engine",
        fallback_reason=fallback_reason,
        confidence=dyn_confidence,
        timestamp=datetime.utcnow().isoformat()
    )


async def calculate_lead_priority(
    prospect: Prospect,
    call_count: int = 0,
    activity_count: int = 0,
    selected_model: Optional[str] = None,
    allow_fallback: bool = False
) -> LeadPriorityAIResult:
    """
    Evaluates lead priority and explainable factor breakdown via LLM default with heuristic fallback.
    """
    formatted_notes = format_untrusted_content(prospect.notes or "None", label="prospect notes")
    
    prompt = f"""
    Evaluate lead priority and deal score for:
    Company: {prospect.company}
    Contact: {prospect.first_name} {prospect.last_name} ({prospect.title})
    Deal Value: ${prospect.deal_value}
    Stage: {prospect.stage.value}
    Deal Outcome: {prospect.deal_outcome or 'None'}
    Logged Calls: {call_count}
    Logged Activities: {activity_count}
    Buying Intent: {prospect.ai_buying_intent or 'high'}
    Sentiment: {prospect.ai_sentiment or 'positive'}
    Notes:
    {formatted_notes}

    CRITICAL: If the prospect has selected a competitor, declined, lost budget, or is closed lost, the score MUST be low (5-15) and priority 'low' regardless of deal value or past calls.

    Provide JSON with:
    - score (integer 0-100)
    - priority ('low', 'medium', 'high', 'critical')
    - rationale (string)
    - risk_factors (list of strings)
    - growth_opportunities (list of strings)
    - confidence (float 0.0 to 1.0)
    """

    res, mode, model, fallback_reason, raw_conf = await ai_client.generate_json(
        prompt,
        selected_model=selected_model,
        allow_fallback=allow_fallback
    )
    if mode == "llm" and res and "score" in res and "priority" in res:
        try:
            heuristics_res = calculate_lead_score_heuristics(prospect, call_count, activity_count)
            comp_conf = calculate_composite_confidence(
                llm_reported_conf=raw_conf or res.get("confidence"),
                evidence_count=call_count + activity_count,
                content_length=len(prospect.notes or "") + 100
            )
            # If there's an active event override on the prospect, respect the authoritative score
            final_score = heuristics_res.score if heuristics_res.event_override else int(res["score"])
            final_priority = heuristics_res.priority if heuristics_res.event_override else PriorityLevel(res["priority"].lower())

            prev_score = prospect.score
            score_diff = (final_score - prev_score) if prev_score is not None else 0

            return LeadPriorityAIResult(
                score=final_score,
                priority=final_priority,
                rationale=res.get("rationale", heuristics_res.rationale),
                previous_score=prev_score,
                current_score=final_score,
                score_change=score_diff,
                previous_priority=prospect.priority,
                current_priority=final_priority,
                deal_outcome=prospect.deal_outcome,
                event_override=heuristics_res.event_override,
                risk_factors=res.get("risk_factors", heuristics_res.risk_factors),
                growth_opportunities=res.get("growth_opportunities", heuristics_res.growth_opportunities),
                factors=heuristics_res.factors,
                analysis_mode="llm",
                model=model,
                fallback_reason=None,
                confidence=comp_conf,
                timestamp=datetime.utcnow().isoformat()
            )
        except Exception as e:
            fallback_reason = f"PARSE_ERROR: {e}"

    if not allow_fallback and selected_model and selected_model.lower() not in ["heuristic", "deterministic", "rule"]:
        raise RuntimeError(f"Lead score AI evaluation failed for provider/model '{model}': {fallback_reason}")

    return calculate_lead_score_heuristics(prospect, call_count, activity_count, fallback_reason=fallback_reason)


def recalculate_prospect_score(db, prospect: Prospect) -> Prospect:
    """
    Authoritative single entry point to recalculate a prospect's Lead Score and Priority.
    Queries database for logged calls and activities, calculates the two-layer score with event overrides,
    and updates prospect.previous_score, prospect.score_change, prospect.previous_priority,
    prospect.score, and prospect.priority.
    """
    from app.models.call import Call
    from app.models.activity import Activity

    if not prospect or not prospect.id:
        return prospect

    call_count = db.query(Call).filter(Call.prospect_id == prospect.id).count()
    activity_count = db.query(Activity).filter(Activity.prospect_id == prospect.id).count()

    # Capture previous state before recalculation
    old_score = prospect.score
    old_priority = prospect.priority.value if prospect.priority else None

    prio_result = calculate_lead_score_heuristics(
        prospect=prospect,
        call_count=call_count,
        activity_count=activity_count
    )

    prospect.previous_score = old_score
    prospect.score = prio_result.score
    prospect.score_change = (prio_result.score - old_score) if old_score is not None else 0
    prospect.previous_priority = old_priority
    prospect.priority = prio_result.priority

    db.commit()
    db.refresh(prospect)
    return prospect
