from typing import Optional, List
from datetime import datetime
from pydantic import BaseModel, EmailStr, ConfigDict
from app.models.prospect import PipelineStage, PriorityLevel


class ProspectBase(BaseModel):
    first_name: str
    last_name: str
    email: EmailStr
    phone: Optional[str] = None
    company: str
    title: Optional[str] = None
    industry: Optional[str] = None
    deal_value: Optional[float] = 0.0
    stage: Optional[PipelineStage] = PipelineStage.LEAD
    score: Optional[int] = None
    priority: Optional[PriorityLevel] = None
    source: Optional[str] = "Inbound Web"
    notes: Optional[str] = None
    ai_summary: Optional[str] = None
    next_action_recommendation: Optional[str] = None
    next_action: Optional[str] = None
    next_action_due: Optional[datetime] = None
    next_action_priority: Optional[str] = "high"
    next_action_source: Optional[str] = "ai"
    next_action_completed: Optional[bool] = False
    ai_sentiment: Optional[str] = "positive"
    ai_buying_intent: Optional[str] = "high"
    ai_key_points: Optional[str] = None
    rep_sentiment: Optional[str] = None
    sentiment_conflict: Optional[bool] = False
    response_status: Optional[str] = "unresolved"
    previous_score: Optional[int] = None
    score_change: Optional[int] = None
    previous_priority: Optional[str] = None
    previous_stage: Optional[str] = None
    previous_sentiment: Optional[str] = None
    previous_buying_intent: Optional[str] = None
    sentiment_history: Optional[str] = None
    sentiment_trend: Optional[str] = "stable"
    buying_intent_history: Optional[str] = None
    deal_outcome: Optional[str] = None
    change_type: Optional[str] = "unchanged"
    change_magnitude: Optional[float] = 0.0
    evidence: Optional[str] = None
    is_stale: Optional[bool] = False
    owner_id: Optional[int] = None


class ProspectCreate(ProspectBase):
    pass


class ProspectUpdate(BaseModel):
    first_name: Optional[str] = None
    last_name: Optional[str] = None
    email: Optional[EmailStr] = None
    phone: Optional[str] = None
    company: Optional[str] = None
    title: Optional[str] = None
    industry: Optional[str] = None
    deal_value: Optional[float] = None
    stage: Optional[PipelineStage] = None
    score: Optional[int] = None
    priority: Optional[PriorityLevel] = None
    source: Optional[str] = None
    notes: Optional[str] = None
    ai_summary: Optional[str] = None
    next_action_recommendation: Optional[str] = None
    next_action: Optional[str] = None
    next_action_due: Optional[datetime] = None
    next_action_priority: Optional[str] = None
    next_action_source: Optional[str] = None
    next_action_completed: Optional[bool] = None
    ai_sentiment: Optional[str] = None
    ai_buying_intent: Optional[str] = None
    ai_key_points: Optional[str] = None
    rep_sentiment: Optional[str] = None
    sentiment_conflict: Optional[bool] = None
    response_status: Optional[str] = None
    previous_score: Optional[int] = None
    score_change: Optional[int] = None
    previous_priority: Optional[str] = None
    previous_stage: Optional[str] = None
    previous_sentiment: Optional[str] = None
    previous_buying_intent: Optional[str] = None
    sentiment_history: Optional[str] = None
    sentiment_trend: Optional[str] = None
    buying_intent_history: Optional[str] = None
    deal_outcome: Optional[str] = None
    change_type: Optional[str] = None
    change_magnitude: Optional[float] = None
    evidence: Optional[str] = None
    owner_id: Optional[int] = None
    last_contacted_at: Optional[datetime] = None


class ProspectResponse(ProspectBase):
    id: int
    organization_id: int = 1
    last_contacted_at: Optional[datetime] = None
    created_at: datetime
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True)


class ProspectListResponse(BaseModel):
    total: int
    page: int
    page_size: int
    items: List[ProspectResponse]


class RelatedCompanyInfo(BaseModel):
    name: str
    industry: Optional[str] = None
    total_deal_value: float = 0.0
    active_prospects_count: int = 1
    phone: Optional[str] = None
    website: Optional[str] = None


class RelatedContact(BaseModel):
    id: int
    first_name: str
    last_name: str
    email: str
    phone: Optional[str] = None
    title: Optional[str] = None
    company: str
    stage: PipelineStage
    score: int
    priority: PriorityLevel


class RelatedDeal(BaseModel):
    id: int
    title: str
    deal_value: float
    stage: PipelineStage
    probability: int
    expected_close: Optional[str] = None


class RelatedMeeting(BaseModel):
    id: str
    title: str
    date: str
    time: str
    type: str
    location: Optional[str] = None
    meeting_url: Optional[str] = None
    status: str = "confirmed"


class RelatedRecordsResponse(BaseModel):
    company: RelatedCompanyInfo
    contacts: List[RelatedContact]
    deals: List[RelatedDeal]
    meetings: List[RelatedMeeting]
    files_count: int = 0
    notes_count: int = 0
    activities_count: int = 0


class PipelineMetrics(BaseModel):
    total_prospects: int
    total_deal_value: float
    total_pipeline_value: Optional[float] = None
    by_stage: dict
    stage_counts: Optional[dict] = None
    stage_values: Optional[dict] = None
    by_priority: dict
    priority_distribution: Optional[dict] = None
    average_lead_score: float
    average_score: Optional[float] = None
    conversion_rate: Optional[float] = None
