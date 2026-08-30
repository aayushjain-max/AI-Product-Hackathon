import { request } from './api';
import { CalendarEvent, CalendarAccount } from '../types/crm';
import { emitDataChange } from './sync';

export function formatEventDate(isoStr?: string): { date: string; time: string } {
  if (!isoStr) return { date: 'Today', time: '10:00 AM' };
  const d = new Date(isoStr);
  if (isNaN(d.getTime())) {
    return { date: 'Scheduled', time: '10:00 AM' };
  }
  const isToday = new Date().toDateString() === d.toDateString();
  const isTomorrow = new Date(Date.now() + 86400000).toDateString() === d.toDateString();
  
  let date = isToday ? 'Today' : isTomorrow ? 'Tomorrow' : d.toLocaleDateString('en-US', { weekday: 'short', month: 'short', day: 'numeric' });
  let time = d.toLocaleTimeString('en-US', { hour: 'numeric', minute: '2-digit', hour12: true });
  return { date, time };
}

export interface ScheduleMeetingPayload {
  prospect_id?: number;
  title: string;
  start_time: string;
  duration_minutes?: number;
  description?: string;
  company?: string;
  location?: string;
  meeting_url?: string;
  event_type?: string;
  attendees?: string[];
  status?: string;
}

export interface UpdateMeetingPayload {
  title?: string;
  start_time?: string;
  duration_minutes?: number;
  description?: string;
  company?: string;
  location?: string;
  meeting_url?: string;
  event_type?: string;
  attendees?: string[];
  status?: string;
}

export const calendarService = {
  async getAccounts(): Promise<CalendarAccount[]> {
    try {
      return await request<CalendarAccount[]>('/calendar/accounts');
    } catch {
      return [];
    }
  },

  async getOAuthConnectUrl(provider: 'google' | 'outlook'): Promise<{ configured: boolean; auth_url: string | null; message?: string }> {
    return await request(`/calendar/oauth/${provider}/connect`);
  },

  async connectDemo(provider: 'google' | 'outlook', email?: string): Promise<any> {
    const res = await request<any>('/calendar/connect-demo', {
      method: 'POST',
      body: JSON.stringify({ provider, email_address: email }),
    });
    emitDataChange('calendar');
    emitDataChange('activities');
    return res;
  },

  async disconnectAccount(accountId: number): Promise<{ status: string }> {
    const res = await request<{ status: string }>(`/calendar/disconnect/${accountId}`, { method: 'POST' });
    emitDataChange('calendar');
    return res;
  },

  async getUpcomingEvents(): Promise<CalendarEvent[]> {
    try {
      const res = await request<any>('/calendar/events');
      const list = Array.isArray(res) ? res : res?.events || [];
      return list.map((item: any) => {
        const { date, time } = formatEventDate(item.start_time || item.start_iso);
        return {
          id: String(item.id || `event-${item.activity_id || item.id}`),
          activity_id: item.activity_id || (typeof item.id === 'string' && item.id.startsWith('event-') ? parseInt(item.id.replace('event-', ''), 10) : undefined),
          title: item.title,
          time: item.time || time,
          date: item.date || date,
          type: item.type || item.event_type || 'meeting',
          status: item.status || 'confirmed',
          attendees: item.attendees || (item.prospect_name ? [item.prospect_name, 'Sales Representative'] : ['Sales Representative']),
          prospect_id: item.prospect_id,
          prospect_name: item.prospect_name,
          company: item.company,
          location: item.location || 'Google Meet',
          meeting_url: item.meeting_url || 'https://meet.google.com/nex-crm-sync',
          description: item.description,
          start_iso: item.start_time || item.start_iso,
          end_iso: item.end_iso,
          deal_value: item.deal_value,
          provider_status: item.provider_status || 'CRM Scheduled',
        };
      });
    } catch (err) {
      console.warn('[Calendar getUpcomingEvents failed]:', err);
      return [];
    }
  },

  async addEvent(newEvent: Omit<CalendarEvent, 'id'> & { prospect_id?: number; duration_minutes?: number }): Promise<CalendarEvent> {
    const payload: ScheduleMeetingPayload = {
      prospect_id: newEvent.prospect_id,
      title: newEvent.title,
      start_time: newEvent.start_iso || new Date().toISOString(),
      duration_minutes: newEvent.duration_minutes || 45,
      description: newEvent.description,
      company: newEvent.company,
      location: newEvent.location || 'Google Meet',
      meeting_url: newEvent.meeting_url,
      event_type: newEvent.type || 'demo',
      attendees: newEvent.attendees,
      status: newEvent.status || 'confirmed',
    };

    const res = await this.scheduleMeeting(payload);
    const activityId = res.activity_id;

    const created: CalendarEvent = {
      ...newEvent,
      id: activityId ? `event-${activityId}` : res.id || `event-${Date.now()}`,
      activity_id: activityId,
    };
    emitDataChange('calendar');
    emitDataChange('activities');
    return created;
  },

  async scheduleMeeting(data: ScheduleMeetingPayload): Promise<{ message: string; activity_id?: number; id?: string }> {
    const res = await request<{ message: string; activity_id?: number; id?: string }>('/calendar/schedule', {
      method: 'POST',
      body: JSON.stringify(data),
    });
    emitDataChange('calendar');
    emitDataChange('activities');
    return res;
  },

  async updateEvent(activityId: number, data: UpdateMeetingPayload): Promise<{ message: string; activity_id?: number }> {
    const res = await request<{ message: string; activity_id?: number }>(`/calendar/events/${activityId}`, {
      method: 'PUT',
      body: JSON.stringify(data),
    });
    emitDataChange('calendar');
    emitDataChange('activities');
    return res;
  },

  async deleteEvent(activityId: number): Promise<void> {
    await request<void>(`/calendar/events/${activityId}`, {
      method: 'DELETE',
    });
    emitDataChange('calendar');
    emitDataChange('activities');
  },

  async syncCalendar(provider?: string): Promise<{ status: string; connected?: boolean; synced_count: number; message?: string }> {
    const res = await request<{ status: string; connected?: boolean; synced_count: number; message?: string }>('/calendar/sync', {
      method: 'POST',
      params: provider ? { provider } : undefined,
    });
    emitDataChange('calendar');
    emitDataChange('activities');
    return res;
  },
};
