import json
import logging
from typing import List, Optional, Dict, Any
from datetime import datetime
from app.ai.client import ai_client
from app.ai.security import format_untrusted_content
from app.ai.confidence import calculate_heuristic_confidence, calculate_composite_confidence, clamp_confidence
from app.models.prospect import Prospect, PipelineStage
from app.schemas.ai import NextActionAIResult

logger = logging.getLogger("nexus.ai_next_action")


def suggest_next_action_heuristics(
    prospect: Prospect,
    fallback_reason: Optional[str] = "LLM_API_KEY_NOT_CONFIGURED",
    rep_preferences: Optional[Dict[str, Any]] = None,
    conversation_context: Optional[str] = None
) -> NextActionAIResult:
    """
    Deterministic Next Action recommender grounded in actual prospect signals,
    objections, pain points, and stage context.
    """
    stage = prospect.stage
    tone = (rep_preferences or {}).get("preferred_tone", "professional")
    length = (rep_preferences or {}).get("preferred_length", "standard")
    
    # Check for specific objections or pain points in conversation or prospect fields
    context_str = f"{prospect.notes or ''} {prospect.ai_summary or ''} {conversation_context or ''}".lower()
    matched_cats = 1

    if "soc2" in context_str or "compliance" in context_str or "security" in context_str:
        title = f"Send SOC2 & Enterprise Security Documentation to {prospect.first_name}"
        channel = "email"
        urgency = "high"
        talking_points = [
            "Provide audited SOC2 Type II compliance package and architecture overview",
            "Clarify data encryption standards (in-transit TLS 1.3 and at-rest AES-256)",
            "Offer a joint security alignment call with our solutions engineer"
        ]
        subject = f"Security & SOC2 Compliance Documentation for {prospect.company}"
        body = (
            f"Hi {prospect.first_name},\n\n"
            f"Following up on our discussion regarding security and compliance requirements at {prospect.company}. "
            f"I have attached our complete SOC2 Type II compliance report, data privacy whitepaper, and security architecture overview.\n\n"
            f"Please let me know if your security team would like to schedule a 15-minute verification call.\n\n"
            f"Best regards,"
        )
        rationale = "Grounded in prospect's specific security/SOC2 compliance concern discussed in recent interactions."
        matched_cats += 2

    elif "expensive" in context_str or "pricing" in context_str or "budget" in context_str:
        title = f"Deliver Tailored ROI & Pricing Breakdown for {prospect.company}"
        channel = "email"
        urgency = "high"
        talking_points = [
            "Detail tiered pricing model and volume discount options",
            "Present 12-month ROI model based on projected sales efficiency gains",
            "Offer flexible payment milestones"
        ]
        subject = f"Tailored ROI & Enterprise Pricing Breakdown — {prospect.company}"
        body = (
            f"Hi {prospect.first_name},\n\n"
            f"Following up on our conversation regarding {prospect.company}'s budget and commercial terms. "
            f"I have assembled a customized pricing model along with a projected ROI breakdown tailored for your team's headcount.\n\n"
            f"Let's connect for 10 minutes this week to walk through the tiered options.\n\n"
            f"Best regards,"
        )
        rationale = "Grounded in pricing and budget evaluation points raised by the prospect."
        matched_cats += 2

    elif "competitor" in context_str or "salesforce" in context_str or "hubspot" in context_str:
        title = f"Share Competitive Feature Comparison & Migration Roadmap"
        channel = "email"
        urgency = "high"
        talking_points = [
            "Highlight real-time conversation intelligence differentiation",
            "Demonstrate automated draft generation vs manual CRM logging",
            "Outline 48-hour seamless data migration process"
        ]
        subject = f"Competitive Solution Comparison & Migration Overview for {prospect.company}"
        body = (
            f"Hi {prospect.first_name},\n\n"
            f"In reference to our discussion comparing Nexus CRM with your current tooling. "
            f"I've summarized the key workflow advantages, automated conversation intelligence capabilities, and our seamless onboarding roadmap.\n\n"
            f"Looking forward to your thoughts!\n\n"
            f"Best regards,"
        )
        rationale = "Grounded in competitive differentiation discussed with prospect."
        matched_cats += 2

    elif stage == PipelineStage.LEAD:
        title = f"Initiate Discovery Call with {prospect.first_name}"
        channel = "phone"
        urgency = "high"
        talking_points = [
            f"Confirm current sales operations workflow at {prospect.company}",
            "Introduce quantifiable ROI metrics from similar industry implementations",
            "Establish evaluation timeline and key stakeholder requirements"
        ]
        subject = f"Connecting on {prospect.company}'s revenue intelligence initiatives"
        body = (
            f"Hi {prospect.first_name},\n\n"
            f"I came across {prospect.company}'s recent growth and wanted to connect. We help enterprise sales teams "
            f"automate conversation intelligence and accelerate pipeline execution.\n\n"
            f"Would you be open to a brief 15-minute introductory call this Thursday?\n\n"
            f"Best regards,"
        )
        rationale = "Lead is in initial discovery phase — prioritize phone outreach to confirm requirements."

    elif stage == PipelineStage.QUALIFIED:
        title = f"Schedule Technical Discovery Session for {prospect.company}"
        channel = "meeting"
        urgency = "medium"
        talking_points = [
            "Review specific integration requirements with internal systems",
            "Demonstrate AI summary and rolling multi-touch prospect memory",
            "Confirm timeline and target evaluation team members"
        ]
        subject = f"Technical Discovery Session — Nexus CRM & {prospect.company}"
        body = (
            f"Hi {prospect.first_name},\n\n"
            f"Great connecting earlier! To ensure Nexus CRM aligns seamlessly with your tech stack, I'd like to schedule "
            f"a 30-minute technical discovery session with our solutions architect.\n\n"
            f"Would Wednesday at 2:00 PM EST or Thursday at 11:00 AM EST work for your schedule?\n\n"
            f"Best regards,"
        )
        rationale = "Grounded in qualified pipeline stage progression requirements."

    elif stage in [PipelineStage.PROPOSAL, PipelineStage.NEGOTIATION]:
        title = f"Deliver Master Services Agreement & Contract Terms to {prospect.first_name}"
        channel = "email"
        urgency = "critical"
        talking_points = [
            "Walk through commercial terms, licensing count, and implementation support",
            "Address legal and data governance provisions",
            "Confirm kickoff timeline for onboarding"
        ]
        subject = f"Executive Agreement & Implementation Kickoff for {prospect.company}"
        body = (
            f"Hi {prospect.first_name},\n\n"
            f"I have finalized the commercial agreement reflecting our negotiated terms for {prospect.company}. "
            f"Attached is the proposal and signature-ready contract.\n\n"
            f"Once executed, our customer success team will initiate your onboarding within 48 hours.\n\n"
            f"Best regards,"
        )
        rationale = "Deal is in late-stage negotiation — focus on contract delivery and closing milestones."

    else:
        title = f"Follow Up with {prospect.first_name} on Next Milestones"
        channel = "email"
        urgency = "medium"
        talking_points = [
            "Check status on internal review",
            "Offer supplemental case studies and customer references",
            "Propose tentative calendar time for next alignment"
        ]
        subject = f"Checking in on next steps — {prospect.company}"
        body = (
            f"Hi {prospect.first_name},\n\n"
            f"Following up to see if you have any questions regarding the materials we discussed. "
            f"Happy to provide additional details or schedule a quick sync whenever convenient.\n\n"
            f"Best regards,"
        )
        rationale = "Standard cadence follow-up based on current pipeline positioning."

    dyn_conf = calculate_heuristic_confidence(
        categories_matched=matched_cats,
        signal_count=len(talking_points),
        content_length=len(context_str)
    )

    return NextActionAIResult(
        action_title=title,
        recommended_channel=channel,
        urgency=urgency,
        talking_points=talking_points,
        suggested_email_template=body,
        draft_subject=subject,
        draft_body=body,
        rationale=rationale,
        grounding_evidence={"stage": stage.value, "context_detected": "specific_objection" if "soc2" in context_str or "expensive" in context_str else "stage_cadence"},
        analysis_mode="heuristic",
        analysis_provider="deterministic_engine",
        analysis_model="crm-deterministic-engine",
        model="crm-deterministic-engine",
        fallback_reason=fallback_reason,
        confidence=dyn_conf,
        timestamp=datetime.utcnow().isoformat()
    )


