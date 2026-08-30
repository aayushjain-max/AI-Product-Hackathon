import enum
from datetime import datetime
from sqlalchemy import Column, Integer, String, Text, DateTime, ForeignKey, Float
from sqlalchemy.orm import relationship
from app.database import Base


class CommitmentOwner(str, enum.Enum):
    SALES_REP = "sales_rep"
    PROSPECT = "prospect"


class CommitmentStatus(str, enum.Enum):
    PENDING = "pending"
    DUE_SOON = "due_soon"
    OVERDUE = "overdue"
    COMPLETED = "completed"
    CANCELLED = "cancelled"


class Commitment(Base):
    __tablename__ = "commitments"

    id = Column(Integer, primary_key=True, index=True)
    organization_id = Column(Integer, ForeignKey("organizations.id"), nullable=False, index=True)
    prospect_id = Column(Integer, ForeignKey("prospects.id"), nullable=False, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=True, index=True)
    call_id = Column(Integer, ForeignKey("calls.id"), nullable=True, index=True)
    activity_id = Column(Integer, ForeignKey("activities.id"), nullable=True, index=True)

    title = Column(String(255), nullable=False)
    action = Column(String(255), nullable=False)
    owner = Column(String(50), default="sales_rep", nullable=False)  # "sales_rep" or "prospect"
    source = Column(String(50), default="call", nullable=True)
    source_type = Column(String(50), default="call", nullable=False)  # "call", "email", "meeting", "note"
    extraction_source = Column(String(50), default="llm", nullable=True)  # "llm", "fallback", "manual", "legacy"
    source_id = Column(String(100), nullable=True)
    source_timestamp = Column(DateTime, nullable=True)
    due_date = Column(DateTime, nullable=True, index=True)
    status = Column(String(50), default="pending", nullable=False, index=True)  # "pending", "due_soon", "overdue", "completed", "cancelled"
    confidence = Column(Float, nullable=True)
    evidence = Column(Text, nullable=True)
    
    completed_at = Column(DateTime, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False)

    # Relationships
    prospect = relationship("Prospect", backref="commitments")
    call = relationship("Call", backref="commitments")
