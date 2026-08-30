from datetime import datetime
from sqlalchemy import Column, Integer, String, Text, DateTime, ForeignKey, Boolean
from sqlalchemy.orm import relationship
from app.database import Base


class StaleEvent(Base):
    __tablename__ = "stale_events"

    id = Column(Integer, primary_key=True, index=True)
    organization_id = Column(Integer, ForeignKey("organizations.id"), nullable=False, index=True)
    prospect_id = Column(Integer, ForeignKey("prospects.id"), nullable=False, index=True)
    reason_code = Column(String(100), nullable=False, index=True)  # e.g., UNANSWERED_OUTBOUND_EMAIL, PROPOSAL_NO_RESPONSE, POST_MEETING_FOLLOWUP_MISSING, OVERDUE_TASK, SILENT_AFTER_ENGAGEMENT, STAGE_TRANSITION_STAGNATION
    reason = Column(Text, nullable=False)
    severity = Column(String(50), default="high", nullable=False)  # "critical", "high", "medium", "low"
    is_active = Column(Boolean, default=True, nullable=False, index=True)
    evidence = Column(Text, nullable=True)  # JSON-encoded evidence dictionary
    recommended_action = Column(Text, nullable=True)
    triggered_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    resolved_at = Column(DateTime, nullable=True)
    analysis_mode = Column(String(50), default="llm", nullable=False)  # "llm" or "heuristic"
    model = Column(String(100), nullable=True)

    # Relationships
    prospect = relationship("Prospect", back_populates="stale_events")
