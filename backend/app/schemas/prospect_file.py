from typing import Optional
from datetime import datetime
from pydantic import BaseModel, ConfigDict


class ProspectFileBase(BaseModel):
    prospect_id: int
    file_name: str
    file_type: str = "document"
    file_path: str
    size_bytes: int = 0
    processing_status: str = "uploaded"  # "uploaded", "processing", "transcribing", "analyzing", "completed", "failed", "ready"
    error_message: Optional[str] = None


class ProspectFileCreate(ProspectFileBase):
    pass


class ProspectFileUpdate(BaseModel):
    processing_status: Optional[str] = None
    error_message: Optional[str] = None


class ProspectFileResponse(ProspectFileBase):
    id: int
    user_id: int
    organization_id: int = 1
    extracted_text: Optional[str] = None
    analysis_json: Optional[str] = None
    commitments_json: Optional[str] = None
    evidence_json: Optional[str] = None
    summary: Optional[str] = None
    sentiment: Optional[str] = None
    buying_intent: Optional[str] = None
    deal_outcome: Optional[str] = None
    next_best_action: Optional[str] = None
    objections_json: Optional[str] = None
    transcription_provider: Optional[str] = None
    transcription_model: Optional[str] = None
    transcript_quality: Optional[str] = None
    requires_review: Optional[bool] = False
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)
