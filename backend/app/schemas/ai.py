from typing import Optional, List, Dict, Any
from datetime import datetime
from pydantic import BaseModel, Field
from app.models.prospect import PriorityLevel, PipelineStage


class ScoreFactor(BaseModel):
    name: str
    points: int
    reason: str
    category: str  # "deal_value", "pipeline_stage", "engagement", "call_activity", "buying_intent", "recency", "follow_up"
    impact: str = "positive"  # "positive" or "negative"


class AIMetaBase(BaseModel):
    analysis_mode: str = "llm"  # "llm", "heuristic", "human_review"
    analysis_provider: Optional[str] = "openai"
    analysis_model: Optional[str] = None
    analysis_source: Optional[str] = None  # "call", "email", "crm_activity", "prospect_memory"
    source_type: Optional[str] = "call"  # "call", "email", "document"
    source_id: Optional[str] = None
    source_quality: Optional[str] = "good"  # "good", "low", "unusable"
    requires_review: bool = False
    review_reason: Optional[str] = None
    fallback_reason: Optional[str] = None
    confidence: float = 0.90
    timestamp: str = Field(default_factory=lambda: datetime.utcnow().isoformat())
    model: Optional[str] = None  # alias for analysis_model for backwards compatibility


class ConversationAnalysisAIResult(AIMetaBase):
    summary: str
    sentiment: str  # positive, neutral, negative, mixed
    sentiment_score: float = 0.5  # 0.0 to 1.0
    sentiment_confidence: Optional[float] = None
    intent: Optional[str] = None
    deal_outcome: Optional[str] = None  # concern, at_risk, on_hold, soft_rejection, competitor_selected, budget_lost, explicit_rejection, closed_won, drastic_positive
    change_type: Optional[str] = "unchanged"  # drastic_positive, moderate_positive, unchanged, moderate_negative, drastic_negative
    change_magnitude: float = 0.0  # normalized 0.0 to 1.0
    buying_intent_score: float = 0.5  # normalized 0.0 to 1.0
    previous_sentiment: Optional[str] = None
    previous_buying_intent: Optional[str] = None
    previous_stage: Optional[str] = None
    previous_score: Optional[int] = None
    score_change: Optional[int] = None
    sentiment_trend: Optional[str] = "stable"  # improving, stable, declining, sharp_decline
    evidence: List[str] = []
    key_objections: List[str] = []
    objections: List[str] = []
    action_items: List[str] = []
    talk_ratio: float = 0.45
    recommended_stage: Optional[PipelineStage] = None
    buyer_intent_signals: List[str] = []
    buying_signals: List[str] = []
    key_topics: List[str] = []
    topics: List[str] = []
    customer_pain_points: List[str] = []
    pain_points: List[str] = []
    questions_asked: List[str] = []
    important_commitments: List[str] = []
    commitments: List[str] = []
    structured_commitments: List[Dict[str, Any]] = []
    competitors_mentioned: List[str] = []
    competitors: List[str] = []
    budget_info: Optional[str] = None
    decision_maker_info: Optional[str] = None
    decision_makers: List[str] = []
    timeline: Optional[str] = None
    risks: List[str] = []
    unanswered_questions: List[str] = []
    next_step_signals: List[str] = []
    recommended_next_action: Optional[str] = None
    recommended_follow_up: Optional[str] = None
    follow_up_recommendation: Optional[str] = None
    follow_up_urgency: Optional[str] = "medium"  # high, medium, low, critical


# Backwards compatibility alias
CallAnalysisAIResult = ConversationAnalysisAIResult


class LeadPriorityAIResult(AIMetaBase):
    score: int
    priority: PriorityLevel
    rationale: str
    previous_score: Optional[int] = None
    current_score: Optional[int] = None
    score_change: Optional[int] = None
    previous_priority: Optional[PriorityLevel] = None
    current_priority: Optional[PriorityLevel] = None
    deal_outcome: Optional[str] = None
    event_override: Optional[str] = None
    risk_factors: List[str] = []
    growth_opportunities: List[str] = []
    factors: List[ScoreFactor] = []


class NextActionAIResult(AIMetaBase):
    action_title: str
    recommended_channel: str = "email"  # email, phone, meeting, linkedin
    urgency: str = "high"  # high, medium, low
    talking_points: List[str] = []
    suggested_email_template: Optional[str] = None
    rationale: Optional[str] = None
    draft_subject: Optional[str] = None
    draft_body: Optional[str] = None
    recommendation_id: Optional[int] = None
    grounding_evidence: Optional[Dict[str, Any]] = None


