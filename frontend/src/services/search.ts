import { request } from './api';
import { GlobalSearchResponse } from '../types/crm';

export const searchService = {
  async search(query: string, limit = 6): Promise<GlobalSearchResponse> {
    if (!query.trim()) {
      return {
        query: '',
        total: 0,
        prospects: [],
        deals: [],
        activities: [],
        calls: [],
        notes: [],
      };
    }
    return await request<GlobalSearchResponse>('/search', {
      params: { q: query.trim(), limit },
    });
  },
};
