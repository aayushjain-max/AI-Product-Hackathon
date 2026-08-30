export type PipelineStage = 'lead' | 'contacted' | 'qualified' | 'proposal' | 'negotiation' | 'closed_won' | 'closed_lost';

export type PriorityLevel = 'low' | 'medium' | 'high' | 'critical';

export type ActivityType = 'call' | 'email' | 'meeting' | 'task' | 'note' | 'status_change' | 'pipeline_change' | 'ai_event';

export type ActivityStatus = 'pending' | 'completed' | 'cancelled';

export interface PipelineMetrics {
  total_pipeline_value: number;
  total_prospects: number;
  stage_breakdown: Record<string, number>;
  stage_values: Record<string, number>;
  win_rate: number;
  avg_deal_size: number;
  stale_deals_count?: number;
  stale_deals_value?: number;
  conversion_rate?: number;
  sales_cycle_days?: number;
  monthly_run_rate?: number;
  weighted_pipeline_value?: number;
  at_risk_deal_count?: number;
  at_risk_deal_value?: number;
}

export interface User {
  id: number;
  organization_id?: number;
  team_id?: number | null;
  email: string;
  full_name: string;
  role: 'admin' | 'sales_rep' | 'manager';
  is_active: boolean;
  created_at?: string;
  updated_at?: string;
}

export interface ScoreFactor {
  name: string;
  points: number;
  reason: string;
  category?: 'base' | 'pipeline_stage' | 'deal_value' | 'call_activity' | 'engagement' | 'buying_intent' | 'recency' | 'follow_up' | string;
  impact?: 'positive' | 'negative' | 'neutral' | string;
}

export interface Prospect {
  id: number;
  organization_id?: number;
  team_id?: number | null;
  first_name: string;
  last_name: string;
  email: string;
  phone?: string | null;
  company: string;
  title?: string | null;
  industry?: string | null;
  deal_value: number;
  stage: PipelineStage;
  score: number;
  priority: PriorityLevel;
  previous_score?: number | null;
  score_change?: number | null;
  previous_priority?: PriorityLevel | string | null;
  previous_stage?: PipelineStage | string | null;
  previous_sentiment?: string | null;
  previous_buying_intent?: string | null;
  sentiment_history?: string | null;
  sentiment_trend?: 'improving' | 'stable' | 'declining' | 'sharp_decline' | string | null;
  buying_intent_history?: string | null;
  deal_outcome?: string | null;
  change_type?: 'drastic_negative' | 'drastic_positive' | 'moderate_negative' | 'moderate_positive' | 'unchanged' | string | null;
  change_magnitude?: number | null;
  evidence?: string | string[] | null;
  source?: string | null;
  notes?: string | null;
  ai_summary?: string | null;
  ai_memory?: string | null;
  next_action_recommendation?: string | null;
  next_action?: string | null;
  next_action_due?: string | null;
  next_action_priority?: 'low' | 'medium' | 'high' | 'critical' | string;
  next_action_source?: 'ai' | 'manual' | string;
  next_action_completed?: boolean;
  ai_sentiment?: 'positive' | 'neutral' | 'negative' | string | null;
  rep_sentiment?: 'positive' | 'neutral' | 'negative' | string | null;
  sentiment_conflict?: boolean;
  response_status?: 'waiting_for_prospect' | 'action_required' | 'no_response_needed' | 'unresolved' | string;
  ai_buying_intent?: 'very_high' | 'high' | 'medium' | 'low' | string | null;
  ai_key_points?: string | string[] | null;
  owner_id?: number | null;
  last_contacted_at?: string | null;
  is_stale?: boolean;
  stale_reason_code?: string | null;
  stale_reason?: string | null;
  stale_severity?: 'critical' | 'high' | 'medium' | 'low' | string | null;
  stale_evidence?: string | Record<string, any> | null;
  stale_triggered_at?: string | null;
  created_at: string;
  updated_at: string;
}

export interface Activity {
  id: number;
  organization_id?: number;
  prospect_id: number;
  user_id: number;
  type: ActivityType;
  status: ActivityStatus;
  title: string;
  description?: string | null;
  source?: 'manual' | 'gmail' | 'calendar' | 'ai' | 'system' | 'email' | 'outlook' | string;
  activity_metadata?: string | null;
  due_date?: string | null;
  completed_at?: string | null;
  created_at: string;
}