class StructuredProspectMemory(BaseModel):
    current_needs: List[str] = []
    pain_points: List[str] = []
    objections: List[str] = []
    competitors: List[str] = []
    timeline: Optional[str] = None
    decision_makers: List[str] = []
    commitments: List[str] = []
    open_questions: List[str] = []
    relationship_status: str = "active"
    summary: str = ""


class ProspectSummaryAIResult(AIMetaBase):
    executive_summary: str
    relationship_health: str = "Strong"
    key_deal_drivers: List[str] = []
    suggested_next_steps: List[str] = []
    structured_memory: Optional[StructuredProspectMemory] = None


class StaleReasonResult(AIMetaBase):
    is_stale: bool
    reason_code: Optional[str] = None  # e.g., "PROPOSAL_NO_RESPONSE", "UNANSWERED_OUTBOUND_EMAIL"
    reason: Optional[str] = None
    severity: str = "medium"  # "critical", "high", "medium", "low"
    triggered_at: Optional[str] = None
    evidence: Dict[str, Any] = {}
    recommended_action: Optional[str] = None


class EmailAnalysisResult(AIMetaBase):
    summary: str
    intent: str  # "interested", "objection", "pricing_inquiry", "meeting_request", "unsubscribe", "neutral"
    sentiment: str  # "positive", "neutral", "negative"
    action_required: bool
    recommended_reply: Optional[str] = None
    suggested_follow_up_timeframe: Optional[str] = None
    key_entities: List[str] = []


class IntelligenceFeedItem(BaseModel):
    id: str
    type: str  # "attention_required", "buying_intent", "overdue_followup", "score_change", "call_analyzed", "stage_stalled"
    title: str
    description: str
    urgency: str  # "critical", "high", "medium", "low"
    timestamp: str
    prospect_id: Optional[int] = None
    call_id: Optional[int] = None
    badge: str
    badge_class: str = "bg-primary-container text-on-primary-container"
    action_label: str = "Review Account"
    metadata: Optional[Dict[str, Any]] = None
    analysis_mode: str = "llm"


class IntelligenceFeedResponse(BaseModel):
    items: List[IntelligenceFeedItem]
    total: int


# Requests
class AnalyzeConversationRequest(BaseModel):
    content: str
    source_type: str = "call"  # "call", "email", "document"
    prospect_id: Optional[int] = None
    call_id: Optional[int] = None
    metadata: Optional[Dict[str, Any]] = None
    model: Optional[str] = None
    allow_fallback: Optional[bool] = False


# Backwards compatibility alias
class AnalyzeCallRequest(BaseModel):
    transcript: str
    prospect_id: Optional[int] = None
    call_id: Optional[int] = None
    model: Optional[str] = None
    allow_fallback: Optional[bool] = False


class LeadScoreRequest(BaseModel):
    prospect_id: int
    model: Optional[str] = None
    allow_fallback: Optional[bool] = False


class NextActionRequest(BaseModel):
    prospect_id: int
    model: Optional[str] = None
    allow_fallback: Optional[bool] = False


class SummarizeProspectRequest(BaseModel):
    prospect_id: int
    model: Optional[str] = None
    allow_fallback: Optional[bool] = False


class GenerateDraftRequest(BaseModel):
    prospect_id: int
    context_notes: Optional[str] = None
    tone: Optional[str] = "professional"  # "professional", "concise", "enthusiastic", "executive"
    action_intent: Optional[str] = None
    model: Optional[str] = None
    allow_fallback: Optional[bool] = False


class CreateDraftInProviderRequest(BaseModel):
    prospect_id: int
    provider: str  # "gmail" or "outlook"
    recipient_email: str
    subject: str
    body: str
    thread_id: Optional[str] = None
    recommendation_id: Optional[int] = None


class SubmitFeedbackRequest(BaseModel):
    recommendation_id: int
    prospect_id: int
    status: str  # "accepted", "edited", "ignored", "dismissed", "completed"
    final_action: Optional[str] = None
    draft_created: bool = False
    draft_provider: Optional[str] = None
    draft_edited: bool = False
    subject_changed: bool = False
    body_changed: bool = False
    char_count_original: int = 0
    char_count_final: int = 0
    email_sent: bool = False
    feedback_notes: Optional[str] = None


class RepPreferenceProfile(BaseModel):
    user_id: int
    total_recommendations: int
    accepted_rate: float
    edited_rate: float
    ignored_rate: float
    preferred_actions: Dict[str, int]
    preferred_tone: str
    preferred_length: str
    adaptive_recommendations_count: int
