import { request } from './api';

export interface UploadedDocument {
  file_name: string;
  saved_as: string;
  file_path: string;
  size_bytes: number;
}

export interface UploadedAudio {
  file_name: string;
  saved_as: string;
  file_path: string;
  size_bytes: number;
}

export const uploadService = {
  async uploadDocument(file: File): Promise<UploadedDocument> {
    const formData = new FormData();
    formData.append('file', file);
    return await request<UploadedDocument>('/uploads/documents', {
      method: 'POST',
      body: formData,
    });
  },

  async uploadAudio(file: File): Promise<UploadedAudio> {
    const formData = new FormData();
    formData.append('file', file);
    return await request<UploadedAudio>('/uploads/audio', {
      method: 'POST',
      body: formData,
    });
  },
};
