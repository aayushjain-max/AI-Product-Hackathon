from datetime import datetime
from sqlalchemy import Column, Integer, String, Text, DateTime, ForeignKey, Float, JSON
from sqlalchemy.orm import relationship
from app.database import Base


class AIInsight(Base):
    __tablename__ = "ai_insights"

    id = Column(Integer, primary_key=True, index=True)
    organization_id = Column(Integer, ForeignKey("organizations.id"), nullable=False, index=True)
    prospect_id = Column(Integer, ForeignKey("prospects.id"), nullable=True, index=True)
    call_id = Column(Integer, ForeignKey("calls.id"), nullable=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=True, index=True)
    insight_type = Column(String(50), nullable=False, index=True)  # "call_analysis", "lead_score", "next_action", "prospect_summary", "stale_explanation", "email_analysis"
    insight_text = Column(Text, nullable=False)
    analysis_mode = Column(String(50), default="llm", nullable=False)  # "llm" or "heuristic"
    model = Column(String(100), nullable=True)
    confidence = Column(Float, default=0.9, nullable=False)
    fallback_reason = Column(String(255), nullable=True)
    meta_json = Column(Text, nullable=True)  # JSON-encoded extra factors/scores/signals
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
