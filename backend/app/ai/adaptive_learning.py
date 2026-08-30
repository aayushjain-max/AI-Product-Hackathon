from typing import Dict, Any, Optional, List
from sqlalchemy.orm import Session
from app.models.recommendation import RecommendationFeedback, FeedbackStatus
from app.models.email_sync import EmailThread, EmailMessage, MessageDirection
from app.schemas.ai import RepPreferenceProfile


def compute_rep_preferences(db: Session, user_id: int) -> Dict[str, Any]:
    """
    Analyzes historical recommendation feedback to calculate rep preferences
    for tone, length, action types, and timing.
    """
    feedbacks = db.query(RecommendationFeedback).filter(RecommendationFeedback.user_id == user_id).all()
    total = len(feedbacks)

    if total == 0:
        return {
            "user_id": user_id,
            "total_recommendations": 0,
            "accepted_rate": 0.0,
            "edited_rate": 0.0,
            "ignored_rate": 0.0,
            "preferred_actions": {},
            "preferred_tone": "consultative and professional",
            "preferred_length": "standard (100-150 words)",
            "brevity_preference_score": 0.5,
            "adaptive_recommendations_count": 0
        }

    accepted_count = sum(1 for f in feedbacks if f.status in [FeedbackStatus.ACCEPTED, FeedbackStatus.COMPLETED])
    edited_count = sum(1 for f in feedbacks if f.status == FeedbackStatus.EDITED or f.draft_edited)
    ignored_count = sum(1 for f in feedbacks if f.status in [FeedbackStatus.IGNORED, FeedbackStatus.DISMISSED])

    # Action type frequency of accepted recommendations
    preferred_actions: Dict[str, int] = {}
    for f in feedbacks:
        if f.status in [FeedbackStatus.ACCEPTED, FeedbackStatus.COMPLETED, FeedbackStatus.EDITED]:
            act = f.recommendation_type or "email"
            preferred_actions[act] = preferred_actions.get(act, 0) + 1

    # Tone & Length analysis from edits
    brevity_count = 0
    detailed_count = 0
    edited_emails = [f for f in feedbacks if f.draft_edited and f.char_count_original > 0 and f.char_count_final > 0]
    for f in edited_emails:
        if f.char_count_final < f.char_count_original * 0.75:
            brevity_count += 1
        elif f.char_count_final > f.char_count_original * 1.25:
            detailed_count += 1

    if brevity_count > detailed_count and brevity_count >= 2:
        preferred_length = "concise and brief (under 75 words)"
        preferred_tone = "direct, punchy, and clear"
        brevity_score = 0.85
    elif detailed_count > brevity_count and detailed_count >= 2:
        preferred_length = "thorough and detailed (150-200 words)"
        preferred_tone = "comprehensive and consultative"
        brevity_score = 0.25
    else:
        preferred_length = "standard (100-140 words)"
        preferred_tone = "professional and friendly"
        brevity_score = 0.50

    return {
        "user_id": user_id,
        "total_recommendations": total,
        "accepted_rate": round(accepted_count / total, 2),
        "edited_rate": round(edited_count / total, 2),
        "ignored_rate": round(ignored_count / total, 2),
        "preferred_actions": preferred_actions,
        "preferred_tone": preferred_tone,
        "preferred_length": preferred_length,
        "brevity_preference_score": brevity_score,
        "adaptive_recommendations_count": len(edited_emails) + accepted_count
    }


def get_prospect_cadence_preference(db: Session, prospect_id: int) -> Dict[str, Any]:
    """
    Computes prospect communication cadence and typical response times from email threads.
    """
    threads = db.query(EmailThread).filter(EmailThread.prospect_id == prospect_id).all()
    if not threads:
        return {"typical_response_days": 2, "cadence": "normal"}

    response_latencies = []
    for t in threads:
        messages = sorted(t.messages, key=lambda m: m.sent_at)
        for i in range(len(messages) - 1):
            curr_m = messages[i]
            next_m = messages[i + 1]
            if curr_m.direction == MessageDirection.OUTBOUND and next_m.direction == MessageDirection.INBOUND:
                delta_days = (next_m.sent_at - curr_m.sent_at).days
                response_latencies.append(delta_days)

    if response_latencies:
        avg_days = sum(response_latencies) / len(response_latencies)
        return {
            "typical_response_days": max(1, round(avg_days)),
            "cadence": "fast" if avg_days <= 1 else ("slow" if avg_days >= 4 else "normal")
        }

    return {"typical_response_days": 2, "cadence": "normal"}