async def suggest_next_action(
    prospect: Prospect,
    rep_preferences: Optional[Dict[str, Any]] = None,
    recent_threads: Optional[List[str]] = None,
    latest_conversation: Optional[str] = None,
    selected_model: Optional[str] = None,
    allow_fallback: bool = False
) -> NextActionAIResult:
    """
    LLM-powered Next Best Action & Grounded Email Draft Generator.
    """
    pref_tone = (rep_preferences or {}).get("preferred_tone", "consultative and professional")
    pref_len = (rep_preferences or {}).get("preferred_length", "medium (100-150 words)")
    
    memory_context = prospect.ai_memory or prospect.ai_summary or "None"
    conv_context = latest_conversation or ("\n".join(recent_threads) if recent_threads else "None")

    formatted_memory = format_untrusted_content(memory_context, label="persistent account memory")
    formatted_conv = format_untrusted_content(conv_context, label="latest conversation evidence")

    prompt = f"""
Recommend the grounded next best sales action and generate a complete personalized email draft for:

Prospect: {prospect.first_name} {prospect.last_name} ({prospect.title or 'Executive'})
Company: {prospect.company} (Industry: {prospect.industry or 'Technology'})
Pipeline Stage: {prospect.stage.value}
Deal Value: ${prospect.deal_value}
Lead Score: {prospect.score}/100
Response Status: {prospect.response_status or 'unresolved'}
AI Sentiment: {prospect.ai_sentiment or 'positive'}
Buying Intent: {prospect.ai_buying_intent or 'high'}

{formatted_memory}

{formatted_conv}

Rep Style Preferences:
- Tone: {pref_tone}
- Length: {pref_len}

CRITICAL RULES:
1. Ground the action title and email directly in the actual conversation context, statements, objections, and needs.
2. DO NOT invent facts that were not present in the conversation, notes, or CRM memory.
3. Generate a complete, ready-to-review email draft with a compelling subject line.

Output strictly valid JSON with:
- action_title (string, concise grounded action title)
- recommended_channel ('email', 'phone', 'meeting', 'linkedin')
- urgency ('high', 'medium', 'low')
- rationale (concise explanation citing the specific conversation evidence)
- talking_points (list of 3 specific bullet points)
- draft_subject (compelling subject line referencing real context)
- draft_body (personalized complete email draft ready for rep review)
- confidence (float 0.0 to 1.0)
"""

    logger.info("Generating grounded next action for prospect id=%d (%s) with model %s",
                prospect.id, prospect.company, selected_model or "(default)")
    res, mode, model, fallback_reason, raw_conf = await ai_client.generate_json(
        prompt,
        selected_model=selected_model,
        allow_fallback=allow_fallback
    )

    if mode == "llm" and res and "action_title" in res:
        try:
            comp_conf = calculate_composite_confidence(
                llm_reported_conf=raw_conf or res.get("confidence"),
                evidence_count=len(res.get("talking_points", [])),
                content_length=len(conv_context)
            )
            provider_name = "gemini" if "gemini" in str(model).lower() else ("local" if any(k in str(model).lower() for k in ["local", "llama", "ollama", "mistral"]) else ("openai" if "gpt" in str(model).lower() else "llm"))
            return NextActionAIResult(
                action_title=res.get("action_title", ""),
                recommended_channel=res.get("recommended_channel", "email"),
                urgency=res.get("urgency", "high"),
                rationale=res.get("rationale", "Generated by AI grounded in conversation evidence."),
                talking_points=res.get("talking_points", []),
                suggested_email_template=res.get("draft_body", ""),
                draft_subject=res.get("draft_subject", f"Following up on {prospect.company}'s requirements"),
                draft_body=res.get("draft_body", ""),
                grounding_evidence={"source": "llm_grounded", "context": conv_context[:200]},
                analysis_mode="llm",
                analysis_provider=provider_name,
                analysis_model=model,
                model=model,
                fallback_reason=None,
                confidence=comp_conf,
                timestamp=datetime.utcnow().isoformat()
            )
        except Exception as e:
            logger.warning("Failed to parse Next Action LLM response: %s", e)
            fallback_reason = f"PARSE_ERROR: {e}"

    if not allow_fallback and selected_model and selected_model.lower() not in ["heuristic", "deterministic", "rule"]:
        raise RuntimeError(f"Next action AI evaluation failed for provider/model '{model}': {fallback_reason}")

    logger.info("Next Action heuristic fallback used for prospect id=%d (reason: %s)", prospect.id, fallback_reason)
    return suggest_next_action_heuristics(
        prospect=prospect,
        fallback_reason=fallback_reason,
        rep_preferences=rep_preferences,
        conversation_context=conv_context
    )
