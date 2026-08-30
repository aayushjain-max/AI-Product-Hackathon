import enum
from datetime import datetime
from sqlalchemy import Column, Integer, String, Text, DateTime, Enum, ForeignKey, Float, Boolean
from sqlalchemy.orm import relationship
from app.database import Base


class CallSentiment(str, enum.Enum):
    POSITIVE = "positive"
    NEUTRAL = "neutral"
    NEGATIVE = "negative"
    MIXED = "mixed"


class Call(Base):
    __tablename__ = "calls"

    id = Column(Integer, primary_key=True, index=True)
    organization_id = Column(Integer, default=1, nullable=False, index=True)
    prospect_id = Column(Integer, ForeignKey("prospects.id"), nullable=False)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    title = Column(String(255), nullable=False, default="Sales Discovery Call")
    duration_seconds = Column(Integer, default=0, nullable=False)
    audio_file_path = Column(String(500), nullable=True)
    transcript = Column(Text, nullable=True)
    ai_summary = Column(Text, nullable=True)
    sentiment = Column(Enum(CallSentiment), default=CallSentiment.NEUTRAL, nullable=False)
    sentiment_score = Column(Float, default=0.5, nullable=False)  # 0.0 (negative) to 1.0 (positive)
    key_objections = Column(Text, nullable=True)  # JSON-encoded list
    action_items = Column(Text, nullable=True)    # JSON-encoded list
    key_topics = Column(Text, nullable=True)      # JSON-encoded list
    customer_pain_points = Column(Text, nullable=True)  # JSON-encoded list
    buyer_intent_signals = Column(Text, nullable=True)  # JSON-encoded list
    recommended_next_action = Column(String(255), nullable=True)
    talk_ratio = Column(Float, default=0.5, nullable=False)  # rep vs prospect talk time (0.0 to 1.0)
    
    # Quality & Defensive Review State
    transcript_quality = Column(String(50), default="good", nullable=True)  # "good", "low", "unusable"
    requires_review = Column(Boolean, default=False, nullable=False)
    review_reason = Column(String(255), nullable=True)

    # Provenance tracking
    analysis_mode = Column(String(50), default="llm", nullable=True)  # "llm" or "heuristic"
    model = Column(String(100), nullable=True)
    confidence = Column(Float, default=0.90, nullable=True)
    fallback_reason = Column(String(255), nullable=True)

    recorded_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)

    # Relationships
    prospect = relationship("Prospect", back_populates="calls")
    user = relationship("User", back_populates="calls")
