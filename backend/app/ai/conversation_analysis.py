import os
import json
import logging
from typing import Dict, Any, Optional, List, Tuple
from datetime import datetime

from app.ai.client import ai_client
from app.ai.cache import analysis_cache, PROMPT_VERSION
from app.ai.security import format_untrusted_content
from app.ai.chunking import chunk_text, aggregate_chunk_signals, MAX_CHUNK_CHARS
from app.ai.validation import validate_and_sanitize_analysis
from app.ai.confidence import calculate_composite_confidence, calculate_commitment_confidence, clamp_confidence
from app.schemas.ai import ConversationAnalysisAIResult
from app.models.prospect import PipelineStage

logger = logging.getLogger("nexus.conversation_analysis")


async def _analyze_single_chunk(
    chunk_content: str,
    source_type: str,
    metadata: Optional[Dict[str, Any]] = None,
    selected_model: Optional[str] = None,
    allow_fallback: bool = False
) -> Tuple[Dict[str, Any], str, str, Optional[str], Optional[float]]:
    """
    Executes a single prompt request for a text segment with prompt-injection security delimiters.
    """
    formatted_content = format_untrusted_content(chunk_content, label=f"sales {source_type} interaction")

    prompt = f"""
Analyze the following sales {source_type} interaction and extract comprehensive structured CRM sales intelligence and explicit commitments:

{formatted_content}

Metadata & Previous Prospect State Context: {metadata or {}}

CRITICAL INSTRUCTIONS:
- Do not require exact keywords. Infer the prospect's actual decision and commercial position from semantic meaning.
- Semantic Rejections: If the prospect chooses another vendor ("going with another vendor", "moving forward with Salesforce instead"), decides not to proceed, handles internally, or finds it's not a fit, classify deal_outcome as 'competitor_selected', 'soft_rejection', or 'explicit_rejection', set intent to 'competitor_selected' or 'rejection', recommended_stage to 'closed_lost', and sentiment to 'negative'.
- Distinguish outcomes: 1. 'concern', 2. 'at_risk', 3. 'on_hold', 4. 'soft_rejection', 5. 'competitor_selected', 6. 'budget_lost', 7. 'explicit_rejection', 8. 'closed_won', 9. 'drastic_positive', 10. 'qualified'. Do NOT classify every negative statement as a rejection.
- Price Objections: If the prospect says pricing is higher than expected or too expensive, classify as 'at_risk' or 'concern' with 'interested_with_objection', NOT 'closed_lost'.
- Avoid False Positives: 'We rejected the old proposal but are still interested in your new proposal' is NOT closed_lost. 'The competitor rejected our proposal' is NOT a rejection of Nexus.
- Compare against previous prospect state in Metadata: calculate 'change_type' ('drastic_positive', 'moderate_positive', 'unchanged', 'moderate_negative', 'drastic_negative') and 'change_magnitude' (0.0 to 1.0).

Return strictly valid JSON containing:
1. summary (concise 2-3 sentence executive summary of conversation)
2. sentiment ('positive', 'neutral', 'negative', 'mixed')
3. sentiment_confidence (float 0.0 to 1.0 confidence in sentiment based on explicit evidence)
4. sentiment_score (float 0.0 to 1.0 representing sentiment polarity)
5. intent (prospect's primary intent, e.g. 'competitor_selected', 'rejection', 'ready_to_buy', 'evaluating_solution', 'interested_with_objection', 'pricing_inquiry', 'meeting_request', 'unsubscribe', 'exploratory')
6. deal_outcome ('competitor_selected', 'explicit_rejection', 'soft_rejection', 'budget_lost', 'on_hold', 'at_risk', 'concern', 'closed_won', 'drastic_positive', 'qualified', 'exploratory')
7. change_type ('drastic_positive', 'moderate_positive', 'unchanged', 'moderate_negative', 'drastic_negative')
8. change_magnitude (float 0.0 to 1.0)
9. buying_intent_score (float 0.0 to 1.0 representing buyer intent strength)
10. evidence (list of grounded string quotes or evidence snippets justifying the classification)
11. topics (list of key discussion topics/themes)
12. buying_signals (list of specific positive purchase intent signals, empty if declining/rejected)
13. objections (list of key objections, hesitation points, or blockers raised)
14. pain_points (list of customer pain points or current workflow bottlenecks)
15. questions_asked (list of key questions asked by prospect or sales rep)
16. action_items (list of clear follow-up action items)
17. recommended_follow_up (specific recommendation for the next follow-up)
18. follow_up_urgency ('critical', 'high', 'medium', 'low'; use 'low' for rejections/competitor selected)
19. important_commitments (list of string commitments made by either sales rep or prospect)
20. structured_commitments (list of objects: {{"action": "Send SOC2 documentation", "owner": "sales_rep", "due_date_str": "tomorrow", "confidence": 0.96, "evidence": "I will send the SOC2 documentation tomorrow."}})
21. competitors_mentioned (list of competitor names mentioned or empty list)
22. budget_info (string describing budget details or null)
23. decision_maker_info (string describing decision makers / stakeholders or null)
24. decision_makers (list of identified decision maker titles/names)
25. timeline (string describing target implementation timeline or null)
26. risks (list of deal risks or potential dealbreakers)
27. unanswered_questions (list of unresolved prospect questions)
28. recommended_next_action (single concise title for next sales activity)
29. talk_ratio (float approx rep share of talking, e.g. 0.45)
30. recommended_stage ('lead', 'contacted', 'qualified', 'proposal', 'negotiation', 'closed_won', 'closed_lost'; use 'closed_lost' when prospect declines/rejects/selects competitor)
31. confidence (float 0.0 to 1.0 overall extraction confidence based on observable evidence)
"""

    system_prompt = (
        "You are an expert enterprise CRM AI sales intelligence engine. "
        "Extract grounded, objective insights, deal state outcomes, and explicit commitments from the provided sales interaction without inventing facts. "
        "Output valid JSON only."
    )

    return await ai_client.generate_json(
        prompt=prompt,
        system_prompt=system_prompt,
        temperature=0.2,
        selected_model=selected_model,
        allow_fallback=allow_fallback
    )


