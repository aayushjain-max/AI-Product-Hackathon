import enum
from datetime import datetime
from sqlalchemy import Column, Integer, String, Text, DateTime, Enum, ForeignKey, Boolean
from sqlalchemy.orm import relationship
from app.database import Base


class NotificationPlatform(str, enum.Enum):
    SLACK = "slack"
    TEAMS = "teams"


class NotificationIntegration(Base):
    __tablename__ = "notification_integrations"

    id = Column(Integer, primary_key=True, index=True)
    organization_id = Column(Integer, ForeignKey("organizations.id"), nullable=False, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=True, index=True)
    platform = Column(Enum(NotificationPlatform), nullable=False)
    webhook_url = Column(Text, nullable=False)
    channel_name = Column(String(255), nullable=True)
    is_enabled = Column(Boolean, default=True, nullable=False)
    digest_time = Column(String(10), default="08:30", nullable=False)  # HH:MM format
    top_n_prospects = Column(Integer, default=5, nullable=False)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False)


class DailyDigest(Base):
    __tablename__ = "daily_digests"

    id = Column(Integer, primary_key=True, index=True)
    organization_id = Column(Integer, ForeignKey("organizations.id"), nullable=False, index=True)
    integration_id = Column(Integer, ForeignKey("notification_integrations.id"), nullable=False, index=True)
    platform = Column(Enum(NotificationPlatform), nullable=False)
    digest_date = Column(String(20), nullable=False, index=True)  # YYYY-MM-DD
    prospects_count = Column(Integer, default=0, nullable=False)
    content_payload = Column(Text, nullable=True)  # JSON-encoded message payload
    delivery_status = Column(String(50), default="delivered", nullable=False)  # "delivered", "failed"
    error_message = Column(Text, nullable=True)
    sent_at = Column(DateTime, default=datetime.utcnow, nullable=False)
