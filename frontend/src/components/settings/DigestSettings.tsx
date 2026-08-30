import React, { useState, useEffect } from 'react';
import { Send, CheckCircle2, AlertTriangle, Bell, Clock, Sliders, ExternalLink, ShieldCheck } from 'lucide-react';
import { digestService } from '../../services/digest';
import { NotificationIntegrationSetting } from '../../types/crm';

export const DigestSettings: React.FC = () => {
  const [integrations, setIntegrations] = useState<NotificationIntegrationSetting[]>([]);
  const [loading, setLoading] = useState(true);
  const [statusMessage, setStatusMessage] = useState<string | null>(null);

  // Slack form state
  const [slackUrl, setSlackUrl] = useState('');
  const [slackChannel, setSlackChannel] = useState('#sales-leads');
  const [slackEnabled, setSlackEnabled] = useState(true);
  const [slackTime, setSlackTime] = useState('08:30');
  const [slackTopN, setSlackTopN] = useState(5);

  // Teams form state
  const [teamsUrl, setTeamsUrl] = useState('');
  const [teamsChannel, setTeamsChannel] = useState('Sales Executive Team');
  const [teamsEnabled, setTeamsEnabled] = useState(true);
  const [teamsTime, setTeamsTime] = useState('08:30');
  const [teamsTopN, setTeamsTopN] = useState(5);

  const loadSettings = async () => {
    setLoading(true);
    try {
      const res = await digestService.getSettings();
      setIntegrations(res);

      const slack = res.find((i) => i.platform === 'slack');
      if (slack) {
        setSlackUrl(slack.full_webhook_url || slack.webhook_url);
        setSlackChannel(slack.channel_name || '#sales-leads');
        setSlackEnabled(slack.is_enabled);
        setSlackTime(slack.digest_time || '08:30');
        setSlackTopN(slack.top_n_prospects || 5);
      }

      const teams = res.find((i) => i.platform === 'teams');
      if (teams) {
        setTeamsUrl(teams.full_webhook_url || teams.webhook_url);
        setTeamsChannel(teams.channel_name || 'Sales Executive Team');
        setTeamsEnabled(teams.is_enabled);
        setTeamsTime(teams.digest_time || '08:30');
        setTeamsTopN(teams.top_n_prospects || 5);
      }
    } catch (err) {
      console.error('Failed to load digest settings:', err);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadSettings();
  }, []);

  const handleSaveSlack = async (e: React.FormEvent) => {
    e.preventDefault();
    try {
      await digestService.configureDigest({
        platform: 'slack',
        webhook_url: slackUrl,
        channel_name: slackChannel,
        is_enabled: slackEnabled,
        digest_time: slackTime,
        top_n_prospects: slackTopN,
      });
      setStatusMessage('Slack daily digest configuration saved.');
      await loadSettings();
    } catch (err: any) {
      setStatusMessage(err.message || 'Failed to save Slack settings.');
    }
  };

  const handleSaveTeams = async (e: React.FormEvent) => {
    e.preventDefault();
    try {
      await digestService.configureDigest({
        platform: 'teams',
        webhook_url: teamsUrl,
        channel_name: teamsChannel,
        is_enabled: teamsEnabled,
        digest_time: teamsTime,
        top_n_prospects: teamsTopN,
      });
      setStatusMessage('Microsoft Teams daily digest configuration saved.');
      await loadSettings();
    } catch (err: any) {
      setStatusMessage(err.message || 'Failed to save Teams settings.');
    }
  };

  const handleTriggerTest = async (platform: 'slack' | 'teams') => {
    const integ = integrations.find((i) => i.platform === platform);
    if (!integ) {
      setStatusMessage(`Please save ${platform.toUpperCase()} webhook configuration first.`);
      return;
    }

    try {
      const res = await digestService.triggerTestDigest(integ.id);
      setStatusMessage(res.message || `Test daily digest delivered to ${platform.toUpperCase()}!`);
    } catch (err: any) {
      setStatusMessage(err.message || `Failed to trigger test digest for ${platform}.`);
    }
  };

  return (
    <div className="space-y-6">
      <div>
        <h3 className="text-base font-headline font-bold text-slate-900">
          Slack & Microsoft Teams Daily Digest
        </h3>
        <p className="text-xs text-slate-500 mt-0.5">
          Deliver morning sales briefings directly to your team communication channels with deep links to CRM prospect profiles.
        </p>
      </div>

      {statusMessage && (
        <div className="p-3 bg-indigo-50 border border-indigo-200 text-indigo-900 rounded-xl text-xs flex items-center gap-2 animate-in fade-in">
          <CheckCircle2 className="w-4 h-4 text-indigo-600 shrink-0" />
          <span>{statusMessage}</span>
        </div>
      )}

      <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
        {/* Slack Configuration Card */}
        <form onSubmit={handleSaveSlack} className="p-5 bg-white rounded-2xl border border-slate-200 shadow-xs space-y-4">
          <div className="flex items-center justify-between">
            <div className="flex items-center gap-3">
              <div className="w-10 h-10 rounded-xl bg-emerald-50 text-emerald-700 flex items-center justify-center font-bold">
                #
              </div>
              <div>
                <h4 className="text-sm font-bold text-slate-900">Slack Webhook</h4>
                <p className="text-[11px] text-slate-400">Incoming webhook integration</p>
              </div>
            </div>

            <label className="relative inline-flex items-center cursor-pointer">
              <input
                type="checkbox"
                checked={slackEnabled}
                onChange={(e) => setSlackEnabled(e.target.checked)}
                className="sr-only peer"
              />
              <div className="w-9 h-5 bg-slate-200 peer-focus:outline-none rounded-full peer peer-checked:after:translate-x-full peer-checked:after:border-white after:content-[''] after:absolute after:top-[2px] after:left-[2px] after:bg-white after:border-slate-300 after:border after:rounded-full after:h-4 after:w-4 after:transition-all peer-checked:bg-emerald-600"></div>
            </label>
          </div>

          <div className="space-y-3 text-xs">
            <div>
              <label className="block text-[10px] font-bold uppercase text-slate-500 mb-1">Webhook URL</label>
              <input
                type="url"
                required
                value={slackUrl}
                onChange={(e) => setSlackUrl(e.target.value)}
                placeholder="https://hooks.slack.com/services/..."
                className="w-full px-3 py-2 border border-slate-200 rounded-xl bg-slate-50 focus:bg-white text-xs font-mono"
              />
            </div>

            <div className="grid grid-cols-2 gap-2">
              <div>
                <label className="block text-[10px] font-bold uppercase text-slate-500 mb-1">Channel Name</label>
                <input
                  type="text"
                  value={slackChannel}
                  onChange={(e) => setSlackChannel(e.target.value)}
                  placeholder="#sales-leads"
                  className="w-full px-3 py-1.5 border border-slate-200 rounded-xl bg-slate-50 focus:bg-white text-xs"
                />
              </div>

              <div>
                <label className="block text-[10px] font-bold uppercase text-slate-500 mb-1">Daily Schedule</label>
                <input
                  type="time"
                  value={slackTime}
                  onChange={(e) => setSlackTime(e.target.value)}
                  className="w-full px-3 py-1.5 border border-slate-200 rounded-xl bg-slate-50 focus:bg-white text-xs"
                />
              </div>
            </div>

            <div>
              <label className="block text-[10px] font-bold uppercase text-slate-500 mb-1">
                Top N High-Priority Follow-ups: <strong className="text-indigo-600">{slackTopN}</strong>
              </label>
              <input
                type="range"
                min="1"
                max="15"
                value={slackTopN}
                onChange={(e) => setSlackTopN(Number(e.target.value))}
                className="w-full"
              />
            </div>
          </div>

          <div className="flex items-center justify-between pt-2 border-t border-slate-100">
            <button
              type="button"
              onClick={() => handleTriggerTest('slack')}
              className="px-3 py-1.5 bg-slate-100 hover:bg-slate-200 text-slate-700 rounded-xl text-xs font-bold transition-colors cursor-pointer"
            >
              Test Digest
            </button>

            <button
              type="submit"
              className="px-4 py-1.5 bg-indigo-600 hover:bg-indigo-700 text-white rounded-xl text-xs font-bold shadow-xs transition-colors cursor-pointer"
            >
              Save Slack Config
            </button>
          </div>
        </form>

        {/* Microsoft Teams Configuration Card */}
        <form onSubmit={handleSaveTeams} className="p-5 bg-white rounded-2xl border border-slate-200 shadow-xs space-y-4">
          <div className="flex items-center justify-between">
            <div className="flex items-center gap-3">
              <div className="w-10 h-10 rounded-xl bg-blue-50 text-blue-700 flex items-center justify-center font-bold">
                T
              </div>
              <div>
                <h4 className="text-sm font-bold text-slate-900">Microsoft Teams Webhook</h4>
                <p className="text-[11px] text-slate-400">Office 365 connector</p>
              </div>
            </div>

            <label className="relative inline-flex items-center cursor-pointer">
              <input
                type="checkbox"
                checked={teamsEnabled}
                onChange={(e) => setTeamsEnabled(e.target.checked)}
                className="sr-only peer"
              />
              <div className="w-9 h-5 bg-slate-200 peer-focus:outline-none rounded-full peer peer-checked:after:translate-x-full peer-checked:after:border-white after:content-[''] after:absolute after:top-[2px] after:left-[2px] after:bg-white after:border-slate-300 after:border after:rounded-full after:h-4 after:w-4 after:transition-all peer-checked:bg-blue-600"></div>
            </label>
          </div>

          <div className="space-y-3 text-xs">
            <div>
              <label className="block text-[10px] font-bold uppercase text-slate-500 mb-1">Webhook URL</label>
              <input
                type="url"
                required
                value={teamsUrl}
                onChange={(e) => setTeamsUrl(e.target.value)}
                placeholder="https://outlook.office.com/webhook/..."
                className="w-full px-3 py-2 border border-slate-200 rounded-xl bg-slate-50 focus:bg-white text-xs font-mono"
              />
            </div>

            <div className="grid grid-cols-2 gap-2">
              <div>
                <label className="block text-[10px] font-bold uppercase text-slate-500 mb-1">Team / Channel Name</label>
                <input
                  type="text"
                  value={teamsChannel}
                  onChange={(e) => setTeamsChannel(e.target.value)}
                  placeholder="Sales Executive Team"
                  className="w-full px-3 py-1.5 border border-slate-200 rounded-xl bg-slate-50 focus:bg-white text-xs"
                />
              </div>

              <div>
                <label className="block text-[10px] font-bold uppercase text-slate-500 mb-1">Daily Schedule</label>
                <input
                  type="time"
                  value={teamsTime}
                  onChange={(e) => setTeamsTime(e.target.value)}
                  className="w-full px-3 py-1.5 border border-slate-200 rounded-xl bg-slate-50 focus:bg-white text-xs"
                />
              </div>
            </div>

            <div>
              <label className="block text-[10px] font-bold uppercase text-slate-500 mb-1">
                Top N High-Priority Follow-ups: <strong className="text-indigo-600">{teamsTopN}</strong>
              </label>
              <input
                type="range"
                min="1"
                max="15"
                value={teamsTopN}
                onChange={(e) => setTeamsTopN(Number(e.target.value))}
                className="w-full"
              />
            </div>
          </div>

          <div className="flex items-center justify-between pt-2 border-t border-slate-100">
            <button
              type="button"
              onClick={() => handleTriggerTest('teams')}
              className="px-3 py-1.5 bg-slate-100 hover:bg-slate-200 text-slate-700 rounded-xl text-xs font-bold transition-colors cursor-pointer"
            >
              Test Digest
            </button>

            <button
              type="submit"
              className="px-4 py-1.5 bg-indigo-600 hover:bg-indigo-700 text-white rounded-xl text-xs font-bold shadow-xs transition-colors cursor-pointer"
            >
              Save Teams Config
            </button>
          </div>
        </form>
      </div>
    </div>
  );
};
