from typing import Optional, List, Dict, Any
from datetime import datetime
from pydantic import BaseModel, Field
from app.models.commitment import CommitmentOwner, CommitmentStatus
from app.models.prospect import PriorityLevel, PipelineStage


class CommitmentBase(BaseModel):
    title: str
    action: str
    owner: CommitmentOwner = CommitmentOwner.SALES_REP
    source_type: str = "call"
    extraction_source: Optional[str] = "llm"  # "llm", "fallback", "manual", "legacy"
    source_id: Optional[Any] = None
    source_timestamp: Optional[datetime] = None
    due_date: Optional[datetime] = None
    status: CommitmentStatus = CommitmentStatus.PENDING
    confidence: Optional[float] = None
    evidence: Optional[str] = None


class CommitmentCreate(CommitmentBase):
    prospect_id: int
    call_id: Optional[int] = None
    activity_id: Optional[int] = None


class CommitmentUpdate(BaseModel):
    title: Optional[str] = None
    action: Optional[str] = None
    owner: Optional[CommitmentOwner] = None
    due_date: Optional[datetime] = None
    status: Optional[CommitmentStatus] = None
    evidence: Optional[str] = None
    completed_at: Optional[datetime] = None


class CommitmentResponse(CommitmentBase):
    id: int
    organization_id: int
    prospect_id: int
    user_id: Optional[int] = None
    call_id: Optional[int] = None
    activity_id: Optional[int] = None
    completed_at: Optional[datetime] = None
    created_at: datetime
    updated_at: datetime
    is_overdue: bool = False

    class Config:
        from_attributes = True


class FollowUpEvidenceItem(BaseModel):
    source_type: str  # "call", "email", "meeting", "note", "crm_activity"
    timestamp: Optional[str] = None
    snippet: str
    detected_signal: str


class FollowUpRecommendationResponse(BaseModel):
    prospect_id: int
    prospect_name: str
    company: str
    deal_value: float = 0.0
    stage: str = "qualified"
    lead_score: int = 50
    lead_priority: str = "medium"
    
    priority: str = "high"  # "critical", "high", "medium", "low"
    follow_up_urgency_score: int = 50  # 0 to 100
    reason: str
    why_now: str
    detected_commitments: List[CommitmentResponse] = []
    next_best_action: str
    channel: str = "email"  # "email", "phone", "meeting", "linkedin"
    suggested_timing: str = "today"  # "immediate", "today", "tomorrow", "this_week"
    draft_subject: Optional[str] = None
    draft_body: Optional[str] = None
    evidence: List[FollowUpEvidenceItem] = []
    
    escalation_level: int = 0  # 0=normal, 1=reminder, 2=high priority, 3=escalated
    escalation_message: Optional[str] = None
    
    confidence: float = 0.90
    recommendation_id: Optional[int] = None
    analysis_mode: str = "llm"  # "llm" or "heuristic"
    model: Optional[str] = None
    status: str = "pending"  # "pending", "completed", "snoozed", "dismissed"
    snoozed_until: Optional[str] = None
    is_snoozed: bool = False
    created_at: Optional[str] = None


# Follow-up Queue response
class FollowUpQueueItem(FollowUpRecommendationResponse):
    pass


class FollowUpQueueResponse(BaseModel):
    items: List[FollowUpQueueItem]
    total: int
    critical_count: int
    high_count: int
    overdue_commitments_count: int
    due_today_count: int
    snoozed_count: int = 0


class FollowUpFeedbackRequest(BaseModel):
    recommendation_id: int
    prospect_id: int
    feedback_rating: str  # "helpful" or "not_helpful"
    feedback_reason: Optional[str] = None  # "wrong_priority", "wrong_action", "wrong_timing", "wrong_context", "already_handled", "other"
    feedback_notes: Optional[str] = None
    final_action: Optional[str] = None
    draft_edited: bool = False
    char_count_original: int = 0
    char_count_final: int = 0


class FollowUpSnoozeRequest(BaseModel):
    days: Optional[int] = 1
    snooze_until: Optional[str] = None
    preset: Optional[str] = None  # "later_today", "tomorrow", "3days", "nextweek", "custom"


class FollowUpEvaluateRequest(BaseModel):
    prospect_id: int
