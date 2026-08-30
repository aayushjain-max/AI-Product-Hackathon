import { request } from './api';
import {
  FollowUpQueueResponse,
  FollowUpRecommendationResponse,
  Commitment,
  FollowUpFeedbackRequest,
  FollowUpSnoozeRequest,
} from '../types/crm';

export const followUpService = {
  /**
   * Fetches the continuously prioritized Follow-Up Queue across prospects.
   */
  async getFollowUpQueue(limit: number = 50, mineOnly: boolean = false): Promise<FollowUpQueueResponse> {
    return request<FollowUpQueueResponse>('/follow-up/queue', {
      params: { limit, mine_only: mineOnly },
    });
  },

  /**
   * Fetches the Follow-Up Recommendation and commitments for a specific prospect.
   */
  async getProspectFollowUp(prospectId: number): Promise<FollowUpRecommendationResponse> {
    return request<FollowUpRecommendationResponse>(`/follow-up/prospect/${prospectId}`);
  },

  /**
   * Forces real-time re-evaluation of Follow-Up Recommendation for a prospect.
   */
  async evaluateProspectFollowUp(prospectId: number): Promise<FollowUpRecommendationResponse> {
    return request<FollowUpRecommendationResponse>(`/follow-up/prospect/${prospectId}/evaluate`, {
      method: 'POST',
    });
  },

  /**
   * Lists commitments tracked across the CRM.
   */
  async listCommitments(prospectId?: number, statusFilter?: string): Promise<Commitment[]> {
    return request<Commitment[]>('/follow-up/commitments', {
      params: { prospect_id: prospectId, status_filter: statusFilter },
    });
  },

  /**
   * Marks a specific commitment as completed.
   */
  async completeCommitment(commitmentId: number): Promise<Commitment> {
    return request<Commitment>(`/follow-up/commitments/${commitmentId}/complete`, {
      method: 'POST',
    });
  },

  /**
   * Marks a follow-up recommendation as completed.
   */
  async completeRecommendation(recommendationId: number): Promise<{ status: string; recommendation_id: number }> {
    return request<{ status: string; recommendation_id: number }>(`/follow-up/recommendations/${recommendationId}/complete`, {
      method: 'POST',
    });
  },

  /**
   * Snoozes a recommendation for specified preset, custom datetime, or days.
   */
  async snoozeRecommendation(
    recommendationId: number,
    payload: FollowUpSnoozeRequest | number = 1
  ): Promise<{ status: string; recommendation_id: number; snoozed_until?: string }> {
    const bodyObj = typeof payload === 'number' ? { days: payload } : payload;
    return request<{ status: string; recommendation_id: number; snoozed_until?: string }>(
      `/follow-up/recommendations/${recommendationId}/snooze`,
      {
        method: 'POST',
        body: JSON.stringify(bodyObj),
      }
    );
  },

  /**
   * Dismisses a recommendation from active queue.
   */
  async dismissRecommendation(recommendationId: number): Promise<{ status: string; recommendation_id: number }> {
    return request<{ status: string; recommendation_id: number }>(`/follow-up/recommendations/${recommendationId}/dismiss`, {
      method: 'POST',
    });
  },

  /**
   * Submits 👍/👎 feedback with category reason tag and notes.
   */
  async submitFeedback(payload: FollowUpFeedbackRequest): Promise<{ status: string; feedback_id: number }> {
    return request<{ status: string; feedback_id: number }>(`/follow-up/recommendations/${payload.recommendation_id}/feedback`, {
      method: 'POST',
      body: JSON.stringify(payload),
    });
  },
};
