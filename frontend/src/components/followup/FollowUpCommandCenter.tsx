import React, { useState, useEffect, useMemo } from 'react';
import {
  Flame,
  AlertTriangle,
  Clock,
  CheckCircle2,
  Mail,
  Search,
  RefreshCw,
  ChevronDown,
  ChevronUp,
  Shield,
  XCircle,
  Eye,
  Send,
  Zap,
  Check,
  Building2,
  ArrowUpDown,
  Calendar
} from 'lucide-react';
import {
  FollowUpQueueResponse,
  FollowUpQueueItem,
  Prospect,
  PipelineStage,
} from '../../types/crm';
import { followUpService } from '../../services/followUp';
import { prospectService } from '../../services/prospects';
import { SnoozeFollowUpModal } from '../modals/SnoozeFollowUpModal';
import { AISourceIndicator } from '../ai/ExplainableBadge';

interface FollowUpCommandCenterProps {
  onOpenProspectDrawer: (prospectId: number) => void;
  onOpenEmailModal?: (prospect: Prospect, prefilledSubject?: string, prefilledBody?: string) => void;
}

export const FollowUpCommandCenter: React.FC<FollowUpCommandCenterProps> = ({
  onOpenProspectDrawer,
  onOpenEmailModal,
}) => {
  const [loading, setLoading] = useState(true);
  const [queueData, setQueueData] = useState<FollowUpQueueResponse | null>(null);
  const [searchQuery, setSearchQuery] = useState('');
  const [activeFilter, setActiveFilter] = useState<'all' | 'critical' | 'high' | 'overdue' | 'due_today' | 'snoozed'>('all');
  const [sortBy, setSortBy] = useState<'urgency' | 'deal_value' | 'lead_score'>('urgency');
  const [expandedEvidenceId, setExpandedEvidenceId] = useState<number | null>(null);
  const [completingId, setCompletingId] = useState<number | null>(null);
  const [dismissingId, setDismissingId] = useState<number | null>(null);
  const [actionFeedback, setActionFeedback] = useState<string | null>(null);

  // Snooze Modal State
  const [snoozeModalOpen, setSnoozeModalOpen] = useState(false);
  const [selectedItemForSnooze, setSelectedItemForSnooze] = useState<FollowUpQueueItem | null>(null);

  const fetchQueue = async () => {
    setLoading(true);
    try {
      const data = await followUpService.getFollowUpQueue(60);
      setQueueData(data);
    } catch (err) {
      console.error('[FollowUpCommandCenter failed to load queue]:', err);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    fetchQueue();
  }, []);

  const handleCompleteRecommendation = async (item: FollowUpQueueItem) => {
    if (!item.recommendation_id) return;
    setCompletingId(item.recommendation_id);
    try {
      await followUpService.completeRecommendation(item.recommendation_id);
      setActionFeedback(`Completed follow-up for ${item.company}! Commitments fulfilled.`);
      setQueueData((prev) =>
        prev
          ? {
              ...prev,
              items: prev.items.filter((i) => i.recommendation_id !== item.recommendation_id),
              total: Math.max(0, prev.total - 1),
              critical_count: item.priority === 'critical' ? Math.max(0, prev.critical_count - 1) : prev.critical_count,
              high_count: item.priority === 'high' ? Math.max(0, prev.high_count - 1) : prev.high_count,
            }
          : null
      );
      setTimeout(() => setActionFeedback(null), 4000);
    } catch (err) {
      console.error('[Failed to complete recommendation]:', err);
    } finally {
      setCompletingId(null);
    }
  };

  const handleDismissRecommendation = async (item: FollowUpQueueItem) => {
    if (!item.recommendation_id) return;
    setDismissingId(item.recommendation_id);
    try {
      await followUpService.dismissRecommendation(item.recommendation_id);
      setActionFeedback(`Dismissed follow-up recommendation for ${item.company}.`);
      setQueueData((prev) =>
        prev
          ? {
              ...prev,
              items: prev.items.filter((i) => i.recommendation_id !== item.recommendation_id),
              total: Math.max(0, prev.total - 1),
            }
          : null
      );
      setTimeout(() => setActionFeedback(null), 4000);
    } catch (err) {
      console.error('[Failed to dismiss recommendation]:', err);
    } finally {
      setDismissingId(null);
    }
  };

  const handleOpenSnooze = (item: FollowUpQueueItem) => {
    setSelectedItemForSnooze(item);
    setSnoozeModalOpen(true);
  };

  const handleSnoozeSuccess = (snoozedUntilStr: string) => {
    if (selectedItemForSnooze) {
      setActionFeedback(`Snoozed follow-up for ${selectedItemForSnooze.company} until ${snoozedUntilStr}.`);
      setQueueData((prev) =>
        prev
          ? {
              ...prev,
              items: prev.items.filter((i) => i.recommendation_id !== selectedItemForSnooze.recommendation_id),
              total: Math.max(0, prev.total - 1),
              snoozed_count: (prev.snoozed_count || 0) + 1,
            }
          : null
      );
      setTimeout(() => setActionFeedback(null), 4000);
    }
    setSelectedItemForSnooze(null);
  };

  const handleReviewAndSendEmail = async (item: FollowUpQueueItem) => {
    if (onOpenEmailModal) {
      let targetProspect: Prospect;
      try {
        targetProspect = await prospectService.getProspectById(item.prospect_id);
      } catch {
        targetProspect = {
          id: item.prospect_id,
          organization_id: 1,
          first_name: item.prospect_name.split(' ')[0] || '',
          last_name: item.prospect_name.split(' ').slice(1).join(' ') || '',
          email: `${item.prospect_name.toLowerCase().replace(/\s+/g, '.')}@${item.company.toLowerCase().replace(/[^a-z0-9]/g, '')}.com`,
          company: item.company,
          stage: item.stage as PipelineStage,
          score: item.lead_score,
          priority: (item.priority as any) || 'high',
          deal_value: item.deal_value,
          created_at: new Date().toISOString(),
          updated_at: new Date().toISOString(),
        };
      }
      onOpenEmailModal(targetProspect, item.draft_subject, item.draft_body);
    } else {
      onOpenProspectDrawer(item.prospect_id);
    }
  };

  const filteredItems = useMemo(() => {
    if (!queueData?.items) return [];

    let list = queueData.items.filter((item) => {
      if (searchQuery.trim()) {
        const q = searchQuery.toLowerCase();
        const matchesName = item.prospect_name?.toLowerCase().includes(q);
        const matchesCompany = item.company?.toLowerCase().includes(q);
        const matchesAction = item.next_best_action?.toLowerCase().includes(q);
        if (!matchesName && !matchesCompany && !matchesAction) return false;
      }

      if (activeFilter === 'critical') return item.priority === 'critical';
      if (activeFilter === 'high') return item.priority === 'high';
      if (activeFilter === 'overdue') {
        return item.detected_commitments?.some((c) => c.status === 'overdue' || c.is_overdue);
      }
      if (activeFilter === 'due_today') {
        return item.detected_commitments?.some((c) => c.status === 'due_soon');
      }
      return true;
    });

    list.sort((a, b) => {
      if (sortBy === 'urgency') return b.follow_up_urgency_score - a.follow_up_urgency_score;
      if (sortBy === 'deal_value') return (b.deal_value || 0) - (a.deal_value || 0);
      if (sortBy === 'lead_score') return (b.lead_score || 0) - (a.lead_score || 0);
      return 0;
    });

    return list;
  }, [queueData, searchQuery, activeFilter, sortBy]);

  const topPriorityItem = filteredItems.length > 0 ? filteredItems[0] : null;

  return (
    <div className="min-h-full bg-slate-900 text-slate-100 p-4 sm:p-6 lg:p-8 max-w-7xl mx-auto w-full space-y-6">
      <div className="flex flex-col md:flex-row md:items-center justify-between gap-4 pb-4 border-b border-slate-800">
        <div>
          <div className="flex items-center gap-2.5">
            <div className="w-9 h-9 rounded-xl bg-indigo-500/20 border border-indigo-500/30 flex items-center justify-center text-indigo-400 shadow-inner">
              <Zap className="w-5 h-5" />
            </div>
            <div>
              <h1 className="text-xl md:text-2xl font-headline font-bold text-white tracking-tight flex items-center gap-2">
                Follow-Up Command Center
                <span className="px-2 py-0.5 rounded-full text-[10px] font-extrabold uppercase tracking-wider bg-emerald-500/20 text-emerald-300 border border-emerald-500/30">
                  Live Agent
                </span>
              </h1>
              <p className="text-xs text-slate-400 mt-0.5">
                Continuously prioritized revenue follow-ups, overdue promise resolution &amp; automated action dispatch.
              </p>
            </div>
          </div>
        </div>

        <div className="flex items-center gap-2.5 self-start md:self-auto">
          <button
            type="button"
            onClick={fetchQueue}
            disabled={loading}
            className="inline-flex items-center gap-1.5 px-3.5 py-2 bg-slate-800 hover:bg-slate-700 text-slate-200 border border-slate-700 rounded-xl text-xs font-semibold shadow-xs transition-all cursor-pointer disabled:opacity-50"
          >
            <RefreshCw className={`w-3.5 h-3.5 ${loading ? 'animate-spin text-indigo-400' : ''}`} />
            <span>Refresh Queue</span>
          </button>
        </div>
      </div>

      {actionFeedback && (
        <div className="p-3 bg-emerald-950/80 border border-emerald-600/40 text-emerald-200 rounded-xl text-xs font-medium flex items-center justify-between shadow-lg animate-in fade-in slide-in-from-top-2">
          <div className="flex items-center gap-2">
            <CheckCircle2 className="w-4 h-4 text-emerald-400 shrink-0" />
            <span>{actionFeedback}</span>
          </div>
          <button
            onClick={() => setActionFeedback(null)}
            className="text-emerald-400 hover:text-emerald-200 text-xs font-bold"
          >
            ✕
          </button>
        </div>
      )}

      <div className="grid grid-cols-2 sm:grid-cols-3 lg:grid-cols-5 gap-3">
        <button
          type="button"
          onClick={() => setActiveFilter(activeFilter === 'critical' ? 'all' : 'critical')}
          className={`p-3.5 rounded-2xl border text-left transition-all cursor-pointer ${
            activeFilter === 'critical'
              ? 'bg-rose-950/40 border-rose-500/60 ring-2 ring-rose-500/40'
              : 'bg-slate-800/60 border-slate-800 hover:bg-slate-800 hover:border-slate-700'
          }`}
        >
          <div className="flex items-center justify-between text-rose-400">
            <span className="text-[11px] font-bold uppercase tracking-wider">Critical Action</span>
            <Flame className="w-4 h-4" />
          </div>
          <div className="mt-2 flex items-baseline gap-2">
            <span className="text-2xl font-bold text-white">
              {queueData?.critical_count ?? 0}
            </span>
            <span className="text-[10px] text-slate-400">overdue/high-risk</span>
          </div>
        </button>

        <button
          type="button"
          onClick={() => setActiveFilter(activeFilter === 'high' ? 'all' : 'high')}
          className={`p-3.5 rounded-2xl border text-left transition-all cursor-pointer ${
            activeFilter === 'high'
              ? 'bg-amber-950/40 border-amber-500/60 ring-2 ring-amber-500/40'
              : 'bg-slate-800/60 border-slate-800 hover:bg-slate-800 hover:border-slate-700'
          }`}
        >
          <div className="flex items-center justify-between text-amber-400">
            <span className="text-[11px] font-bold uppercase tracking-wider">High Urgency</span>
            <AlertTriangle className="w-4 h-4" />
          </div>
          <div className="mt-2 flex items-baseline gap-2">
            <span className="text-2xl font-bold text-white">
              {queueData?.high_count ?? 0}
            </span>
            <span className="text-[10px] text-slate-400">score 60–79</span>
          </div>
        </button>

        <button
          type="button"
          onClick={() => setActiveFilter(activeFilter === 'overdue' ? 'all' : 'overdue')}
          className={`p-3.5 rounded-2xl border text-left transition-all cursor-pointer ${
            activeFilter === 'overdue'
              ? 'bg-red-950/40 border-red-500/60 ring-2 ring-red-500/40'
              : 'bg-slate-800/60 border-slate-800 hover:bg-slate-800 hover:border-slate-700'
          }`}
        >
          <div className="flex items-center justify-between text-red-400">
            <span className="text-[11px] font-bold uppercase tracking-wider">Overdue Promises</span>
            <Clock className="w-4 h-4" />
          </div>
          <div className="mt-2 flex items-baseline gap-2">
            <span className="text-2xl font-bold text-white">
              {queueData?.overdue_commitments_count ?? 0}
            </span>
            <span className="text-[10px] text-slate-400">promises passed</span>
          </div>
        </button>

        <button
          type="button"
          onClick={() => setActiveFilter(activeFilter === 'due_today' ? 'all' : 'due_today')}
          className={`p-3.5 rounded-2xl border text-left transition-all cursor-pointer ${
            activeFilter === 'due_today'
              ? 'bg-indigo-950/40 border-indigo-500/60 ring-2 ring-indigo-500/40'
              : 'bg-slate-800/60 border-slate-800 hover:bg-slate-800 hover:border-slate-700'
          }`}
        >
          <div className="flex items-center justify-between text-indigo-400">
            <span className="text-[11px] font-bold uppercase tracking-wider">Due Today</span>
            <Calendar className="w-4 h-4" />
          </div>
          <div className="mt-2 flex items-baseline gap-2">
            <span className="text-2xl font-bold text-white">
              {queueData?.due_today_count ?? 0}
            </span>
            <span className="text-[10px] text-slate-400">scheduled today</span>
          </div>
        </button>

        <div className="p-3.5 rounded-2xl border bg-slate-800/40 border-slate-800 text-left">
          <div className="flex items-center justify-between text-slate-400">
            <span className="text-[11px] font-bold uppercase tracking-wider">Snoozed</span>
            <Clock className="w-4 h-4" />
          </div>
          <div className="mt-2 flex items-baseline gap-2">
            <span className="text-2xl font-bold text-slate-300">
              {queueData?.snoozed_count ?? 0}
            </span>
            <span className="text-[10px] text-slate-500">paused until date</span>
          </div>
        </div>
      </div>

      {topPriorityItem && activeFilter === 'all' && !searchQuery && (
        <div className="bg-gradient-to-r from-indigo-950/90 via-slate-900 to-indigo-950/60 border-2 border-indigo-500/50 rounded-2xl p-5 shadow-2xl relative overflow-hidden">
          <div className="absolute top-0 right-0 p-8 opacity-10 pointer-events-none">
            <Flame className="w-36 h-36 text-indigo-400" />
          </div>

          <div className="relative z-10 space-y-3">
            <div className="flex items-center justify-between flex-wrap gap-2">
              <div className="flex items-center gap-2">
                <span className="px-2.5 py-1 rounded-md text-[10px] font-extrabold uppercase tracking-wider bg-rose-500/20 text-rose-300 border border-rose-500/30 flex items-center gap-1">
                  <Flame className="w-3.5 h-3.5 text-rose-400" />
                  Top Recommendation — Do This Now
                </span>
                <span className="text-xs text-slate-400">
                  Urgency Score:{' '}
                  <strong className="text-white text-sm">{topPriorityItem.follow_up_urgency_score}/100</strong>
                </span>
              </div>

              <AISourceIndicator
                mode={topPriorityItem.analysis_mode}
                model={topPriorityItem.model}
              />
            </div>

            <div className="grid grid-cols-1 lg:grid-cols-3 gap-4 pt-1">
              <div className="lg:col-span-2 space-y-2">
                <div className="flex items-center gap-2">
                  <h3 className="text-base md:text-lg font-bold text-white">
                    {topPriorityItem.next_best_action}
                  </h3>
                </div>

                <p className="text-xs text-slate-300 leading-relaxed bg-slate-800/60 p-3 rounded-xl border border-slate-700/60">
                  <strong className="text-indigo-300 block mb-0.5 uppercase text-[10px] tracking-wider">
                    Why Now?
                  </strong>
                  {topPriorityItem.why_now}
                </p>

                <div className="flex items-center gap-3 text-xs text-slate-400 flex-wrap">
                  <span className="flex items-center gap-1 text-slate-300">
                    <Building2 className="w-3.5 h-3.5 text-indigo-400" />
                    <strong>{topPriorityItem.company}</strong> ({topPriorityItem.prospect_name})
                  </span>
                  <span>•</span>
                  <span>
                    Deal Value: <strong className="text-emerald-400">${(topPriorityItem.deal_value || 0).toLocaleString()}</strong>
                  </span>
                  <span>•</span>
                  <span className="capitalize">Stage: {topPriorityItem.stage.replace('_', ' ')}</span>
                  <span>•</span>
                  <span className="text-indigo-400 font-semibold">Channel: {topPriorityItem.channel} ({topPriorityItem.suggested_timing})</span>
                </div>
              </div>

              <div className="flex flex-col justify-between gap-2.5 bg-slate-800/80 p-4 rounded-xl border border-slate-700">
                <div>
                  <span className="text-[10px] uppercase font-bold text-slate-400 tracking-wider block mb-1">
                    Pre-Engineered Draft
                  </span>
                  <p className="text-xs text-slate-200 font-semibold line-clamp-1">
                    "{topPriorityItem.draft_subject}"
                  </p>
                  <p className="text-[11px] text-slate-400 line-clamp-2 mt-1 italic">
                    "{topPriorityItem.draft_body}"
                  </p>
                </div>

                <div className="flex items-center gap-2 pt-2 border-t border-slate-700">
                  <button
                    type="button"
                    onClick={() => handleReviewAndSendEmail(topPriorityItem)}
                    className="flex-1 px-3 py-2 bg-indigo-600 hover:bg-indigo-500 text-white rounded-xl text-xs font-bold shadow-xs transition-all flex items-center justify-center gap-1.5 cursor-pointer"
                  >
                    <Send className="w-3.5 h-3.5" />
                    <span>Review &amp; Send</span>
                  </button>

                  <button
                    type="button"
                    onClick={() => handleCompleteRecommendation(topPriorityItem)}
                    disabled={completingId === topPriorityItem.recommendation_id}
                    className="px-3 py-2 bg-emerald-700 hover:bg-emerald-600 text-white rounded-xl text-xs font-bold shadow-xs transition-all flex items-center gap-1 cursor-pointer disabled:opacity-50"
                  >
                    <Check className="w-3.5 h-3.5" />
                    <span>Done</span>
                  </button>

                  <button
                    type="button"
                    onClick={() => handleOpenSnooze(topPriorityItem)}
                    className="p-2 bg-slate-700 hover:bg-slate-600 text-slate-200 rounded-xl text-xs font-bold transition-all cursor-pointer"
                    title="Snooze recommendation"
                  >
                    <Clock className="w-4 h-4 text-amber-400" />
                  </button>
                </div>
              </div>
            </div>
          </div>
        </div>
      )}

      <div className="flex flex-col sm:flex-row items-center justify-between gap-3 bg-slate-800/40 p-3 rounded-2xl border border-slate-800">
        <div className="flex items-center gap-2 w-full sm:w-auto flex-1 max-w-md">
          <div className="relative w-full">
            <Search className="w-4 h-4 text-slate-400 absolute left-3 top-1/2 -translate-y-1/2" />
            <input
              type="text"
              value={searchQuery}
              onChange={(e) => setSearchQuery(e.target.value)}
              placeholder="Filter by prospect, company, action..."
              className="w-full pl-9 pr-3 py-1.5 bg-slate-900 border border-slate-700 rounded-xl text-xs text-white placeholder:text-slate-500 focus:outline-none focus:ring-2 focus:ring-indigo-500"
            />
          </div>
        </div>

        <div className="flex items-center gap-2 w-full sm:w-auto justify-end flex-wrap">
          <div className="flex items-center gap-1 bg-slate-900/80 p-1 rounded-xl border border-slate-700/80 text-xs">
            {(['all', 'critical', 'high', 'overdue', 'due_today'] as const).map((filterId) => (
              <button
                key={filterId}
                type="button"
                onClick={() => setActiveFilter(filterId)}
                className={`px-2.5 py-1 rounded-lg font-semibold capitalize transition-all cursor-pointer ${
                  activeFilter === filterId
                    ? 'bg-indigo-600 text-white shadow-xs'
                    : 'text-slate-400 hover:text-slate-200'
                }`}
              >
                {filterId.replace('_', ' ')}
              </button>
            ))}
          </div>

          <div className="flex items-center gap-1.5 bg-slate-900/80 px-2.5 py-1 rounded-xl border border-slate-700/80 text-xs">
            <ArrowUpDown className="w-3.5 h-3.5 text-slate-400" />
            <select
              value={sortBy}
              onChange={(e) => setSortBy(e.target.value as any)}
              className="bg-transparent text-xs text-slate-200 font-semibold focus:outline-none cursor-pointer"
            >
              <option value="urgency" className="bg-slate-900 text-white">Sort: Urgency Score</option>
              <option value="deal_value" className="bg-slate-900 text-white">Sort: Deal Value</option>
              <option value="lead_score" className="bg-slate-900 text-white">Sort: Lead Score</option>
            </select>
          </div>
        </div>
      </div>

      <div className="space-y-3">
        {loading ? (
          <div className="p-12 text-center text-slate-400 bg-slate-800/30 rounded-2xl border border-slate-800 space-y-3">
            <RefreshCw className="w-6 h-6 animate-spin mx-auto text-indigo-400" />
            <p className="text-sm">Calculating urgency scores &amp; detecting commitments across active deals...</p>
          </div>
        ) : filteredItems.length === 0 ? (
          <div className="p-12 text-center text-slate-400 bg-slate-800/20 rounded-2xl border border-slate-800 space-y-2">
            <CheckCircle2 className="w-8 h-8 text-emerald-400 mx-auto" />
            <h4 className="text-base font-bold text-white">All Follow-Ups Clean</h4>
            <p className="text-xs text-slate-400 max-w-md mx-auto">
              No outstanding follow-ups match your current filter. Check back after your next client interaction or email sync.
            </p>
          </div>
        ) : (
          filteredItems.map((item) => {
            const isCritical = item.priority === 'critical' || item.follow_up_urgency_score >= 80;
            const isHigh = item.priority === 'high' || (item.follow_up_urgency_score >= 60 && !isCritical);
            const isEvidenceExpanded = expandedEvidenceId === item.prospect_id;
            const hasOverdue = item.detected_commitments?.some((c) => c.status === 'overdue' || c.is_overdue);

            return (
              <div
                key={item.recommendation_id || item.prospect_id}
                className={`p-4 rounded-2xl border transition-all ${
                  isCritical
                    ? 'bg-slate-800/80 border-rose-500/40 hover:border-rose-500/70 shadow-xs'
                    : isHigh
                    ? 'bg-slate-800/70 border-amber-500/30 hover:border-amber-500/60'
                    : 'bg-slate-800/50 border-slate-700/60 hover:border-slate-600'
                }`}
              >
                <div className="flex flex-col lg:flex-row lg:items-center justify-between gap-3">
                  <div className="flex items-start gap-3.5 flex-1 min-w-0">
                    <div
                      className={`w-12 h-12 rounded-xl flex flex-col items-center justify-center shrink-0 border ${
                        isCritical
                          ? 'bg-rose-950/60 border-rose-500/50 text-rose-300'
                          : isHigh
                          ? 'bg-amber-950/60 border-amber-500/50 text-amber-300'
                          : 'bg-indigo-950/60 border-indigo-500/50 text-indigo-300'
                      }`}
                    >
                      <span className="text-base font-extrabold leading-none">{item.follow_up_urgency_score}</span>
                      <span className="text-[9px] uppercase font-bold tracking-tighter mt-0.5">urgency</span>
                    </div>

                    <div className="space-y-1 flex-1 min-w-0">
                      <div className="flex items-center gap-2 flex-wrap text-xs">
                        <button
                          type="button"
                          onClick={() => onOpenProspectDrawer(item.prospect_id)}
                          className="font-bold text-white hover:text-indigo-400 hover:underline flex items-center gap-1.5 cursor-pointer text-sm"
                        >
                          <Building2 className="w-3.5 h-3.5 text-indigo-400" />
                          <span>{item.company}</span>
                        </button>
                        <span className="text-slate-400">•</span>
                        <span className="text-slate-300">{item.prospect_name}</span>
                        <span className="text-slate-400">•</span>
                        <span className="text-emerald-400 font-bold">
                          ${(item.deal_value || 0).toLocaleString()}
                        </span>
                        <span
                          className={`text-[9px] font-bold px-2 py-0.5 rounded-full uppercase ${
                            isCritical
                              ? 'bg-rose-500/20 text-rose-300 border border-rose-500/40'
                              : isHigh
                              ? 'bg-amber-500/20 text-amber-300 border border-amber-500/40'
                              : 'bg-indigo-500/20 text-indigo-300 border border-indigo-500/40'
                          }`}
                        >
                          {item.priority}
                        </span>
                        {hasOverdue && (
                          <span className="text-[9px] font-bold px-1.5 py-0.5 rounded bg-red-600/30 text-red-300 border border-red-500/40 animate-pulse">
                            Overdue Commitment
                          </span>
                        )}
                      </div>

                      <div className="text-sm font-bold text-slate-100 flex items-center gap-2">
                        <span>{item.next_best_action}</span>
                      </div>

                      <p className="text-xs text-slate-300 leading-relaxed line-clamp-2">
                        <strong className="text-indigo-300 uppercase text-[10px] tracking-wider mr-1">
                          Why Now:
                        </strong>
                        {item.why_now}
                      </p>

                      <div className="flex items-center gap-2 pt-1 flex-wrap text-[11px] text-slate-400">
                        <span className="flex items-center gap-1">
                          <Clock className="w-3 h-3 text-indigo-400" />
                          Suggested: <strong className="text-slate-200">{item.suggested_timing} ({item.channel})</strong>
                        </span>
                        {item.detected_commitments && item.detected_commitments.length > 0 && (
                          <>
                            <span>•</span>
                            <span className="text-indigo-300 font-medium">
                              {item.detected_commitments.length} Commitment(s) Tracked
                            </span>
                          </>
                        )}
                        {item.evidence && item.evidence.length > 0 && (
                          <button
                            type="button"
                            onClick={() => setExpandedEvidenceId(isEvidenceExpanded ? null : item.prospect_id)}
                            className="text-indigo-400 hover:text-indigo-300 hover:underline flex items-center gap-1 font-semibold cursor-pointer ml-1"
                          >
                            <Shield className="w-3 h-3" />
                            <span>{item.evidence.length} Evidence Signals</span>
                            {isEvidenceExpanded ? <ChevronUp className="w-3 h-3" /> : <ChevronDown className="w-3 h-3" />}
                          </button>
                        )}
                      </div>
                    </div>
                  </div>

                  <div className="flex items-center gap-2 self-end lg:self-center shrink-0 pt-2 lg:pt-0 border-t lg:border-t-0 border-slate-700 w-full lg:w-auto justify-end">
                    <button
                      type="button"
                      onClick={() => onOpenProspectDrawer(item.prospect_id)}
                      className="px-2.5 py-1.5 bg-slate-700 hover:bg-slate-600 text-slate-200 rounded-xl text-xs font-semibold shadow-2xs transition-all flex items-center gap-1 cursor-pointer"
                      title="Open prospect details and full activity timeline"
                    >
                      <Eye className="w-3.5 h-3.5 text-slate-300" />
                      <span>Review</span>
                    </button>

                    <button
                      type="button"
                      onClick={() => handleReviewAndSendEmail(item)}
                      className="px-3 py-1.5 bg-indigo-600 hover:bg-indigo-500 text-white rounded-xl text-xs font-bold shadow-xs transition-all flex items-center gap-1 cursor-pointer"
                    >
                      <Send className="w-3.5 h-3.5" />
                      <span>Send Draft</span>
                    </button>

                    <button
                      type="button"
                      onClick={() => handleCompleteRecommendation(item)}
                      disabled={completingId === item.recommendation_id}
                      className="px-2.5 py-1.5 bg-emerald-800 hover:bg-emerald-700 text-white rounded-xl text-xs font-bold shadow-xs transition-all flex items-center gap-1 cursor-pointer disabled:opacity-50"
                      title="Mark follow-up complete & fulfill referenced commitments"
                    >
                      <Check className="w-3.5 h-3.5" />
                      <span>{completingId === item.recommendation_id ? 'Done...' : 'Done'}</span>
                    </button>

                    <button
                      type="button"
                      onClick={() => handleOpenSnooze(item)}
                      className="p-1.5 bg-slate-700 hover:bg-slate-600 text-amber-400 rounded-xl text-xs font-bold transition-all cursor-pointer"
                      title="Snooze until tomorrow / custom date"
                    >
                      <Clock className="w-4 h-4" />
                    </button>

                    <button
                      type="button"
                      onClick={() => handleDismissRecommendation(item)}
                      disabled={dismissingId === item.recommendation_id}
                      className="p-1.5 bg-slate-700/60 hover:bg-rose-950/80 text-slate-400 hover:text-rose-300 rounded-xl text-xs font-bold transition-all cursor-pointer"
                      title="Dismiss recommendation from queue"
                    >
                      <XCircle className="w-4 h-4" />
                    </button>
                  </div>
                </div>

                {isEvidenceExpanded && (
                  <div className="mt-3 pt-3 border-t border-slate-700/80 space-y-2 text-xs bg-slate-900/60 p-3 rounded-xl animate-in fade-in duration-150">
                    <span className="font-bold text-slate-300 block text-[11px] uppercase tracking-wider">
                      Grounded Citations &amp; Detected Promises
                    </span>

                    {item.detected_commitments && item.detected_commitments.length > 0 && (
                      <div className="space-y-1.5">
                        {item.detected_commitments.map((c) => (
                          <div
                            key={c.id}
                            className="p-2 bg-slate-800/80 rounded-lg border border-slate-700 flex items-center justify-between text-slate-300"
                          >
                            <div>
                              <span className="font-bold text-white">{c.action}</span>
                              <span className="text-[10px] text-slate-400 ml-2">
                                Owner: {c.owner} | Source: {c.source_type}
                              </span>
                              {c.evidence && <p className="text-[10px] text-slate-400 italic">"{c.evidence}"</p>}
                            </div>
                            <span
                              className={`text-[9px] px-2 py-0.5 rounded font-bold uppercase ${
                                c.status === 'overdue'
                                  ? 'bg-rose-900/80 text-rose-200 border border-rose-700'
                                  : 'bg-indigo-900/60 text-indigo-200'
                              }`}
                            >
                              {c.status}
                            </span>
                          </div>
                        ))}
                      </div>
                    )}

                    {item.evidence && item.evidence.length > 0 && (
                      <div className="space-y-1">
                        {item.evidence.map((ev, idx) => (
                          <div
                            key={idx}
                            className="p-2 bg-slate-800/50 rounded-lg border border-slate-700/60 text-[11px] text-slate-300"
                          >
                            <div className="flex items-center justify-between text-[10px] text-slate-400 mb-0.5">
                              <span className="font-bold text-indigo-400 uppercase">{ev.source_type}</span>
                              <span>{ev.timestamp}</span>
                            </div>
                            <p className="italic font-medium text-slate-200">"{ev.snippet}"</p>
                            <span className="text-[10px] text-indigo-300 block mt-0.5">Signal: {ev.detected_signal}</span>
                          </div>
                        ))}
                      </div>
                    )}
                  </div>
                )}
              </div>
            );
          })
        )}
      </div>

      {selectedItemForSnooze && (
        <SnoozeFollowUpModal
          isOpen={snoozeModalOpen}
          prospect={{
            id: selectedItemForSnooze.prospect_id,
            organization_id: 1,
            first_name: selectedItemForSnooze.prospect_name.split(' ')[0] || '',
            last_name: selectedItemForSnooze.prospect_name.split(' ').slice(1).join(' ') || '',
            email: '',
            company: selectedItemForSnooze.company,
            stage: selectedItemForSnooze.stage as PipelineStage,
            score: selectedItemForSnooze.lead_score,
            priority: (selectedItemForSnooze.priority as any) || 'high',
            deal_value: selectedItemForSnooze.deal_value,
            created_at: new Date().toISOString(),
            updated_at: new Date().toISOString(),
          }}
          recommendation={selectedItemForSnooze}
          onClose={() => {
            setSnoozeModalOpen(false);
            setSelectedItemForSnooze(null);
          }}
          onSnoozed={handleSnoozeSuccess}
        />
      )}
    </div>
  );
};
