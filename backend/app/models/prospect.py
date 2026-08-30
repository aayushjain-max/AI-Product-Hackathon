import enum
from datetime import datetime
from sqlalchemy import Column, Integer, String, Float, Text, DateTime, Enum, ForeignKey, Boolean
from sqlalchemy.orm import relationship
from app.database import Base


class PipelineStage(str, enum.Enum):
    LEAD = "lead"
    CONTACTED = "contacted"
    QUALIFIED = "qualified"
    PROPOSAL = "proposal"
    NEGOTIATION = "negotiation"
    CLOSED_WON = "closed_won"
    CLOSED_LOST = "closed_lost"


class PriorityLevel(str, enum.Enum):
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"
    CRITICAL = "critical"


class Prospect(Base):
    __tablename__ = "prospects"

    id = Column(Integer, primary_key=True, index=True)
    first_name = Column(String(100), nullable=False)
    last_name = Column(String(100), nullable=False)
    email = Column(String(255), index=True, nullable=False)
    phone = Column(String(50), nullable=True)
    company = Column(String(150), index=True, nullable=False)
    title = Column(String(150), nullable=True)
    industry = Column(String(100), nullable=True)
    deal_value = Column(Float, default=0.0, nullable=False)
    stage = Column(Enum(PipelineStage), default=PipelineStage.LEAD, nullable=False)
    score = Column(Integer, default=50, nullable=False)  # 0 to 100 lead score
    priority = Column(Enum(PriorityLevel), default=PriorityLevel.MEDIUM, nullable=False)
    source = Column(String(100), default="Inbound Web", nullable=False)
    notes = Column(Text, nullable=True)
    ai_summary = Column(Text, nullable=True)
    next_action_recommendation = Column(Text, nullable=True)
    next_action = Column(String(255), nullable=True)
    next_action_due = Column(DateTime, nullable=True)
    next_action_priority = Column(String(50), default="high", nullable=False)
    next_action_source = Column(String(50), default="ai", nullable=False)  # "ai" or "manual"
    next_action_completed = Column(Boolean, default=False, nullable=False)
    ai_sentiment = Column(String(50), default="positive", nullable=True)  # "positive", "neutral", "negative"
    rep_sentiment = Column(String(50), nullable=True)  # Rep-asserted sentiment override
    sentiment_conflict = Column(Boolean, default=False, nullable=False)  # True if AI and Rep sentiment conflict
    response_status = Column(String(50), default="unresolved", nullable=False)  # waiting_for_prospect, action_required, no_response_needed, unresolved
    ai_memory = Column(Text, nullable=True)  # Structured JSON multi-touch persistent rolling memory
    ai_buying_intent = Column(String(50), default="high", nullable=True)  # "very_high", "high", "medium", "low"
    ai_key_points = Column(Text, nullable=True)  # JSON-encoded array of key insights
    last_contacted_at = Column(DateTime, nullable=True)

    # Historical score & sentiment progression tracking
    previous_score = Column(Integer, nullable=True)
    score_change = Column(Integer, default=0, nullable=True)
    previous_priority = Column(String(50), nullable=True)
    previous_stage = Column(String(50), nullable=True)
    previous_sentiment = Column(String(50), nullable=True)
    previous_buying_intent = Column(String(50), nullable=True)
    sentiment_history = Column(Text, nullable=True)  # JSON-encoded array of past sentiments
    sentiment_trend = Column(String(50), default="stable", nullable=True)  # improving, stable, declining, sharp_decline
    buying_intent_history = Column(Text, nullable=True)  # JSON-encoded array of past intents
    deal_outcome = Column(String(50), nullable=True)  # concern, at_risk, on_hold, soft_rejection, competitor_selected, budget_lost, explicit_rejection, closed_won, drastic_positive
    change_type = Column(String(50), default="unchanged", nullable=True)  # drastic_positive, moderate_positive, unchanged, moderate_negative, drastic_negative
    change_magnitude = Column(Float, default=0.0, nullable=True)
    evidence = Column(Text, nullable=True)  # Grounded evidence summary
    
    # Stale intelligence fields
    is_stale = Column(Boolean, default=False, nullable=False, index=True)
    stale_reason_code = Column(String(100), nullable=True, index=True)
    stale_reason = Column(Text, nullable=True)
    stale_severity = Column(String(50), default="high", nullable=True)
    stale_evidence = Column(Text, nullable=True)  # JSON evidence
    stale_triggered_at = Column(DateTime, nullable=True)

    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False)

    owner_id = Column(Integer, ForeignKey("users.id"), nullable=True, index=True)
    team_id = Column(Integer, ForeignKey("teams.id"), nullable=True, index=True)
    organization_id = Column(Integer, ForeignKey("organizations.id"), default=1, nullable=False, index=True)

    # Relationships
    owner = relationship("User", back_populates="prospects")
    team = relationship("Team", back_populates="prospects")
    activities = relationship("Activity", back_populates="prospect", cascade="all, delete-orphan")
    calls = relationship("Call", back_populates="prospect", cascade="all, delete-orphan")
    reminders = relationship("Reminder", back_populates="prospect", cascade="all, delete-orphan")
    notes_list = relationship("Note", back_populates="prospect", cascade="all, delete-orphan")
    files = relationship("ProspectFile", back_populates="prospect", cascade="all, delete-orphan")
    email_threads = relationship("EmailThread", back_populates="prospect", cascade="all, delete-orphan")
    stale_events = relationship("StaleEvent", back_populates="prospect", cascade="all, delete-orphan")
    recommendations = relationship("Recommendation", back_populates="prospect", cascade="all, delete-orphan")
