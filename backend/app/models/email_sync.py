import enum
from datetime import datetime
from sqlalchemy import Column, Integer, String, Text, DateTime, Enum, ForeignKey, Boolean, JSON
from sqlalchemy.orm import relationship
from app.database import Base


class EmailProviderType(str, enum.Enum):
    GMAIL = "gmail"
    OUTLOOK = "outlook"


class MessageDirection(str, enum.Enum):
    INBOUND = "inbound"
    OUTBOUND = "outbound"


class EmailAccount(Base):
    __tablename__ = "email_accounts"

    id = Column(Integer, primary_key=True, index=True)
    organization_id = Column(Integer, ForeignKey("organizations.id"), nullable=False, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False, index=True)
    provider = Column(Enum(EmailProviderType), nullable=False)
    email_address = Column(String(255), nullable=False, index=True)
    encrypted_access_token = Column(Text, nullable=True)
    encrypted_refresh_token = Column(Text, nullable=True)
    token_expires_at = Column(DateTime, nullable=True)
    is_active = Column(Boolean, default=True, nullable=False)
    sync_status = Column(String(50), default="connected", nullable=False)  # "connected", "syncing", "error", "disconnected"
    last_synced_at = Column(DateTime, nullable=True)
    sync_cursor = Column(String(255), nullable=True)  # history_id for Gmail / deltaToken for Outlook
    error_message = Column(Text, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False)

    # Relationships
    threads = relationship("EmailThread", back_populates="account", cascade="all, delete-orphan")


class EmailThread(Base):
    __tablename__ = "email_threads"

    id = Column(Integer, primary_key=True, index=True)
    organization_id = Column(Integer, ForeignKey("organizations.id"), nullable=False, index=True)
    account_id = Column(Integer, ForeignKey("email_accounts.id"), nullable=False, index=True)
    prospect_id = Column(Integer, ForeignKey("prospects.id"), nullable=True, index=True)
    provider = Column(Enum(EmailProviderType), nullable=False)
    external_thread_id = Column(String(255), nullable=False, index=True)
    subject = Column(String(500), nullable=False)
    participants = Column(Text, nullable=True)  # JSON array of email addresses
    snippet = Column(Text, nullable=True)
    last_message_at = Column(DateTime, nullable=False, index=True)
    last_message_direction = Column(Enum(MessageDirection), default=MessageDirection.INBOUND, nullable=False)
    response_status = Column(String(50), default="unresolved", nullable=False)  # waiting_for_prospect, action_required, no_response_needed, unresolved
    match_status = Column(String(50), default="matched", nullable=False)  # matched, unmatched, review_needed
    unanswered = Column(Boolean, default=False, nullable=False, index=True)
    message_count = Column(Integer, default=1, nullable=False)
    synced_at = Column(DateTime, default=datetime.utcnow, nullable=False)

    # Relationships
    account = relationship("EmailAccount", back_populates="threads")
    prospect = relationship("Prospect", back_populates="email_threads")
    messages = relationship("EmailMessage", back_populates="thread", cascade="all, delete-orphan", order_by="EmailMessage.sent_at")


class EmailMessage(Base):
    __tablename__ = "email_messages"

    id = Column(Integer, primary_key=True, index=True)
    organization_id = Column(Integer, ForeignKey("organizations.id"), nullable=False, index=True)
    thread_id = Column(Integer, ForeignKey("email_threads.id"), nullable=False, index=True)
    external_message_id = Column(String(255), nullable=False, index=True)
    sender = Column(String(255), nullable=False)
    recipients = Column(Text, nullable=False)  # JSON array of recipient emails
    subject = Column(String(500), nullable=False)
    body_text = Column(Text, nullable=True)
    body_html = Column(Text, nullable=True)
    snippet = Column(Text, nullable=True)
    direction = Column(Enum(MessageDirection), nullable=False)
    is_analyzed = Column(Boolean, default=False, nullable=False)
    sent_at = Column(DateTime, nullable=False, index=True)
    attachments_metadata = Column(Text, nullable=True)  # JSON array of filename/size/type
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)

    # Relationships
    thread = relationship("EmailThread", back_populates="messages")
