import re
import logging
from typing import Dict, Any, Tuple
from app.models.prospect import PipelineStage
from app.ai.confidence import clamp_confidence

logger = logging.getLogger("nexus.ai_validation")

REJECTION_PATTERNS = [
    "decided not to move forward", "not move forward", "not moving forward", "won't be moving forward",
    "decided not to proceed", "not to proceed", "not proceed", "will not proceed", "won't be proceeding",
    "rejected", "reject the proposal", "reject your proposal", "rejected our proposal", "rejected the proposal",
    "went with another vendor", "chose another vendor", "selected another vendor", "decided to go with another vendor", "going with another vendor",
    "went with a competitor", "chose a competitor", "selected a competitor", "decided to go with a competitor", "going with a competitor", "go with a competitor",
    "not interested", "no longer interested", "not interested at this time", "not interested in moving forward",
    "pass on this", "passing on this",
    "cancel the project", "cancel contract", "cancelling the project", "cancelled the project",
    "remove us from your follow-up list", "remove from your list", "remove us",
    "unsubscribe", "stop contacting", "not a fit", "do not contact",
    "not the right fit", "isn't the right fit", "is not the right fit", "not a right fit",
    "going in a different direction", "decided to go in a different direction",
    "handle this internally", "handle internally", "building internally", "build this in-house", "handling this in-house"
]

POSITIVE_PURCHASE_PATTERNS = [
    "ready to move forward", "send the contract", "send contract", "please send the contract",
    "budget approved", "ready to sign", "send the enterprise plan", "discuss pricing",
    "signed the agreement", "purchase confirmed", "we agree to terms", "order confirmed"
]

VALID_SENTIMENTS = {"positive", "neutral", "negative", "mixed"}
VALID_URGENCIES = {"critical", "high", "medium", "low"}


def validate_and_sanitize_analysis(
    analysis_dict: Dict[str, Any],
    raw_content: str
) -> Tuple[Dict[str, Any], bool, str]:
    """
    Lightweight deterministic validation layer.
    Validates LLM structured outputs against raw observable evidence to prevent:
    1. Invalid status escalation (e.g. closed_won without agreement/contract)
    2. Contradictory signals (e.g. ready_to_buy on explicit rejections)
    3. Malformed or impossible numeric/enum values

    Returns: (sanitized_dict, is_valid, validation_notes)
    """
    if not isinstance(analysis_dict, dict):
        return {}, False, "Analysis output is not a valid dictionary"

    sanitized = dict(analysis_dict)
    lower_content = (raw_content or "").lower()
    
    # False positive guardrails (e.g. rejecting old proposal but interested in new, or competitor rejected)
    is_competitor_rejected_us = bool(re.search(r"(?:competitor|salesforce|hubspot|pipedrive|zoho|microsoft dynamics|dynamics|gong|clari|outreach|salesloft|other vendor)\s+(?:has\s+)?rejected\s+(?:our|the)\s+(?:\w+\s+)?proposal", lower_content))
    is_rejecting_competitor = bool(re.search(r"reject(?:ed|ing)\s+(?:their|the\s+other|competitor'?s?|salesforce|hubspot|pipedrive|zoho)\s+(?:proposal|offer)", lower_content))
    is_rejected_old_but_interested_new = bool(
        ("rejected" in lower_content or "reject" in lower_content or "passed on" in lower_content) and
        ("old proposal" in lower_content or "previous proposal" in lower_content or "initial proposal" in lower_content or "last proposal" in lower_content) and
        ("interested in" in lower_content or "new proposal" in lower_content or "updated proposal" in lower_content or "revised proposal" in lower_content or "still interested" in lower_content)
    )
    is_false_positive_rejection = is_competitor_rejected_us or is_rejecting_competitor or is_rejected_old_but_interested_new

    is_rejection = not is_false_positive_rejection and any(p in lower_content for p in REJECTION_PATTERNS)
    has_positive_evidence = any(p in lower_content for p in POSITIVE_PURCHASE_PATTERNS)

    validation_modified = False
    validation_notes = []

    # 1. Contradictory Evidence Check: Rejection in text vs Positive LLM output
    if is_rejection:
        current_intent = str(sanitized.get("intent", "")).lower()
        if current_intent not in ["rejection", "unsubscribe", "not_interested", "lost"]:
            sanitized["intent"] = "rejection"
            validation_modified = True
            validation_notes.append("Corrected intent to 'rejection' due to explicit negative/rejection phrases in content.")

        sanitized["sentiment"] = "negative"
        sanitized["sentiment_score"] = min(0.20, float(sanitized.get("sentiment_score", 0.15)))
        sanitized["recommended_stage"] = PipelineStage.CLOSED_LOST.value
        sanitized["follow_up_urgency"] = "low"
        sanitized["buyer_intent_signals"] = []
        sanitized["buying_signals"] = []
        if sanitized.get("deal_outcome") not in ["competitor_selected", "explicit_rejection", "soft_rejection", "budget_lost", "on_hold"]:
            sanitized["deal_outcome"] = "soft_rejection"
            validation_modified = True

    # 2. Invalid Stage Escalation Check: closed_won without proof
    raw_stage = str(sanitized.get("recommended_stage", "")).lower()
    if raw_stage == "closed_won" and not has_positive_evidence:
        sanitized["recommended_stage"] = PipelineStage.QUALIFIED.value
        validation_modified = True
        validation_notes.append("Downgraded stage from 'closed_won' to 'qualified': no contract or confirmation evidence in source.")

    # 3. Validate and Clamp Sentiments & Scores
    sent = str(sanitized.get("sentiment", "neutral")).lower()
    if sent not in VALID_SENTIMENTS:
        sanitized["sentiment"] = "neutral"
    
    score = sanitized.get("sentiment_score")
    try:
        f_score = float(score) if score is not None else 0.50
        sanitized["sentiment_score"] = max(0.0, min(1.0, round(f_score, 2)))
    except (ValueError, TypeError):
        sanitized["sentiment_score"] = 0.50

    # 4. Validate and Clamp Urgency
    urgency = str(sanitized.get("follow_up_urgency", "medium")).lower()
    if urgency not in VALID_URGENCIES:
        sanitized["follow_up_urgency"] = "medium"

    # 5. Sanitize Lists and String fields
    for list_field in ["topics", "buying_signals", "objections", "pain_points", "questions_asked", "action_items", "commitments", "risks", "competitors"]:
        val = sanitized.get(list_field)
        if isinstance(val, str):
            sanitized[list_field] = [val] if val.strip() else []
        elif not isinstance(val, list):
            sanitized[list_field] = []
        else:
            # Deduplicate and strip empty strings
            cleaned_list = []
            for item in val:
                if item and isinstance(item, str) and item.strip() and item.strip() not in cleaned_list:
                    cleaned_list.append(item.strip())
            sanitized[list_field] = cleaned_list

    # 6. Sanitize Structured Commitments
    commits = sanitized.get("structured_commitments")
    if not isinstance(commits, list):
        sanitized["structured_commitments"] = []
    else:
        valid_commits = []
        for c in commits:
            if isinstance(c, dict) and c.get("action"):
                c["confidence"] = clamp_confidence(c.get("confidence"), default=0.75)
                valid_commits.append(c)
        sanitized["structured_commitments"] = valid_commits

    status_msg = "Validated successfully" if not validation_modified else "; ".join(validation_notes)
    if validation_modified:
        logger.info("[VALIDATION_ADJUSTMENT] %s", status_msg)

    return sanitized, True, status_msg
