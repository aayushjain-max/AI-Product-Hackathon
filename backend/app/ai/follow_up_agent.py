import json
import logging
from typing import Dict, Any, Optional, List, Tuple
from datetime import datetime, timedelta
from sqlalchemy.orm import Session

from app.ai.client import ai_client
from app.ai.confidence import calculate_heuristic_confidence, calculate_composite_confidence, clamp_confidence
from app.ai.security import format_untrusted_content
from app.models.prospect import Prospect, PipelineStage, PriorityLevel
from app.models.commitment import Commitment, CommitmentOwner, CommitmentStatus
from app.models.call import Call
from app.models.activity import Activity, ActivityType
from app.models.email_sync import EmailThread, EmailMessage, MessageDirection
from app.models.recommendation import Recommendation, RecommendationFeedback
from app.schemas.follow_up import (
    FollowUpRecommendationResponse,
    FollowUpEvidenceItem,
    CommitmentResponse
)

logger = logging.getLogger("nexus.follow_up_agent")


class FollowUpAgent:
    """
    Central FollowUpAgent Orchestration Layer.
    
    Transforms the CRM from a passive system into an active, proactive sales follow-up agent.
    Answers the central sales question: "What should this sales representative do RIGHT NOW?"
    
    Combines:
    - Extracted explicit commitments & promises
    - Audio call transcripts & email threads
    - Opportunity value & pipeline stage
    - Response delays & unanswered buyer questions
    - Adaptive rep preferences & historical cadence
    - Automatic escalation rules
    """

    def __init__(self):
        pass

    def evaluate_commitments(
        self,
        db: Session,
        prospect_id: int
    ) -> List[Commitment]:
        """
        Retrieves all commitments for the prospect and dynamically updates their status
        (e.g., flags overdue commitments if due_date < now).
        """
        now = datetime.utcnow()
        commitments = db.query(Commitment).filter(Commitment.prospect_id == prospect_id).all()
        
        updated = False
        for c in commitments:
            if c.status not in [CommitmentStatus.COMPLETED, CommitmentStatus.CANCELLED]:
                if c.due_date:
                    if c.due_date < now:
                        if c.status != CommitmentStatus.OVERDUE:
                            c.status = CommitmentStatus.OVERDUE
                            updated = True
                    elif (c.due_date - now).total_seconds() <= 86400:
                        if c.status != CommitmentStatus.DUE_SOON:
                            c.status = CommitmentStatus.DUE_SOON
                            updated = True
                    else:
                        if c.status != CommitmentStatus.PENDING:
                            c.status = CommitmentStatus.PENDING
                            updated = True
        if updated:
            db.commit()
            
        return commitments

    def calculate_urgency_score(
        self,
        prospect: Prospect,
        commitments: List[Commitment],
        activities: List[Activity],
        threads: List[EmailThread],
        latest_call: Optional[Call] = None
    ) -> Tuple[int, str, List[Dict[str, Any]], str, int, Optional[str]]:
        """
        Calculates Follow-Up Urgency Score (0-100) independently from Lead Score.
        Returns: (urgency_score, priority, score_factors, why_now, escalation_level, escalation_message)
        """
        now = datetime.utcnow()
        score = 15
        factors = []
        why_now_reasons = []

        # 1. Commitment Evaluation (Very High Impact)
        overdue_rep_commits = [c for c in commitments if c.status == CommitmentStatus.OVERDUE and c.owner == CommitmentOwner.SALES_REP]
        overdue_prospect_commits = [c for c in commitments if c.status == CommitmentStatus.OVERDUE and c.owner == CommitmentOwner.PROSPECT]
        due_soon_commits = [c for c in commitments if c.status == CommitmentStatus.DUE_SOON]
        pending_rep_commits = [c for c in commitments if c.status == CommitmentStatus.PENDING and c.owner == CommitmentOwner.SALES_REP]

        if overdue_rep_commits:
            score += 45
            days_overdue = max(1, (now - overdue_rep_commits[0].due_date).days) if overdue_rep_commits[0].due_date else 1
            commit_titles = ", ".join([f"'{c.title}'" for c in overdue_rep_commits[:2]])
            factors.append({
                "factor": "Overdue Promised Commitment",
                "points": 45,
                "reason": f"Sales rep promised {commit_titles} which is now {days_overdue} day(s) overdue."
            })
            why_now_reasons.append(f"You promised to {overdue_rep_commits[0].action.lower()} and it is now {days_overdue} day(s) overdue.")
        elif due_soon_commits:
            score += 30
            factors.append({
                "factor": "Commitment Due Today",
                "points": 30,
                "reason": f"Commitment '{due_soon_commits[0].title}' is due within 24 hours."
            })
            why_now_reasons.append(f"Your promised follow-up '{due_soon_commits[0].title}' is due today.")
        elif pending_rep_commits:
            score += 15
            factors.append({
                "factor": "Active Rep Commitment",
                "points": 15,
                "reason": f"Pending commitment '{pending_rep_commits[0].title}' logged."
            })

        # 2. Unanswered Outbound Email / Prospect Silence
        unanswered_thread = next((t for t in threads if t.unanswered and t.last_message_direction == MessageDirection.OUTBOUND), None)
        if unanswered_thread and unanswered_thread.last_message_at:
            days_since_email = (now - unanswered_thread.last_message_at).days
            if days_since_email >= 3:
                pts = 25 if days_since_email >= 5 else 18
                score += pts
                factors.append({
                    "factor": "Unanswered Outbound Email",
                    "points": pts,
                    "reason": f"Outbound email '{unanswered_thread.subject}' unanswered for {days_since_email} days."
                })
                if not why_now_reasons:
                    why_now_reasons.append(f"The prospect has not replied to '{unanswered_thread.subject}' in {days_since_email} days.")

        # 3. Pipeline Stage & Deal Value Sizing
        if prospect.stage in [PipelineStage.PROPOSAL, PipelineStage.NEGOTIATION]:
            score += 20
            factors.append({
                "factor": f"High Stakes Stage ({prospect.stage.value.title()})",
                "points": 20,
                "reason": f"Opportunity is in active commercial closing stage ({prospect.stage.value})."
            })
        elif prospect.stage == PipelineStage.QUALIFIED:
            score += 12
            factors.append({
                "factor": "Qualified Opportunity",
                "points": 12,
                "reason": "Opportunity is validated and ready for next technical/commercial milestone."
            })

        if prospect.deal_value >= 50000:
            score += 15
            factors.append({
                "factor": "High Enterprise Value",
                "points": 15,
                "reason": f"Significant revenue impact (${prospect.deal_value:,.0f})."
            })
        elif prospect.deal_value >= 20000:
            score += 8
            factors.append({
                "factor": "Mid-Market Value",
                "points": 8,
                "reason": f"Mid-market deal value (${prospect.deal_value:,.0f})."
            })

        # 4. Buying Intent Signals
        intent = (prospect.ai_buying_intent or "").lower()
        if intent in ["very_high", "high"]:
            score += 15
            factors.append({
                "factor": "Strong Buying Intent",
                "points": 15,
                "reason": "High intent signals detected in recent conversation transcripts."
            })
            if not why_now_reasons:
                why_now_reasons.append(f"Strong purchase intent signals detected with target evaluation timeline.")

        # 5. Last Contact Delay & Stale Risk
        if prospect.last_contacted_at:
            days_inactive = (now - prospect.last_contacted_at).days
            if days_inactive >= 7:
                score += 12
                factors.append({
                    "factor": "Communication Delay",
                    "points": 12,
                    "reason": f"No touchpoint recorded for {days_inactive} days."
                })
                if not why_now_reasons:
                    why_now_reasons.append(f"No touchpoints recorded in the last {days_inactive} days.")
            elif days_inactive >= 4:
                score += 6
                factors.append({
                    "factor": "Follow-Up Window",
                    "points": 6,
                    "reason": f"Last contact was {days_inactive} days ago."
                })

        # 6. Response Status Flag
        if prospect.response_status == "action_required":
            score += 15
            factors.append({
                "factor": "Action Required Status",
                "points": 15,
                "reason": "CRM flagged pending rep action required."
            })

        # 7. Deal Outcome & Change Event Adaptations (Part 8)
        outcome = (prospect.deal_outcome or "").lower()
        if outcome in ["competitor_selected", "explicit_rejection", "soft_rejection", "budget_lost", "on_hold"] or prospect.stage == PipelineStage.CLOSED_LOST:
            score = min(score, 20)
            factors.append({
                "factor": "Deal Lost / Rejection Outcome",
                "points": -30,
                "reason": f"Prospect status '{outcome or 'closed_lost'}' removes aggressive follow-up urgency."
            })
            why_now_reasons = [f"Deal marked as Closed Lost ({outcome.replace('_', ' ') or 'rejection'}). Log loss intelligence and archive or send relationship note."]
        elif outcome in ["drastic_positive", "closed_won"] or prospect.stage == PipelineStage.CLOSED_WON:
            score = max(score, 90)
            factors.append({
                "factor": "Confirmed Purchase / Budget Approval",
                "points": 40,
                "reason": "Explicit budget approval or purchase intent confirmed. Fast-track contracts immediately."
            })
            why_now_reasons = [f"Prospect confirmed purchase/budget approval. Deliver Master Services Agreement (MSA) and contracts immediately."]
        elif outcome == "at_risk" or prospect.change_type == "drastic_negative":
            score += 30
            factors.append({
                "factor": "At Risk / Price Objection",
                "points": 30,
                "reason": "Commercial objection or negative shift detected. Objection-handling intervention required."
            })
            why_now_reasons = [f"Prospect raised pricing/commercial concerns. Urgent tailored response needed before deal momentum is lost."]

        # Clamp Urgency Score between 10 and 99
        urgency_score = max(10, min(99, score))

        # Escalation Logic (0 = None, 1 = Reminder, 2 = High Priority, 3 = Manager Escalation)
        escalation_level = 0
        escalation_message = None

        if outcome in ["competitor_selected", "explicit_rejection", "soft_rejection"] or prospect.stage == PipelineStage.CLOSED_LOST:
            escalation_level = 0
            escalation_message = None
        elif overdue_rep_commits:
            oldest_overdue = min([c.due_date for c in overdue_rep_commits if c.due_date], default=now)
            days_overdue = (now - oldest_overdue).days
            if days_overdue >= 5:
                escalation_level = 3
                escalation_message = f"{prospect.company} follow-up has been overdue for {days_overdue} days despite reminders. Immediate managerial review or re-assignment recommended."
            elif days_overdue >= 3:
                escalation_level = 2
                escalation_message = f"Urgent: {len(overdue_rep_commits)} promised follow-up(s) for {prospect.company} are overdue by {days_overdue} days."
            else:
                escalation_level = 1
                escalation_message = f"Reminder: Promised follow-up for {prospect.company} is due today."
        elif urgency_score >= 85 and prospect.last_contacted_at and (now - prospect.last_contacted_at).days >= 6:
            escalation_level = 2
            escalation_message = f"Critical high-value opportunity (${prospect.deal_value:,.0f}) is at risk due to lack of recent follow-up."

        # Priority label
        if outcome in ["competitor_selected", "explicit_rejection", "soft_rejection"] or prospect.stage == PipelineStage.CLOSED_LOST:
            priority = "low"
        elif urgency_score >= 80 or overdue_rep_commits or escalation_level >= 2:
            priority = "critical"
        elif urgency_score >= 60:
            priority = "high"
        elif urgency_score >= 40:
            priority = "medium"
        else:
            priority = "low"

        # Default why now if empty
        if not why_now_reasons:
            why_now = f"Account is in {prospect.stage.value.replace('_', ' ')} stage; scheduled touchpoint recommended to maintain momentum."
        else:
            why_now = why_now_reasons[0]

        return urgency_score, priority, factors, why_now, escalation_level, escalation_message

    def extract_grounded_evidence(
        self,
        prospect: Prospect,
        commitments: List[Commitment],
        latest_call: Optional[Call] = None,
        threads: Optional[List[EmailThread]] = None
    ) -> List[FollowUpEvidenceItem]:
        """
        Builds structured provenance citations from real conversation transcripts,
        commitments, and email threads.
        """
        evidence_items: List[FollowUpEvidenceItem] = []

        # 1. Commitment Evidence
        for c in commitments:
            if c.evidence:
                evidence_items.append(FollowUpEvidenceItem(
                    source_type=c.source_type,
                    timestamp=c.source_timestamp.strftime("%b %d, %Y") if c.source_timestamp else (c.created_at.strftime("%b %d, %Y") if c.created_at else "Recent"),
                    snippet=c.evidence,
                    detected_signal=f"Explicit promise: '{c.action}' (Status: {c.status.value if hasattr(c.status, 'value') else c.status})"
                ))

        # 2. Latest Call Evidence
        if latest_call and latest_call.transcript:
            snippet = latest_call.transcript[:240].strip() + ("..." if len(latest_call.transcript) > 240 else "")
            evidence_items.append(FollowUpEvidenceItem(
                source_type="call",
                timestamp=latest_call.recorded_at.strftime("%b %d, %Y") if latest_call.recorded_at else "Recent Call",
                snippet=snippet,
                detected_signal=f"Call analysis: {latest_call.ai_summary or 'Discovery session recorded'}"
            ))

        # 3. Email Thread Evidence
        if threads:
            for t in threads[:2]:
                if t.snippet:
                    evidence_items.append(FollowUpEvidenceItem(
                        source_type="email",
                        timestamp=t.last_message_at.strftime("%b %d, %Y") if t.last_message_at else "Recent Email",
                        snippet=f"Subject: {t.subject} — {t.snippet[:180]}",
                        detected_signal="Unanswered outbound email" if t.unanswered else "Recent email exchange"
                    ))

        # 4. Fallback from Prospect Notes/Memory
        if not evidence_items and prospect.notes:
            evidence_items.append(FollowUpEvidenceItem(
                source_type="crm_activity",
                timestamp="Account Record",
                snippet=prospect.notes[:200],
                detected_signal="CRM Account Notes & History"
            ))

        return evidence_items

    async def generate_recommendation(
        self,
        db: Session,
        prospect: Prospect,
        rep_preferences: Optional[Dict[str, Any]] = None,
        force_refresh: bool = False
    ) -> FollowUpRecommendationResponse:
        """
        Generates a complete structured recommendation for a prospect:
        1. Gathers full prospect context
        2. Evaluates active & overdue commitments
        3. Computes follow-up urgency score
        4. Reuses active cached recommendation if valid & fresh, or generates via LLM/Heuristics
        5. Grounded personalized email draft & evidence citations
        6. Persists recommendation record in database
        """
        # Gather Context
        commitments = self.evaluate_commitments(db, prospect.id)
        activities = db.query(Activity).filter(Activity.prospect_id == prospect.id).order_by(Activity.created_at.desc()).all()
        threads = db.query(EmailThread).filter(EmailThread.prospect_id == prospect.id).order_by(EmailThread.last_message_at.desc()).all()
        latest_call = db.query(Call).filter(Call.prospect_id == prospect.id).order_by(Call.recorded_at.desc()).first()

        # Urgency & Scoring
        urgency_score, priority, factors, why_now, esc_level, esc_msg = self.calculate_urgency_score(
            prospect=prospect,
            commitments=commitments,
            activities=activities,
            threads=threads,
            latest_call=latest_call
        )

        # Grounded Evidence
        evidence_items = self.extract_grounded_evidence(
            prospect=prospect,
            commitments=commitments,
            latest_call=latest_call,
            threads=threads
        )

        now_dt = datetime.utcnow()
        rec_existing = db.query(Recommendation).filter(
            Recommendation.prospect_id == prospect.id,
            Recommendation.is_active == True
        ).first()

        # Instant Cache Hit: If active valid recommendation exists and force_refresh is not set, update dynamic scores & return immediately
        if rec_existing and rec_existing.suggested_body and not force_refresh:
            is_snooze_active = bool(rec_existing.status == "snoozed" and rec_existing.snoozed_until and rec_existing.snoozed_until > now_dt)
            rec_existing.urgency = priority
            rec_existing.follow_up_urgency_score = urgency_score
            rec_existing.why_now = why_now
            rec_existing.escalation_level = esc_level
            rec_existing.escalation_message = esc_msg
            rec_existing.evidence_json = json.dumps([e.model_dump() for e in evidence_items])
            rec_existing.commitments_json = json.dumps([c.id for c in commitments])
            
            prospect.next_action = rec_existing.action_title
            prospect.next_action_recommendation = rec_existing.action_title
            prospect.next_action_priority = priority
            db.commit()
            db.refresh(rec_existing)

            commitment_responses = [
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
                for c in commitments
            ]

            return FollowUpRecommendationResponse(
                prospect_id=prospect.id,
                prospect_name=f"{prospect.first_name} {prospect.last_name}",
                company=prospect.company,
                deal_value=float(prospect.deal_value or 0.0),
                stage=prospect.stage.value,
                lead_score=prospect.score,
                lead_priority=prospect.priority.value if hasattr(prospect.priority, 'value') else str(prospect.priority),
                priority=priority,
                follow_up_urgency_score=urgency_score,
                reason=rec_existing.action_description or why_now,
                why_now=why_now,
                detected_commitments=commitment_responses,
                next_best_action=rec_existing.action_title,
                channel=rec_existing.recommended_channel or "email",
                suggested_timing=rec_existing.suggested_timing or "today",
                draft_subject=rec_existing.suggested_subject or f"Following up on our discussion — {prospect.company}",
                draft_body=rec_existing.suggested_body,
                evidence=evidence_items,
                escalation_level=esc_level,
                escalation_message=esc_msg,
                confidence=rec_existing.confidence or 0.85,
                recommendation_id=rec_existing.id,
                analysis_mode=rec_existing.analysis_mode or "heuristic",
                model=rec_existing.model or "crm-deterministic-engine",
                status=rec_existing.status,
                snoozed_until=rec_existing.snoozed_until.isoformat() if rec_existing.snoozed_until else None,
                is_snoozed=is_snooze_active,
                created_at=rec_existing.created_at.isoformat() if rec_existing.created_at else None
            )

        # Determine Next Best Action & Channel
        overdue_commits = [c for c in commitments if c.status == CommitmentStatus.OVERDUE and c.owner == CommitmentOwner.SALES_REP]
        due_soon_commits = [c for c in commitments if c.status == CommitmentStatus.DUE_SOON]

        outcome = (prospect.deal_outcome or "").lower()
        is_terminal_loss = outcome in ["competitor_selected", "explicit_rejection", "soft_rejection", "budget_lost", "on_hold"] or prospect.stage == PipelineStage.CLOSED_LOST

        action_title = f"Follow up with {prospect.first_name} regarding {prospect.company}'s evaluation"
        channel = "email"
        timing = "today"
        detailed_reason = f"Proactive follow-up regarding {prospect.company}'s evaluation."

        if outcome in ["competitor_selected"]:
            action_title = f"Log competitor loss intelligence & send relationship note to {prospect.first_name}"
            channel = "email"
            timing = "this_week"
            detailed_reason = f"Prospect chose another vendor/competitor. Standard sales push halted; archive loss reason and maintain relationship."
        elif outcome in ["explicit_rejection", "soft_rejection"]:
            action_title = f"Record loss reason & archive {prospect.company}"
            channel = "email"
            timing = "this_week"
            detailed_reason = f"Prospect decided not to proceed. Conclude outreach respectfully."
        elif outcome == "at_risk":
            action_title = f"Address commercial & pricing objections with {prospect.first_name}"
            channel = "email"
            timing = "today"
            detailed_reason = f"Prospect raised pricing/commercial hesitation. Provide tailored commercial flexibility or ROI context."
        elif outcome in ["drastic_positive", "closed_won"] or prospect.stage == PipelineStage.CLOSED_WON:
            action_title = f"Deliver Master Services Agreement (MSA) and contracts to {prospect.first_name}"
            channel = "email"
            timing = "immediate"
            detailed_reason = f"Prospect confirmed budget/purchase approval. Deliver contracts for signature immediately."
        elif overdue_commits:
            actions_list = " + ".join([c.action for c in overdue_commits])
            action_title = f"Fulfill overdue commitment: {actions_list}"
            channel = "email"
            timing = "immediate"
            detailed_reason = f"{prospect.first_name} requested {actions_list.lower()} and the promised follow-up is now overdue. Send the requested documentation immediately."
        elif due_soon_commits:
            actions_list = " + ".join([c.action for c in due_soon_commits])
            action_title = f"Send promised {actions_list} to {prospect.first_name}"
            channel = "email"
            timing = "today"
            detailed_reason = f"Follow-up promised for today regarding {actions_list.lower()}."
        elif prospect.next_action:
            action_title = prospect.next_action
            channel = "email" if "email" in prospect.next_action.lower() or "send" in prospect.next_action.lower() else ("phone" if "call" in prospect.next_action.lower() else "meeting")
            timing = "today"
            detailed_reason = f"Scheduled next step: {prospect.next_action}."

        # Adaptive Rep Preferences
        pref_tone = (rep_preferences or {}).get("preferred_tone", "professional and consultative")
        pref_length = (rep_preferences or {}).get("preferred_length", "concise and direct (75-125 words)")

        # Generate Grounded Draft via LLM with Heuristic Fallback
        draft_subject = ""
        draft_body = ""
        analysis_mode = "heuristic"
        model_name = "crm-deterministic-engine"
        confidence = calculate_heuristic_confidence(
            categories_matched=len(evidence_items) + len(commitments),
            signal_count=len(commitments),
            content_length=len(str(why_now)) + 100
        )

        # Prepare context prompt with security delimiters
        from app.ai.security import format_untrusted_content
        from app.ai.confidence import calculate_composite_confidence

        evidence_raw = "\n".join([f"- [{e.source_type.upper()}]: {e.snippet}" for e in evidence_items])
        commitments_raw = "\n".join([f"- {c.action} (due: {c.due_date}, status: {c.status.value if hasattr(c.status, 'value') else c.status})" for c in commitments])
        
        evidence_context = format_untrusted_content(evidence_raw or "Standard stage cadence", label="conversation evidence")
        commitments_context = format_untrusted_content(commitments_raw or "None", label="commitments context")

        prompt = f"""
You are the Nexus CRM AI Follow-Up Agent. Generate a grounded next best action recommendation and a personalized email draft for:

Prospect: {prospect.first_name} {prospect.last_name} ({prospect.title or 'Decision Maker'})
Company: {prospect.company} (Industry: {prospect.industry or 'Technology'})
Deal Value: ${prospect.deal_value}
Pipeline Stage: {prospect.stage.value}
Deal Outcome: {outcome or 'active'}
Follow-Up Urgency Score: {urgency_score}/100 ({priority.upper()})
Why Now: {why_now}

Detected Commitments:
{commitments_context}

Evidence from Conversations & Emails:
{evidence_context}

Rep Style Preferences:
- Tone: {pref_tone}
- Length: {pref_length}

CRITICAL RULES:
1. If the deal outcome is competitor_selected or explicit_rejection, generate a gracious closing relationship email thanking them for their time and keeping the door open. DO NOT push for a sales demo.
2. If the deal outcome is at_risk / price concern, address the pricing objection directly with helpful options.
3. Ground the email draft directly in the actual commitments, requests, and discussions (e.g. if SOC2 and enterprise pricing were promised, specifically address them).
4. DO NOT use generic phrases like "just checking in" or "touching base".
5. Never claim an attachment exists unless metadata confirms it.
6. Write a compelling subject line and ready-to-send draft body.

Output strictly valid JSON with:
- action_title (concise grounded action title)
- channel ('email', 'phone', 'meeting')
- suggested_timing ('immediate', 'today', 'tomorrow', 'this_week')
- reason (1-2 sentences explaining why this follow-up is needed now)
- draft_subject (subject line)
- draft_body (complete email body)
- confidence (float 0.0 to 1.0)
"""

        res, mode, model, fallback_reason, conf = await ai_client.generate_json(prompt)
        if mode == "llm" and res and "draft_body" in res and "action_title" in res:
            action_title = res.get("action_title", action_title)
            channel = res.get("channel", channel)
            timing = res.get("suggested_timing", timing)
            detailed_reason = res.get("reason", detailed_reason)
            draft_subject = res.get("draft_subject", f"Following up on our discussion — {prospect.company}")
            draft_body = res.get("draft_body", "")
            if "i have attached" in draft_body.lower() or "i've attached" in draft_body.lower() or "attached is" in draft_body.lower() or "attached are" in draft_body.lower():
                draft_body = draft_body.replace("I have attached", "Here are the details for").replace("I've attached", "Here are the details for").replace("Attached is", "Here is").replace("Attached are", "Here are")
            analysis_mode = "llm"
            model_name = model
            confidence = calculate_composite_confidence(
                llm_reported_conf=conf or res.get("confidence"),
                evidence_count=len(evidence_items) + len(commitments),
                content_length=len(draft_body)
            )
        else:
            # Deterministic grounded fallback
            analysis_mode = "heuristic"
            model_name = "crm-deterministic-engine"
            
            # Grounded heuristics based on deal outcome and commitments
            if outcome in ["competitor_selected", "explicit_rejection", "soft_rejection"]:
                draft_subject = f"Thank you for your time — {prospect.company}"
                draft_body = (
                    f"Hi {prospect.first_name},\n\n"
                    f"Thank you for taking the time to evaluate Nexus. We understand you've decided to go in another direction for now.\n\n"
                    f"We wish {prospect.company} all the best with your implementation and would love to stay in touch for future initiatives.\n\n"
                    f"Best regards,"
                )
            elif outcome == "at_risk":
                draft_subject = f"Commercial options & pricing overview for {prospect.company}"
                draft_body = (
                    f"Hi {prospect.first_name},\n\n"
                    f"Following our recent discussion regarding {prospect.company}'s budget and licensing requirements, "
                    f"I wanted to share flexible pricing tiers and ROI projections tailored to your current team size.\n\n"
                    f"Let me know if you have 10 minutes to review these options this week.\n\n"
                    f"Best regards,"
                )
            elif outcome in ["drastic_positive", "closed_won"] or prospect.stage == PipelineStage.CLOSED_WON:
                draft_subject = f"Nexus Agreement & Master Services Agreement for {prospect.company}"
                draft_body = (
                    f"Hi {prospect.first_name},\n\n"
                    f"We're thrilled to partner with {prospect.company}! As discussed, please review the finalized agreement and terms below.\n\n"
                    f"Let me know if your legal team has any questions prior to signature.\n\n"
                    f"Best regards,"
                )
            elif overdue_commits or "pricing" in action_title.lower() or "soc2" in action_title.lower():
                draft_subject = f"Enterprise Pricing & SOC2 Compliance Documentation for {prospect.company}"
                draft_body = (
                    f"Hi {prospect.first_name},\n\n"
                    f"Following up on our conversation regarding {prospect.company}'s evaluation. "
                    f"As promised, I wanted to share our detailed enterprise pricing breakdown and our complete SOC2 Type II security package details.\n\n"
                    f"Please let me know if your team has any questions or if you would like to schedule a brief walkthrough this week.\n\n"
                    f"Best regards,"
                )
            elif prospect.stage in [PipelineStage.PROPOSAL, PipelineStage.NEGOTIATION]:
                draft_subject = f"Following up on our proposal for {prospect.company}"
                draft_body = (
                    f"Hi {prospect.first_name},\n\n"
                    f"I wanted to follow up on the commercial proposal we shared for {prospect.company}. "
                    f"We're excited about the opportunity to partner with your team and wanted to confirm if you've had a chance to review the terms.\n\n"
                    f"Looking forward to helping you finalize the next steps.\n\n"
                    f"Best regards,"
                )
            else:
                draft_subject = f"Next steps for {prospect.company}'s sales operations"
                draft_body = (
                    f"Hi {prospect.first_name},\n\n"
                    f"Following up on our recent touchpoint regarding {prospect.company}'s revenue intelligence initiatives. "
                    f"Let's connect for 10 minutes this week to review the rollout roadmap.\n\n"
                    f"Best regards,"
                )

        # Persist Recommendation in Database
        now_dt = datetime.utcnow()
        rec = db.query(Recommendation).filter(
            Recommendation.prospect_id == prospect.id,
            Recommendation.is_active == True
        ).first()

        # Check if currently snoozed
        is_snooze_active = bool(rec and rec.status == "snoozed" and rec.snoozed_until and rec.snoozed_until > now_dt)

        if not rec:
            rec = Recommendation(
                organization_id=prospect.organization_id or 1,
                prospect_id=prospect.id,
                user_id=prospect.owner_id,
                recommendation_type="follow_up_email" if channel == "email" else channel,
                action_title=action_title,
                action_description=detailed_reason,
                urgency=priority,
                follow_up_urgency_score=urgency_score,
                why_now=why_now,
                suggested_timing=timing,
                recommended_channel=channel,
                suggested_subject=draft_subject,
                suggested_body=draft_body,
                evidence_json=json.dumps([e.model_dump() for e in evidence_items]),
                commitments_json=json.dumps([c.id for c in commitments]),
                escalation_level=esc_level,
                escalation_message=esc_msg,
                analysis_mode=analysis_mode,
                model=model_name,
                confidence=confidence,
                status="pending",
                is_active=True
            )
            db.add(rec)
        else:
            rec.action_title = action_title
            rec.action_description = detailed_reason
            rec.urgency = priority
            rec.follow_up_urgency_score = urgency_score
            rec.why_now = why_now
            rec.suggested_timing = timing
            rec.recommended_channel = channel
            rec.suggested_subject = draft_subject
            rec.suggested_body = draft_body
            rec.evidence_json = json.dumps([e.model_dump() for e in evidence_items])
            rec.commitments_json = json.dumps([c.id for c in commitments])
            rec.escalation_level = esc_level
            rec.escalation_message = esc_msg
            rec.analysis_mode = analysis_mode
            rec.model = model_name
            rec.confidence = confidence
            if not is_snooze_active and rec.status in ["completed", "dismissed"]:
                rec.status = "pending"

        # Also sync Next Action to Prospect model
        prospect.next_action = action_title
        prospect.next_action_recommendation = action_title
        prospect.next_action_priority = priority
        db.commit()
        db.refresh(rec)

        # Build Response
        commitment_responses = [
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
            for c in commitments
        ]

        is_snoozed_now = bool(rec.status == "snoozed" and rec.snoozed_until and rec.snoozed_until > now_dt)

        return FollowUpRecommendationResponse(
            prospect_id=prospect.id,
            prospect_name=f"{prospect.first_name} {prospect.last_name}",
            company=prospect.company,
            deal_value=float(prospect.deal_value or 0.0),
            stage=prospect.stage.value,
            lead_score=prospect.score,
            lead_priority=prospect.priority.value if hasattr(prospect.priority, 'value') else str(prospect.priority),
            priority=priority,
            follow_up_urgency_score=urgency_score,
            reason=detailed_reason,
            why_now=why_now,
            detected_commitments=commitment_responses,
            next_best_action=action_title,
            channel=channel,
            suggested_timing=timing,
            draft_subject=draft_subject,
            draft_body=draft_body,
            evidence=evidence_items,
            escalation_level=esc_level,
            escalation_message=esc_msg,
            confidence=confidence,
            recommendation_id=rec.id,
            analysis_mode=analysis_mode,
            model=model_name,
            status=rec.status,
            snoozed_until=rec.snoozed_until.isoformat() if rec.snoozed_until else None,
            is_snoozed=is_snoozed_now,
            created_at=rec.created_at.isoformat() if rec.created_at else None
        )


follow_up_agent = FollowUpAgent()
