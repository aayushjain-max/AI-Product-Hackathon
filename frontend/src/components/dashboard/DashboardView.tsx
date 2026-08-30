import React, { useState, useEffect } from 'react';
import { Prospect, CalendarEvent, PipelineMetrics, Activity, Reminder, IntelligenceFeedItem, FollowUpQueueItem, User } from '../../types/crm';
import { prospectService } from '../../services/prospects';
import { calendarService } from '../../services/calendar';
import { emailService } from '../../services/email';
import { activityService } from '../../services/activities';
import { aiService } from '../../services/ai';
import { followUpService } from '../../services/followUp';
import { authService } from '../../services/auth';
import { syncEngine } from '../../services/sync';
import { ExplainableBadge } from '../ai/ExplainableBadge';
import { ensureAbsoluteUrl } from '../../lib/utils';
import { Sparkles, TrendingUp, AlertTriangle, CheckCircle, Clock, Calendar, ArrowRight, ShieldCheck, PhoneCall, Mail, Plus, RefreshCw, ExternalLink, Video } from 'lucide-react';


interface DashboardViewProps {
  currentUser?: User | null;
  onOpenProspect?: (prospect: Prospect) => void;
  onOpenCreateModal?: () => void;
  onOpenAILab?: () => void;
  onOpenEmailModal?: (prospect?: Prospect) => void;
  onOpenCalendarModal?: () => void;
  onNavigateTab: (tab: 'dashboard' | 'manager' | 'followup' | 'prospects' | 'pipeline' | 'analytics' | 'settings') => void;
}

interface PriorityItem {
  id: number;
  initials: string;
  avatarBg: string;
  title: string;
  subtitle: string;
  priority: 'Critical' | 'High' | 'Medium' | 'Low';
  priorityBadge: string;
  completed: boolean;
  prospectId?: number;
  isReminder?: boolean;
  recommendationId?: number | null;
  urgencyScore?: number;
  whyNow?: string;
}

