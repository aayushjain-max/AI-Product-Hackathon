import { request } from './api';
import { Activity, ActivityType, ActivityStatus, Reminder } from '../types/crm';
import { emitDataChange } from './sync';

export const activityService = {
  async getActivities(params?: {
    skip?: number;
    limit?: number;
    activity_type?: ActivityType;
    prospect_id?: number;
  }): Promise<Activity[]> {
    if (params?.prospect_id) {
      return await this.getProspectActivities(params.prospect_id);
    }
    return await request<Activity[]>('/activities', { params });
  },

  async getProspectActivities(prospectId: number): Promise<Activity[]> {
    return await request<Activity[]>(`/activities/prospect/${prospectId}`);
  },

  async createActivity(data: {
    prospect_id?: number;
    type: ActivityType;
    title: string;
    description?: string;
    source?: string;
    activity_metadata?: string;
    due_date?: string;
    status?: ActivityStatus;
  }): Promise<Activity> {
    const created = await request<Activity>('/activities', {
      method: 'POST',
      body: JSON.stringify(data),
    });
    emitDataChange('activities', created);
    emitDataChange('prospects', created);
    emitDataChange('metrics');
    return created;
  },

  async updateActivity(id: number, data: Partial<Activity>): Promise<Activity> {
    const updated = await request<Activity>(`/activities/${id}`, {
      method: 'PUT',
      body: JSON.stringify(data),
    });
    emitDataChange('activities', updated);
    emitDataChange('prospects', updated);
    emitDataChange('metrics');
    return updated;
  },

  async deleteActivity(id: number): Promise<void> {
    await request<void>(`/activities/${id}`, {
      method: 'DELETE',
    });
    emitDataChange('activities', { deletedId: id });
    emitDataChange('prospects', { deletedId: id });
    emitDataChange('metrics');
  },

  async getReminders(): Promise<Reminder[]> {
    return await request<Reminder[]>('/activities/reminders');
  },

  async toggleReminder(id: number, isCompleted: boolean): Promise<Reminder> {
    const updated = await request<Reminder>(`/activities/reminders/${id}`, {
      method: 'PUT',
      body: JSON.stringify({ is_completed: isCompleted }),
    });
    emitDataChange('activities', updated);
    return updated;
  },

  async updateReminder(id: number, data: Partial<Reminder>): Promise<Reminder> {
    const updated = await request<Reminder>(`/activities/reminders/${id}`, {
      method: 'PUT',
      body: JSON.stringify(data),
    });
    emitDataChange('activities', updated);
    return updated;
  },
};
