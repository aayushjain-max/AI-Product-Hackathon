import { request } from './api';
import { EmailTemplate, EmailAccount, EmailThread } from '../types/crm';
import { emitDataChange } from './sync';

export const emailService = {
  async getTemplates(prospectId?: number): Promise<EmailTemplate[]> {
    try {
      const res = await request<any>('/email/templates', {
        params: prospectId ? { prospect_id: prospectId } : undefined,
      });
      const list = Array.isArray(res) ? res : res?.templates || [];
      return list.map((item: any) => ({
        id: item.id || `tmpl-${Math.random()}`,
        title: item.title || item.name || 'Email Template',
        subject: item.subject || '',
        body: item.body || '',
        category: (item.category || item.id || 'follow_up') as any,
      }));
    } catch {
      return [];
    }
  },

  async getAccounts(): Promise<EmailAccount[]> {
    try {
      return await request<EmailAccount[]>('/email/accounts');
    } catch {
      return [];
    }
  },

  async getOAuthConnectUrl(provider: 'gmail' | 'outlook'): Promise<{ configured: boolean; auth_url: string | null; message?: string }> {
    return await request(`/email/oauth/${provider}/connect`);
  },

  async disconnectAccount(accountId: number): Promise<{ status: string }> {
    return await request(`/email/disconnect/${accountId}`, { method: 'POST' });
  },

  async getThreads(prospectId?: number): Promise<EmailThread[]> {
    try {
      return await request<EmailThread[]>('/email/threads', {
        params: prospectId ? { prospect_id: prospectId } : undefined,
      });
    } catch {
      return [];
    }
  },

  async syncEmails(accountId?: number): Promise<{ status: string; connected: boolean; message?: string; results?: any[] }> {
    const res = await request<any>('/email/sync', {
      method: 'POST',
      params: accountId ? { account_id: accountId } : undefined,
    });
    emitDataChange('activities');
    return res;
  },

  async connectDemo(provider: 'gmail' | 'outlook', email?: string): Promise<any> {
    const res = await request<any>('/email/connect-demo', {
      method: 'POST',
      body: JSON.stringify({ provider, email_address: email }),
    });
    emitDataChange('activities');
    return res;
  },

  async logDraftOpened(data: {
    prospect_id: number;
    provider: 'gmail' | 'outlook' | 'mailto' | string;
    subject: string;
    body?: string;
    recipient_email?: string;
  }): Promise<{ status: string; activity_id?: number }> {
    const res = await request<any>('/email/log-draft-opened', {
      method: 'POST',
      body: JSON.stringify(data),
    });
    emitDataChange('activities');
    return res;
  },

  openWebCompose(
    provider: 'gmail' | 'outlook' | 'mailto',
    options: { to: string; subject: string; body: string; prospectId?: number }
  ): void {
    const { to, subject, body, prospectId } = options;
    const encodedTo = encodeURIComponent(to || '');
    const encodedSubj = encodeURIComponent(subject || '');
    const encodedBody = encodeURIComponent(body || '');

    let url = '';
    if (provider === 'gmail') {
      // Official Google Web Compose URL
      url = `https://mail.google.com/mail/?view=cm&fs=1&to=${encodedTo}&su=${encodedSubj}&body=${encodedBody}`;
    } else if (provider === 'outlook') {
      // Official Microsoft Outlook Web Compose Deep-Link
      url = `https://outlook.live.com/mail/0/deeplink/compose?to=${encodedTo}&subject=${encodedSubj}&body=${encodedBody}`;
    } else {
      // Default Native / OS Mailto URL
      url = `mailto:${encodedTo}?subject=${encodedSubj}&body=${encodedBody}`;
    }

    // Open compose tab in new window
    window.open(url, '_blank', 'noopener,noreferrer');

    // Automatically log draft dispatch to CRM activity timeline
    if (prospectId) {
      this.logDraftOpened({
        prospect_id: prospectId,
        provider,
        subject,
        body,
        recipient_email: to,
      }).catch((err) => console.warn('[Log draft error]:', err));
    }
  },

  async sendEmail(data: {
    to_email: string;
    subject: string;
    body: string;
    prospect_id?: number;
  }): Promise<{ status: string; message_id?: string; activity_id?: number }> {
    const res = await request<any>('/email/send', {
      method: 'POST',
      body: JSON.stringify({
        prospect_id: data.prospect_id || 1,
        recipient_email: data.to_email,
        subject: data.subject,
        body: data.body,
      }),
    });
    emitDataChange('activities');
    return res;
  },
};

