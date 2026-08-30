import { request, getSelectedModel } from './api';
import {
  CallAnalysisAIResult,
  LeadPriorityAIResult,
  NextActionAIResult,
  ProspectSummaryAIResult,
  StaleReasonResult,
  IntelligenceFeedResponse,
  RepPreferenceProfile,
} from '../types/crm';

export const aiService = {
  async analyzeConversation(
    content: string,
    sourceType: string = 'call',
    metadata?: Record<string, any>,
    model?: string,
    allowFallback: boolean = false
  ): Promise<CallAnalysisAIResult> {
    const activeModel = model || getSelectedModel();
    return await request<CallAnalysisAIResult>('/ai/analyze-conversation', {
      method: 'POST',
      body: JSON.stringify({
        content,
        source_type: sourceType,
        metadata,
        model: activeModel,
        allow_fallback: allowFallback
      }),
    });
  },

  async analyzeCallTranscript(
    transcript: string,
    callId?: number,
    model?: string,
    allowFallback: boolean = false
  ): Promise<CallAnalysisAIResult> {
    const activeModel = model || getSelectedModel();
    return await request<CallAnalysisAIResult>('/ai/analyze-call', {
      method: 'POST',
      body: JSON.stringify({
        transcript,
        call_id: callId,
        model: activeModel,
        allow_fallback: allowFallback
      }),
    });
  },

  async calculateLeadScore(
    prospectId: number,
    model?: string,
    allowFallback: boolean = false
  ): Promise<LeadPriorityAIResult> {
    const activeModel = model || getSelectedModel();
    return await request<LeadPriorityAIResult>('/ai/lead-score', {
      method: 'POST',
      body: JSON.stringify({
        prospect_id: prospectId,
        model: activeModel,
        allow_fallback: allowFallback
      }),
    });
  },

  async getNextAction(
    prospectId: number,
    model?: string,
    allowFallback: boolean = false
  ): Promise<NextActionAIResult> {
    const activeModel = model || getSelectedModel();
    return await request<NextActionAIResult>('/ai/next-action', {
      method: 'POST',
      body: JSON.stringify({
        prospect_id: prospectId,
        model: activeModel,
        allow_fallback: allowFallback
      }),
    });
  },

  async summarizeProspect(
    prospectId: number,
    model?: string,
    allowFallback: boolean = false
  ): Promise<ProspectSummaryAIResult> {
    const activeModel = model || getSelectedModel();
    return await request<ProspectSummaryAIResult>('/ai/summarize', {
      method: 'POST',
      body: JSON.stringify({
        prospect_id: prospectId,
        model: activeModel,
        allow_fallback: allowFallback
      }),
    });
  },

  async getStaleReason(prospectId: number): Promise<StaleReasonResult> {
    return await request<StaleReasonResult>(`/ai/stale-reason/${prospectId}`);
  },

  async setRepSentiment(prospectId: number, sentiment: string): Promise<{ status: string; prospect_id: number; sentiment_conflict: boolean }> {
    return await request('/ai/set-rep-sentiment', {
      method: 'POST',
      body: JSON.stringify({ prospect_id: prospectId, sentiment }),
    });
  },

  async createDraft(payload: {
    prospect_id: number;
    provider: 'gmail' | 'outlook' | string;
    recipient_email: string;
    subject: string;
    body: string;
    thread_id?: string;
    recommendation_id?: number;
  }): Promise<{ status: string; provider: string; draft_id: string; message: string }> {
    return await request('/ai/create-draft', {
      method: 'POST',
      body: JSON.stringify(payload),
    });
  },

  async submitFeedback(payload: {
    recommendation_id: number;
    prospect_id: number;
    status: 'accepted' | 'edited' | 'ignored' | 'dismissed' | 'completed';
    final_action?: string;
    draft_created?: boolean;
    draft_provider?: string;
    draft_edited?: boolean;
    subject_changed?: boolean;
    body_changed?: boolean;
    char_count_original?: number;
    char_count_final?: number;
    email_sent?: boolean;
    feedback_notes?: string;
  }): Promise<{ status: string; feedback_id?: number }> {
    return await request('/ai/feedback', {
      method: 'POST',
      body: JSON.stringify(payload),
    });
  },

  async getRepPreferences(): Promise<RepPreferenceProfile> {
    return await request<RepPreferenceProfile>('/ai/rep-preferences');
  },

  async getIntelligenceFeed(): Promise<IntelligenceFeedResponse> {
    return await request<IntelligenceFeedResponse>('/ai/intelligence-feed');
  },

  async generateEmail(
    prospectId: number,
    prompt: string,
    tone?: string,
    model?: string,
    allowFallback: boolean = false
  ): Promise<{
    subject: string;
    body: string;
    analysis_mode: string;
    model: string;
    prospect_name?: string;
    company?: string;
  }> {
    const activeModel = model || getSelectedModel();
    return await request('/ai/generate-email', {
      method: 'POST',
      body: JSON.stringify({
        prospect_id: prospectId,
        prompt,
        tone: tone || 'professional',
        model: activeModel,
        allow_fallback: allowFallback
      }),
    });
  },
};
