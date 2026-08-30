import enum
from datetime import datetime
from sqlalchemy import Column, Integer, String, Text, DateTime, Enum, ForeignKey, Boolean, Float
from sqlalchemy.orm import relationship
from app.database import Base


class FeedbackStatus(str, enum.Enum):
    PENDING = "pending"
    ACCEPTED = "accepted"
    EDITED = "edited"
    IGNORED = "ignored"
    DISMISSED = "dismissed"
    COMPLETED = "completed"


class Recommendation(Base):
    __tablename__ = "recommendations"

    id = Column(Integer, primary_key=True, index=True)
    organization_id = Column(Integer, ForeignKey("organizations.id"), nullable=False, index=True)
    prospect_id = Column(Integer, ForeignKey("prospects.id"), nullable=False, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=True, index=True)
    recommendation_type = Column(String(100), default="follow_up_email", nullable=False)  # "follow_up_email", "call", "meeting", "proposal_review"
    action_title = Column(String(255), nullable=False)
    action_description = Column(Text, nullable=True)
    urgency = Column(String(50), default="high", nullable=False)
    follow_up_urgency_score = Column(Integer, default=50, nullable=False)
    why_now = Column(Text, nullable=True)
    suggested_timing = Column(String(50), default="today", nullable=False)
    recommended_channel = Column(String(50), default="email", nullable=False)
    suggested_subject = Column(String(500), nullable=True)
    suggested_body = Column(Text, nullable=True)
    evidence_json = Column(Text, nullable=True)
    commitments_json = Column(Text, nullable=True)
    escalation_level = Column(Integer, default=0, nullable=False)
    escalation_message = Column(Text, nullable=True)
    snoozed_until = Column(DateTime, nullable=True)
    status = Column(String(50), default="pending", nullable=False)  # "pending", "completed", "snoozed", "dismissed"
    analysis_mode = Column(String(50), default="llm", nullable=False)
    model = Column(String(100), nullable=True)
    confidence = Column(Float, default=0.9, nullable=False)
    fallback_reason = Column(String(255), nullable=True)
    is_active = Column(Boolean, default=True, nullable=False)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)

    # Relationships
    prospect = relationship("Prospect", back_populates="recommendations")
    feedback = relationship("RecommendationFeedback", back_populates="recommendation", uselist=False, cascade="all, delete-orphan")


class RecommendationFeedback(Base):
    __tablename__ = "recommendation_feedback"

    id = Column(Integer, primary_key=True, index=True)
    organization_id = Column(Integer, ForeignKey("organizations.id"), nullable=False, index=True)
    recommendation_id = Column(Integer, ForeignKey("recommendations.id"), nullable=False, index=True)
    prospect_id = Column(Integer, ForeignKey("prospects.id"), nullable=False, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False, index=True)
    recommendation_type = Column(String(100), nullable=False)
    original_action = Column(Text, nullable=False)
    final_action = Column(Text, nullable=True)
    status = Column(Enum(FeedbackStatus), default=FeedbackStatus.PENDING, nullable=False, index=True)
    
    # User-facing feedback buttons & categories
    feedback_rating = Column(String(50), nullable=True)  # "helpful", "not_helpful"
    feedback_reason = Column(String(100), nullable=True)  # "wrong_priority", "wrong_action", "wrong_timing", "wrong_context", "already_handled", "other"

    # Email specific tracking
    draft_created = Column(Boolean, default=False, nullable=False)
    draft_provider = Column(String(50), nullable=True)  # "gmail" or "outlook"
    draft_external_id = Column(String(255), nullable=True)
    draft_edited = Column(Boolean, default=False, nullable=False)
    subject_changed = Column(Boolean, default=False, nullable=False)
    body_changed = Column(Boolean, default=False, nullable=False)
    char_count_original = Column(Integer, default=0, nullable=False)
    char_count_final = Column(Integer, default=0, nullable=False)
    email_sent = Column(Boolean, default=False, nullable=False)
    
    feedback_notes = Column(Text, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    completed_at = Column(DateTime, nullable=True)

    # Relationships
    recommendation = relationship("Recommendation", back_populates="feedback")