export interface Call {
  id: number;
  organization_id?: number;
  prospect_id: number;
  user_id: number;
  title: string;
  duration_seconds: number;
  audio_file_path?: string | null;
  recording_url?: string | null;
  transcript?: string | null;
  ai_summary?: string | null;
  summary?: string | null;
  sentiment?: 'positive' | 'neutral' | 'negative' | 'mixed' | null;
  sentiment_score?: number | null;
  key_objections?: string[] | string | null;
  objections_raised?: string[] | string | null;
  action_items?: string[] | string | null;
  customer_pain_points?: string[] | string | null;
  competitors_mentioned?: string[] | string | null;
  key_topics?: string[] | string | null;
  buyer_intent_signals?: string[] | string | null;
  budget_info?: string | null;
  decision_maker_info?: string | null;
  recommended_next_action?: string | null;
  talk_ratio?: number | null;
  transcript_quality?: 'good' | 'low' | 'unusable' | string;
  requires_review?: boolean;
  review_reason?: string | null;
  analysis_mode?: 'llm' | 'heuristic' | 'human_review' | string;
  model?: string | null;
  confidence?: number | null;
  fallback_reason?: string | null;
  recorded_at: string;
  created_at: string;
}

export interface Note {
  id: number;
  organization_id?: number;
  prospect_id: number;
  user_id: number;
  title: string;
  content: string;
  created_at: string;
  updated_at: string;
}

export type FileProcessingStatus = 'uploaded' | 'processing' | 'transcribing' | 'extracting_text' | 'analyzing' | 'completed' | 'transcription_failed' | 'failed' | 'ready';

export interface ProspectFile {
  id: number;
  organization_id?: number;
  prospect_id: number;
  user_id: number;
  file_name: string;
  file_type: string;
  file_path: string;
  size_bytes: number;
  processing_status: FileProcessingStatus;
  error_message?: string | null;
  transcription_provider?: string | null;
  transcription_model?: string | null;
  transcript_quality?: 'good' | 'low' | 'unusable' | string;
  requires_review?: boolean;
  extracted_text?: string | null;
  analysis_json?: string | null;
  commitments_json?: string | null;
  evidence_json?: string | null;
  summary?: string | null;
  sentiment?: string | null;
  buying_intent?: string | null;
  deal_outcome?: string | null;
  next_best_action?: string | null;
  objections_json?: string | null;
  created_at: string;
}

export interface Reminder {
  id: number;
  organization_id?: number;
  user_id: number;
  prospect_id?: number | null;
  title: string;
  description?: string | null;
  remind_at: string;
  is_completed: boolean;
  status?: 'active' | 'snoozed' | 'completed' | string;
  created_at: string;
}

export interface AIMeta {
  analysis_mode?: 'llm' | 'heuristic' | 'human_review' | string;
  analysis_provider?: string | null;
  analysis_model?: string | null;
  model?: string | null;
  source_type?: 'call' | 'email' | 'document' | 'crm_activity' | string;
  source_quality?: 'good' | 'low' | 'unusable' | string;
  requires_review?: boolean;
  review_reason?: string | null;
  fallback_reason?: string | null;
  confidence?: number;
  timestamp?: string;
}

export interface CallAnalysisAIResult extends AIMeta {
  summary: string;
  sentiment: 'positive' | 'neutral' | 'negative';
  sentiment_score: number;
  key_objections: string[];
  action_items: string[];
  talk_ratio: number;
  key_topics?: string[];
  customer_pain_points?: string[];
  competitors_mentioned?: string[];
  budget_info?: string | null;
  decision_maker_info?: string | null;
  recommended_next_action?: string | null;
  follow_up_recommendation?: string | null;
  recommended_stage?: PipelineStage | string;
  buyer_intent_signals?: string[];
  deal_outcome?: string | null;
  change_type?: string | null;
  change_magnitude?: number | null;
  sentiment_trend?: string | null;
  evidence?: string[];
}

