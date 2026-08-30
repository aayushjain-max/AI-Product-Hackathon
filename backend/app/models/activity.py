import enum
from datetime import datetime
from sqlalchemy import Column, Integer, String, Text, DateTime, Enum, ForeignKey, Boolean
from sqlalchemy.orm import relationship
from app.database import Base


class ActivityType(str, enum.Enum):
    EMAIL = "email"
    CALL = "call"
    MEETING = "meeting"
    NOTE = "note"
    TASK = "task"
    STATUS_CHANGE = "status_change"
    PIPELINE_CHANGE = "pipeline_change"
    AI_EVENT = "ai_event"


class ActivityStatus(str, enum.Enum):
    PENDING = "pending"
    COMPLETED = "completed"
    CANCELLED = "cancelled"


class Activity(Base):
    __tablename__ = "activities"

    id = Column(Integer, primary_key=True, index=True)
    organization_id = Column(Integer, default=1, nullable=False, index=True)
    prospect_id = Column(Integer, ForeignKey("prospects.id"), nullable=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    type = Column(Enum(ActivityType), default=ActivityType.NOTE, nullable=False)
    status = Column(Enum(ActivityStatus), default=ActivityStatus.COMPLETED, nullable=False)
    title = Column(String(255), nullable=False)
    description = Column(Text, nullable=True)
    source = Column(String(50), default="manual", nullable=False)  # "manual", "gmail", "calendar", "ai", "system"
    activity_metadata = Column(Text, nullable=True)  # JSON-encoded metadata (outcome, subject, direction, etc.)
    due_date = Column(DateTime, nullable=True)
    completed_at = Column(DateTime, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)

    # Relationships
    prospect = relationship("Prospect", back_populates="activities")
    user = relationship("User", back_populates="activities")
