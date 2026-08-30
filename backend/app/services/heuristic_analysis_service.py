import re
from typing import List, Dict, Any, Optional
from datetime import datetime
from app.schemas.ai import ConversationAnalysisAIResult, CallAnalysisAIResult
from app.models.prospect import PipelineStage
from app.ai.confidence import calculate_heuristic_confidence, calculate_commitment_confidence, clamp_confidence
from app.ai.validation import validate_and_sanitize_analysis


def analyze_transcript_heuristics(
    content: str,
    source_type: str = "call",
    fallback_reason: Optional[str] = "LLM_API_KEY_NOT_CONFIGURED",
    metadata: Optional[Dict[str, Any]] = None
) -> ConversationAnalysisAIResult:
    """
    Deterministic Semantic NLP Engine to extract key sales insights from calls, emails, or documents.
    Designated strictly as a deterministic engine when LLM is unconfigured, unreachable, or as fallback.
    Performs semantic deal-state detection, intent resolution, change detection against previous prospect state,
    and derives realistic, evidence-based confidence dynamically.
    """
    lower = content.lower() if content else ""
    content_len = len(content or "")
    meta = metadata or {}

    # Extract previous prospect state from metadata if available
    prev_sentiment = meta.get("previous_sentiment") or meta.get("ai_sentiment")
    prev_intent = meta.get("previous_buying_intent") or meta.get("ai_buying_intent")
    prev_stage = meta.get("previous_stage") or meta.get("stage")
    prev_score = meta.get("previous_score") or meta.get("score")

    # =========================================================================
    # FALSE POSITIVE GUARDRAILS (Part 14)
    # Check if a negative keyword is actually NOT a rejection of Nexus:
    # 1. "We rejected the old proposal but are still interested in your new proposal"
    # 2. "The competitor / Salesforce rejected our proposal"
    # 3. "We are rejecting their offer" (rejecting competitor)
    # =========================================================================
    is_competitor_rejected_us = bool(re.search(r"(?:competitor|salesforce|hubspot|pipedrive|zoho|microsoft dynamics|dynamics|gong|clari|outreach|salesloft|other vendor)\s+(?:has\s+)?rejected\s+(?:our|the)\s+(?:\w+\s+)?proposal", lower))
    is_rejecting_competitor = bool(re.search(r"reject(?:ed|ing)\s+(?:their|the\s+other|competitor'?s?|salesforce|hubspot|pipedrive|zoho)\s+(?:proposal|offer)", lower))
    is_rejected_old_but_interested_new = bool(
        ("rejected" in lower or "reject" in lower or "passed on" in lower) and
        ("old proposal" in lower or "previous proposal" in lower or "initial proposal" in lower or "last proposal" in lower) and
        ("interested in" in lower or "new proposal" in lower or "updated proposal" in lower or "revised proposal" in lower or "still interested" in lower)
    )

    is_false_positive_rejection = is_competitor_rejected_us or is_rejecting_competitor or is_rejected_old_but_interested_new

    # =========================================================================
    # SEMANTIC DEAL-STATE DETECTION (Defense-in-depth: Rejection checked first)
    # =========================================================================

    # 1. Competitor Selected Patterns
    competitor_selected_patterns = [
        "went with another vendor", "decided to go with another vendor", "go with another vendor",
        "going with another vendor", "chosen another vendor", "chose another vendor",
        "selected another vendor", "selecting another vendor", "signed with another vendor",
        "chosen an alternative", "chose an alternative", "selected an alternative",
        "going with an alternative", "went with an alternative", "going with another provider",
        "went with another provider", "chose another provider", "selected another provider",
        "moving forward with another", "move forward with another", "decided to go with another",
        "went with a competitor", "chose a competitor", "selected a competitor",
        "signed with a competitor", "going with a competitor", "decided to go with a competitor",
        "go with a competitor", "chose another", "selected another"
    ]
    competitor_names = ["salesforce", "hubspot", "pipedrive", "zoho", "microsoft dynamics", "dynamics", "gong", "clari", "outreach", "salesloft"]
    has_competitor_switch = any(
        (
            f"moving forward with {c}" in lower or
            f"move forward with {c}" in lower or
            f"going with {c}" in lower or
            f"go with {c}" in lower or
            f"went with {c}" in lower or
            f"chose {c}" in lower or
            f"chosen {c}" in lower or
            f"selected {c}" in lower or
            f"signed with {c}" in lower or
            f"decided on {c}" in lower
        )
        for c in competitor_names
    )
    is_competitor_selected = not is_false_positive_rejection and (
        any(p in lower for p in competitor_selected_patterns) or has_competitor_switch
    )

    # 2. Budget Lost / Funding Cut Patterns
    budget_lost_patterns = [
        "budget has been removed", "budget was removed", "budget removed",
        "budget has been cut", "budget was cut", "budget cut", "lost our budget",
        "lost the budget", "budget eliminated", "budget was cancelled",
        "budget has been cancelled", "budget withdrawn", "budget was withdrawn",
        "no longer have budget", "no budget allocated", "budget was pulled", "budget pulled",
        "budget has been eliminated", "budget was eliminated",
        "funding was cut", "funding cut", "budget was frozen",
        "budget freeze", "hiring and spending freeze", "procurement freeze",
        "procurement is frozen", "procurement is indefinitely frozen",
        "all software initiatives are cancelled", "software initiatives are cancelled",
        "initiatives are cancelled", "project cancelled", "project has been cancelled"
    ]
    is_budget_lost = not is_false_positive_rejection and any(p in lower for p in budget_lost_patterns)

    # 3. Explicit Rejection & Project Cancellation
    explicit_rejection_patterns = [
        "cancelling the project", "cancel the project", "cancelled the project",
        "canceling the project", "cancel contract", "cancelling contract", "cancelled contract",
        "stop contacting", "do not contact", "remove us from your follow-up list",
        "remove from your list", "remove us", "unsubscribe", "remove me",
        "reject the proposal", "reject your proposal", "rejected the proposal", "rejected your proposal",
        "rejecting your proposal", "rejected our proposal", "explicitly reject",
        "rejected", "reject", "no longer want to be affiliates", "no longer want to be affiliated",
        "not want to be affiliates", "not want to be affiliated", "not want to be connected",
        "no longer want to be connected", "disconnect from your", "terminate our relationship",
        "terminate relationship", "terminate contract", "terminate partnership",
        "cancel our agreement", "cancel agreement", "cancel account", "delete my account"
    ]
    is_explicit_rejection = not is_false_positive_rejection and any(p in lower for p in explicit_rejection_patterns)

    # 4. On Hold Patterns
    on_hold_patterns = [
        "shelved indefinitely", "initiative has been shelved", "project has been shelved",
        "put on hold indefinitely", "on hold indefinitely", "frozen indefinitely",
        "paused indefinitely", "tabled indefinitely", "indefinitely on hold",
        "indefinitely frozen"
    ]
    is_on_hold = not is_false_positive_rejection and any(p in lower for p in on_hold_patterns)

    # 5. Soft Rejection Patterns
    soft_rejection_patterns = [
        "isn't the right fit", "is not the right fit", "not the right fit", "not a right fit",
        "not a fit for our team", "not a fit for us", "not a fit", "not the right fit for our team",
        "decided not to proceed", "not to proceed", "will not proceed", "won't be proceeding",
        "not proceeding", "decided not to move forward", "not move forward", "not moving forward",
        "won't be moving ahead", "will not be moving ahead", "not moving ahead", "won't be moving forward",
        "no longer evaluating solutions", "no longer evaluating", "stopped our evaluation",
        "stopped evaluating", "halted our evaluation", "closing our evaluation", "closed our evaluation",
        "close our evaluation", "ending our evaluation", "going in a different direction",
        "decided to go in a different direction", "chosen a different direction",
        "don't see enough value to continue", "do not see enough value to continue",
        "don't see enough value", "do not see enough value", "not seeing enough value",
        "handle this internally", "decided to handle this internally", "chosen to handle this internally",
        "building internally", "decided to build internally", "build this in-house",
        "handling this in-house", "handle in-house", "building this in-house",
        "no longer interested", "not interested in moving forward", "pass on this",
        "passing on this", "not interested at this time", "not interested",
        "rather than procuring", "build and handle this internally", "handle internally", "built internally",
        "no longer wish to", "no longer want to", "do not wish to continue", "don't wish to continue"
    ]
    is_soft_rejection = not is_false_positive_rejection and (
        any(p in lower for p in soft_rejection_patterns) or
        ("internally" in lower and ("build" in lower or "handle" in lower or "rather than procuring" in lower)) or
        ("in-house" in lower and ("build" in lower or "handle" in lower))
    )

    # 6. Price Objection & Concern Patterns (at_risk / concern - NOT closed lost!)
    price_concern_patterns = [
        "pricing is higher than expected", "price is higher than expected",
        "higher than expected", "too expensive for our current budget", "too expensive",
        "too costly", "price is too high", "pricing is too high", "expensive for our current budget",
        "cost concern", "budget concern", "outside of our budget range", "above our budget",
        "more than we budgeted"
    ]
    is_price_concern = any(p in lower for p in price_concern_patterns)

    # Determine overall terminal rejection vs concern
    is_terminal_lost = is_competitor_selected or is_explicit_rejection or is_soft_rejection or is_on_hold or is_budget_lost

    # 7. Strong Positive Purchase Signals (Only valid if NOT rejected/terminal lost)
    strong_positive_patterns = [
        "ready to move forward", "send the contract", "send contract", "please send the contract",
        "budget approved", "budget is approved", "received budget approval", "budget has been approved",
        "approved the budget", "approved budget", "approved the $", "approved $",
        "ready to sign", "ready to buy", "send the msa", "send msa",
        "send invoice", "approved the proposal", "sign the agreement",
        "procurement approved", "deal approved", "send over the agreement"
    ]
    is_strong_positive = not is_terminal_lost and any(p in lower for p in strong_positive_patterns)

    # Resolve Deal Outcome
    if is_competitor_selected:
        deal_outcome = "competitor_selected"
    elif is_explicit_rejection:
        deal_outcome = "explicit_rejection"
    elif is_on_hold:
        deal_outcome = "on_hold"
    elif is_budget_lost:
        deal_outcome = "budget_lost"
    elif is_soft_rejection:
        deal_outcome = "soft_rejection"
    elif is_strong_positive:
        deal_outcome = "drastic_positive"
    elif is_price_concern:
        deal_outcome = "at_risk"
    elif is_rejected_old_but_interested_new:
        deal_outcome = "concern"
    elif "concern" in lower or "hesitant" in lower or "blocker" in lower:
        deal_outcome = "concern"
    elif "demo" in lower or "qualif" in lower:
        deal_outcome = "qualified"
    else:
        deal_outcome = "exploratory"

    # =========================================================================
    # SENTIMENT & SENTIMENT SCORE ANALYSIS (Clean, un-fabricated polarity words)
    # =========================================================================
    positive_words = [
        "great", "love", "awesome", "excited", "perfect", "impressive",
        "valuable", "helpful", "sounds good", "looks good", "pleased",
        "delighted", "fantastic", "excellent"
    ]
    if not is_terminal_lost:
        positive_words.extend(["excited to work", "impressed with"])

    negative_words = [
        "expensive", "too costly", "no budget", "cancel", "bad", "dislike",
        "hesitant", "concern", "issue", "delay", "blocker", "stalled",
        "frustrated", "difficult", "problem", "not at this time", "higher than expected",
        "disappointed", "unhappy"
    ]

    pos_count = 0 if is_terminal_lost else sum(1 for w in positive_words if w in lower)
    neg_count = sum(1 for w in negative_words if w in lower)

    if is_terminal_lost:
        sentiment = "negative"
        sentiment_score = 0.10
        buying_intent_score = 0.05
    elif is_strong_positive:
        sentiment = "positive"
        sentiment_score = min(0.98, round(0.85 + (pos_count * 0.03), 2))
        buying_intent_score = 0.95
    elif is_price_concern:
        sentiment = "negative" if neg_count >= pos_count else "mixed"
        sentiment_score = 0.35 if sentiment == "negative" else 0.50
        buying_intent_score = 0.45
    elif is_rejected_old_but_interested_new:
        sentiment = "mixed"
        sentiment_score = 0.55
        buying_intent_score = 0.70
    elif pos_count > 0 and neg_count > 0 and abs(pos_count - neg_count) <= 1:
        sentiment = "mixed"
        sentiment_score = 0.50
        buying_intent_score = 0.50
    elif pos_count > neg_count and pos_count > 0:
        sentiment = "positive"
        sentiment_score = min(0.96, round(0.65 + (pos_count * 0.05), 2))
        buying_intent_score = min(0.90, round(0.60 + (pos_count * 0.05), 2))
    elif neg_count > pos_count and neg_count > 0:
        sentiment = "negative"
        sentiment_score = max(0.15, round(0.40 - (neg_count * 0.06), 2))
        buying_intent_score = max(0.20, round(0.40 - (neg_count * 0.05), 2))
    else:
        sentiment = "neutral"
        sentiment_score = 0.50
        buying_intent_score = 0.50

    # =========================================================================
    # TOPICS, OBJECTIONS, PAIN POINTS, COMPETITORS, COMMITMENTS, SIGNALS
    # =========================================================================
    matched_categories = 0

    # 1. Key topics
    key_topics: List[str] = []
    if "integration" in lower or "api" in lower or "webhook" in lower:
        key_topics.append("API & Systems Integration")
    if "security" in lower or "compliance" in lower or "soc2" in lower or "gdpr" in lower:
        key_topics.append("Security & Enterprise Compliance")
    if "pricing" in lower or "license" in lower or "cost" in lower or "tier" in lower or "budget" in lower:
        key_topics.append("Pricing Structure & Licensing Tiers")
    if "demo" in lower or "workflow" in lower or "feature" in lower or "product" in lower:
        key_topics.append("Feature Workflow & User Adoption")
    if "onboarding" in lower or "training" in lower or "support" in lower:
        key_topics.append("Implementation & Onboarding Support")

    if key_topics:
        matched_categories += 1
    elif is_terminal_lost:
        key_topics.append("Proposal Decision & Vendor Outcome")
    else:
        key_topics.append("General Discussion")

    # 2. Pain points (Only strictly matched, no fabricated defaults)
    pain_points: List[str] = []
    if "manual process" in lower or "manual data entry" in lower or "too slow" in lower or "slow sales cycle" in lower or "wasting time" in lower or "time consuming" in lower:
        pain_points.append("Manual data entry and slow sales cycle turnaround")
    if "pipeline visibility" in lower or "visibility" in lower or "forecast" in lower or "pipeline tracking" in lower:
        pain_points.append("Lack of real-time pipeline visibility and accurate revenue forecasting")
    if "low adoption" in lower or "software adoption" in lower or "difficult adoption" in lower:
        pain_points.append("Low sales team software adoption with previous tooling")
    if "missed follow-up" in lower or "missed follow up" in lower or "lead leakage" in lower:
        pain_points.append("Missed follow-ups and lead leakage across the funnel")

    if pain_points:
        matched_categories += 1

    # 3. Objections
    objections: List[str] = []
    if is_competitor_selected:
        objections.append("Prospect selected alternative vendor/competitor")
        matched_categories += 1
    elif is_explicit_rejection:
        objections.append("Prospect explicitly declined proposal / requested no further contact / cancelled project")
        matched_categories += 1
    elif is_budget_lost:
        objections.append("Budget withdrawn / removed for current initiative")
        matched_categories += 1
    elif is_on_hold:
        objections.append("Project / initiative shelved indefinitely")
        matched_categories += 1
    elif is_soft_rejection:
        objections.append("Prospect decided not to proceed / solution not right fit / handling internally")
        matched_categories += 1

    if is_price_concern or "too expensive" in lower or "price is higher" in lower:
        objections.append("Pricing & budget allocation constraints for current cycle")
    if "competitor" in lower or "alternative" in lower or "another vendor" in lower or has_competitor_switch:
        objections.append("Incumbent software comparison or competitor preference")
    if "timeline delay" in lower or "next quarter" in lower or "delayed to" in lower:
        objections.append("Implementation timeline prioritization and bandwidth")
    if "soc2" in lower or "gdpr" in lower or "compliance review" in lower or "legal review" in lower:
        objections.append("Security review, legal terms, and compliance sign-off")

    if len(objections) > (1 if is_terminal_lost else 0):
        matched_categories += 1

    # 4. Competitors mentioned
    competitors: List[str] = []
    comp_keywords = ["salesforce", "hubspot", "pipedrive", "zoho", "microsoft dynamics", "dynamics", "gong", "clari", "outreach", "salesloft"]
    for c in comp_keywords:
        if c in lower:
            competitors.append(c.title())
    if is_competitor_selected and not competitors:
        competitors.append("Alternative Vendor")
    if competitors:
        matched_categories += 1

    # 5. Budget info
    budget_info: Optional[str] = None
    budget_match = re.search(r"\$(\d+(?:,\d+)*(?:\.\d+)?|\d+k|\d+m)", lower)
    if budget_match:
        budget_info = f"Budget discussed around {budget_match.group(0).upper()}"
        matched_categories += 1
    elif is_strong_positive or "budget approved" in lower:
        budget_info = "Budget explicitly confirmed and approved"
        matched_categories += 1
    elif is_budget_lost:
        budget_info = "Budget withdrawn / removed"
        matched_categories += 1
    elif "budget" in lower and not is_terminal_lost:
        budget_info = "Budget discussed subject to commercial proposal"

    # 6. Decision maker info
    decision_makers: List[str] = []
    if "vp" in lower or "director" in lower or "ceo" in lower or "cro" in lower or "head of" in lower:
        decision_makers.append("Executive Leadership / Stakeholder")
    if "committee" in lower or "board of directors" in lower:
        decision_makers.append("Evaluation Committee")
    decision_maker_info = ", ".join(decision_makers) if decision_makers else None
    if decision_makers:
        matched_categories += 1

    # 7. Timeline detection
    timeline: Optional[str] = None
    if is_terminal_lost:
        timeline = "Opportunity terminated / Closed Lost"
    elif "q1" in lower or "q2" in lower or "q3" in lower or "q4" in lower:
        timeline = "Targeting quarterly milestone deployment"
        matched_categories += 1
    elif "next month" in lower or "next week" in lower:
        timeline = "Near-term implementation (1-4 weeks)"
        matched_categories += 1
    elif "asap" in lower or "immediate" in lower:
        timeline = "Immediate deployment priority"
        matched_categories += 1

    # 8. Action items & Next step
    action_items: List[str] = []
    if is_competitor_selected:
        action_items.append("Mark opportunity as Closed Lost (competitor selected) and record loss intelligence")
    elif is_terminal_lost:
        action_items.append("Mark opportunity as Closed Lost and record loss reason")
    elif is_strong_positive or "contract" in lower or "send the contract" in lower:
        action_items.append("Deliver Master Services Agreement (MSA) and contract for signature")
    elif is_price_concern:
        action_items.append("Prepare tailored commercial options / ROI justification to address price concerns")
    elif "soc2" in lower or "compliance" in lower or "security" in lower:
        action_items.append("Send security documentation addressing prospect's SOC2/compliance concern")
    elif "proposal" in lower or "quote" in lower:
        action_items.append("Send tailored pricing proposal and executive ROI summary")
    elif "demo" in lower:
        action_items.append("Schedule deep-dive technical demo with solutions team")
    else:
        action_items.append("Follow up within 48 hours to confirm decision timeline")

    # 9. Questions asked
    questions_asked: List[str] = []
    for sentence in re.split(r"[.?!\n]", content or ""):
        s = sentence.strip()
        if "?" in s or any(s.lower().startswith(qw) for qw in ["how do you", "what is the", "can we", "is there a", "when can we"]):
            if len(s) > 10:
                questions_asked.append(s)
    unanswered_questions = [q for q in questions_asked if any(k in q.lower() for k in ["pricing", "timeline", "security", "integration", "support"])]
    if questions_asked:
        matched_categories += 1

    # 10. Commitments & structured commitments
    commitments: List[str] = []
    structured_commitments: List[Dict[str, Any]] = []

    if not is_terminal_lost:
        date_mention = None
        if "friday" in lower or "by friday" in lower:
            date_mention = "friday"
        elif "tomorrow" in lower or "24h" in lower:
            date_mention = "tomorrow"
        elif "next week" in lower:
            date_mention = "next week"
        elif "48 hour" in lower or "2 days" in lower:
            date_mention = "in 48 hours"

        # Commitment: Pricing
        if "pricing" in lower and ("send" in lower or "share" in lower or "please send" in lower or "promised" in lower):
            commitments.append("Sales rep promised to send enterprise pricing")
            ev_snip = next((s.strip() for s in re.split(r"[.!\n]", content or "") if "pricing" in s.lower()), "Please send pricing by Friday.")
            conf_c = calculate_commitment_confidence(has_action=True, has_owner=True, has_due_date=bool(date_mention), has_evidence=bool(ev_snip), source="fallback")
            structured_commitments.append({
                "action": "Send enterprise pricing",
                "owner": "sales_rep",
                "due_date_str": date_mention,
                "confidence": conf_c,
                "evidence": ev_snip,
                "extraction_source": "fallback"
            })

        # Commitment: SOC2 / Security
        if ("soc2" in lower or "security" in lower or "compliance" in lower) and ("send" in lower or "documentation" in lower or "share" in lower):
            commitments.append("Sales rep promised to send SOC2 security documentation")
            ev_snip = next((s.strip() for s in re.split(r"[.!\n]", content or "") if "soc2" in s.lower() or "security" in s.lower()), "Please send us the SOC2 documentation.")
            conf_c = calculate_commitment_confidence(has_action=True, has_owner=True, has_due_date=bool(date_mention), has_evidence=bool(ev_snip), source="fallback")
            structured_commitments.append({
                "action": "Send SOC2 documentation",
                "owner": "sales_rep",
                "due_date_str": date_mention,
                "confidence": conf_c,
                "evidence": ev_snip,
                "extraction_source": "fallback"
            })

        # Commitment: Review proposal
        if "will review" in lower or "will check with" in lower:
            commitments.append("Prospect committed to review proposal with stakeholders")
            conf_c = calculate_commitment_confidence(has_action=True, has_owner=True, has_due_date=bool(date_mention), has_evidence=True, source="fallback")
            structured_commitments.append({
                "action": "Review proposal with stakeholders",
                "owner": "prospect",
                "due_date_str": date_mention or "next week",
                "confidence": conf_c,
                "evidence": "Prospect mentioned they will review with internal team",
                "extraction_source": "fallback"
            })

        # Commitment: Contract / agreement delivery
        if ("send the contract" in lower or "send contract" in lower or "send over the agreement" in lower or "send the agreement" in lower) and not any(c.get("action") == "Send contract for signature" for c in structured_commitments):
            commitments.append("Sales rep committed to send contract for signature")
            ev_snip = next((s.strip() for s in re.split(r"[.!\n]", content or "") if "contract" in s.lower() or "agreement" in s.lower() or "send" in s.lower()), "Please send the contract tomorrow.")
            conf_c = calculate_commitment_confidence(has_action=True, has_owner=True, has_due_date=bool(date_mention), has_evidence=True, source="fallback")
            structured_commitments.append({
                "action": "Send contract for signature",
                "owner": "sales_rep",
                "due_date_str": date_mention or "tomorrow",
                "confidence": conf_c,
                "evidence": ev_snip,
                "extraction_source": "fallback"
            })

    if commitments:
        matched_categories += 1

    # 11. Buyer intent & signals (Task 4: Grounded signals ONLY, no fabrication)
    signals: List[str] = []
    if is_terminal_lost:
        signals = []
    elif is_strong_positive:
        signals.append("Explicit budget authorization and purchase intent confirmed")
        matched_categories += 1
    elif any(p in lower for p in ["ready to evaluate", "interested in purchasing", "looking to procure", "interested in moving forward", "send proposal", "send a quote", "send quote", "requesting pricing"]):
        signals.append("Active solution evaluation and commercial proposal interest")
        matched_categories += 1
    elif any(p in lower for p in ["interested in the platform", "interested in the solution", "interested in your product", "keen to explore"]):
        signals.append("Active product fit interest and qualification")
        matched_categories += 1

    if pos_count > 0 or neg_count > 0:
        matched_categories += 1

    # 12. Risks
    risks: List[str] = []
    if is_competitor_selected:
        risks.append("Deal lost — competitor selected by prospect")
    elif is_terminal_lost:
        risks.append("Deal lost — prospect declined to proceed")
    elif is_price_concern:
        risks.append("Commercial risk: price or budget objection raised")
    if competitors and not is_competitor_selected:
        risks.append("Active competitive evaluation in progress")

    # Primary Intent Resolution
    if is_terminal_lost:
        intent = "rejection"
    elif is_strong_positive:
        intent = "ready_to_buy"
    elif is_price_concern:
        intent = "interested_with_objection"
    elif "pricing" in lower or "quote" in lower:
        intent = "pricing_inquiry"
    elif "reschedule" in lower or "schedule the meeting" in lower or "meeting" in lower or "call" in lower:
        intent = "meeting_request"
    elif pos_count > neg_count and pos_count > 0:
        intent = "evaluating_solution"
    else:
        intent = "exploratory"

    # Urgency
    if is_terminal_lost:
        follow_up_urgency = "low"
    elif is_strong_positive:
        follow_up_urgency = "critical"
    elif is_price_concern:
        follow_up_urgency = "high"
    else:
        follow_up_urgency = "medium"

    recommended_next_action = action_items[0] if action_items else "Follow up with prospect"

    # Recommended Stage
    if is_terminal_lost:
        stage = PipelineStage.CLOSED_LOST
    elif is_strong_positive or "send the contract" in lower or "sign the agreement" in lower:
        stage = PipelineStage.NEGOTIATION
    elif is_price_concern:
        stage = PipelineStage.PROPOSAL if ("proposal" in str(prev_stage or "").lower() or "pricing" in lower) else PipelineStage.QUALIFIED
    elif "proposal" in lower or "quote" in lower:
        stage = PipelineStage.PROPOSAL
    elif "demo" in lower or pos_count >= 3:
        stage = PipelineStage.QUALIFIED
    else:
        stage = PipelineStage.CONTACTED

    # =========================================================================
    # EVIDENCE GROUNDING LIST
    # =========================================================================
    evidence_list: List[str] = []
    if is_competitor_selected:
        evidence_list.append(f"Prospect indicated decision to select competitor/alternative: '{content[:120]}'")
    elif is_terminal_lost:
        evidence_list.append(f"Prospect indicated decision not to proceed: '{content[:120]}'")
    elif is_strong_positive:
        evidence_list.append(f"Prospect confirmed purchase/budget approval: '{content[:120]}'")
    elif is_price_concern:
        evidence_list.append(f"Prospect raised price objection: '{content[:120]}'")
    for c in structured_commitments:
        if c.get("evidence"):
            evidence_list.append(f"Commitment: {c['action']} ({c['evidence']})")

    # =========================================================================
    # CHANGE DETECTION & PREVIOUS PROSPECT STATE COMPARISON
    # =========================================================================
    prev_was_positive = (
        str(prev_sentiment or "").lower() == "positive" or
        str(prev_intent or "").lower() in ["very_high", "high"] or
        (isinstance(prev_score, int) and prev_score >= 60) or
        (isinstance(prev_score, (int, float)) and prev_score >= 60)
    )
    prev_was_low_or_med = (
        str(prev_intent or "").lower() in ["low", "medium", "none"] or
        (isinstance(prev_score, (int, float)) and prev_score <= 45)
    )

    if is_terminal_lost and prev_was_positive:
        change_type = "drastic_negative"
        change_magnitude = 0.90
    elif is_terminal_lost:
        change_type = "moderate_negative"
        change_magnitude = 0.60
    elif is_strong_positive and (prev_was_low_or_med or str(prev_stage or "").lower() in ["lead", "contacted"]):
        change_type = "drastic_positive"
        change_magnitude = 0.85
    elif is_strong_positive:
        change_type = "moderate_positive"
        change_magnitude = 0.60
    elif is_price_concern:
        change_type = "moderate_negative"
        change_magnitude = 0.40
    elif pos_count > neg_count + 1:
        change_type = "moderate_positive"
        change_magnitude = 0.40
    elif neg_count > pos_count + 1:
        change_type = "moderate_negative"
        change_magnitude = 0.40
    else:
        change_type = "unchanged"
        change_magnitude = 0.0

    # Sentiment Trend
    if prev_sentiment:
        prev_s = str(prev_sentiment).lower()
        curr_s = sentiment.lower()
        if prev_s == "positive" and curr_s == "negative":
            sentiment_trend = "sharp_decline" if is_terminal_lost else "declining"
        elif prev_s in ["positive", "neutral"] and curr_s == "negative":
            sentiment_trend = "declining"
        elif prev_s in ["negative", "mixed"] and curr_s == "positive":
            sentiment_trend = "improving"
        elif prev_s == curr_s:
            sentiment_trend = "stable"
        else:
            sentiment_trend = "stable"
    else:
        sentiment_trend = "sharp_decline" if is_terminal_lost else ("improving" if is_strong_positive else "stable")

    # =========================================================================
    # TASK 5: UNRECOGNIZED INPUT / LOW SIGNAL MATCH DETECTION
    # =========================================================================
    sentences = [s.strip() for s in re.split(r"[.!?\n]", content or "") if len(s.strip()) > 10]
    is_unrecognized = (
        content_len > 0 and
        matched_categories == 0 and
        not is_terminal_lost and
        not is_strong_positive
    )

    if is_unrecognized:
        requires_review = True
        review_reason = "No recognizable sales language patterns matched -- review manually"
        source_quality = "low"
        sentiment = "neutral"
        sentiment_score = 0.50
        buying_intent_score = 0.50
        intent = "exploratory"
        deal_outcome = "exploratory"
        signals = []
        objections = []
        pain_points = []
        summary_text = (
            f"Note: No recognizable sales language patterns matched -- review manually. "
            f"Source text snippet: '{sentences[0]}'." if sentences
            else "No recognizable sales language patterns matched -- review manually."
        )
        final_confidence = calculate_heuristic_confidence(
            categories_matched=0,
            signal_count=0,
            content_length=content_len
        )
    else:
        requires_review = False
        review_reason = None
        source_quality = "good"
        if len(sentences) >= 2:
            summary_text = f"Discussion focused on: '{sentences[0]}'. Prospect status: {deal_outcome.replace('_', ' ').title()} ({action_items[0] if action_items else 'Follow up'})."
        elif sentences:
            summary_text = f"Interaction note: '{sentences[0]}'. Classified as {deal_outcome.replace('_', ' ')}."
        else:
            summary_text = f"Communication ({source_type}) regarding requirements, solution fit, and next milestones."

        total_signals = len(signals) + len(objections) + len(pain_points) + len(commitments) + len(competitors)
        final_cats = max(matched_categories, 2) if (is_terminal_lost or is_strong_positive) else matched_categories
        final_signals = total_signals + (3 if (is_terminal_lost or is_strong_positive) else 0)

        final_confidence = calculate_heuristic_confidence(
            categories_matched=final_cats,
            signal_count=final_signals,
            content_length=content_len,
            is_direct_intent_match=is_strong_positive or is_terminal_lost,
            is_rejection=is_terminal_lost
        )
        if is_terminal_lost or is_strong_positive:
            final_confidence = max(final_confidence, 0.90)

    # =========================================================================
    # TASK 2: ROUTE OUTPUT THROUGH VALIDATOR & SANITIZER
    # =========================================================================
    raw_result_dict = {
        "summary": summary_text,
        "sentiment": sentiment,
        "sentiment_score": sentiment_score,
        "sentiment_confidence": final_confidence,
        "intent": intent,
        "deal_outcome": deal_outcome,
        "change_type": change_type,
        "change_magnitude": change_magnitude,
        "buying_intent_score": buying_intent_score,
        "previous_sentiment": prev_sentiment,
        "previous_buying_intent": prev_intent,
        "previous_stage": str(prev_stage) if prev_stage else None,
        "previous_score": int(prev_score) if prev_score is not None else None,
        "score_change": None,
        "sentiment_trend": sentiment_trend,
        "evidence": evidence_list,
        "key_objections": objections,
        "objections": objections,
        "action_items": action_items,
        "talk_ratio": 0.45,
        "recommended_stage": stage.value if isinstance(stage, PipelineStage) else stage,
        "buyer_intent_signals": signals,
        "buying_signals": signals,
        "key_topics": key_topics,
        "topics": key_topics,
        "customer_pain_points": pain_points,
        "pain_points": pain_points,
        "questions_asked": questions_asked,
        "important_commitments": commitments,
        "commitments": commitments,
        "structured_commitments": structured_commitments,
        "competitors_mentioned": competitors,
        "competitors": competitors,
        "budget_info": budget_info,
        "decision_maker_info": decision_maker_info,
        "decision_makers": decision_makers,
        "timeline": timeline,
        "risks": risks,
        "unanswered_questions": unanswered_questions,
        "next_step_signals": action_items,
        "recommended_next_action": recommended_next_action,
        "recommended_follow_up": recommended_next_action,
        "follow_up_recommendation": recommended_next_action,
        "follow_up_urgency": follow_up_urgency,
        "analysis_mode": "heuristic",
        "analysis_provider": "deterministic_engine",
        "analysis_model": "crm-deterministic-engine",
        "analysis_source": source_type,
        "source_type": source_type,
        "model": "crm-deterministic-engine",
        "fallback_reason": fallback_reason,
        "confidence": final_confidence,
        "requires_review": requires_review,
        "review_reason": review_reason,
        "source_quality": source_quality,
        "timestamp": datetime.utcnow().isoformat()
    }

    sanitized_dict, is_valid, val_note = validate_and_sanitize_analysis(
        analysis_dict=raw_result_dict,
        raw_content=content
    )

    raw_stage = sanitized_dict.get("recommended_stage", "contacted")
    try:
        final_stage = PipelineStage(raw_stage.lower() if isinstance(raw_stage, str) else raw_stage.value)
    except Exception:
        final_stage = PipelineStage.CONTACTED

    final_signals = sanitized_dict.get("buying_signals") or sanitized_dict.get("buyer_intent_signals") or []

    return ConversationAnalysisAIResult(
        summary=sanitized_dict.get("summary", summary_text),
        sentiment=sanitized_dict.get("sentiment", sentiment),
        sentiment_score=float(sanitized_dict.get("sentiment_score", sentiment_score)),
        sentiment_confidence=final_confidence,
        intent=sanitized_dict.get("intent", intent),
        deal_outcome=sanitized_dict.get("deal_outcome", deal_outcome),
        change_type=change_type,
        change_magnitude=change_magnitude,
        buying_intent_score=buying_intent_score,
        previous_sentiment=prev_sentiment,
        previous_buying_intent=prev_intent,
        previous_stage=str(prev_stage) if prev_stage else None,
        previous_score=int(prev_score) if prev_score is not None else None,
        score_change=None,
        sentiment_trend=sentiment_trend,
        evidence=sanitized_dict.get("evidence", evidence_list),
        key_objections=sanitized_dict.get("objections", objections),
        objections=sanitized_dict.get("objections", objections),
        action_items=sanitized_dict.get("action_items", action_items),
        talk_ratio=0.45,
        recommended_stage=final_stage,
        buyer_intent_signals=final_signals,
        buying_signals=final_signals,
        key_topics=sanitized_dict.get("topics", key_topics),
        topics=sanitized_dict.get("topics", key_topics),
        customer_pain_points=sanitized_dict.get("pain_points", pain_points),
        pain_points=sanitized_dict.get("pain_points", pain_points),
        questions_asked=questions_asked,
        important_commitments=sanitized_dict.get("commitments", commitments),
        commitments=sanitized_dict.get("commitments", commitments),
        structured_commitments=sanitized_dict.get("structured_commitments", structured_commitments),
        competitors_mentioned=sanitized_dict.get("competitors", competitors),
        competitors=sanitized_dict.get("competitors", competitors),
        budget_info=sanitized_dict.get("budget_info", budget_info),
        decision_maker_info=sanitized_dict.get("decision_maker_info", decision_maker_info),
        decision_makers=decision_makers,
        timeline=sanitized_dict.get("timeline", timeline),
        risks=sanitized_dict.get("risks", risks),
        unanswered_questions=sanitized_dict.get("unanswered_questions", unanswered_questions),
        next_step_signals=sanitized_dict.get("action_items", action_items),
        recommended_next_action=sanitized_dict.get("recommended_next_action", recommended_next_action),
        recommended_follow_up=sanitized_dict.get("recommended_follow_up", recommended_next_action),
        follow_up_recommendation=sanitized_dict.get("follow_up_recommendation", recommended_next_action),
        follow_up_urgency=sanitized_dict.get("follow_up_urgency", follow_up_urgency),
        analysis_mode="heuristic",
        analysis_provider="deterministic_engine",
        analysis_model="crm-deterministic-engine",
        analysis_source=source_type,
        source_type=source_type,
        model="crm-deterministic-engine",
        fallback_reason=fallback_reason,
        confidence=final_confidence,
        requires_review=sanitized_dict.get("requires_review", requires_review),
        review_reason=sanitized_dict.get("review_reason", review_reason),
        source_quality=sanitized_dict.get("source_quality", source_quality),
        timestamp=datetime.utcnow().isoformat()
    )