export interface LeadPriorityAIResult extends AIMeta {
  score: number;
  priority: PriorityLevel;
  rationale: string;
  previous_score?: number | null;
  current_score?: number | null;
  score_change?: number | null;
  previous_priority?: PriorityLevel | string | null;
  current_priority?: PriorityLevel | string | null;
  deal_outcome?: string | null;
  event_override?: string | null;
  factors: ScoreFactor[];
  conversion_probability?: number;
  risk_factors?: string[];
  growth_opportunities?: string[];
}

export interface NextActionAIResult extends AIMeta {
  action_title: string;
  action_description?: string;
  recommended_channel: 'phone' | 'email' | 'meeting' | 'linkedin' | string;
  urgency: 'high' | 'medium' | 'low';
  suggested_timeframe?: string;
  talking_points?: string[];
  suggested_email_template?: string | null;
  draft_subject?: string | null;
  draft_body?: string | null;
  recommendation_id?: number | null;
  rationale?: string | null;
}

export interface ProspectSummaryAIResult extends AIMeta {
  executive_summary: string;
  key_challenges?: string[];
  key_deal_drivers?: string[];
  suggested_next_steps?: string[];
  relationship_health: string;
}

export interface StaleReasonResult extends AIMeta {
  is_stale: boolean;
  reason_code?: string | null;
  reason?: string | null;
  severity: 'critical' | 'high' | 'medium' | 'low' | string;
  triggered_at?: string | null;
  evidence?: Record<string, any>;
  recommended_action?: string | null;
}

export interface EmailMessage {
  id: number;
  sender: string;
  subject: string;
  snippet?: string;
  direction: 'inbound' | 'outbound';
  sent_at: string;
}

export interface EmailThread {
  id: number;
  provider: 'gmail' | 'outlook' | string;
  external_thread_id: string;
  prospect_id?: number | null;
  subject: string;
  snippet?: string;
  last_message_at?: string | null;
  last_message_direction: 'inbound' | 'outbound';
  unanswered: boolean;
  message_count: number;
  messages: EmailMessage[];
}

export interface EmailAccount {
  id: number;
  provider: 'gmail' | 'outlook';
  email_address: string;
  is_active: boolean;
  sync_status: 'connected' | 'syncing' | 'error' | 'disconnected';
  last_synced_at?: string | null;
  error_message?: string | null;
}

export interface CalendarAccount {
  id: number;
  provider: 'google' | 'outlook';
  email_address: string;
  is_active: boolean;
  sync_status: 'connected' | 'syncing' | 'error' | 'disconnected';
  last_synced_at?: string | null;
  auto_sync_meetings?: boolean;
  error_message?: string | null;
}


export interface RepPreferenceProfile {
  user_id: number;
  total_recommendations: number;
  accepted_rate: number;
  edited_rate: number;
  ignored_rate: number;
  preferred_actions: Record<string, number>;
  preferred_tone: string;
  preferred_length: string;
  adaptive_recommendations_count: number;
}

export interface RepPerformanceMetric {
  user_id: number;
  full_name: string;
  email: string;
  role: string;
  team_id?: number | null;
  active_prospects: number;
  stale_prospects: number;
  urgent_leads?: number;
  overdue_commitments?: number;
  follow_ups_due: number;
  follow_ups_completed: number;
  compliance_pct: number;
  ai_recs_accepted: number;
  ai_recs_ignored: number;
}

export interface ManagerDrillDownItem {
  prospect_id: number;
  company: string;
  contact_name: string;
  deal_value: number;
  stage: string;
  score: number;
  priority: string;
  urgency?: 'critical' | 'high' | 'medium' | 'low' | string;
  is_stale: boolean;
  stale_reason_code?: string | null;
  stale_reason?: string | null;
  stale_severity?: string | null;
  overdue_commitments_count?: number;
  recommended_action?: string | null;
  rep_name: string;
  rep_id?: number | null;
}

export interface ManagerOverdueCommitment {
  id: number;
  prospect_id: number;
  prospect_name: string;
  company: string;
  action: string;
  title: string;
  owner: string;
  rep_name: string;
  due_date: string | null;
  days_overdue: number;
  confidence?: number | null;
  extraction_source?: string;
  status: string;
  evidence?: string | null;
}

