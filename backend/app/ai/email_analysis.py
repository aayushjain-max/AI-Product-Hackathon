from typing import Dict, Any, Optional, List
from datetime import datetime
from app.ai.client import ai_client
from app.ai.security import format_untrusted_content
from app.ai.cache import analysis_cache, PROMPT_VERSION
from app.ai.confidence import calculate_heuristic_confidence, calculate_composite_confidence, clamp_confidence
from app.ai.validation import validate_and_sanitize_analysis
from app.schemas.ai import EmailAnalysisResult


def analyze_email_heuristics(
    subject: str,
    body: str,
    direction: str = "inbound",
    fallback_reason: Optional[str] = "LLM_API_KEY_NOT_CONFIGURED"
) -> EmailAnalysisResult:
    full_text = f"{subject} {body}".strip()
    lower = full_text.lower()

    # Intent detection
    intent = "neutral"
    action_required = False
    matched_categories = 0
    signals_count = 0

    if "pricing" in lower or "cost" in lower or "quote" in lower or "proposal" in lower:
        intent = "pricing_inquiry"
        action_required = True
        matched_categories += 1
        signals_count += 1
    elif "demo" in lower or "meet" in lower or "schedule" in lower or "call" in lower or "time to chat" in lower:
        intent = "meeting_request"
        action_required = True
        matched_categories += 1
        signals_count += 1
    elif "interested" in lower or "sounds good" in lower or "let's move forward" in lower or "sign" in lower:
        intent = "interested"
        action_required = True
        matched_categories += 1
        signals_count += 1
    elif "not interested" in lower or "unsubscribe" in lower or "remove me" in lower or "reject" in lower:
        intent = "unsubscribe"
        action_required = False
        matched_categories += 1
        signals_count += 1
    elif "competitor" in lower or "already have" in lower or "too expensive" in lower:
        intent = "objection"
        action_required = True
        matched_categories += 1
        signals_count += 1

    # Sentiment
    if "great" in lower or "thanks" in lower or "excited" in lower or "love" in lower or intent == "interested":
        sentiment = "positive"
        matched_categories += 1
    elif "frustrated" in lower or "issue" in lower or "bad" in lower or "cancel" in lower or intent == "unsubscribe":
        sentiment = "negative"
        matched_categories += 1
    else:
        sentiment = "neutral"

    # Entities
    key_entities = [w for w in ["pricing", "demo", "security", "contract", "timeline"] if w in lower]
    if key_entities:
        matched_categories += 1
        signals_count += len(key_entities)

    # Suggested Reply
    if intent == "pricing_inquiry":
        reply = "Hi,\n\nThanks for reaching out! I've attached our tiered enterprise pricing overview. Let's schedule 15 minutes to review volume discounts for your team.\n\nBest,"
    elif intent == "meeting_request":
        reply = "Hi,\n\nLooking forward to meeting! Would Thursday at 2:00 PM EST or Friday at 11:00 AM EST work for your calendar?\n\nBest,"
    elif intent == "interested":
        reply = "Hi,\n\nThat's great news! I will send over the agreement and implementation kickoff details right away.\n\nBest,"
    elif intent == "unsubscribe":
        reply = "Hi,\n\nThank you for letting us know. We have updated our records and removed you from future correspondence.\n\nBest,"
    else:
        reply = "Hi,\n\nThank you for your response. Let me know if you have any questions as you review our materials.\n\nBest,"

    summary = f"Email regarding '{subject[:60]}...' with {sentiment} sentiment and {intent.replace('_', ' ')} intent."

    dyn_conf = calculate_heuristic_confidence(
        categories_matched=matched_categories,
        signal_count=signals_count,
        content_length=len(full_text),
        is_direct_intent_match=(intent in ["pricing_inquiry", "meeting_request", "interested"]),
        is_rejection=(intent == "unsubscribe")
    )

    return EmailAnalysisResult(
        summary=summary,
        intent=intent,
        sentiment=sentiment,
        action_required=action_required,
        recommended_reply=reply,
        suggested_follow_up_timeframe="Within 24 hours" if action_required else "Nurture track (5-7 days)",
        key_entities=key_entities,
        analysis_mode="heuristic",
        model="crm-deterministic-engine",
        fallback_reason=fallback_reason,
        confidence=dyn_conf,
        timestamp=datetime.utcnow().isoformat()
    )


