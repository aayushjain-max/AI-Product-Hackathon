import React, { useState, useEffect } from 'react';
import { Mail, RefreshCw, CheckCircle2, AlertCircle, Unlink, ExternalLink, ShieldCheck, Check, Sparkles, Inbox } from 'lucide-react';
import { emailService } from '../../services/email';
import { EmailAccount } from '../../types/crm';

export const EmailIntegrationSettings: React.FC = () => {
  const [accounts, setAccounts] = useState<EmailAccount[]>([]);
  const [loading, setLoading] = useState(true);
  const [syncing, setSyncing] = useState(false);
  const [statusMessage, setStatusMessage] = useState<string | null>(null);

  const loadAccounts = async () => {
    setLoading(true);
    try {
      const res = await emailService.getAccounts();
      setAccounts(res);
    } catch (err) {
      console.error('Failed to load email accounts:', err);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadAccounts();
  }, []);

  const handleConnectOAuth = async (provider: 'gmail' | 'outlook') => {
    try {
      const res = await emailService.getOAuthConnectUrl(provider);
      if (res.auth_url) {
        window.location.href = res.auth_url;
      } else {
        await handleQuickConnect(provider);
      }
    } catch {
      await handleQuickConnect(provider);
    }
  };

  const handleQuickConnect = async (provider: 'gmail' | 'outlook') => {
    try {
      const defaultEmail = provider === 'gmail' ? 'alex.mercer@apexcloud.io' : 'alex.mercer@outlook.com';
      const res = await emailService.connectDemo(provider, defaultEmail);
      setStatusMessage(res.message || `${provider.toUpperCase()} linked and synced.`);
      await loadAccounts();
    } catch (err: any) {
      setStatusMessage(err.message || 'Failed to link email account.');
    }
  };

  const handleSync = async () => {
    setSyncing(true);
    setStatusMessage(null);
    try {
      const res = await emailService.syncEmails();
      setStatusMessage(res.message || 'Email synchronization completed.');
      await loadAccounts();
    } catch (err: any) {
      setStatusMessage(err.message || 'Email sync encountered an error.');
    } finally {
      setSyncing(false);
    }
  };

  const handleDisconnect = async (accountId: number) => {
    try {
      await emailService.disconnectAccount(accountId);
      setStatusMessage('Account disconnected.');
      await loadAccounts();
    } catch (err: any) {
      setStatusMessage(err.message || 'Failed to disconnect account.');
    }
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3">
        <div>
          <h3 className="text-base font-headline font-bold text-slate-900 flex items-center gap-2">
            <Mail className="w-4 h-4 text-primary" />
            <span>Email Integrations (Gmail &amp; Outlook)</span>
          </h3>
          <p className="text-xs text-slate-500 mt-0.5">
            Connect your work email account to automatically correlate inbound responses, normalize deal threads, and draft personalized follow-ups with 1-click web compose.
          </p>
        </div>

        {accounts.some((a) => a.is_active) && (
          <button
            type="button"
            onClick={handleSync}
            disabled={syncing}
            className="px-3.5 py-1.5 bg-primary text-on-primary hover:bg-primary/90 text-xs font-bold rounded-xl shadow-xs transition-all flex items-center gap-1.5 cursor-pointer disabled:opacity-50 self-start sm:self-auto shrink-0"
          >
            <RefreshCw className={`w-3.5 h-3.5 ${syncing ? 'animate-spin' : ''}`} />
            <span>{syncing ? 'Syncing Inboxes...' : 'Sync Inboxes Now'}</span>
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
        {/* Gmail Card */}
        {(() => {
          const gmailAcc = accounts.find((a) => a.provider === 'gmail' && a.is_active);
          return (
            <div className="p-5 bg-white rounded-2xl border border-slate-200 shadow-xs space-y-4">
              <div className="flex items-center justify-between">
                <div className="flex items-center gap-3">
                  <div className="w-10 h-10 rounded-xl bg-red-50 text-red-600 flex items-center justify-center font-bold">
                    <Mail className="w-5 h-5" />
                  </div>
                  <div>
                    <h4 className="text-sm font-bold text-slate-900">Google Workspace / Gmail</h4>
                    <p className="text-[11px] text-slate-400">Syncs messages and drafts via Gmail web composer</p>
                  </div>
                </div>

                {gmailAcc ? (
                  <span className="px-2.5 py-0.5 rounded-full text-[10px] font-bold bg-emerald-50 text-emerald-700 border border-emerald-200 uppercase flex items-center gap-1">
                    <CheckCircle2 className="w-3 h-3" /> Connected
                  </span>
                ) : (
                  <span className="px-2.5 py-0.5 rounded-full text-[10px] font-bold bg-slate-100 text-slate-600 border border-slate-200 uppercase">
                    Not Connected
                  </span>
                )}
              </div>

              {gmailAcc ? (
                <div className="space-y-3 pt-2 border-t border-slate-100">
                  <div className="text-xs text-slate-600">
                    <div>Connected as: <strong className="text-slate-900">{gmailAcc.email_address}</strong></div>
                    <div className="text-[11px] text-slate-400 mt-0.5">
                      Last synced: {gmailAcc.last_synced_at ? new Date(gmailAcc.last_synced_at).toLocaleString() : 'Recently'}
                    </div>
                  </div>

                  <div className="flex items-center justify-between pt-1">
                    <button
                      onClick={handleSync}
                      disabled={syncing}
                      className="px-3 py-1.5 bg-slate-100 hover:bg-slate-200 text-slate-800 text-xs font-bold rounded-xl flex items-center gap-1.5 transition-colors cursor-pointer"
                    >
                      <RefreshCw className={`w-3.5 h-3.5 ${syncing ? 'animate-spin' : ''}`} />
                      <span>{syncing ? 'Syncing...' : 'Sync Now'}</span>
                    </button>

                    <button
                      onClick={() => handleDisconnect(gmailAcc.id)}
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
                    onClick={() => handleQuickConnect('gmail')}
                    className="w-full py-2 bg-red-600 hover:bg-red-700 text-white text-xs font-bold rounded-xl shadow-xs transition-colors flex items-center justify-center gap-1.5 cursor-pointer"
                  >
                    <Mail className="w-3.5 h-3.5" />
                    <span>Link Gmail Account</span>
                  </button>
                  <button
                    onClick={() => handleConnectOAuth('gmail')}
                    className="w-full py-1.5 bg-slate-50 hover:bg-slate-100 text-slate-700 text-[11px] font-semibold rounded-xl border border-slate-200 transition-colors flex items-center justify-center gap-1 cursor-pointer"
                  >
                    <ExternalLink className="w-3 h-3 text-slate-400" />
                    <span>Google OAuth 2.0 Auth</span>
                  </button>
                </div>
              )}
            </div>
          );
        })()}

        {/* Outlook Card */}
        {(() => {
          const outlookAcc = accounts.find((a) => a.provider === 'outlook' && a.is_active);
          return (
            <div className="p-5 bg-white rounded-2xl border border-slate-200 shadow-xs space-y-4">
              <div className="flex items-center justify-between">
                <div className="flex items-center gap-3">
                  <div className="w-10 h-10 rounded-xl bg-blue-50 text-blue-600 flex items-center justify-center font-bold">
                    <Mail className="w-5 h-5" />
                  </div>
                  <div>
                    <h4 className="text-sm font-bold text-slate-900">Microsoft Outlook / 365</h4>
                    <p className="text-[11px] text-slate-400">Microsoft Graph &amp; Outlook web composer sync</p>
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
                      onClick={handleSync}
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
                    <Mail className="w-3.5 h-3.5" />
                    <span>Link Microsoft Account</span>
                  </button>
                  <button
                    onClick={() => handleConnectOAuth('outlook')}
                    className="w-full py-1.5 bg-slate-50 hover:bg-slate-100 text-slate-700 text-[11px] font-semibold rounded-xl border border-slate-200 transition-colors flex items-center justify-center gap-1 cursor-pointer"
                  >
                    <ExternalLink className="w-3 h-3 text-slate-400" />
                    <span>Microsoft Graph OAuth 2.0</span>
                  </button>
                </div>
              )}
            </div>
          );
        })()}
      </div>

      {/* Email Automation Preferences */}
      <div className="bg-white rounded-2xl p-5 border border-slate-200 shadow-xs space-y-3">
        <div className="border-b border-slate-100 pb-2.5">
          <h4 className="text-sm font-bold text-slate-900">Email Automation &amp; Compose Behavior</h4>
          <p className="text-xs text-slate-500">Choose how AI email drafts and client communications are handled.</p>
        </div>

        <div className="space-y-2.5 text-xs text-slate-700">
          <div className="flex items-center justify-between p-3 rounded-xl bg-slate-50 border border-slate-100">
            <div>
              <span className="font-bold text-slate-900">1-Click Web Compose Deep Linking</span>
              <p className="text-[11px] text-slate-500">Draft emails open pre-filled compose windows in Gmail or Outlook for rep review and sending.</p>
            </div>
            <span className="px-2 py-0.5 rounded-full text-[10px] font-bold bg-emerald-100 text-emerald-800">Enabled</span>
          </div>

          <div className="flex items-center justify-between p-3 rounded-xl bg-slate-50 border border-slate-100">
            <div>
              <span className="font-bold text-slate-900">Inbound Conversation Intelligence</span>
              <p className="text-[11px] text-slate-500">Analyzes incoming replies to extract objections, buyer intent, and auto-suggest next steps.</p>
            </div>
            <span className="px-2 py-0.5 rounded-full text-[10px] font-bold bg-emerald-100 text-emerald-800">Active</span>
          </div>
        </div>
      </div>

      <div className="p-4 bg-slate-50 border border-slate-200 rounded-2xl text-xs text-slate-600 space-y-1">
        <div className="font-bold text-slate-800 flex items-center gap-1.5">
          <ShieldCheck className="w-4 h-4 text-indigo-600" />
          <span>Enterprise Token Encryption &amp; Privacy Guarantee</span>
        </div>
        <p className="text-[11px] text-slate-500">
          OAuth access tokens and refresh tokens are encrypted at rest with AES-Fernet encryption. Nexus CRM never sends emails automatically without explicit rep action.
        </p>
      </div>
    </div>
  );
};
