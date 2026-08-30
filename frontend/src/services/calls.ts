import { request, getSelectedModel } from './api';
import { Call, CallAnalysisAIResult } from '../types/crm';
import { emitDataChange } from './sync';

export interface CallUploadResponse {
  status: string;
  transcript: string;
  analysis: CallAnalysisAIResult;
  call: Call;
  stage?: string;
  error?: string;
}

export const callService = {
  async getCalls(prospectId?: number): Promise<Call[]> {
    return await request<Call[]>('/calls', {
      params: prospectId ? { prospect_id: prospectId } : undefined,
    });
  },

  async getCallById(id: number): Promise<Call> {
    return await request<Call>(`/calls/${id}`);
  },

  async createCall(data: {
    prospect_id: number;
    title: string;
    duration_seconds: number;
    transcript?: string;
    audio_file_path?: string;
  }): Promise<Call> {
    const created = await request<Call>('/calls', {
      method: 'POST',
      body: JSON.stringify(data),
    });
    emitDataChange('calls', created);
    emitDataChange('prospects', created);
    emitDataChange('metrics');
    return created;
  },

  async uploadCallAudio(
    file: File,
    prospectId?: number,
    title?: string,
    model?: string
  ): Promise<CallUploadResponse> {
    const activeModel = model || getSelectedModel();
    const formData = new FormData();
    formData.append('file', file);
    if (prospectId) formData.append('prospect_id', prospectId.toString());
    if (title) formData.append('title', title);
    if (activeModel) formData.append('model', activeModel);

    const result = await request<CallUploadResponse>('/calls/upload', {
      method: 'POST',
      body: formData,
    });
    if (result.call) {
      emitDataChange('calls', result.call);
      emitDataChange('prospects', result.call);
      emitDataChange('metrics');
    }
    return result;
  },

  async analyzeCall(callId: number, transcript: string, model?: string): Promise<CallAnalysisAIResult> {
    const activeModel = model || getSelectedModel();
    return await request<CallAnalysisAIResult>('/ai/analyze-call', {
      method: 'POST',
      body: JSON.stringify({ call_id: callId, transcript, model: activeModel }),
    });
  },
};