async def analyze_email_communication(
    subject: str,
    direction: str,
    messages_snippet: str,
    selected_model: Optional[str] = None,
    allow_fallback: bool = False
) -> EmailAnalysisResult:
    """
    Analyzes an email or full thread using LLM with cache, security delimiters, and heuristic fallback.
    """
    full_content = f"Subject: {subject}\nDirection: {direction}\n\n{messages_snippet}"
    provider, model_name, _, _ = ai_client.get_active_provider(selected_model)

    # Cache lookup
    cached = analysis_cache.get(full_content, analysis_type="email", model_name=model_name, prompt_version=PROMPT_VERSION)
    if cached and isinstance(cached, dict):
        try:
            return EmailAnalysisResult(**cached)
        except Exception:
            pass

    formatted = format_untrusted_content(f"Subject: {subject}\nDirection: {direction}\nThread:\n{messages_snippet}", label="email thread")

    prompt = f"""
    Analyze this sales email communication:
    {formatted}

    Output JSON with:
    - summary (1-2 sentence overview of the conversation state)
    - intent ('interested', 'objection', 'pricing_inquiry', 'meeting_request', 'unsubscribe', 'neutral')
    - sentiment ('positive', 'neutral', 'negative')
    - action_required (boolean)
    - recommended_reply (personalized complete reply draft ready for sales rep)
    - suggested_follow_up_timeframe (e.g. 'Within 4 hours', 'Within 24 hours', 'Next week')
    - key_entities (list of key product/deal entities mentioned)
    - confidence (float 0.0 to 1.0 extraction confidence)
    """

    res, mode, model, fallback_reason, raw_conf = await ai_client.generate_json(
        prompt,
        selected_model=selected_model,
        allow_fallback=allow_fallback
    )
    if mode == "llm" and res and isinstance(res, dict) and "summary" in res:
        try:
            sanitized, _, _ = validate_and_sanitize_analysis(res, raw_content=full_content)
            comp_conf = calculate_composite_confidence(
                llm_reported_conf=raw_conf or res.get("confidence"),
                evidence_count=len(sanitized.get("key_entities", [])),
                content_length=len(full_content)
            )

            provider_name = "gemini" if "gemini" in str(model).lower() else ("local" if any(k in str(model).lower() for k in ["local", "llama", "ollama", "mistral"]) else ("openai" if "gpt" in str(model).lower() else "llm"))
            result = EmailAnalysisResult(
                summary=sanitized.get("summary", ""),
                intent=sanitized.get("intent", "neutral"),
                sentiment=sanitized.get("sentiment", "neutral"),
                action_required=bool(sanitized.get("action_required", True)),
                recommended_reply=sanitized.get("recommended_reply", ""),
                suggested_follow_up_timeframe=sanitized.get("suggested_follow_up_timeframe", "Within 24 hours"),
                key_entities=sanitized.get("key_entities", []),
                analysis_mode="llm",
                analysis_provider=provider_name,
                analysis_model=model,
                model=model,
                fallback_reason=None,
                confidence=comp_conf,
                timestamp=datetime.utcnow().isoformat()
            )

            # Store in cache
            analysis_cache.set(full_content, analysis_type="email", model_name=model, data=result.model_dump(), prompt_version=PROMPT_VERSION)
            return result
        except Exception as e:
            fallback_reason = f"PARSE_ERROR: {e}"

    if not allow_fallback and selected_model and selected_model.lower() not in ["heuristic", "deterministic", "rule"]:
        raise RuntimeError(f"Email analysis AI failed for provider/model '{model}': {fallback_reason}")

    return analyze_email_heuristics(subject, messages_snippet, direction=direction, fallback_reason=fallback_reason)