async def analyze_conversation(
    content: str,
    source_type: str = "call",
    metadata: Optional[Dict[str, Any]] = None,
    selected_model: Optional[str] = None,
    allow_fallback: bool = False
) -> ConversationAnalysisAIResult:
    """
    Unified Conversation Intelligence Service.
    Analyzes any sales interaction (call transcript, email thread, document, meeting notes, activity).
    
    Architecture Flow:
    1. Content Validation & Normalization
    2. Cache Lookup (Content-Hash + Model + Prompt Version)
    3. Content Length & Chunking Management (if long)
    4. Secure LLM Execution with Prompt Injection Delimiters & Transient Retry
    5. Post-LLM Deterministic Sanity Validation
    6. Dynamic Evidence-Derived Confidence Calculation
    7. Cache Storage on Validated Success
    8. Strict Provider Error Propagation / Controlled Fallback
    """
    from app.services.heuristic_analysis_service import analyze_transcript_heuristics

    if not content or not content.strip():
        logger.warning("Empty content received for conversation analysis (%s). Running fallback heuristics.", source_type)
        res = analyze_transcript_heuristics("", source_type=source_type, fallback_reason="EMPTY_CONTENT")
        res.requires_review = True
        res.review_reason = "Empty content provided for conversation analysis"
        return res

    clean_content = content.strip()
    if len(clean_content) < 15:
        logger.warning("Very short content received for conversation analysis. Flagging for review.")
        res = analyze_transcript_heuristics(clean_content, source_type=source_type, fallback_reason="SHORT_CONTENT")
        res.requires_review = True
        res.review_reason = "Content too short for confident AI analysis"
        return res

    provider, model_name, _, _ = ai_client.get_active_provider(selected_model)

    # Step 2: Cache Lookup
    cached_payload = analysis_cache.get(
        content=clean_content,
        analysis_type=source_type,
        model_name=model_name,
        prompt_version=PROMPT_VERSION
    )
    if cached_payload and isinstance(cached_payload, dict):
        try:
            cached_result = ConversationAnalysisAIResult(**cached_payload)
            logger.info("[CACHE_SERVED] Returning cached validated analysis for %s (model: %s)", source_type, model_name)
            return cached_result
        except Exception as c_err:
            logger.warning("Failed to deserialize cached analysis (%s), proceeding with fresh analysis", c_err)

    # Step 3: Handle Long Transcripts/Documents via Chunking
    chunks = chunk_text(clean_content, max_chunk_chars=MAX_CHUNK_CHARS)

    logger.info("[ANALYSIS_STARTED] Analyzing %s interaction (%d chars, %d chunk(s), model: %s)",
                source_type, len(clean_content), len(chunks), model_name)

    fallback_reason = None
    all_chunk_data: List[Dict[str, Any]] = []
    effective_model = model_name
    reported_model_conf = None

    if len(chunks) == 1:
        res, mode, model, fallback_reason, raw_conf = await _analyze_single_chunk(
            chunk_content=chunks[0],
            source_type=source_type,
            metadata=metadata,
            selected_model=selected_model,
            allow_fallback=allow_fallback
        )
        effective_model = model
        reported_model_conf = raw_conf
        if mode == "llm" and res and isinstance(res, dict) and "summary" in res:
            all_chunk_data.append(res)
    else:
        # Multi-chunk processing
        for c_idx, chunk in enumerate(chunks):
            res, mode, model, fallback_reason, raw_conf = await _analyze_single_chunk(
                chunk_content=chunk,
                source_type=source_type,
                metadata={"chunk_index": c_idx + 1, "total_chunks": len(chunks), **(metadata or {})},
                selected_model=selected_model,
                allow_fallback=allow_fallback
            )
            effective_model = model
            if raw_conf:
                reported_model_conf = raw_conf
            if mode == "llm" and res and isinstance(res, dict) and "summary" in res:
                all_chunk_data.append(res)
            else:
                break

    # If LLM succeeded across chunks
    if all_chunk_data and len(all_chunk_data) == len(chunks):
        try:
            # Aggregate multi-chunk signals
            aggregated_raw = aggregate_chunk_signals(all_chunk_data)

            # Step 5: Post-LLM Deterministic Sanity Validation
            sanitized_data, is_valid, val_note = validate_and_sanitize_analysis(
                analysis_dict=aggregated_raw,
                raw_content=clean_content
            )

            # Parse fields cleanly
            topics = sanitized_data.get("topics") or []
            buying_signals = sanitized_data.get("buying_signals") or []
            objections = sanitized_data.get("objections") or []
            pain_points = sanitized_data.get("pain_points") or []
            action_items = sanitized_data.get("action_items") or []
            questions = sanitized_data.get("questions_asked") or []
            commitments = sanitized_data.get("commitments") or []
            structured_commits = sanitized_data.get("structured_commitments") or []
            competitors = sanitized_data.get("competitors") or []
            decision_makers = sanitized_data.get("decision_makers") or []
            risks = sanitized_data.get("risks") or []
            unanswered = sanitized_data.get("unanswered_questions") or []

            raw_stage = sanitized_data.get("recommended_stage", "qualified")
            try:
                stage = PipelineStage(raw_stage.lower())
            except Exception:
                stage = PipelineStage.QUALIFIED

            sent_score = float(sanitized_data.get("sentiment_score", 0.50))

            # Step 6: Derive Real Evidence-Grounded Confidence
            evidence_count = len(buying_signals) + len(objections) + len(pain_points) + len(commitments) + len(competitors)
            composite_conf = calculate_composite_confidence(
                llm_reported_conf=reported_model_conf or sanitized_data.get("confidence") or sanitized_data.get("sentiment_confidence"),
                evidence_count=evidence_count,
                content_length=len(clean_content),
                is_valid_structure=is_valid
            )

            # Assign commitment confidences dynamically
            for c in structured_commits:
                if isinstance(c, dict):
                    c["extraction_source"] = "llm"
                    c["confidence"] = calculate_commitment_confidence(
                        has_action=bool(c.get("action")),
                        has_owner=bool(c.get("owner")),
                        has_due_date=bool(c.get("due_date_str")),
                        has_evidence=bool(c.get("evidence")),
                        source="llm",
                        raw_conf=c.get("confidence")
                    )

            meta = metadata or {}
            prev_sentiment = meta.get("previous_sentiment") or meta.get("ai_sentiment")
            prev_intent = meta.get("previous_buying_intent") or meta.get("ai_buying_intent")
            prev_stage = meta.get("previous_stage") or meta.get("stage")
            prev_score = meta.get("previous_score") or meta.get("score")

            deal_outcome = sanitized_data.get("deal_outcome")
            change_type = sanitized_data.get("change_type", "unchanged")
            change_magnitude = float(sanitized_data.get("change_magnitude", 0.0))
            buying_intent_score = float(sanitized_data.get("buying_intent_score", 0.5))
            evidence_quotes = sanitized_data.get("evidence") or []

            # Sentiment trend calculation
            curr_sentiment = str(sanitized_data.get("sentiment", "neutral")).lower()
            if prev_sentiment:
                ps = str(prev_sentiment).lower()
                if ps == "positive" and curr_sentiment == "negative":
                    sentiment_trend = "sharp_decline" if deal_outcome in ["competitor_selected", "explicit_rejection", "soft_rejection"] else "declining"
                elif ps in ["positive", "neutral"] and curr_sentiment == "negative":
                    sentiment_trend = "declining"
                elif ps in ["negative", "mixed"] and curr_sentiment == "positive":
                    sentiment_trend = "improving"
                elif ps == curr_sentiment:
                    sentiment_trend = "stable"
                else:
                    sentiment_trend = "stable"
            else:
                sentiment_trend = "stable"

            result = ConversationAnalysisAIResult(
                summary=str(sanitized_data.get("summary", "")).strip(),
                sentiment=curr_sentiment,
                sentiment_score=sent_score,
                sentiment_confidence=composite_conf,
                intent=sanitized_data.get("intent"),
                deal_outcome=deal_outcome,
                change_type=change_type,
                change_magnitude=change_magnitude,
                buying_intent_score=buying_intent_score,
                previous_sentiment=prev_sentiment,
                previous_buying_intent=prev_intent,
                previous_stage=str(prev_stage) if prev_stage else None,
                previous_score=int(prev_score) if prev_score is not None else None,
                score_change=None,
                sentiment_trend=sentiment_trend,
                evidence=evidence_quotes if isinstance(evidence_quotes, list) else [str(evidence_quotes)],
                key_objections=objections,
                objections=objections,
                action_items=action_items,
                talk_ratio=float(sanitized_data.get("talk_ratio", 0.45)),
                recommended_stage=stage,
                buyer_intent_signals=buying_signals,
                buying_signals=buying_signals,
                key_topics=topics,
                topics=topics,
                customer_pain_points=pain_points,
                pain_points=pain_points,
                questions_asked=questions,
                important_commitments=commitments,
                commitments=commitments,
                structured_commitments=structured_commits,
                competitors_mentioned=competitors,
                competitors=competitors,
                budget_info=sanitized_data.get("budget_info"),
                decision_maker_info=sanitized_data.get("decision_maker_info") or (", ".join(decision_makers) if decision_makers else None),
                decision_makers=decision_makers,
                timeline=sanitized_data.get("timeline"),
                risks=risks,
                unanswered_questions=unanswered,
                next_step_signals=action_items,
                recommended_next_action=sanitized_data.get("recommended_next_action") or (action_items[0] if action_items else "Follow up with prospect"),
                recommended_follow_up=sanitized_data.get("recommended_follow_up") or sanitized_data.get("recommended_next_action"),
                follow_up_recommendation=sanitized_data.get("recommended_follow_up") or "Follow up within 2 business days",
                follow_up_urgency=sanitized_data.get("follow_up_urgency", "medium"),
                analysis_mode="llm",
                analysis_provider="gemini" if "gemini" in str(effective_model).lower() else ("local" if any(k in str(effective_model).lower() for k in ["local", "llama", "ollama", "mistral"]) else ("openai" if "gpt" in str(effective_model).lower() else "llm")),
                analysis_model=effective_model,
                analysis_source=source_type,
                source_type=source_type,
                model=effective_model,
                fallback_reason=None,
                confidence=composite_conf,
                requires_review=False,
                timestamp=datetime.utcnow().isoformat()
            )

            # Step 7: Cache validated successful result
            analysis_cache.set(
                content=clean_content,
                analysis_type=source_type,
                model_name=effective_model,
                data=result.model_dump(),
                prompt_version=PROMPT_VERSION
            )

            logger.info("[LLM_ANALYSIS_COMPLETED] Succeeded (mode: llm, model: %s, confidence: %.2f)", effective_model, composite_conf)
            return result

        except Exception as e:
            logger.warning("Failed during structured synthesis/validation (%s), falling back to heuristics", e)
            fallback_reason = f"SYNTHESIS_ERROR: {e}"

    if not allow_fallback and selected_model and selected_model.lower() not in ["heuristic", "deterministic", "rule"]:
        raise RuntimeError(f"AI analysis failed for provider/model '{effective_model}': {fallback_reason or 'LLM did not return a valid structured response'}")

    # Step 8: Fallback to Heuristic Intelligence
    logger.warning("[HEURISTIC_FALLBACK_USED] Fallback activated for %s analysis (reason: %s)", source_type, fallback_reason)
    result = analyze_transcript_heuristics(
        clean_content,
        source_type=source_type,
        fallback_reason=fallback_reason,
        metadata=metadata
    )
    return result


# Backwards compatibility alias
analyze_call_transcript = analyze_conversation