export interface ManagerDashboardData {
  overview: {
    total_prospects: number;
    active_leads: number;
    stale_leads: number;
    urgent_leads_count?: number;
    high_priority_leads: number;
    overdue_commitments_count?: number;
    follow_ups_due: number;
    overdue_follow_ups: number;
    average_compliance_pct: number;
    urgency_breakdown?: Record<string, number>;
  };
  urgency_breakdown?: Record<string, number>;
  overdue_commitments?: ManagerOverdueCommitment[];
  high_priority_urgent_leads?: Array<{
    prospect_id: number;
    company: string;
    contact_name: string;
    deal_value: number;
    stage: string;
    score: number;
    priority: string;
    urgency: string;
    rep_name: string;
    recommended_action: string;
    overdue_commitments_count: number;
    is_stale: boolean;
  }>;
  rep_performance: RepPerformanceMetric[];
  stale_reasons_breakdown: Record<string, number>;
  drill_down: ManagerDrillDownItem[];
  urgency_trend?: Array<{ day: string; critical: number; high: number; resolved: number }>;
  teams: { id: number; name: string; manager_id?: number | null }[];
  scoped_team_id?: number | null;
}

export interface NotificationIntegrationSetting {
  id: number;
  platform: 'slack' | 'teams';
  webhook_url: string;
  full_webhook_url?: string;
  channel_name?: string;
  is_enabled: boolean;
  digest_time: string;
  top_n_prospects: number;
  created_at: string;
}

export interface RelatedCompanyInfo {
  name: string;
  industry?: string | null;
  total_deal_value: number;
  active_prospects_count: number;
  phone?: string | null;
  website?: string | null;
}

export interface RelatedContact {
  id: number;
  first_name: string;
  last_name: string;
  email: string;
  phone?: string | null;
  title?: string | null;
  company: string;
  stage: PipelineStage;
  score: number;
  priority: PriorityLevel;
}

export interface RelatedDeal {
  id: number;
  title: string;
  deal_value: number;
  stage: PipelineStage;
  probability: number;
  expected_close?: string | null;
}

export interface RelatedMeeting {
  id: string;
  title: string;
  date: string;
  time: string;
  type: string;
  location?: string | null;
  meeting_url?: string | null;
  status: string;
}

export interface RelatedRecordsResponse {
  company: RelatedCompanyInfo;
  contacts: RelatedContact[];
  deals: RelatedDeal[];
  meetings: RelatedMeeting[];
  files_count: number;
  notes_count: number;
  activities_count: number;
}

export interface IntelligenceFeedItem {
  id: string;
  type: 'attention_required' | 'buying_intent' | 'overdue_followup' | 'score_change' | 'call_analyzed' | string;
  title: string;
  description: string;
  urgency: 'critical' | 'high' | 'medium' | 'low' | string;
  timestamp: string;
  prospect_id?: number | null;
  deal_id?: number | null;
  call_id?: number | null;
  activity_id?: number | null;
  badge: string;
  badge_class: string;
  action_label?: string;
  metadata?: Record<string, any>;
  analysis_mode?: 'llm' | 'heuristic' | string;
}

export interface IntelligenceFeedResponse {
  items: IntelligenceFeedItem[];
  total: number;
}

export interface CalendarEvent {
  id: string;
  activity_id?: number;
  prospect_id?: number | null;
  title: string;
  time: string;
  date: string;
  attendees: string[];
  type: 'call' | 'meeting' | 'demo' | 'internal' | 'review' | string;
  status: 'confirmed' | 'pending' | 'completed' | 'cancelled' | string;
  company?: string;
  prospect_name?: string;
  deal_value?: number;
  location?: string;
  meeting_url?: string;
  description?: string;
  start_iso?: string;
  end_iso?: string;
  priority?: 'critical' | 'high' | 'medium' | 'low' | string;
  provider_status?: string;
}

export interface EmailTemplate {
  id: string;
  name?: string;
  title?: string;
  subject: string;
  body: string;
  category?: 'follow_up' | 'intro' | 'proposal' | 'nurture' | string;
}

