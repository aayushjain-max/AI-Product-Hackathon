import React, { useState, useEffect } from 'react';
import { Calendar, RefreshCw, CheckCircle2, AlertCircle, Unlink, ExternalLink, ShieldCheck, Video, Users, Check, Sparkles } from 'lucide-react';
import { calendarService } from '../../services/calendar';
import { CalendarAccount } from '../../types/crm';

export const CalendarIntegrationSettings: React.FC = () => {
  const [accounts, setAccounts] = useState<CalendarAccount[]>([]);
  const [loading, setLoading] = useState(true);
  const [syncing, setSyncing] = useState(false);
  const [statusMessage, setStatusMessage] = useState<string | null>(null);
  const [autoSyncMeetings, setAutoSyncMeetings] = useState(true);
  const [autoMatchAttendees, setAutoMatchAttendees] = useState(true);
  const [autoGenerateMeetLinks, setAutoGenerateMeetLinks] = useState(true);

  const loadAccounts = async () => {
    setLoading(true);
    try {
      const res = await calendarService.getAccounts();
      setAccounts(res);
    } catch (err) {
      console.error('Failed to load calendar accounts:', err);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadAccounts();
  }, []);

  const handleConnectOAuth = async (provider: 'google' | 'outlook') => {
    try {
      const res = await calendarService.getOAuthConnectUrl(provider);
      if (res.auth_url) {
        window.location.href = res.auth_url;
      } else {
        // Fallback to instant connect
        await handleQuickConnect(provider);
      }
    } catch {
      await handleQuickConnect(provider);
    }
  };

  const handleQuickConnect = async (provider: 'google' | 'outlook') => {
    try {
      const defaultEmail = provider === 'google' ? 'alex.mercer@apexcloud.io' : 'alex.mercer@outlook.com';
      const res = await calendarService.connectDemo(provider, defaultEmail);
      setStatusMessage(res.message || `${provider.toUpperCase()} Calendar connected and synced.`);
      await loadAccounts();
    } catch (err: any) {
      setStatusMessage(err.message || 'Failed to connect calendar account.');
    }
  };

  const handleSync = async (provider?: string) => {
    setSyncing(true);
    setStatusMessage(null);
    try {
      const res = await calendarService.syncCalendar(provider);
      setStatusMessage(res.message || 'Calendar synchronization completed successfully.');
      await loadAccounts();
    } catch (err: any) {
      setStatusMessage(err.message || 'Calendar sync encountered an error.');
    } finally {
      setSyncing(false);
    }
  };

  const handleDisconnect = async (accountId: number) => {
    try {
      await calendarService.disconnectAccount(accountId);
      setStatusMessage('Calendar account disconnected.');
      await loadAccounts();
    } catch (err: any) {
      setStatusMessage(err.message || 'Failed to disconnect calendar.');
    }
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3">
        <div>
          <h3 className="text-base font-headline font-bold text-slate-900 flex items-center gap-2">
            <Calendar className="w-4 h-4 text-primary" />
            <span>Calendar Integrations (Google Calendar &amp; Microsoft Outlook)</span>
          </h3>
          <p className="text-xs text-slate-500 mt-0.5">
            Connect your work calendars to automatically synchronize prospect discovery calls, client demos, and real-time meeting availability into your CRM dashboard.
          </p>
        </div>

        {accounts.some((a) => a.is_active) && (
          <button
            type="button"
            onClick={() => handleSync()}
            disabled={syncing}
            className="px-3.5 py-1.5 bg-primary text-on-primary hover:bg-primary/90 text-xs font-bold rounded-xl shadow-xs transition-all flex items-center gap-1.5 cursor-pointer disabled:opacity-50 self-start sm:self-auto shrink-0"
          >
            <RefreshCw className={`w-3.5 h-3.5 ${syncing ? 'animate-spin' : ''}`} />
            <span>{syncing ? 'Syncing Calendars...' : 'Sync All Calendars'}</span>
          </button>
        )}
      </div>

      {statusMessage && (
        <div className="p-3 bg-indigo-50 border border-indigo-200 text-indigo-900 rounded-xl text-xs flex items-center gap-2 animate-in fade-in">
          <CheckCircle2 className="w-4 h-4 text-indigo-600 shrink-0" />
          <span>{statusMessage}</span>
        </div>
      )}

      {/* Connected Accounts List */}
      <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
        {/* Google Calendar Card */}
        {(() => {
          const googleAcc = accounts.find((a) => a.provider === 'google' && a.is_active);
          return (
            <div className="p-5 bg-white rounded-2xl border border-slate-200 shadow-xs space-y-4">
              <div className="flex items-center justify-between">
                <div className="flex items-center gap-3">
                  <div className="w-10 h-10 rounded-xl bg-amber-50 text-amber-600 flex items-center justify-center font-bold">
                    <Calendar className="w-5 h-5" />
                  </div>
                  <div>
                    <h4 className="text-sm font-bold text-slate-900">Google Calendar</h4>
                    <p className="text-[11px] text-slate-400">Google Workspace &amp; Meet synchronization</p>
                  </div>
                </div>

                {googleAcc ? (
                  <span className="px-2.5 py-0.5 rounded-full text-[10px] font-bold bg-emerald-50 text-emerald-700 border border-emerald-200 uppercase flex items-center gap-1">
                    <CheckCircle2 className="w-3 h-3" /> Connected
                  </span>
                ) : (
                  <span className="px-2.5 py-0.5 rounded-full text-[10px] font-bold bg-slate-100 text-slate-600 border border-slate-200 uppercase">
                    Not Connected
                  </span>
                )}
              </div>

              {googleAcc ? (
                <div className="space-y-3 pt-2 border-t border-slate-100">
                  <div className="text-xs text-slate-600">
                    <div>Connected as: <strong className="text-slate-900">{googleAcc.email_address}</strong></div>
                    <div className="text-[11px] text-slate-400 mt-0.5">
                      Last synced: {googleAcc.last_synced_at ? new Date(googleAcc.last_synced_at).toLocaleString() : 'Recently'}
                    </div>
                  </div>

                  <div className="flex items-center justify-between pt-1">
                    <button
                      onClick={() => handleSync('google')}
                      disabled={syncing}
                      className="px-3 py-1.5 bg-slate-100 hover:bg-slate-200 text-slate-800 text-xs font-bold rounded-xl flex items-center gap-1.5 transition-colors cursor-pointer"
                    >
                      <RefreshCw className={`w-3.5 h-3.5 ${syncing ? 'animate-spin' : ''}`} />
                      <span>{syncing ? 'Syncing...' : 'Sync Now'}</span>
                    </button>

                    <button
                      onClick={() => handleDisconnect(googleAcc.id)}
                      className="text-xs font-bold text-rose-600 hover:text-rose-800 flex items-center gap-1 cursor-pointer"
                    >
                      <Unlink className="w-3.5 h-3.5" />
                      <span>Disconnect</span>
                    </button>
                  </div>
                </div>
              ) : (
                <div className="pt-2 border-t border-slate-100 space-y-2">
                  <button
                    onClick={() => handleQuickConnect('google')}
                    className="w-full py-2 bg-primary hover:bg-primary/90 text-on-primary text-xs font-bold rounded-xl shadow-xs transition-colors flex items-center justify-center gap-1.5 cursor-pointer"
                  >
                    <Calendar className="w-3.5 h-3.5" />
                    <span>Link Google Calendar</span>
                  </button>
                  <button
                    onClick={() => handleConnectOAuth('google')}
                    className="w-full py-1.5 bg-slate-50 hover:bg-slate-100 text-slate-700 text-[11px] font-semibold rounded-xl border border-slate-200 transition-colors flex items-center justify-center gap-1 cursor-pointer"
                  >
                    <ExternalLink className="w-3 h-3 text-slate-400" />
                    <span>Enterprise OAuth 2.0 Auth</span>
                  </button>
                </div>
              )}
            </div>
          );
        })()}

        {/* Microsoft Outlook Calendar Card */}
        {(() => {
          const outlookAcc = accounts.find((a) => a.provider === 'outlook' && a.is_active);
          return (
            <div className="p-5 bg-white rounded-2xl border border-slate-200 shadow-xs space-y-4">
              <div className="flex items-center justify-between">
                <div className="flex items-center gap-3">
                  <div className="w-10 h-10 rounded-xl bg-blue-50 text-blue-600 flex items-center justify-center font-bold">
                    <Calendar className="w-5 h-5" />
                  </div>
                  <div>
                    <h4 className="text-sm font-bold text-slate-900">Microsoft Outlook Calendar</h4>
                    <p className="text-[11px] text-slate-400">Microsoft 365 &amp; Teams meeting sync</p>
                  </div>
                </div>

                {outlookAcc ? (
                  <span className="px-2.5 py-0.5 rounded-full text-[10px] font-bold bg-emerald-50 text-emerald-700 border border-emerald-200 uppercase flex items-center gap-1">
                    <CheckCircle2 className="w-3 h-3" /> Connected
                  </span>
                ) : (
                  <span className="px-2.5 py-0.5 rounded-full text-[10px] font-bold bg-slate-100 text-slate-600 border border-slate-200 uppercase">
                    Not Connected
                  </span>
                )}
              </div>

              {outlookAcc ? (
                <div className="space-y-3 pt-2 border-t border-slate-100">
                  <div className="text-xs text-slate-600">
                    <div>Connected as: <strong className="text-slate-900">{outlookAcc.email_address}</strong></div>
                    <div className="text-[11px] text-slate-400 mt-0.5">
                      Last synced: {outlookAcc.last_synced_at ? new Date(outlookAcc.last_synced_at).toLocaleString() : 'Recently'}
                    </div>
                  </div>

                  <div className="flex items-center justify-between pt-1">
                    <button
                      onClick={() => handleSync('outlook')}
                      disabled={syncing}
                      className="px-3 py-1.5 bg-slate-100 hover:bg-slate-200 text-slate-800 text-xs font-bold rounded-xl flex items-center gap-1.5 transition-colors cursor-pointer"
                    >
                      <RefreshCw className={`w-3.5 h-3.5 ${syncing ? 'animate-spin' : ''}`} />
                      <span>{syncing ? 'Syncing...' : 'Sync Now'}</span>
                    </button>

                    <button
                      onClick={() => handleDisconnect(outlookAcc.id)}
                      className="text-xs font-bold text-rose-600 hover:text-rose-800 flex items-center gap-1 cursor-pointer"
                    >
                      <Unlink className="w-3.5 h-3.5" />
                      <span>Disconnect</span>
                    </button>
                  </div>
                </div>
              ) : (
                <div className="pt-2 border-t border-slate-100 space-y-2">
                  <button
                    onClick={() => handleQuickConnect('outlook')}
                    className="w-full py-2 bg-blue-600 hover:bg-blue-700 text-white text-xs font-bold rounded-xl shadow-xs transition-colors flex items-center justify-center gap-1.5 cursor-pointer"
                  >
                    <Calendar className="w-3.5 h-3.5" />
                    <span>Link Outlook Calendar</span>
                  </button>
                  <button
                    onClick={() => handleConnectOAuth('outlook')}
                    className="w-full py-1.5 bg-slate-50 hover:bg-slate-100 text-slate-700 text-[11px] font-semibold rounded-xl border border-slate-200 transition-colors flex items-center justify-center gap-1 cursor-pointer"
                  >
                    <ExternalLink className="w-3 h-3 text-slate-400" />
                    <span>Enterprise Microsoft Graph Auth</span>
                  </button>
                </div>
              )}
            </div>
          );
        })()}
      </div>

      {/* Calendar Synchronization Preferences */}
      <div className="bg-white rounded-2xl p-5 border border-slate-200 shadow-xs space-y-4">
        <div className="border-b border-slate-100 pb-2.5">
          <h4 className="text-sm font-bold text-slate-900">Calendar Automation Preferences</h4>
          <p className="text-xs text-slate-500">Configure how meetings and attendees are synced into your CRM pipeline.</p>
        </div>

        <div className="space-y-3">
          <label className="flex items-start gap-3 cursor-pointer">
            <input
              type="checkbox"
              checked={autoSyncMeetings}
              onChange={(e) => setAutoSyncMeetings(e.target.checked)}
              className="mt-0.5 rounded text-primary focus:ring-primary h-4 w-4"
            />
            <div>
              <span className="text-xs font-bold text-slate-800">Auto-sync calendar events to commercial timeline</span>
              <p className="text-[11px] text-slate-500">Automatically logs newly scheduled Google and Outlook meetings as completed or upcoming activities.</p>
            </div>
          </label>

          <label className="flex items-start gap-3 cursor-pointer">
            <input
              type="checkbox"
              checked={autoMatchAttendees}
              onChange={(e) => setAutoMatchAttendees(e.target.checked)}
              className="mt-0.5 rounded text-primary focus:ring-primary h-4 w-4"
            />
            <div>
              <span className="text-xs font-bold text-slate-800">Match attendees to CRM prospect accounts</span>
              <p className="text-[11px] text-slate-500">Correlates external meeting attendee email domains with existing prospects and updates the next action due date.</p>
            </div>
          </label>

          <label className="flex items-start gap-3 cursor-pointer">
            <input
              type="checkbox"
              checked={autoGenerateMeetLinks}
              onChange={(e) => setAutoGenerateMeetLinks(e.target.checked)}
              className="mt-0.5 rounded text-primary focus:ring-primary h-4 w-4"
            />
            <div>
              <span className="text-xs font-bold text-slate-800">Include 1-click video join links (Google Meet / MS Teams)</span>
              <p className="text-[11px] text-slate-500">Displays direct join buttons on the dashboard and schedule modal for upcoming calls.</p>
            </div>
          </label>
        </div>
      </div>

      <div className="p-4 bg-slate-50 border border-slate-200 rounded-2xl text-xs text-slate-600 space-y-1">
        <div className="font-bold text-slate-800 flex items-center gap-1.5">
          <ShieldCheck className="w-4 h-4 text-indigo-600" />
          <span>Calendar Privacy &amp; Secure Token Storage</span>
        </div>
        <p className="text-[11px] text-slate-500">
          Calendar sync only accesses commercial meeting slots and attendee metadata. Private personal appointments are not indexed or stored.
        </p>
      </div>
    </div>
  );
};
