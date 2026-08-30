from datetime import datetime
from sqlalchemy import Column, Integer, String, Text, DateTime, ForeignKey, Boolean
from sqlalchemy.orm import relationship
from app.database import Base


class Reminder(Base):
    __tablename__ = "reminders"

    id = Column(Integer, primary_key=True, index=True)
    organization_id = Column(Integer, default=1, nullable=False, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    prospect_id = Column(Integer, ForeignKey("prospects.id"), nullable=True)
    title = Column(String(255), nullable=False)
    description = Column(Text, nullable=True)
    remind_at = Column(DateTime, nullable=False)
    is_completed = Column(Boolean, default=False, nullable=False)
    status = Column(String(50), default="active", nullable=False)  # "active", "snoozed", "completed"
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)

    # Relationships
    user = relationship("User", back_populates="reminders")
    prospect = relationship("Prospect", back_populates="reminders")
