from typing import Dict, Any, Optional, List
from datetime import datetime
from sqlalchemy.orm import Session

from app.models.recommendation import Recommendation, RecommendationFeedback, FeedbackStatus
from app.ai.adaptive_learning import compute_rep_preferences
from app.schemas.ai import SubmitFeedbackRequest, RepPreferenceProfile


def record_recommendation_feedback(
    db: Session,
    payload: SubmitFeedbackRequest,
    user_id: int,
    organization_id: int
) -> Dict[str, Any]:
    """
    Records rep interaction with an AI recommendation (accepted, edited, ignored, etc.)
    and email-specific draft editing metrics.
    """
    feedback = db.query(RecommendationFeedback).filter(
        RecommendationFeedback.recommendation_id == payload.recommendation_id
    ).first()

    status_enum = FeedbackStatus(payload.status.lower()) if payload.status.lower() in [s.value for s in FeedbackStatus] else FeedbackStatus.ACCEPTED

    if feedback:
        feedback.status = status_enum
        feedback.final_action = payload.final_action or feedback.final_action
        feedback.draft_created = payload.draft_created or feedback.draft_created
        feedback.draft_provider = payload.draft_provider or feedback.draft_provider
        feedback.draft_edited = payload.draft_edited or feedback.draft_edited
        feedback.subject_changed = payload.subject_changed or feedback.subject_changed
        feedback.body_changed = payload.body_changed or feedback.body_changed
        feedback.char_count_original = payload.char_count_original or feedback.char_count_original
        feedback.char_count_final = payload.char_count_final or feedback.char_count_final
        feedback.email_sent = payload.email_sent or feedback.email_sent
        feedback.feedback_notes = payload.feedback_notes or feedback.feedback_notes
        feedback.completed_at = datetime.utcnow()
    else:
        rec = db.query(Recommendation).filter(Recommendation.id == payload.recommendation_id).first()
        feedback = RecommendationFeedback(
            organization_id=organization_id,
            recommendation_id=payload.recommendation_id,
            prospect_id=payload.prospect_id,
            user_id=user_id,
            recommendation_type=rec.recommendation_type if rec else "follow_up_email",
            original_action=rec.action_title if rec else "AI Suggestion",
            final_action=payload.final_action or (rec.action_title if rec else "Action"),
            status=status_enum,
            draft_created=payload.draft_created,
            draft_provider=payload.draft_provider,
            draft_edited=payload.draft_edited,
            subject_changed=payload.subject_changed,
            body_changed=payload.body_changed,
            char_count_original=payload.char_count_original,
            char_count_final=payload.char_count_final,
            email_sent=payload.email_sent,
            feedback_notes=payload.feedback_notes,
            completed_at=datetime.utcnow()
        )
        db.add(feedback)

    db.commit()
    db.refresh(feedback)

    return {
        "status": "success",
        "feedback_id": feedback.id,
        "recommendation_id": feedback.recommendation_id,
        "status_recorded": feedback.status.value,
        "message": "Feedback recorded for AI adaptive learning engine."
    }


def get_rep_preference_profile(db: Session, user_id: int) -> RepPreferenceProfile:
    """
    Returns calculated adaptive profile for rep.
    """
    prefs = compute_rep_preferences(db, user_id)
    return RepPreferenceProfile(
        user_id=user_id,
        total_recommendations=prefs.get("total_recommendations", 0),
        accepted_rate=prefs.get("accepted_rate", 0.0),
        edited_rate=prefs.get("edited_rate", 0.0),
        ignored_rate=prefs.get("ignored_rate", 0.0),
        preferred_actions=prefs.get("preferred_actions", {}),
        preferred_tone=prefs.get("preferred_tone", "professional"),
        preferred_length=prefs.get("preferred_length", "standard"),
        adaptive_recommendations_count=prefs.get("adaptive_recommendations_count", 0)
    )