export interface GlobalSearchResultProspect {
  id: number;
  name: string;
  company: string;
  email: string;
  phone?: string;
  title?: string;
  score: number;
  priority: string;
  stage: string;
  deal_value: number;
  type: 'prospect';
}

export interface GlobalSearchResultDeal {
  id: number;
  deal_name: string;
  company: string;
  contact: string;
  deal_value: number;
  stage: string;
  score: number;
  type: 'deal';
}

export interface GlobalSearchResultActivity {
  id: number;
  title: string;
  description: string;
  activity_type: string;
  status: string;
  prospect_id: number;
  prospect_name: string;
  company: string;
  created_at?: string;
  type: 'activity';
}

export interface GlobalSearchResultCall {
  id: number;
  prospect_id: number;
  prospect_name: string;
  company: string;
  title: string;
  summary: string;
  sentiment: string;
  duration_seconds: number;
  created_at?: string;
  type: 'call';
}

export interface GlobalSearchResultNote {
  id: number;
  prospect_id: number;
  prospect_name: string;
  company: string;
  title: string;
  content: string;
  created_at?: string;
  type: 'note';
}

export interface GlobalSearchResponse {
  query: string;
  total: number;
  prospects: GlobalSearchResultProspect[];
  deals: GlobalSearchResultDeal[];
  activities: GlobalSearchResultActivity[];
  calls: GlobalSearchResultCall[];
  notes: GlobalSearchResultNote[];
}

export type CommitmentOwner = 'sales_rep' | 'prospect';
export type CommitmentStatus = 'pending' | 'due_soon' | 'overdue' | 'completed' | 'cancelled';

export interface Commitment {
  id: number;
  organization_id: number;
  prospect_id: number;
  user_id?: number | null;
  call_id?: number | null;
  activity_id?: number | null;
  title: string;
  action: string;
  owner: CommitmentOwner;
  source_type: string;
  source_id?: string | number | null;
  source_timestamp?: string | null;
  due_date?: string | null;
  status: CommitmentStatus;
  confidence?: number | null;
  extraction_source?: 'llm' | 'fallback' | 'manual' | 'legacy' | string;
  evidence?: string | null;
  completed_at?: string | null;
  created_at: string;
  updated_at: string;
  is_overdue?: boolean;
}

export interface FollowUpEvidenceItem {
  source_type: string;
  timestamp: string;
  snippet: string;
  detected_signal: string;
}

export interface FollowUpRecommendationResponse {
  prospect_id: number;
  prospect_name: string;
  company: string;
  deal_value: number;
  stage: string;
  lead_score: number;
  lead_priority: string;
  priority: 'critical' | 'high' | 'medium' | 'low';
  follow_up_urgency_score: number;
  reason: string;
  why_now: string;
  detected_commitments: Commitment[];
  next_best_action: string;
  channel: 'email' | 'phone' | 'meeting' | string;
  suggested_timing: string;
  draft_subject: string;
  draft_body: string;
  evidence: FollowUpEvidenceItem[];
  escalation_level: number;
  escalation_message?: string | null;
  confidence: number;
  recommendation_id?: number | null;
  analysis_mode: string;
  model?: string | null;
  status?: string;
  snoozed_until?: string | null;
  is_snoozed?: boolean;
  created_at?: string | null;
}

export interface FollowUpQueueItem extends FollowUpRecommendationResponse {}

export interface FollowUpQueueResponse {
  items: FollowUpQueueItem[];
  total: number;
  critical_count: number;
  high_count: number;
  overdue_commitments_count: number;
  due_today_count: number;
  snoozed_count: number;
}

export interface FollowUpSnoozeRequest {
  days?: number;
  snooze_until?: string | null;
  preset?: 'later_today' | 'tomorrow' | '3days' | 'nextweek' | 'custom' | string;
}

export interface FollowUpFeedbackRequest {
  recommendation_id: number;
  prospect_id: number;
  feedback_rating: 'helpful' | 'not_helpful';
  feedback_reason?: 'wrong_priority' | 'wrong_action' | 'wrong_timing' | 'wrong_context' | 'already_handled' | 'other' | string | null;
  feedback_notes?: string | null;
  final_action?: string | null;
  draft_edited?: boolean;
  char_count_original?: number | null;
  char_count_final?: number | null;
}

