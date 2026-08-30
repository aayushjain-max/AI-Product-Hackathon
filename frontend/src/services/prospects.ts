import { request, getSelectedModel } from './api';
import { Prospect, PipelineStage, PriorityLevel, PipelineMetrics } from '../types/crm';
import { emitDataChange } from './sync';

export interface ProspectListResponse {
  total: number;
  page: number;
  page_size: number;
  items: Prospect[];
}

export interface ProspectCreateParams {
  first_name: string;
  last_name: string;
  email: string;
  company: string;
  deal_value: number;
  stage?: PipelineStage;
  priority?: PriorityLevel;
  phone?: string;
  title?: string;
  industry?: string;
  source?: string;
  notes?: string;
}

export interface ProspectUpdateParams extends Partial<ProspectCreateParams> {
  score?: number;
  ai_summary?: string;
  next_action_recommendation?: string;
  next_action?: string;
  next_action_due?: string;
  next_action_priority?: string;
  next_action_source?: string;
  next_action_completed?: boolean;
  ai_sentiment?: string;
  ai_buying_intent?: string;
  ai_key_points?: string;
}

export const prospectService = {
  async getProspects(params?: {
    page?: number;
    page_size?: number;
    search?: string;
    stage?: PipelineStage;
    priority?: PriorityLevel;
    owner_id?: number;
  }): Promise<ProspectListResponse> {
    return await request<ProspectListResponse>('/prospects', { params });
  },

  async getProspectById(id: number): Promise<Prospect> {
    return await request<Prospect>(`/prospects/${id}`);
  },

  async createProspect(data: ProspectCreateParams): Promise<Prospect> {
    const created = await request<Prospect>('/prospects', {
      method: 'POST',
      body: JSON.stringify(data),
    });
    emitDataChange('prospects', created);
    emitDataChange('metrics');
    return created;
  },

  async updateProspect(id: number, data: ProspectUpdateParams): Promise<Prospect> {
    const updated = await request<Prospect>(`/prospects/${id}`, {
      method: 'PUT',
      body: JSON.stringify(data),
    });
    emitDataChange('prospects', updated);
    emitDataChange('metrics');
    return updated;
  },

  async deleteProspect(id: number): Promise<void> {
    await request<void>(`/prospects/${id}`, {
      method: 'DELETE',
    });
    emitDataChange('prospects', { deletedId: id });
    emitDataChange('metrics');
  },

  async getPipelineMetrics(): Promise<PipelineMetrics> {
    return await request<PipelineMetrics>('/prospects/metrics');
  },

  async recalculateScore(id: number): Promise<Prospect> {
    const updated = await request<Prospect>(`/prospects/${id}/recalculate-score`, {
      method: 'POST',
    });
    emitDataChange('prospects', updated);
    emitDataChange('metrics');
    return updated;
  },

  // Related Records
  async getRelatedRecords(prospectId: number) {
    return await request<import('../types/crm').RelatedRecordsResponse>(`/prospects/${prospectId}/related`);
  },

  // Notes
  async getNotes(prospectId: number) {
    return await request<import('../types/crm').Note[]>(`/prospects/${prospectId}/notes`);
  },

  async createNote(data: { prospect_id: number; title?: string; content: string }) {
    const note = await request<import('../types/crm').Note>(`/prospects/${data.prospect_id}/notes`, {
      method: 'POST',
      body: JSON.stringify(data),
    });
    emitDataChange('activities', note);
    emitDataChange('prospects', note);
    emitDataChange('metrics');
    return note;
  },

  async updateNote(id: number, data: { title?: string; content?: string }) {
    return await request<import('../types/crm').Note>(`/activities/notes/${id}`, {
      method: 'PUT',
      body: JSON.stringify(data),
    });
  },

  async deleteNote(id: number) {
    await request<void>(`/activities/notes/${id}`, {
      method: 'DELETE',
    });
    emitDataChange('activities', { deletedId: id });
    emitDataChange('prospects');
    emitDataChange('metrics');
  },

  // Files
  async getFiles(prospectId: number) {
    return await request<import('../types/crm').ProspectFile[]>(`/prospects/${prospectId}/files`);
  },

  async getFile(prospectId: number, fileId: number) {
    return await request<import('../types/crm').ProspectFile>(`/prospects/${prospectId}/files/${fileId}`);
  },

  async uploadProspectFile(prospectId: number, file: File, fileType?: string, model?: string) {
    const activeModel = model || getSelectedModel();
    const formData = new FormData();
    formData.append('file', file);
    if (fileType) {
      formData.append('file_type', fileType);
    }
    if (activeModel) {
      formData.append('model', activeModel);
    }
    const uploaded = await request<import('../types/crm').ProspectFile>(`/prospects/${prospectId}/files`, {
      method: 'POST',
      body: formData,
    });
    emitDataChange('activities', uploaded);
    emitDataChange('prospects', uploaded);
    emitDataChange('metrics');
    return uploaded;
  },

  async retryFile(prospectId: number, fileId: number, model?: string) {
    const activeModel = model || getSelectedModel();
    const formData = new FormData();
    if (activeModel) {
      formData.append('model', activeModel);
    }
    const retried = await request<import('../types/crm').ProspectFile>(`/prospects/${prospectId}/files/${fileId}/retry`, {
      method: 'POST',
      body: formData,
    });
    emitDataChange('activities', retried);
    emitDataChange('prospects', retried);
    emitDataChange('metrics');
    return retried;
  },

  async deleteFile(prospectId: number, fileId: number) {
    await request<void>(`/prospects/${prospectId}/files/${fileId}`, {
      method: 'DELETE',
    });
    emitDataChange('activities', { deletedFileId: fileId });
    emitDataChange('prospects');
  },

  // Calls
  async getCalls(prospectId: number) {
    return await request<import('../types/crm').Call[]>(`/calls/prospect/${prospectId}`);
  },

  // Reminders & Snooze
  async setReminder(prospectId: number, data: { title: string; remind_at: string; description?: string; status?: string }) {
    const reminder = await request<import('../types/crm').Reminder>(`/prospects/${prospectId}/reminder`, {
      method: 'POST',
      body: JSON.stringify(data),
    });
    emitDataChange('activities', reminder);
    emitDataChange('prospects', reminder);
    emitDataChange('metrics');
    return reminder;
  },
};
