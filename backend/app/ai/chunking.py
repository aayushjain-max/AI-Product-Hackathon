import os
import re
import logging
from typing import List, Dict, Any, Tuple

logger = logging.getLogger("nexus.ai_chunking")

MAX_ANALYSIS_CHARS = int(os.getenv("MAX_ANALYSIS_CHARS", "12000"))
MAX_CHUNK_CHARS = int(os.getenv("MAX_CHUNK_CHARS", "4000"))
MAX_CHUNKS = int(os.getenv("MAX_CHUNKS", "5"))
CHUNK_OVERLAP_CHARS = int(os.getenv("CHUNK_OVERLAP_CHARS", "200"))


def chunk_text(
    text: str,
    max_chunk_chars: int = MAX_CHUNK_CHARS,
    overlap_chars: int = CHUNK_OVERLAP_CHARS,
    max_chunks: int = MAX_CHUNKS
) -> List[str]:
    """
    Splits long conversation or document content into bounded, overlapping chunks.
    Preserves natural sentence and paragraph boundaries to avoid breaking context mid-word.
    """
    if not text or len(text) <= max_chunk_chars:
        return [text] if text else []

    # First split on paragraph breaks or line breaks
    paragraphs = text.split("\n\n")
    if len(paragraphs) == 1:
        # Fallback to sentence boundaries
        paragraphs = re.split(r"(?<=[.!?])\s+", text)

    chunks: List[str] = []
    current_chunk: List[str] = []
    current_len = 0

    for para in paragraphs:
        p_len = len(para)
        if current_len + p_len > max_chunk_chars and current_chunk:
            chunk_str = "\n\n".join(current_chunk).strip()
            chunks.append(chunk_str)
            if len(chunks) >= max_chunks:
                logger.info("Reached maximum allowed chunks (%d). Halting chunk splitting.", max_chunks)
                break

            # Carry over overlap if possible
            if overlap_chars > 0 and len(chunk_str) > overlap_chars:
                overlap_text = chunk_str[-overlap_chars:]
                current_chunk = [overlap_text, para]
                current_len = len(overlap_text) + p_len
            else:
                current_chunk = [para]
                current_len = p_len
        else:
            current_chunk.append(para)
            current_len += p_len + 2

    if current_chunk and len(chunks) < max_chunks:
        chunks.append("\n\n".join(current_chunk).strip())

    logger.info("Split text (%d chars) into %d chunks (max_chunk_chars: %d)", len(text), len(chunks), max_chunk_chars)
    return chunks


def aggregate_chunk_signals(chunk_results: List[Dict[str, Any]]) -> Dict[str, Any]:
    """
    Aggregates extracted intelligence signals across all analyzed chunks.
    Deduplicates and synthesizes list items while preserving chronological progression.
    """
    if not chunk_results:
        return {}

    if len(chunk_results) == 1:
        return chunk_results[0]

    merged_topics: List[str] = []
    merged_buying_signals: List[str] = []
    merged_objections: List[str] = []
    merged_pain_points: List[str] = []
    merged_questions: List[str] = []
    merged_action_items: List[str] = []
    merged_commitments: List[str] = []
    merged_structured_commitments: List[Dict[str, Any]] = []
    merged_competitors: List[str] = []
    merged_decision_makers: List[str] = []
    merged_risks: List[str] = []

    summaries: List[str] = []
    sentiment_scores: List[float] = []
    sentiments: List[str] = []

    # Final stage and intent take precedence from later chunks (e.g. closing outcome)
    latest_stage = None
    latest_intent = None
    latest_next_action = None
    latest_urgency = "medium"

    for r in chunk_results:
        if not isinstance(r, dict):
            continue

        if r.get("summary"):
            summaries.append(r["summary"])
        if r.get("sentiment_score") is not None:
            sentiment_scores.append(float(r["sentiment_score"]))
        if r.get("sentiment"):
            sentiments.append(r["sentiment"])

        # Lists aggregation helper
        for item in (r.get("topics") or r.get("key_topics") or []):
            if item and item not in merged_topics:
                merged_topics.append(item)

        for item in (r.get("buying_signals") or r.get("buyer_intent_signals") or []):
            if item and item not in merged_buying_signals:
                merged_buying_signals.append(item)

        for item in (r.get("objections") or r.get("key_objections") or []):
            if item and item not in merged_objections:
                merged_objections.append(item)

        for item in (r.get("pain_points") or r.get("customer_pain_points") or []):
            if item and item not in merged_pain_points:
                merged_pain_points.append(item)

        for item in (r.get("questions_asked") or []):
            if item and item not in merged_questions:
                merged_questions.append(item)

        for item in (r.get("action_items") or []):
            if item and item not in merged_action_items:
                merged_action_items.append(item)

        for item in (r.get("commitments") or r.get("important_commitments") or []):
            if item and item not in merged_commitments:
                merged_commitments.append(item)

        for c in (r.get("structured_commitments") or []):
            if isinstance(c, dict):
                # Avoid duplicate actions
                if not any(sc.get("action") == c.get("action") for sc in merged_structured_commitments):
                    merged_structured_commitments.append(c)

        for item in (r.get("competitors") or r.get("competitors_mentioned") or []):
            if item and item not in merged_competitors:
                merged_competitors.append(item)

        for item in (r.get("decision_makers") or []):
            if item and item not in merged_decision_makers:
                merged_decision_makers.append(item)

        for item in (r.get("risks") or []):
            if item and item not in merged_risks:
                merged_risks.append(item)

        if r.get("recommended_stage"):
            latest_stage = r["recommended_stage"]
        if r.get("intent"):
            latest_intent = r["intent"]
        if r.get("recommended_next_action"):
            latest_next_action = r["recommended_next_action"]
        if r.get("follow_up_urgency"):
            latest_urgency = r["follow_up_urgency"]

    # Calculate aggregate sentiment
    avg_sentiment_score = sum(sentiment_scores) / max(1, len(sentiment_scores)) if sentiment_scores else 0.55
    if any(s == "negative" for s in sentiments[-2:]):
        final_sentiment = "negative"
    elif any(s == "positive" for s in sentiments) and not any(s == "negative" for s in sentiments):
        final_sentiment = "positive"
    elif "positive" in sentiments and "negative" in sentiments:
        final_sentiment = "mixed"
    else:
        final_sentiment = sentiments[-1] if sentiments else "neutral"

    # Synthesize rolling executive summary
    if len(summaries) > 1:
        composite_summary = " ".join(summaries[:2])
    elif summaries:
        composite_summary = summaries[0]
    else:
        composite_summary = "Multi-segment sales interaction analyzed across multiple discussion topics."

    return {
        "summary": composite_summary,
        "sentiment": final_sentiment,
        "sentiment_score": round(avg_sentiment_score, 2),
        "intent": latest_intent or "evaluating_solution",
        "topics": merged_topics[:8],
        "buying_signals": merged_buying_signals[:8],
        "objections": merged_objections[:8],
        "pain_points": merged_pain_points[:8],
        "questions_asked": merged_questions[:8],
        "action_items": merged_action_items[:8],
        "commitments": merged_commitments[:8],
        "structured_commitments": merged_structured_commitments[:8],
        "competitors": merged_competitors[:5],
        "decision_makers": merged_decision_makers[:5],
        "risks": merged_risks[:5],
        "recommended_next_action": latest_next_action or (merged_action_items[0] if merged_action_items else "Follow up with prospect"),
        "follow_up_urgency": latest_urgency,
        "recommended_stage": latest_stage or "qualified"
    }