export const DashboardView: React.FC<DashboardViewProps> = ({
  currentUser,
  onNavigateTab,
  onOpenCreateModal,
  onOpenAILab,
  onOpenCalendarModal,
  onOpenProspect,
  onOpenEmailModal,
}) => {
  const [metrics, setMetrics] = useState<PipelineMetrics | null>(null);
  const [events, setEvents] = useState<CalendarEvent[]>([]);
  const [activities, setActivities] = useState<Activity[]>([]);
  const [priorities, setPriorities] = useState<PriorityItem[]>([]);
  const [topProspect, setTopProspect] = useState<Prospect | null>(null);
  const [topFollowUp, setTopFollowUp] = useState<FollowUpQueueItem | null>(null);
  const [followUpQueue, setFollowUpQueue] = useState<FollowUpQueueItem[]>([]);
  const [feedItems, setFeedItems] = useState<IntelligenceFeedItem[]>([]);
  const [feedLoading, setFeedLoading] = useState(false);
  const [newPriorityText, setNewPriorityText] = useState('');
  const [showAddPriority, setShowAddPriority] = useState(false);
  const [isAddingPriority, setIsAddingPriority] = useState(false);
  const [syncingIntegrations, setSyncingIntegrations] = useState(false);
  const [syncFeedback, setSyncFeedback] = useState<string | null>(null);

  const handleSyncAllIntegrations = async () => {
    setSyncingIntegrations(true);
    setSyncFeedback(null);
    try {
      await Promise.allSettled([
        emailService.syncEmails(),
        calendarService.syncCalendar(),
      ]);
      setSyncFeedback('Mail & Calendar sync complete');
      await fetchDashboardData();
      setTimeout(() => setSyncFeedback(null), 3000);
    } catch {
      setSyncFeedback('Sync completed with warnings');
      setTimeout(() => setSyncFeedback(null), 3000);
    } finally {
      setSyncingIntegrations(false);
    }
  };

  const isFetchingRef = React.useRef(false);

  const fetchDashboardData = async () => {
    if (isFetchingRef.current) return;
    isFetchingRef.current = true;
    try {
      const [mRes, eRes, aRes, rRes, pRes, fRes, fuRes] = await Promise.allSettled([
        prospectService.getPipelineMetrics(),
        calendarService.getUpcomingEvents(),
        activityService.getActivities({ limit: 10 }),
        activityService.getReminders(),
        prospectService.getProspects({ page_size: 20 }),
        aiService.getIntelligenceFeed(),
        followUpService.getFollowUpQueue(15),
      ]);

      if (mRes.status === 'fulfilled') {
        setMetrics(mRes.value);
      }
      if (eRes.status === 'fulfilled') {
        setEvents(eRes.value);
      }
      if (aRes.status === 'fulfilled') {
        setActivities(aRes.value);
      }
      if (fRes.status === 'fulfilled') {
        setFeedItems(fRes.value.items || []);
      }

      let prospectsList: Prospect[] = [];
      if (pRes.status === 'fulfilled' && pRes.value.items) {
        prospectsList = pRes.value.items;
      }

      let queueItems: FollowUpQueueItem[] = [];
      if (fuRes.status === 'fulfilled' && fuRes.value && fuRes.value.items) {
        queueItems = fuRes.value.items;
        setFollowUpQueue(queueItems);
        if (queueItems.length > 0) {
          setTopFollowUp(queueItems[0]);
          // Match prospect object
          const matched = prospectsList.find((p) => p.id === queueItems[0].prospect_id);
          if (matched) {
            setTopProspect(matched);
          } else {
            setTopProspect({
              id: queueItems[0].prospect_id,
              first_name: queueItems[0].prospect_name.split(' ')[0] || 'Lead',
              last_name: queueItems[0].prospect_name.split(' ').slice(1).join(' ') || '',
              company: queueItems[0].company,
              email: `${queueItems[0].company.toLowerCase().replace(/\s+/g, '')}@example.com`,
              deal_value: queueItems[0].deal_value,
              stage: queueItems[0].stage as any,
              score: queueItems[0].lead_score,
              priority: queueItems[0].priority,
              next_action_recommendation: queueItems[0].next_best_action,
              created_at: new Date().toISOString(),
              updated_at: new Date().toISOString(),
            });
          }
        }
      } else if (prospectsList.length > 0) {
        const sorted = [...prospectsList].sort((a, b) => b.score - a.score);
        setTopProspect(sorted[0]);
      }

      // Build priorities list from AI Follow-Up Queue + backend reminders
      const priorityItems: PriorityItem[] = [];

      // 1. Add AI Follow-Up Queue Items
      queueItems.forEach((fu, idx) => {
        const initials = fu.prospect_name
          ? fu.prospect_name.split(' ').map((n) => n[0]).join('').slice(0, 2).toUpperCase()
          : fu.company.slice(0, 2).toUpperCase();

        const isCrit = fu.priority === 'critical' || fu.follow_up_urgency_score >= 80;

        priorityItems.push({
          id: 10000 + fu.prospect_id,
          initials,
          avatarBg: isCrit ? 'bg-rose-100 text-rose-800 font-black' : 'bg-indigo-100 text-indigo-800 font-bold',
          title: fu.next_best_action,
          subtitle: `${fu.company} ($${fu.deal_value.toLocaleString()}) • ${fu.why_now || fu.reason}`,
          priority: isCrit ? 'Critical' : 'High',
          priorityBadge: isCrit
            ? `bg-rose-100 text-rose-800 border-rose-200`
            : `bg-indigo-100 text-indigo-800 border-indigo-200`,
          completed: false,
          prospectId: fu.prospect_id,
          recommendationId: fu.recommendation_id,
          urgencyScore: fu.follow_up_urgency_score,
          whyNow: fu.why_now,
        });
      });

      // 2. Add Reminders if not duplicated
      if (rRes.status === 'fulfilled' && Array.isArray(rRes.value)) {
        rRes.value.forEach((rem: Reminder) => {
          if (!priorityItems.some((p) => p.prospectId === rem.prospect_id && p.title === rem.title)) {
            const associatedProspect = prospectsList.find((p) => p.id === rem.prospect_id);
            priorityItems.push({
              id: rem.id,
              initials: associatedProspect ? `${associatedProspect.first_name[0]}${associatedProspect.last_name[0]}` : 'NX',
              avatarBg: rem.is_completed ? 'bg-slate-100 text-slate-700' : 'bg-amber-100 text-amber-800',
              title: rem.title,
              subtitle: associatedProspect
                ? `${associatedProspect.company} ($${associatedProspect.deal_value.toLocaleString()}) • Due Today`
                : rem.description || 'Priority follow-up task',
              priority: associatedProspect?.priority === 'critical' ? 'Critical' : 'High',
              priorityBadge: associatedProspect?.priority === 'critical'
                ? 'bg-rose-100 text-rose-800 border-rose-200'
                : 'bg-amber-100 text-amber-800 border-amber-200',
              completed: rem.is_completed,
              prospectId: rem.prospect_id || undefined,
              isReminder: true,
            });
          }
        });
      }

      setPriorities(priorityItems);
    } catch (err) {
      console.error('[DashboardView fetch error]:', err);
    } finally {
      isFetchingRef.current = false;
    }
  };

  useEffect(() => {
    fetchDashboardData();

    const unsubscribe = syncEngine.subscribe((event) => {
      if (
        event.type.startsWith('MUTATION_') ||
        event.type === 'DATA_MUTATED' ||
        event.type === 'POLL_TICK'
      ) {
        fetchDashboardData();
      }
    });

    return () => {
      unsubscribe();
    };
  }, []);

  const togglePriority = async (item: PriorityItem) => {
    const targetId = item.id;
    const nextCompleted = !item.completed;

    setPriorities((prev) =>
      prev.map((p) => (p.id === targetId ? { ...p, completed: nextCompleted } : p))
    );

    try {
      if (item.isReminder) {
        await activityService.toggleReminder(targetId, nextCompleted);
      } else {
        await activityService.createActivity({
          prospect_id: item.prospectId,
          type: 'task',
          title: nextCompleted ? `Completed: ${item.title}` : item.title,
          status: nextCompleted ? 'completed' : 'pending',
        });
      }
    } catch (err) {
      console.error('[Failed to update priority status]:', err);
      fetchDashboardData();
    }
  };

  const handleAddPriority = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!newPriorityText.trim()) return;

    try {
      setIsAddingPriority(true);
      await activityService.createActivity({
        prospect_id: topProspect?.id,
        type: 'task',
        title: newPriorityText.trim(),
        description: 'Manual Priority Task recorded from Dashboard',
        status: 'pending',
      });

      setNewPriorityText('');
      setShowAddPriority(false);
      await fetchDashboardData();
    } catch (err) {
      console.error('[Failed to add priority]:', err);
    } finally {
      setIsAddingPriority(false);
    }
  };

  const handleFeedItemClick = async (item: IntelligenceFeedItem) => {
    if (item.prospect_id && onOpenProspect) {
      try {
        const p = await prospectService.getProspectById(item.prospect_id);
        if (p) onOpenProspect(p);
      } catch {
        onNavigateTab('prospects');
      }
    } else {
      onNavigateTab('prospects');
    }
  };

  const overdueCount = activities.filter((a) => a.status === 'pending').length;
  const dueTodayCount = priorities.filter((p) => !p.completed).length;
  const upcomingCount = events.length;

  const getGreeting = () => {
    const hour = new Date().getHours();
    if (hour < 12) return 'Good morning';
    if (hour < 18) return 'Good afternoon';
    return 'Good evening';
  };
  const greeting = getGreeting();
  const currentDateFormatted = new Date().toLocaleDateString('en-US', {
    weekday: 'long',
    month: 'long',
    day: 'numeric',
    year: 'numeric',
  });
  const userName = currentUser?.full_name?.trim()
    ? currentUser.full_name.trim().split(' ')[0]
    : currentUser?.email
    ? currentUser.email.split('@')[0]
    : 'there';

  return (
    <div className="p-4 sm:p-6 lg:p-8 max-w-7xl mx-auto w-full animate-fadeIn">
      <div className="flex flex-col lg:flex-row gap-6 lg:gap-8 items-start">
        {/* Left / Center Main Canvas */}
        <div className="flex-1 min-w-0 w-full space-y-6">
          {/* Greeting & Date Header */}
          <div className="border-b border-outline-variant/60 pb-4 flex flex-col sm:flex-row sm:items-center justify-between gap-3">
            <div>
              <h2 className="text-2xl sm:text-3xl font-headline font-bold text-on-surface tracking-tight">
                {greeting}, {userName}
              </h2>
              <div className="flex items-center gap-2 mt-1 flex-wrap">
                <span className="text-xs text-on-surface-variant font-medium">
                  {currentDateFormatted}
                </span>
                <span className="inline-flex items-center gap-1.5 px-2.5 py-0.5 rounded-full text-[11px] font-bold bg-emerald-50 text-emerald-700 border border-emerald-200">
                  <span className="w-1.5 h-1.5 rounded-full bg-emerald-500 animate-pulse" />
                  AI Sales Intelligence Active
                </span>
              </div>
            </div>

            <div className="flex items-center gap-2 self-start sm:self-auto">
              <button
                type="button"
                onClick={onOpenCalendarModal}
                className="px-3.5 py-2 bg-surface hover:bg-surface-container-high border border-outline-variant text-on-surface text-xs font-bold rounded-xl shadow-2xs transition-all flex items-center gap-1.5 cursor-pointer active:scale-95"
              >
                <Calendar className="w-3.5 h-3.5 text-primary" />
                <span>Schedule Meeting</span>
              </button>
            </div>
          </div>


          {/* AI Urgent Top Opportunity Alert */}
          {topProspect && (
            <div className="bg-gradient-to-r from-indigo-900 via-slate-900 to-indigo-950 p-5 rounded-2xl text-white shadow-lg border border-indigo-800/40 flex flex-col sm:flex-row sm:items-center justify-between gap-4">
              <div className="flex items-start gap-3.5">
                <div className="p-2.5 rounded-xl bg-indigo-500/30 text-indigo-300 border border-indigo-400/30 shrink-0">
                  <Sparkles className="w-5 h-5 text-indigo-300" />
                </div>
                <div>
                  <div className="flex items-center gap-2 flex-wrap">
                    <span className="text-xs font-bold uppercase tracking-wider text-indigo-300">
                      High-Priority Opportunity Velocity
                    </span>
                    <span className="px-2 py-0.5 rounded-full text-[10px] font-extrabold bg-rose-500/20 text-rose-300 border border-rose-400/30 uppercase tracking-wider">
                      Lead Score: {topProspect.score}/100
                    </span>
                    <ExplainableBadge prospect={topProspect} type="score" />
                  </div>
                  <h3 className="text-base font-bold text-white mt-1">
                    {topProspect.company} — ${(topProspect.deal_value || 0).toLocaleString()} Enterprise Deal
                  </h3>
                  <p className="text-xs text-indigo-200/90 mt-0.5 leading-relaxed">
                    Contact: {topProspect.first_name} {topProspect.last_name} ({topProspect.title || 'Executive'}) • Recommended Action: {topProspect.next_action_recommendation || 'Send final master service agreement'}
                  </p>
                </div>
              </div>
              <button
                onClick={() => {
                  if (onOpenProspect) {
                    onOpenProspect(topProspect);
                  } else {
                    onNavigateTab('prospects');
                  }
                }}
                className="px-4 py-2.5 bg-indigo-500 hover:bg-indigo-400 text-white text-xs font-bold rounded-xl shadow-sm transition-all shrink-0 self-start sm:self-auto flex items-center gap-1.5 cursor-pointer active:scale-95"
              >
                <span>Take Action</span>
                <ArrowRight className="w-3.5 h-3.5" />
              </button>
            </div>
          )}

          {/* AI Sales Intelligence Live Event Feed */}
          <div className="space-y-3">
            <div className="flex items-center justify-between">
              <div className="flex items-center gap-2">
                <div className="p-1.5 rounded-lg bg-indigo-100 text-indigo-700">
                  <Sparkles className="w-4 h-4" />
                </div>
                <h3 className="text-base font-headline font-bold text-slate-900">
                  AI Sales Intelligence Feed
                </h3>
              </div>
              <span className="text-xs text-indigo-600 font-semibold bg-indigo-50 px-2.5 py-0.5 rounded-full border border-indigo-200">
                {feedItems.length} Live Signals
              </span>
            </div>

            <div className="grid grid-cols-1 md:grid-cols-2 gap-3.5">
              {feedItems.slice(0, 6).map((item) => (
                <div
                  key={item.id}
                  onClick={() => handleFeedItemClick(item)}
                  className="bg-white p-4 rounded-xl shadow-xs border border-slate-200 hover:border-indigo-300 hover:shadow-md transition-all cursor-pointer flex flex-col justify-between space-y-3 group"
                >
                  <div className="flex items-start justify-between gap-2">
                    <span className={`text-[10px] font-bold px-2 py-0.5 rounded-md ${item.badge_class}`}>
                      {item.badge}
                    </span>
                    <span className="text-[11px] font-medium text-slate-400">
                      {item.timestamp}
                    </span>
                  </div>

                  <div>
                    <h4 className="text-xs font-bold text-slate-900 group-hover:text-indigo-600 transition-colors leading-snug">
                      {item.title}
                    </h4>
                    <p className="text-xs text-slate-600 mt-1 leading-relaxed line-clamp-2">
                      {item.description}
                    </p>
                  </div>

                  <div className="flex items-center justify-between pt-2 border-t border-slate-100 text-[11px]">
                    <span className="font-semibold text-indigo-600 group-hover:underline flex items-center gap-1">
                      {item.action_label || 'View Intelligence'}
                      <ArrowRight className="w-3 h-3 group-hover:translate-x-0.5 transition-transform" />
                    </span>
                    <span className="text-slate-400 capitalize">{item.urgency} priority</span>
                  </div>
                </div>
              ))}
            </div>
          </div>

          {/* My Day Summary KPI Cards */}
          <div>
            <div className="flex items-center justify-between mb-3">
              <h3 className="text-base font-headline font-bold text-slate-900">
                Operational Overview
              </h3>
            </div>

            <div className="grid grid-cols-1 sm:grid-cols-3 gap-3.5">
              {/* Needs Attention */}
              <div
                onClick={() => onNavigateTab('followup')}
                className="bg-rose-50/70 hover:bg-rose-100/80 p-4 rounded-xl border border-rose-200 transition-all hover:scale-[1.01] cursor-pointer"
              >
                <div className="flex justify-between items-start mb-2">
                  <AlertTriangle className="w-5 h-5 text-rose-600" />
                  <span className="text-[10px] font-bold uppercase text-rose-700 bg-rose-200/70 px-2 py-0.5 rounded-full">
                    Action Needed
                  </span>
                </div>
                <p className="text-2xl font-black text-rose-950">{overdueCount}</p>
                <p className="text-xs font-bold text-rose-800 mt-0.5">Pending Follow-ups</p>
              </div>

              {/* Due Today */}
              <div
                onClick={() => onNavigateTab('pipeline')}
                className="bg-amber-50/70 hover:bg-amber-100/80 p-4 rounded-xl border border-amber-200 transition-all hover:scale-[1.01] cursor-pointer"
              >
                <div className="flex justify-between items-start mb-2">
                  <Clock className="w-5 h-5 text-amber-600" />
                  <span className="text-[10px] font-bold uppercase text-amber-800 bg-amber-200/70 px-2 py-0.5 rounded-full">
                    Active
                  </span>
                </div>
                <p className="text-2xl font-black text-amber-950">{dueTodayCount}</p>
                <p className="text-xs font-bold text-amber-800 mt-0.5">Due Today Milestones</p>
              </div>

              {/* Engagements */}
              <div
                onClick={() => onNavigateTab('prospects')}
                className="bg-emerald-50/70 hover:bg-emerald-100/80 p-4 rounded-xl border border-emerald-200 transition-all hover:scale-[1.01] cursor-pointer"
              >
                <div className="flex justify-between items-start mb-2">
                  <CheckCircle className="w-5 h-5 text-emerald-600" />
                  <span className="text-[10px] font-bold uppercase text-emerald-800 bg-emerald-200/70 px-2 py-0.5 rounded-full">
                    On Schedule
                  </span>
                </div>
                <p className="text-2xl font-black text-emerald-950">{upcomingCount}</p>
                <p className="text-xs font-bold text-emerald-800 mt-0.5">Scheduled Engagements</p>
              </div>
            </div>
          </div>

          {/* Today's Priorities */}
          <div>
            <div className="flex justify-between items-center mb-3">
              <div className="flex items-center gap-2">
                <h3 className="text-base font-headline font-bold text-slate-900">Today's Priorities</h3>
                <span className="text-xs bg-slate-100 text-slate-700 px-2 py-0.5 rounded-full font-bold">
                  {priorities.filter((p) => !p.completed).length} Pending
                </span>
              </div>
              <div className="flex items-center gap-2">
                <button
                  type="button"
                  onClick={() => setShowAddPriority(!showAddPriority)}
                  className="text-xs font-bold text-indigo-600 hover:text-indigo-800 flex items-center gap-1 px-2.5 py-1 rounded-lg hover:bg-indigo-50 transition-colors"
                >
                  <Plus className="w-3.5 h-3.5" />
                  <span>Add Priority</span>
                </button>
              </div>
            </div>

            {showAddPriority && (
              <form onSubmit={handleAddPriority} className="mb-3 p-3 bg-slate-50 rounded-xl border border-indigo-200 flex gap-2">
                <input
                  type="text"
                  required
                  placeholder="Enter new priority task for CRM database..."
                  value={newPriorityText}
                  onChange={(e) => setNewPriorityText(e.target.value)}
                  className="flex-1 text-xs px-3 py-2 rounded-lg border border-slate-300 bg-white focus:outline-none focus:ring-2 focus:ring-indigo-500"
                  autoFocus
                />
                <button
                  type="submit"
                  disabled={isAddingPriority}
                  className="px-3.5 py-1.5 bg-indigo-600 text-white text-xs font-bold rounded-lg shadow-sm hover:bg-indigo-700 disabled:opacity-50"
                >
                  {isAddingPriority ? 'Saving...' : 'Save Task'}
                </button>
                <button
                  type="button"
                  onClick={() => setShowAddPriority(false)}
                  className="px-2.5 py-1.5 text-xs text-slate-600 hover:bg-slate-200 rounded-lg"
                >
                  Cancel
                </button>
              </form>
            )}

            <div className="bg-white rounded-xl shadow-xs border border-slate-200 overflow-hidden divide-y divide-slate-100">
              {priorities.length === 0 ? (
                <div className="p-6 text-center text-slate-400 text-xs">
                  All scheduled tasks and reminders completed!
                </div>
              ) : (
                priorities.map((item) => (
                  <div
                    key={`${item.id}-${item.title}`}
                    className="p-3.5 hover:bg-slate-50 transition-colors flex items-center justify-between group"
                  >
                    <div className="flex items-center gap-3 flex-1 min-w-0 pr-4">
                      <div className={`w-8 h-8 rounded-lg ${item.avatarBg} flex items-center justify-center font-bold text-xs shrink-0 shadow-xs`}>
                        {item.initials}
                      </div>
                      <div className="min-w-0 flex-1">
                        <h4 className={`font-bold text-xs text-slate-900 truncate ${item.completed ? 'line-through opacity-40' : ''}`}>
                          {item.title}
                        </h4>
                        <p className="text-[11px] text-slate-500 truncate mt-0.5">{item.subtitle}</p>
                      </div>
                    </div>

                    <div className="flex items-center gap-2.5 shrink-0">
                      <span className={`px-2 py-0.5 text-[10px] font-bold rounded-md border uppercase ${item.priorityBadge}`}>
                        {item.priority}
                      </span>
                      <button
                        type="button"
                        onClick={() => togglePriority(item)}
                        title={item.completed ? 'Mark pending' : 'Mark completed in database'}
                        className={`w-7 h-7 rounded-lg border flex items-center justify-center transition-all ${
                          item.completed
                            ? 'bg-indigo-600 text-white border-indigo-600 shadow-xs'
                            : 'border-slate-300 text-slate-400 hover:text-indigo-600 hover:border-indigo-600'
                        }`}
                      >
                        <CheckCircle className="w-3.5 h-3.5" />
                      </button>
                    </div>
                  </div>
                ))
              )}
            </div>
          </div>
        </div>

        {/* Right Column: Upcoming Meetings & Live Activity Feed */}
        <div className="w-full lg:w-80 space-y-6 shrink-0">
          {/* Upcoming Scheduled Meetings Card */}
          <div className="bg-white rounded-xl shadow-xs border border-slate-200 p-5">
            <div className="flex items-center justify-between mb-3.5">
              <h3 className="text-xs font-headline font-bold text-slate-900 uppercase tracking-wider flex items-center gap-1.5">
                <Calendar className="w-4 h-4 text-indigo-600" />
                <span>Commercial Schedule</span>
              </h3>
              <button
                type="button"
                onClick={onOpenCalendarModal}
                className="text-[11px] font-bold text-indigo-600 hover:underline cursor-pointer"
              >
                View All ({events.length})
              </button>
            </div>

            <div className="min-h-[200px] max-h-[280px] overflow-y-auto space-y-2.5 pr-0.5 scrollbar-thin">
              {events.length === 0 ? (
                <div className="py-8 px-4 text-center text-xs text-slate-400 flex flex-col items-center justify-center h-full">
                  <Calendar className="w-8 h-8 text-slate-300 mb-2 stroke-1" />
                  <span>No upcoming meetings scheduled.</span>
                  <button
                    type="button"
                    onClick={onOpenCalendarModal}
                    className="mt-2 text-[11px] font-bold text-indigo-600 hover:underline cursor-pointer"
                  >
                    + Schedule a Meeting
                  </button>
                </div>
              ) : (
                events.slice(0, 6).map((evt) => (
                  <div
                    key={evt.id}
                    onClick={onOpenCalendarModal}
                    className="hover:bg-slate-50 transition-all flex items-start justify-between gap-2.5 rounded-xl p-2.5 border border-slate-100 cursor-pointer group"
                  >
                    <div className="flex items-start gap-2.5 min-w-0 flex-1">
                      <div className={`w-8 h-8 rounded-lg flex items-center justify-center shrink-0 ${
                        evt.provider_status?.includes('Google')
                          ? 'bg-amber-50 text-amber-700'
                          : evt.provider_status?.includes('Outlook')
                          ? 'bg-blue-50 text-blue-700'
                          : 'bg-indigo-50 text-indigo-700'
                      }`}>
                        <Calendar className="w-4 h-4" />
                      </div>
                      <div className="min-w-0 flex-1">
                        <h4
                          className="font-bold text-slate-900 text-xs truncate group-hover:text-indigo-600 transition-colors"
                          title={evt.title}
                        >
                          {evt.title}
                        </h4>
                        <div className="flex items-center gap-1.5 mt-0.5 text-[10px] text-slate-500">
                          <span>{evt.date} • {evt.time}</span>
                        </div>
                        {evt.company && (
                          <span className="text-[10px] text-slate-400 block truncate" title={evt.company}>
                            {evt.company}
                          </span>
                        )}
                      </div>
                    </div>

                    {evt.meeting_url && (
                      <a
                        href={ensureAbsoluteUrl(evt.meeting_url)}
                        target="_blank"
                        rel="noreferrer"
                        onClick={(e) => e.stopPropagation()}
                        className="px-2 py-1 bg-primary/10 hover:bg-primary/20 text-primary text-[10px] font-bold rounded-lg transition-colors shrink-0 flex items-center gap-1"
                        title="Join video session"
                      >
                        <Video className="w-3 h-3" />
                        <span>Join</span>
                      </a>
                    )}
                  </div>
                ))
              )}
            </div>
          </div>

          {/* Live Timeline Activity Feed */}
          <div className="bg-white rounded-xl shadow-xs border border-slate-200 p-5">
            <div className="flex items-center justify-between mb-3.5">
              <h3 className="text-xs font-headline font-bold text-slate-900 uppercase tracking-wider flex items-center gap-1.5">
                <Clock className="w-4 h-4 text-slate-600" />
                <span>Live Communications &amp; Activity</span>
              </h3>
              <span className="w-2 h-2 rounded-full bg-emerald-500 animate-pulse" />
            </div>

            <div className="space-y-3">
              {activities.slice(0, 5).map((act) => (
                <div key={act.id} className="flex items-start gap-2.5 text-xs p-1.5 rounded-lg hover:bg-slate-50 transition-colors">
                  <div className={`w-7 h-7 rounded-lg flex items-center justify-center shrink-0 mt-0.5 ${
                    act.source === 'gmail' ? 'bg-red-50 text-red-600' :
                    act.source === 'outlook' ? 'bg-blue-50 text-blue-600' :
                    act.source === 'google_calendar' ? 'bg-amber-50 text-amber-600' :
                    act.source === 'outlook_calendar' ? 'bg-blue-50 text-blue-600' :
                    act.type === 'call' ? 'bg-indigo-50 text-indigo-600' :
                    act.type === 'email' ? 'bg-emerald-50 text-emerald-600' :
                    'bg-slate-100 text-slate-700'
                  }`}>
                    {act.type === 'call' ? <PhoneCall className="w-3.5 h-3.5" /> :
                     act.type === 'email' ? <Mail className="w-3.5 h-3.5" /> :
                     act.type === 'meeting' ? <Calendar className="w-3.5 h-3.5" /> :
                     <CheckCircle className="w-3.5 h-3.5" />}
                  </div>
                  <div className="flex-1 min-w-0">
                    <div className="flex items-center gap-1.5 flex-wrap">
                      <p className="text-slate-900 font-medium truncate">
                        {act.title}
                      </p>
                      {act.source && act.source !== 'manual' && (
                        <span className="px-1.5 py-0.2 rounded text-[9px] font-bold bg-slate-100 text-slate-600 uppercase">
                          {act.source.replace('_', ' ')}
                        </span>
                      )}
                    </div>
                    <span className="text-[10px] text-slate-400 block mt-0.5 truncate">
                      {act.description ? act.description.split('\n')[0] : 'Activity logged to CRM database'}
                    </span>
                  </div>
                </div>
              ))}
            </div>
          </div>
        </div>
      </div>
    </div>
  );
};
