from typing import Optional, List
from datetime import datetime
from pydantic import BaseModel, ConfigDict
from app.models.call import CallSentiment
from app.schemas.ai import CallAnalysisAIResult


class CallBase(BaseModel):
    prospect_id: int
    title: Optional[str] = "Sales Discovery Call"
    duration_seconds: Optional[int] = 0
    audio_file_path: Optional[str] = None
    transcript: Optional[str] = None
    ai_summary: Optional[str] = None
    sentiment: Optional[CallSentiment] = CallSentiment.NEUTRAL
    sentiment_score: Optional[float] = 0.5
    key_objections: Optional[str] = None
    action_items: Optional[str] = None
    key_topics: Optional[str] = None
    customer_pain_points: Optional[str] = None
    buyer_intent_signals: Optional[str] = None
    recommended_next_action: Optional[str] = None
    talk_ratio: Optional[float] = 0.5
    
    # Provenance
    analysis_mode: Optional[str] = "llm"  # "llm" or "heuristic"
    model: Optional[str] = None
    confidence: Optional[float] = 0.90
    fallback_reason: Optional[str] = None
    
    recorded_at: Optional[datetime] = None


class CallCreate(CallBase):
    pass


class CallUpdate(BaseModel):
    title: Optional[str] = None
    transcript: Optional[str] = None
    ai_summary: Optional[str] = None
    sentiment: Optional[CallSentiment] = None
    sentiment_score: Optional[float] = None
    key_objections: Optional[str] = None
    action_items: Optional[str] = None
    key_topics: Optional[str] = None
    customer_pain_points: Optional[str] = None
    buyer_intent_signals: Optional[str] = None
    recommended_next_action: Optional[str] = None
    talk_ratio: Optional[float] = None
    analysis_mode: Optional[str] = None
    model: Optional[str] = None
    confidence: Optional[float] = None
    fallback_reason: Optional[str] = None


class CallResponse(CallBase):
    id: int
    user_id: int
    organization_id: int = 1
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


class CallUploadResponse(BaseModel):
    status: str  # "completed" or "failed"
    transcript: Optional[str] = None
    analysis: Optional[CallAnalysisAIResult] = None
    call: Optional[CallResponse] = None
    stage: Optional[str] = None
    error: Optional[str] = None


class CallAnalyzeRequest(BaseModel):
    call_id: Optional[int] = None
    prospect_id: Optional[int] = None
    transcript: str
