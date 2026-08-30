import { request } from './api';
import { NotificationIntegrationSetting } from '../types/crm';

export const digestService = {
  async getSettings(): Promise<NotificationIntegrationSetting[]> {
    return await request<NotificationIntegrationSetting[]>('/digest/settings');
  },

  async configureDigest(payload: {
    platform: 'slack' | 'teams';
    webhook_url: string;
    channel_name?: string;
    is_enabled: boolean;
    digest_time: string;
    top_n_prospects: number;
  }): Promise<{ status: string; id: number; message: string }> {
    return await request('/digest/configure', {
      method: 'POST',
      body: JSON.stringify(payload),
    });
  },

  async triggerTestDigest(integrationId: number): Promise<{ status: string; message?: string }> {
    return await request(`/digest/trigger-test/${integrationId}`, {
      method: 'POST',
    });
  },

  async getHistory(): Promise<any[]> {
    return await request<any[]>('/digest/history');
  }
};
