from datetime import datetime
from sqlalchemy import Column, Integer, String, DateTime, ForeignKey, Boolean, Text
from sqlalchemy.orm import relationship
from app.database import Base


class ProspectFile(Base):
    __tablename__ = "prospect_files"

    id = Column(Integer, primary_key=True, index=True)
    organization_id = Column(Integer, default=1, nullable=False, index=True)
    prospect_id = Column(Integer, ForeignKey("prospects.id"), nullable=False)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    file_name = Column(String(255), nullable=False)
    file_type = Column(String(100), default="document", nullable=False)  # "call_recording", "pdf", "document", etc.
    file_path = Column(String(500), nullable=False)
    size_bytes = Column(Integer, default=0, nullable=False)
    processing_status = Column(String(50), default="uploaded", nullable=False)  # "uploaded", "processing", "transcribing", "analyzing", "completed", "transcription_failed", "failed", "ready"
    error_message = Column(String(500), nullable=True)
    
    # STT & Quality Metadata
    transcription_provider = Column(String(50), nullable=True)  # "openai", "faster-whisper"
    transcription_model = Column(String(100), nullable=True)
    transcript_quality = Column(String(50), default="good", nullable=True)  # "good", "low", "unusable"
    requires_review = Column(Boolean, default=False, nullable=False)

    # Persisted extraction & intelligence analysis
    extracted_text = Column(Text, nullable=True)
    analysis_json = Column(Text, nullable=True)
    commitments_json = Column(Text, nullable=True)
    evidence_json = Column(Text, nullable=True)
    summary = Column(Text, nullable=True)
    sentiment = Column(String(50), nullable=True)
    buying_intent = Column(String(50), nullable=True)
    deal_outcome = Column(String(50), nullable=True)
    next_best_action = Column(String(255), nullable=True)
    objections_json = Column(Text, nullable=True)
    
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)

    # Relationships
    prospect = relationship("Prospect", back_populates="files")
    user = relationship("User")
