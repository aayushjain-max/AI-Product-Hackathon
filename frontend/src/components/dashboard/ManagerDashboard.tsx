import React, { useState, useEffect } from 'react';
import {
  Users,
  ShieldCheck,
  AlertTriangle,
  CheckCircle2,
  TrendingUp,
  Clock,
  ArrowRight,
  Filter,
  BarChart3,
  Sparkles,
  ChevronRight,
  RefreshCw,
  ExternalLink,
  Flame,
  AlertCircle
} from 'lucide-react';
import { managerService } from '../../services/manager';
import { ManagerDashboardData, ManagerDrillDownItem, RepPerformanceMetric, ManagerOverdueCommitment } from '../../types/crm';
import { AISourceIndicator } from '../ai/ExplainableBadge';

interface ManagerDashboardProps {
  onSelectProspect?: (prospectId: number) => void;
}

export const ManagerDashboard: React.FC<ManagerDashboardProps> = ({ onSelectProspect }) => {
  const [data, setData] = useState<ManagerDashboardData | null>(null);
  const [loading, setLoading] = useState(true);
  const [selectedTeamId, setSelectedTeamId] = useState<number | undefined>(undefined);
  const [drilldownFilter, setDrilldownFilter] = useState<'all' | 'urgent_only' | 'stale_only' | 'overdue_only'>('urgent_only');
  const [repFilter, setRepFilter] = useState<string>('all');

  const loadData = async () => {
    setLoading(true);
    try {
      const res = await managerService.getDashboardData(selectedTeamId);
      setData(res);
    } catch (err) {
      console.error('Failed to load manager dashboard:', err);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadData();
  }, [selectedTeamId]);

  if (loading && !data) {
    return (
      <div className="p-12 text-center space-y-3">
        <RefreshCw className="w-8 h-8 text-indigo-600 animate-spin mx-auto" />
        <p className="text-sm font-bold text-slate-700">Loading Manager & Team Intelligence...</p>
      </div>
    );
  }

  const overview = data?.overview || {
    total_prospects: 0,
    active_leads: 0,
    stale_leads: 0,
    urgent_leads_count: 0,
    high_priority_leads: 0,
    overdue_commitments_count: 0,
    follow_ups_due: 0,
    overdue_follow_ups: 0,
    average_compliance_pct: 0,
  };

  const repPerformance = data?.rep_performance || [];
  const staleReasons = data?.stale_reasons_breakdown || {};
  const urgencyBreakdown = data?.urgency_breakdown || { critical: 0, high: 0, medium: 0, low: 0 };
  const overdueCommitments = data?.overdue_commitments || [];

  const drillDownList = (data?.drill_down || []).filter((item) => {
    if (drilldownFilter === 'urgent_only' && item.urgency !== 'critical' && item.urgency !== 'high') return false;
    if (drilldownFilter === 'stale_only' && !item.is_stale) return false;
    if (drilldownFilter === 'overdue_only' && (!item.overdue_commitments_count || item.overdue_commitments_count <= 0)) return false;
    if (repFilter !== 'all' && item.rep_name !== repFilter) return false;
    return true;
  });

  const getComplianceBar = (pct: number) => {
    const filledBlocks = Math.round((pct / 100) * 10);
    const emptyBlocks = 10 - filledBlocks;
    const bar = '█'.repeat(filledBlocks) + '░'.repeat(emptyBlocks);
    let colorClass = 'text-emerald-600';
    if (pct < 70) colorClass = 'text-rose-600';
    else if (pct < 85) colorClass = 'text-amber-600';

    return (
      <div className="flex items-center gap-2">
        <span className={`font-mono text-xs tracking-tighter ${colorClass}`}>{bar}</span>
        <span className={`text-xs font-bold ${colorClass}`}>{pct}%</span>
      </div>
    );
  };

  const getSeverityBadge = (sev?: string | null) => {
    switch ((sev || '').toLowerCase()) {
      case 'critical':
        return 'bg-rose-100 text-rose-800 border-rose-300';
      case 'high':
        return 'bg-amber-100 text-amber-800 border-amber-300';
      default:
        return 'bg-slate-100 text-slate-700 border-slate-200';
    }
  };

  const getUrgencyBadge = (urgency?: string | null) => {
    switch ((urgency || '').toLowerCase()) {
      case 'critical':
        return 'bg-rose-100 text-rose-800 border-rose-300';
      case 'high':
        return 'bg-amber-100 text-amber-800 border-amber-300';
      case 'medium':
        return 'bg-indigo-50 text-indigo-700 border-indigo-200';
      default:
        return 'bg-slate-100 text-slate-700 border-slate-200';
    }
  };

  return (
    <div className="p-4 sm:p-6 lg:p-8 max-w-7xl mx-auto w-full space-y-6 animate-in fade-in duration-200">
      {/* Header & Controls */}
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4 bg-white p-5 rounded-2xl border border-slate-200 shadow-xs">
        <div>
          <div className="flex items-center gap-2">
            <h1 className="text-xl font-headline font-bold text-slate-900 tracking-tight">
              Manager & Team Intelligence
            </h1>
            <span className="px-2.5 py-0.5 rounded-full text-[10px] font-bold bg-indigo-50 text-indigo-700 border border-indigo-200 uppercase">
              Team Oversight
            </span>
          </div>
          <p className="text-xs text-slate-500 mt-1">
            Monitor team urgency signals, rep follow-up compliance, overdue commitments, and stale deal recovery.
          </p>
        </div>

        <div className="flex items-center gap-3">
          {/* Team Filter Dropdown */}
          <div className="flex items-center gap-1.5 text-xs">
            <span className="text-slate-500 font-semibold">Team:</span>
            <select
              value={selectedTeamId || ''}
              onChange={(e) => setSelectedTeamId(e.target.value ? Number(e.target.value) : undefined)}
              className="px-3 py-1.5 bg-slate-50 border border-slate-200 rounded-xl text-xs font-bold text-slate-800 focus:outline-none focus:ring-2 focus:ring-indigo-500 cursor-pointer"
            >
              <option value="">All Teams (Organization)</option>
              {(data?.teams || []).map((t) => (
                <option key={t.id} value={t.id}>
                  {t.name}
                </option>
              ))}
            </select>
          </div>

          <button
            onClick={loadData}
            title="Refresh Intelligence Data"
            className="p-2 bg-slate-100 hover:bg-slate-200 rounded-xl text-slate-700 transition-colors cursor-pointer"
          >
            <RefreshCw className={`w-4 h-4 ${loading ? 'animate-spin' : ''}`} />
          </button>
        </div>
      </div>

      {/* 1. Team Overview KPIs */}
      <div className="grid grid-cols-2 sm:grid-cols-3 lg:grid-cols-6 gap-3">
        <div className="bg-white p-4 rounded-2xl border border-slate-200 shadow-xs space-y-1">
          <span className="text-[10px] font-bold uppercase tracking-wider text-slate-400">Total Prospects</span>
          <div className="text-2xl font-black text-slate-900">{overview.total_prospects}</div>
          <span className="text-[11px] text-slate-500 font-medium">{overview.active_leads} Active Leads</span>
        </div>

        {/* Urgent Leads KPI */}
        <div className="bg-white p-4 rounded-2xl border border-rose-200 shadow-xs space-y-1 bg-rose-50/30">
          <span className="text-[10px] font-bold uppercase tracking-wider text-rose-700 flex items-center gap-1">
            <Flame className="w-3 h-3 text-rose-600" />
            Urgent Leads
          </span>
          <div className="text-2xl font-black text-rose-950">
            {overview.urgent_leads_count ?? overview.high_priority_leads}
          </div>
          <span className="text-[11px] text-rose-700 font-medium">
            {urgencyBreakdown.critical || 0} Critical · {urgencyBreakdown.high || 0} High
          </span>
        </div>

        {/* Overdue Commitments KPI */}
        <div className="bg-white p-4 rounded-2xl border border-rose-200 shadow-xs space-y-1 bg-rose-50/20">
          <span className="text-[10px] font-bold uppercase tracking-wider text-rose-700 flex items-center gap-1">
            <AlertCircle className="w-3 h-3 text-rose-600" />
            Overdue Promises
          </span>
          <div className="text-2xl font-black text-rose-900">
            {overview.overdue_commitments_count ?? overview.overdue_follow_ups}
          </div>
          <span className="text-[11px] text-rose-600 font-medium">Missed Commitments</span>
        </div>

        <div className="bg-white p-4 rounded-2xl border border-amber-200 shadow-xs space-y-1 bg-amber-50/20">
          <span className="text-[10px] font-bold uppercase tracking-wider text-amber-700 flex items-center gap-1">
            <AlertTriangle className="w-3 h-3 text-amber-600" />
            Stale Leads
          </span>
          <div className="text-2xl font-black text-amber-950">{overview.stale_leads}</div>
          <span className="text-[11px] text-amber-700 font-medium">Needs Attention</span>
        </div>

        <div className="bg-white p-4 rounded-2xl border border-slate-200 shadow-xs space-y-1">
          <span className="text-[10px] font-bold uppercase tracking-wider text-slate-400">Follow-ups Due</span>
          <div className="text-2xl font-black text-indigo-600">{overview.follow_ups_due}</div>
          <span className="text-[11px] text-slate-500 font-medium">Scheduled</span>
        </div>

        <div className="bg-white p-4 rounded-2xl border border-emerald-200 shadow-xs space-y-1 bg-emerald-50/20">
          <span className="text-[10px] font-bold uppercase tracking-wider text-emerald-700">Avg Compliance</span>
          <div className="text-2xl font-black text-emerald-900">{overview.average_compliance_pct}%</div>
          <span className="text-[11px] text-emerald-700 font-medium">Follow-ups Met</span>
        </div>
      </div>

      {/* 2. Team Urgency Breakdown & Overdue Commitments Spotlight */}
      <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
        {/* Team Urgency Breakdown */}
        <div className="lg:col-span-6 bg-white p-5 rounded-2xl border border-slate-200 shadow-xs space-y-4">
          <div className="flex items-center justify-between">
            <div className="flex items-center gap-2">
              <Flame className="w-5 h-5 text-rose-600" />
              <h2 className="text-sm font-headline font-bold text-slate-900">
                Team Urgency Breakdown
              </h2>
            </div>
            <AISourceIndicator mode="llm" model="gpt-4o-mini" />
          </div>

          <div className="space-y-3 pt-1">
            {[
              { level: 'Critical', count: urgencyBreakdown.critical || 0, color: 'bg-rose-500', textClass: 'text-rose-900 bg-rose-50 border-rose-200' },
              { level: 'High', count: urgencyBreakdown.high || 0, color: 'bg-amber-500', textClass: 'text-amber-900 bg-amber-50 border-amber-200' },
              { level: 'Medium', count: urgencyBreakdown.medium || 0, color: 'bg-indigo-500', textClass: 'text-indigo-900 bg-indigo-50 border-indigo-200' },
              { level: 'Low', count: urgencyBreakdown.low || 0, color: 'bg-slate-400', textClass: 'text-slate-700 bg-slate-50 border-slate-200' },
            ].map(({ level, count, color, textClass }) => {
              const totalActive = Math.max(1, overview.active_leads);
              const pct = Math.round((count / totalActive) * 100);
              return (
                <div key={level} className="space-y-1">
                  <div className="flex justify-between items-center text-xs">
                    <span className="font-semibold text-slate-800">{level} Priority</span>
                    <span className={`font-bold px-2 py-0.5 rounded-md border text-[11px] ${textClass}`}>
                      {count} leads ({pct}%)
                    </span>
                  </div>
                  <div className="w-full bg-slate-100 h-2 rounded-full overflow-hidden">
                    <div
                      className={`${color} h-full rounded-full transition-all duration-300`}
                      style={{ width: `${Math.max(count > 0 ? 8 : 0, pct)}%` }}
                    />
                  </div>
                </div>
              );
            })}
          </div>
        </div>

        {/* Stale Reasons Breakdown */}
        <div className="lg:col-span-6 bg-white p-5 rounded-2xl border border-slate-200 shadow-xs space-y-4">
          <div className="flex items-center justify-between">
            <div className="flex items-center gap-2">
              <BarChart3 className="w-5 h-5 text-amber-600" />
              <h2 className="text-sm font-headline font-bold text-slate-900">
                Stale Reasons Breakdown
              </h2>
            </div>
            <span className="text-[11px] text-slate-500 font-medium">{overview.stale_leads} At Risk</span>
          </div>

          <div className="space-y-3 pt-1">
            {Object.keys(staleReasons).length === 0 ? (
              <div className="p-8 text-center text-slate-400 text-xs">
                No stale accounts currently detected in this scope.
              </div>
            ) : (
              Object.entries(staleReasons).map(([reason, count]) => {
                const totalStale = overview.stale_leads || 1;
                const percentage = Math.round((count / totalStale) * 100);

                return (
                  <div key={reason} className="space-y-1">
                    <div className="flex justify-between items-center text-xs">
                      <span className="font-semibold text-slate-800 truncate">{reason}</span>
                      <span className="font-bold text-amber-900 bg-amber-50 px-2 py-0.5 rounded-md border border-amber-200 text-[11px]">
                        {count} leads
                      </span>
                    </div>
                    <div className="w-full bg-slate-100 h-2 rounded-full overflow-hidden">
                      <div
                        className="bg-amber-500 h-full rounded-full transition-all duration-300"
                        style={{ width: `${Math.max(10, percentage)}%` }}
                      />
                    </div>
                  </div>
                );
              })
            )}
          </div>
        </div>
      </div>

      {/* 3. Rep Follow-Up Compliance & Urgency Breakdown Table */}
      <div className="bg-white p-5 rounded-2xl border border-slate-200 shadow-xs space-y-4">
        <div className="flex items-center justify-between">
          <div className="flex items-center gap-2">
            <ShieldCheck className="w-5 h-5 text-indigo-600" />
            <h2 className="text-sm font-headline font-bold text-slate-900">
              Sales Rep Urgency & Follow-Up Compliance
            </h2>
          </div>
          <span className="text-[11px] text-slate-500 font-medium">Sorted by Urgent Unresolved Follow-Ups</span>
        </div>

        <div className="overflow-x-auto">
          <table className="w-full text-left text-xs">
            <thead className="bg-slate-50 text-slate-500 uppercase text-[10px] font-bold tracking-wider border-y border-slate-200">
              <tr>
                <th className="py-2.5 px-3">Sales Rep</th>
                <th className="py-2.5 px-3">Urgent Leads</th>
                <th className="py-2.5 px-3">Overdue Promises</th>
                <th className="py-2.5 px-3">Active / Stale</th>
                <th className="py-2.5 px-3">Compliance Rate</th>
                <th className="py-2.5 px-3 text-right">AI Recs Used</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {repPerformance.map((rep) => (
                <tr key={rep.user_id} className="hover:bg-slate-50/60 transition-colors">
                  <td className="py-3 px-3">
                    <div className="font-bold text-slate-900">{rep.full_name}</div>
                    <div className="text-[10px] text-slate-400 capitalize">{rep.role.replace('_', ' ')}</div>
                  </td>
                  <td className="py-3 px-3">
                    <span className={`inline-flex items-center gap-1 font-bold px-2 py-0.5 rounded-full text-[11px] border ${
                      (rep.urgent_leads || 0) > 0 ? 'bg-rose-50 text-rose-800 border-rose-200' : 'bg-slate-50 text-slate-600 border-slate-200'
                    }`}>
                      <Flame className="w-3 h-3 text-rose-600" />
                      {rep.urgent_leads || 0} urgent
                    </span>
                  </td>
                  <td className="py-3 px-3">
                    <span className={`font-bold ${
                      (rep.overdue_commitments || 0) > 0 ? 'text-rose-700 font-black' : 'text-slate-400'
                    }`}>
                      {rep.overdue_commitments || 0} overdue
                    </span>
                  </td>
                  <td className="py-3 px-3">
                    <span className="font-bold text-slate-800">{rep.active_prospects}</span> active ·{' '}
                    <span className={`font-bold ${rep.stale_prospects > 0 ? 'text-amber-700' : 'text-slate-400'}`}>
                      {rep.stale_prospects} stale
                    </span>
                  </td>
                  <td className="py-3 px-3">
                    {getComplianceBar(rep.compliance_pct)}
                    <div className="text-[10px] text-slate-400 mt-0.5">
                      {rep.follow_ups_completed} of {rep.follow_ups_due} follow-ups completed
                    </div>
                  </td>
                  <td className="py-3 px-3 text-right">
                    <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded-full text-[10px] font-bold bg-indigo-50 text-indigo-700 border border-indigo-200">
                      <Sparkles className="w-2.5 h-2.5" />
                      {rep.ai_recs_accepted} accepted
                    </span>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>

      {/* 4. Overdue Commitments Table (due_date < today and not completed) */}
      {overdueCommitments.length > 0 && (
        <div className="bg-white p-5 rounded-2xl border border-rose-200 shadow-xs space-y-4">
          <div className="flex items-center justify-between">
            <div className="flex items-center gap-2">
              <AlertCircle className="w-5 h-5 text-rose-600" />
              <h2 className="text-sm font-headline font-bold text-slate-900">
                Overdue Commitments & Rep Promises ({overdueCommitments.length})
              </h2>
            </div>
            <span className="text-[11px] text-rose-700 font-bold bg-rose-50 px-2.5 py-0.5 rounded-full border border-rose-200">
              Immediate Follow-Up Required
            </span>
          </div>

          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs">
              <thead className="bg-slate-50 text-slate-500 uppercase text-[10px] font-bold tracking-wider border-y border-slate-200">
                <tr>
                  <th className="py-2.5 px-3">Prospect & Company</th>
                  <th className="py-2.5 px-3">Action Promised</th>
                  <th className="py-2.5 px-3">Owner</th>
                  <th className="py-2.5 px-3">Assigned Rep</th>
                  <th className="py-2.5 px-3">Days Overdue</th>
                  <th className="py-2.5 px-3 text-right">Source</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {overdueCommitments.map((c) => (
                  <tr
                    key={c.id}
                    className="hover:bg-rose-50/30 transition-colors group cursor-pointer"
                    onClick={() => onSelectProspect && onSelectProspect(c.prospect_id)}
                  >
                    <td className="py-3 px-3">
                      <div className="font-bold text-slate-900 group-hover:text-indigo-600 transition-colors">
                        {c.company}
                      </div>
                      <div className="text-[11px] text-slate-500">{c.prospect_name}</div>
                    </td>
                    <td className="py-3 px-3">
                      <div className="font-bold text-slate-900">{c.action}</div>
                      {c.evidence && (
                        <div className="text-[10px] text-slate-500 mt-0.5 italic max-w-sm truncate">
                          "{c.evidence}"
                        </div>
                      )}
                    </td>
                    <td className="py-3 px-3">
                      <span className="px-2 py-0.5 rounded-md text-[10px] font-bold uppercase bg-slate-100 text-slate-700">
                        {c.owner.replace('_', ' ')}
                      </span>
                    </td>
                    <td className="py-3 px-3 font-semibold text-slate-800">
                      {c.rep_name}
                    </td>
                    <td className="py-3 px-3">
                      <span className="px-2 py-0.5 rounded-full text-[10px] font-black bg-rose-100 text-rose-800 border border-rose-200">
                        {c.days_overdue}d overdue
                      </span>
                    </td>
                    <td className="py-3 px-3 text-right">
                      <span className={`px-2 py-0.5 rounded-full text-[10px] font-bold border ${
                        c.extraction_source === 'llm'
                          ? 'bg-indigo-50 text-indigo-700 border-indigo-200'
                          : 'bg-slate-100 text-slate-600 border-slate-200'
                      }`}>
                        {c.extraction_source || 'llm'}
                      </span>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}

      {/* 5. Deal Intelligence Drill-Down Table */}
      <div className="bg-white p-5 rounded-2xl border border-slate-200 shadow-xs space-y-4">
        <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3">
          <div className="flex items-center gap-2">
            <Users className="w-5 h-5 text-indigo-600" />
            <h2 className="text-sm font-headline font-bold text-slate-900">
              Deal Intelligence Drill-Down
            </h2>
          </div>

          <div className="flex items-center gap-2 flex-wrap">
            {/* Filter Toggle */}
            <div className="flex items-center bg-slate-100 p-0.5 rounded-xl text-xs font-semibold">
              <button
                onClick={() => setDrilldownFilter('urgent_only')}
                className={`px-3 py-1 rounded-lg transition-all cursor-pointer ${
                  drilldownFilter === 'urgent_only' ? 'bg-white text-indigo-600 shadow-2xs font-bold' : 'text-slate-600'
                }`}
              >
                Urgent Only ({overview.urgent_leads_count ?? overview.high_priority_leads})
              </button>
              <button
                onClick={() => setDrilldownFilter('stale_only')}
                className={`px-3 py-1 rounded-lg transition-all cursor-pointer ${
                  drilldownFilter === 'stale_only' ? 'bg-white text-indigo-600 shadow-2xs font-bold' : 'text-slate-600'
                }`}
              >
                Stale Only ({overview.stale_leads})
              </button>
              <button
                onClick={() => setDrilldownFilter('overdue_only')}
                className={`px-3 py-1 rounded-lg transition-all cursor-pointer ${
                  drilldownFilter === 'overdue_only' ? 'bg-white text-indigo-600 shadow-2xs font-bold' : 'text-slate-600'
                }`}
              >
                Overdue ({overview.overdue_commitments_count ?? overview.overdue_follow_ups})
              </button>
              <button
                onClick={() => setDrilldownFilter('all')}
                className={`px-3 py-1 rounded-lg transition-all cursor-pointer ${
                  drilldownFilter === 'all' ? 'bg-white text-indigo-600 shadow-2xs font-bold' : 'text-slate-600'
                }`}
              >
                All ({overview.total_prospects})
              </button>
            </div>

            {/* Rep Filter */}
            <select
              value={repFilter}
              onChange={(e) => setRepFilter(e.target.value)}
              className="px-2.5 py-1 bg-slate-50 border border-slate-200 rounded-xl text-xs font-semibold text-slate-700 cursor-pointer"
            >
              <option value="all">All Sales Reps</option>
              {repPerformance.map((r) => (
                <option key={r.user_id} value={r.full_name}>
                  {r.full_name}
                </option>
              ))}
            </select>
          </div>
        </div>

        {/* Drill-down Table */}
        <div className="overflow-x-auto">
          <table className="w-full text-left text-xs">
            <thead className="bg-slate-50 text-slate-500 uppercase text-[10px] font-bold tracking-wider border-y border-slate-200">
              <tr>
                <th className="py-2.5 px-3">Company & Contact</th>
                <th className="py-2.5 px-3">Assigned Rep</th>
                <th className="py-2.5 px-3">Urgency & Score</th>
                <th className="py-2.5 px-3">Deal Sizing</th>
                <th className="py-2.5 px-3">Status & Risk</th>
                <th className="py-2.5 px-3">Recommended Next Action</th>
                <th className="py-2.5 px-3 text-right">Action</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {drillDownList.length === 0 ? (
                <tr>
                  <td colSpan={7} className="py-8 text-center text-slate-400">
                    No accounts matching the filter criteria.
                  </td>
                </tr>
              ) : (
                drillDownList.map((item) => (
                  <tr
                    key={item.prospect_id}
                    className="hover:bg-indigo-50/30 transition-colors group cursor-pointer"
                    onClick={() => onSelectProspect && onSelectProspect(item.prospect_id)}
                  >
                    <td className="py-3 px-3">
                      <div className="font-bold text-slate-900 group-hover:text-indigo-600 transition-colors">
                        {item.company}
                      </div>
                      <div className="text-[11px] text-slate-500">{item.contact_name}</div>
                    </td>
                    <td className="py-3 px-3">
                      <span className="font-semibold text-slate-800">{item.rep_name}</span>
                    </td>
                    <td className="py-3 px-3">
                      <div className="flex items-center gap-1.5">
                        <span className={`px-2 py-0.5 rounded-full text-[10px] font-bold uppercase border ${getUrgencyBadge(item.urgency)}`}>
                          {item.urgency || 'medium'}
                        </span>
                        <span className="text-[11px] font-bold text-slate-700">
                          {item.score}/100
                        </span>
                      </div>
                    </td>
                    <td className="py-3 px-3">
                      <div className="font-bold text-slate-900">${item.deal_value.toLocaleString()}</div>
                      <div className="text-[10px] text-slate-400 uppercase font-semibold">{item.stage.replace('_', ' ')}</div>
                    </td>
                    <td className="py-3 px-3">
                      {item.is_stale ? (
                        <div>
                          <span className={`inline-block text-[10px] font-bold px-2 py-0.5 rounded-full border uppercase ${getSeverityBadge(item.stale_severity)}`}>
                            {item.stale_severity || 'High'} Stale
                          </span>
                          <div className="text-[11px] font-bold text-slate-800 mt-1 max-w-xs truncate">
                            {item.stale_reason || item.stale_reason_code || 'Unanswered communication'}
                          </div>
                        </div>
                      ) : (item.overdue_commitments_count || 0) > 0 ? (
                        <span className="text-[10px] font-bold text-rose-700 bg-rose-50 px-2 py-0.5 rounded-full border border-rose-200">
                          {item.overdue_commitments_count} Overdue Promise(s)
                        </span>
                      ) : (
                        <span className="text-[11px] font-bold text-emerald-700 bg-emerald-50 px-2 py-0.5 rounded-full border border-emerald-200">
                          Active Cadence
                        </span>
                      )}
                    </td>
                    <td className="py-3 px-3 max-w-xs">
                      <div className="text-[11px] text-slate-700 leading-snug line-clamp-2">
                        {item.recommended_action || 'Follow up with stakeholder'}
                      </div>
                    </td>
                    <td className="py-3 px-3 text-right">
                      <button
                        onClick={(e) => {
                          e.stopPropagation();
                          if (onSelectProspect) onSelectProspect(item.prospect_id);
                        }}
                        className="p-1.5 text-indigo-600 hover:bg-indigo-50 rounded-lg transition-colors cursor-pointer"
                        title="View Prospect Intelligence"
                      >
                        <ChevronRight className="w-4 h-4" />
                      </button>
                    </td>
                  </tr>
                ))
              )}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
};
