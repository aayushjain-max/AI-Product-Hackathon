import React, { useState, useEffect, useRef, useMemo } from 'react';
import { Prospect, PipelineStage, PriorityLevel, Activity } from '../../types/crm';
import { prospectService } from '../../services/prospects';
import { activityService } from '../../services/activities';
import { uploadService } from '../../services/uploads';
import { syncEngine, emitDataChange } from '../../services/sync';
import { ProspectDetailDrawer } from './ProspectDetailDrawer';
import { Filter, X, ArrowUpDown, ArrowUp, ArrowDown, Search, Plus, Trash2, CheckCircle2, Check } from 'lucide-react';

interface ProspectsViewProps {
  initialSelectedProspect?: Prospect | null;
  onOpenCreateModal?: () => void;
  onOpenEmailModal?: (prospect?: Prospect) => void;
  onOpenAILab?: () => void;
}

type SortField = 'name' | 'company' | 'stage' | 'score' | 'deal_value' | 'priority' | 'last_contacted';
type SortDirection = 'asc' | 'desc' | null;

interface FilterState {
  stage: string;
  priority: string;
  scoreRange: string;
  company: string;
  industry: string;
  dealValueRange: string;
  lastContacted: string;
}

const initialFilters: FilterState = {
  stage: 'all',
  priority: 'all',
  scoreRange: 'all',
  company: 'all',
  industry: 'all',
  dealValueRange: 'all',
  lastContacted: 'all',
};

export const ProspectsView: React.FC<ProspectsViewProps> = ({
  initialSelectedProspect,
  onOpenCreateModal,
  onOpenEmailModal,
}) => {
  const [prospects, setProspects] = useState<Prospect[]>([]);
  const [selectedProspect, setSelectedProspect] = useState<Prospect | null>(initialSelectedProspect || null);
  const selectedProspectRef = useRef<Prospect | null>(initialSelectedProspect || null);
  const [searchQuery, setSearchQuery] = useState('');
  const [loading, setLoading] = useState(false);
  const [selectedIds, setSelectedIds] = useState<Record<number, boolean>>({});
  const [lastUpdatedTime, setLastUpdatedTime] = useState<string>('just now');

  // Keep ref synchronized with state to prevent stale closure during syncEngine polling
  useEffect(() => {
    selectedProspectRef.current = selectedProspect;
  }, [selectedProspect]);

  // Filters State
  const [filters, setFilters] = useState<FilterState>(initialFilters);
  const [isFilterOpen, setIsFilterOpen] = useState(false);
  const filterPopoverRef = useRef<HTMLDivElement>(null);

  // Sorting State
  const [sortField, setSortField] = useState<SortField | null>('score');
  const [sortDirection, setSortDirection] = useState<SortDirection>('desc');

  const loadProspects = async () => {
    try {
      setLoading(true);
      const res = await prospectService.getProspects({ page_size: 100 });
      setProspects(res.items || []);
      setLastUpdatedTime(
        new Date().toLocaleTimeString('en-US', { hour: 'numeric', minute: '2-digit', hour12: true })
      );
      if (selectedProspectRef.current && res.items) {
        const fresh = res.items.find((p) => p.id === selectedProspectRef.current?.id);
        if (fresh) {
          setSelectedProspect(fresh);
          selectedProspectRef.current = fresh;
        }
      }
    } catch (err) {
      console.error('[ProspectsView load error]:', err);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadProspects();

    const unsubscribe = syncEngine.subscribe((event) => {
      if (
        event.type === 'MUTATION_PROSPECTS' ||
        event.type === 'DATA_MUTATED' ||
        event.type === 'POLL_TICK'
      ) {
        loadProspects();
      }
    });

    return () => {
      unsubscribe();
    };
  }, []);

  const lastInitialIdRef = useRef<number | undefined>(initialSelectedProspect?.id);
  useEffect(() => {
    if (initialSelectedProspect && initialSelectedProspect.id !== lastInitialIdRef.current) {
      setSelectedProspect(initialSelectedProspect);
      selectedProspectRef.current = initialSelectedProspect;
      lastInitialIdRef.current = initialSelectedProspect.id;
    } else if (!initialSelectedProspect) {
      lastInitialIdRef.current = undefined;
    }
  }, [initialSelectedProspect]);

  // Close filter popover on outside click
  useEffect(() => {
    const handleClickOutside = (e: MouseEvent) => {
      if (filterPopoverRef.current && !filterPopoverRef.current.contains(e.target as Node)) {
        setIsFilterOpen(false);
      }
    };
    document.addEventListener('mousedown', handleClickOutside);
    return () => document.removeEventListener('mousedown', handleClickOutside);
  }, []);

  // Unique options for filter dropdowns extracted from database
  const uniqueCompanies = useMemo(() => {
    const set = new Set<string>();
    prospects.forEach((p) => {
      if (p.company) set.add(p.company);
    });
    return Array.from(set).sort();
  }, [prospects]);

  const uniqueIndustries = useMemo(() => {
    const set = new Set<string>();
    prospects.forEach((p) => {
      if (p.industry) set.add(p.industry);
    });
    return Array.from(set).sort();
  }, [prospects]);

  // Handle Sort Toggle
  const handleSort = (field: SortField) => {
    if (sortField !== field) {
      setSortField(field);
      setSortDirection('desc');
    } else if (sortDirection === 'desc') {
      setSortDirection('asc');
    } else if (sortDirection === 'asc') {
      setSortField(null);
      setSortDirection(null);
    } else {
      setSortField(field);
      setSortDirection('desc');
    }
  };

  const getSortIcon = (field: SortField) => {
    if (sortField !== field || !sortDirection) {
      return <ArrowUpDown className="w-3 h-3 text-slate-400 opacity-60 group-hover:opacity-100 transition-opacity" />;
    }
    return sortDirection === 'asc' ? (
      <ArrowUp className="w-3.5 h-3.5 text-primary font-bold" />
    ) : (
      <ArrowDown className="w-3.5 h-3.5 text-primary font-bold" />
    );
  };

  // Priority Weight Mapping
  const priorityWeights: Record<string, number> = {
    critical: 4,
    high: 3,
    medium: 2,
    low: 1,
  };

  // Stage Progression Weight
  const stageWeights: Record<string, number> = {
    lead: 1,
    contacted: 2,
    qualified: 3,
    proposal: 4,
    negotiation: 5,
    closed_won: 6,
    closed_lost: 0,
  };

  // Filter & Sort Logic
  const filteredAndSortedProspects = useMemo(() => {
    const now = new Date();

    const filtered = prospects.filter((p) => {
      // Search
      const searchStr = `${p.first_name} ${p.last_name} ${p.company} ${p.email} ${p.phone || ''} ${p.industry || ''}`.toLowerCase();
      if (searchQuery.trim() && !searchStr.includes(searchQuery.toLowerCase().trim())) {
        return false;
      }

      // Stage Filter
      if (filters.stage !== 'all' && p.stage !== filters.stage) {
        return false;
      }

      // Priority Filter
      if (filters.priority !== 'all' && p.priority !== filters.priority) {
        return false;
      }

      // Lead Score Range Filter
      if (filters.scoreRange !== 'all') {
        const score = p.score || 0;
        if (filters.scoreRange === '0-25' && (score < 0 || score > 25)) return false;
        if (filters.scoreRange === '26-50' && (score < 26 || score > 50)) return false;
        if (filters.scoreRange === '51-75' && (score < 51 || score > 75)) return false;
        if (filters.scoreRange === '76-100' && (score < 76 || score > 100)) return false;
      }

      // Company Filter
      if (filters.company !== 'all' && p.company !== filters.company) {
        return false;
      }

      // Industry Filter
      if (filters.industry !== 'all' && p.industry !== filters.industry) {
        return false;
      }

      // Deal Value Range Filter
      if (filters.dealValueRange !== 'all') {
        const val = p.deal_value || 0;
        if (filters.dealValueRange === '<25k' && val >= 25000) return false;
        if (filters.dealValueRange === '25k-50k' && (val < 25000 || val > 50000)) return false;
        if (filters.dealValueRange === '50k-100k' && (val < 50000 || val > 100000)) return false;
        if (filters.dealValueRange === '>100k' && val <= 100000) return false;
      }

      // Last Contacted Filter
      if (filters.lastContacted !== 'all') {
        if (!p.last_contacted_at) {
          if (filters.lastContacted !== 'never') return false;
        } else {
          const lastDate = new Date(p.last_contacted_at);
          const diffDays = Math.floor((now.getTime() - lastDate.getTime()) / (1000 * 3600 * 24));
          if (filters.lastContacted === 'today' && diffDays > 0) return false;
          if (filters.lastContacted === '7d' && diffDays > 7) return false;
          if (filters.lastContacted === '30d' && diffDays > 30) return false;
          if (filters.lastContacted === '>30d' && diffDays <= 30) return false;
          if (filters.lastContacted === 'never') return false;
        }
      }

      return true;
    });

    // Sorting
    if (sortField && sortDirection) {
      filtered.sort((a, b) => {
        let valA: any = 0;
        let valB: any = 0;

        switch (sortField) {
          case 'name':
            valA = `${a.first_name} ${a.last_name}`.toLowerCase();
            valB = `${b.first_name} ${b.last_name}`.toLowerCase();
            break;
          case 'company':
            valA = (a.company || '').toLowerCase();
            valB = (b.company || '').toLowerCase();
            break;
          case 'stage':
            valA = stageWeights[a.stage] || 0;
            valB = stageWeights[b.stage] || 0;
            break;
          case 'score':
            valA = a.score || 0;
            valB = b.score || 0;
            break;
          case 'deal_value':
            valA = a.deal_value || 0;
            valB = b.deal_value || 0;
            break;
          case 'priority':
            valA = priorityWeights[a.priority] || 0;
            valB = priorityWeights[b.priority] || 0;
            break;
          case 'last_contacted':
            valA = a.last_contacted_at ? new Date(a.last_contacted_at).getTime() : 0;
            valB = b.last_contacted_at ? new Date(b.last_contacted_at).getTime() : 0;
            break;
          default:
            return 0;
        }

        if (valA < valB) return sortDirection === 'asc' ? -1 : 1;
        if (valA > valB) return sortDirection === 'asc' ? 1 : -1;
        return 0;
      });
    }

    return filtered;
  }, [prospects, searchQuery, filters, sortField, sortDirection]);

  // Active filters list for chips
  const activeFilterList = useMemo(() => {
    const list: { key: keyof FilterState; label: string; value: string }[] = [];
    if (filters.stage !== 'all') {
      list.push({ key: 'stage', label: 'Status', value: filters.stage.replace('_', ' ').toUpperCase() });
    }
    if (filters.priority !== 'all') {
      list.push({ key: 'priority', label: 'Priority', value: filters.priority.toUpperCase() });
    }
    if (filters.scoreRange !== 'all') {
      list.push({ key: 'scoreRange', label: 'Score', value: filters.scoreRange });
    }
    if (filters.company !== 'all') {
      list.push({ key: 'company', label: 'Company', value: filters.company });
    }
    if (filters.industry !== 'all') {
      list.push({ key: 'industry', label: 'Industry', value: filters.industry });
    }
    if (filters.dealValueRange !== 'all') {
      list.push({
        key: 'dealValueRange',
        label: 'Value',
        value:
          filters.dealValueRange === '<25k'
            ? '< $25k'
            : filters.dealValueRange === '25k-50k'
            ? '$25k–$50k'
            : filters.dealValueRange === '50k-100k'
            ? '$50k–$100k'
            : '> $100k',
      });
    }
    if (filters.lastContacted !== 'all') {
      list.push({
        key: 'lastContacted',
        label: 'Contacted',
        value:
          filters.lastContacted === 'today'
            ? 'Today'
            : filters.lastContacted === '7d'
            ? 'Last 7 Days'
            : filters.lastContacted === '30d'
            ? 'Last 30 Days'
            : filters.lastContacted === '>30d'
            ? '> 30 Days Ago'
            : 'Never',
      });
    }
    return list;
  }, [filters]);

  const removeSingleFilter = (key: keyof FilterState) => {
    setFilters((prev) => ({ ...prev, [key]: 'all' }));
  };

  const handleClearAllFilters = () => {
    setFilters(initialFilters);
    setSearchQuery('');
  };

  const handleDeleteSelected = async () => {
    const ids = Object.keys(selectedIds).map(Number);
    if (ids.length === 0) return;
    if (!window.confirm(`Delete ${ids.length} selected prospect(s) from server storage?`)) return;

    for (const id of ids) {
      try {
        await prospectService.deleteProspect(id);
      } catch (err) {
        console.error(`[Failed to delete prospect ${id}]:`, err);
      }
    }
    setSelectedIds({});
    if (selectedProspect && ids.includes(selectedProspect.id)) {
      setSelectedProspect(null);
    }
    await loadProspects();
  };

  const handleMarkDone = async (prospect: Prospect, e: React.MouseEvent) => {
    e.stopPropagation();
    try {
      await prospectService.updateProspect(prospect.id, {
        next_action_completed: true,
      });
      emitDataChange('prospects');
      emitDataChange('activities');
      await loadProspects();
    } catch (err) {
      console.error('[Failed to mark next action done]:', err);
    }
  };

  const toggleSelectAll = () => {
    if (Object.keys(selectedIds).length === filteredAndSortedProspects.length) {
      setSelectedIds({});
    } else {
      const all: Record<number, boolean> = {};
      filteredAndSortedProspects.forEach((p) => {
        all[p.id] = true;
      });
      setSelectedIds(all);
    }
  };

  const toggleSelectOne = (id: number) => {
    setSelectedIds((prev) => {
      const next = { ...prev };
      if (next[id]) delete next[id];
      else next[id] = true;
      return next;
    });
  };

  const getStageBadge = (stage: PipelineStage) => {
    switch (stage) {
      case 'lead':
        return 'bg-blue-100 text-blue-800 border-blue-200';
      case 'contacted':
        return 'bg-purple-100 text-purple-800 border-purple-200';
      case 'qualified':
        return 'bg-amber-100 text-amber-800 border-amber-200';
      case 'proposal':
        return 'bg-indigo-100 text-indigo-800 border-indigo-200';
      case 'negotiation':
        return 'bg-rose-100 text-rose-800 border-rose-200';
      case 'closed_won':
        return 'bg-emerald-100 text-emerald-800 border-emerald-200';
      case 'closed_lost':
        return 'bg-slate-100 text-slate-700 border-slate-200';
      default:
        return 'bg-slate-100 text-slate-700';
    }
  };

  const getScoreColor = (score: number) => {
    if (score >= 80) return 'bg-emerald-600 text-emerald-700';
    if (score >= 60) return 'bg-amber-500 text-amber-700';
    return 'bg-rose-500 text-rose-700';
  };

  const getPriorityBadge = (priority: PriorityLevel) => {
    switch (priority) {
      case 'critical':
        return 'bg-rose-100 text-rose-800 border-rose-200 font-bold';
      case 'high':
        return 'bg-amber-100 text-amber-800 border-amber-200 font-bold';
      case 'medium':
        return 'bg-blue-100 text-blue-800 border-blue-200';
      case 'low':
        return 'bg-slate-100 text-slate-700 border-slate-200';
      default:
        return 'bg-slate-100 text-slate-700';
    }
  };

  const formatLastContact = (dateStr?: string | null) => {
    if (!dateStr) return 'Never';
    const d = new Date(dateStr);
    const now = new Date();
    const diffDays = Math.floor((now.getTime() - d.getTime()) / (1000 * 3600 * 24));
    if (diffDays === 0) return 'Today';
    if (diffDays === 1) return 'Yesterday';
    if (diffDays <= 7) return `${diffDays}d ago`;
    return d.toLocaleDateString('en-US', { month: 'short', day: 'numeric' });
  };

  return (
    <div className="p-4 sm:p-6 lg:p-8 bg-surface-container-low min-h-full animate-in fade-in duration-200 space-y-4 max-w-7xl mx-auto w-full">
      {/* Page Header & Actions */}
      <div className="flex flex-col xl:flex-row xl:items-center justify-between gap-4">
        <div className="shrink-0 min-w-0">
          <div className="flex items-center gap-2.5 flex-wrap sm:flex-nowrap">
            <h1 className="text-xl sm:text-2xl font-headline font-bold text-on-surface whitespace-nowrap">
              Prospects Intelligence
            </h1>
            <span className="px-2.5 py-0.5 rounded-full text-xs font-bold bg-primary-container text-on-primary-container whitespace-nowrap shrink-0 inline-flex items-center">
              {filteredAndSortedProspects.length} Active Leads
            </span>
          </div>
          <p className="mt-1 text-xs text-on-surface-variant">
            Full enterprise lead directory with predictive scoring, buying signals &amp; communication workflows.
          </p>
        </div>

        {/* Action Toolbar */}
        <div className="flex items-center gap-2.5 shrink-0 flex-wrap sm:flex-nowrap">
          {Object.keys(selectedIds).length > 0 && (
            <button
              type="button"
              onClick={handleDeleteSelected}
              className="inline-flex items-center justify-center gap-1.5 px-3 py-2 text-xs font-bold text-rose-700 bg-rose-100 hover:bg-rose-200 border border-rose-300 rounded-xl transition-all cursor-pointer shadow-2xs"
            >
              <Trash2 className="w-3.5 h-3.5" />
              <span>Delete ({Object.keys(selectedIds).length})</span>
            </button>
          )}

          {/* Quick Search */}
          <div className="relative w-44 sm:w-56 shrink-0">
            <Search className="w-3.5 h-3.5 absolute left-3 top-1/2 -translate-y-1/2 text-on-surface-variant" />
            <input
              type="text"
              placeholder="Search directory..."
              value={searchQuery}
              onChange={(e) => setSearchQuery(e.target.value)}
              className="w-full pl-8 pr-3.5 py-2 text-xs rounded-xl border border-outline-variant bg-surface text-on-surface focus:outline-none focus:ring-2 focus:ring-primary/20 focus:border-primary shadow-xs transition-all"
            />
          </div>

          {/* Filter Popover Button */}
          <div className="relative shrink-0" ref={filterPopoverRef}>
            <button
              type="button"
              onClick={() => setIsFilterOpen(!isFilterOpen)}
              title="Filter Prospects by criteria"
              className={`inline-flex items-center gap-1.5 px-3.5 py-2 text-xs font-bold rounded-xl border transition-all cursor-pointer shadow-xs ${
                activeFilterList.length > 0
                  ? 'bg-primary-container text-on-primary-container border-primary/30 font-bold'
                  : 'bg-surface text-on-surface border-outline-variant hover:bg-surface-container-high'
              }`}
            >
              <Filter className="w-3.5 h-3.5" />
              <span>Filter</span>
              {activeFilterList.length > 0 && (
                <span className="w-5 h-5 rounded-full bg-primary text-on-primary text-[10px] flex items-center justify-center font-black ml-0.5">
                  {activeFilterList.length}
                </span>
              )}
            </button>

            {/* Filter Menu Dropdown Popover */}
            {isFilterOpen && (
              <div className="absolute left-0 xl:left-auto xl:right-0 mt-2 w-[calc(100vw-3rem)] sm:w-96 max-w-[380px] bg-surface rounded-2xl shadow-2xl border border-outline-variant/90 p-4 sm:p-5 z-50 animate-in fade-in slide-in-from-top-2 duration-150 space-y-4 max-sm:fixed max-sm:left-4 max-sm:right-4 max-sm:top-24 max-sm:w-auto">
                <div className="flex items-center justify-between border-b border-outline-variant/60 pb-3">
                  <div className="flex items-center gap-2">
                    <Filter className="w-4 h-4 text-primary" />
                    <h3 className="text-xs font-bold text-on-surface uppercase tracking-wider">Prospect Filters</h3>
                  </div>
                  <button
                    type="button"
                    onClick={handleClearAllFilters}
                    className="text-[11px] font-bold text-primary hover:underline cursor-pointer"
                  >
                    Clear All
                  </button>
                </div>

                <div className="space-y-3.5 max-h-[60vh] overflow-y-auto px-1.5 py-1 text-xs">
                  {/* Status / Stage */}
                  <div className="space-y-1">
                    <label className="block text-[11px] font-bold text-on-surface">Pipeline Stage</label>
                    <select
                      value={filters.stage}
                      onChange={(e) => setFilters({ ...filters, stage: e.target.value })}
                      className="w-full px-3 py-2 rounded-xl border border-outline-variant bg-surface text-xs text-on-surface focus:outline-none focus:ring-2 focus:ring-primary/20"
                    >
                      <option value="all">All Stages</option>
                      <option value="lead">Lead</option>
                      <option value="contacted">Contacted</option>
                      <option value="qualified">Qualified</option>
                      <option value="proposal">Proposal</option>
                      <option value="negotiation">Negotiation</option>
                      <option value="closed_won">Closed Won</option>
                      <option value="closed_lost">Closed Lost</option>
                    </select>
                  </div>

                  {/* Priority */}
                  <div className="space-y-1">
                    <label className="block text-[11px] font-bold text-on-surface">Priority Tier</label>
                    <select
                      value={filters.priority}
                      onChange={(e) => setFilters({ ...filters, priority: e.target.value })}
                      className="w-full px-3 py-2 rounded-xl border border-outline-variant bg-surface text-xs text-on-surface focus:outline-none focus:ring-2 focus:ring-primary/20"
                    >
                      <option value="all">All Priorities</option>
                      <option value="critical">Critical Priority</option>
                      <option value="high">High Priority</option>
                      <option value="medium">Medium Priority</option>
                      <option value="low">Low Priority</option>
                    </select>
                  </div>

                  {/* Lead Score Range */}
                  <div className="space-y-1">
                    <label className="block text-[11px] font-bold text-on-surface">AI Lead Score</label>
                    <select
                      value={filters.scoreRange}
                      onChange={(e) => setFilters({ ...filters, scoreRange: e.target.value })}
                      className="w-full px-3 py-2 rounded-xl border border-outline-variant bg-surface text-xs text-on-surface focus:outline-none focus:ring-2 focus:ring-primary/20"
                    >
                      <option value="all">All Scores (0–100)</option>
                      <option value="76-100">76 – 100 (High Velocity)</option>
                      <option value="51-75">51 – 75 (Moderate Intent)</option>
                      <option value="26-50">26 – 50 (Developing)</option>
                      <option value="0-25">0 – 25 (Low Engagement)</option>
                    </select>
                  </div>

                  {/* Company */}
                  <div className="space-y-1">
                    <label className="block text-[11px] font-bold text-on-surface">Company Account</label>
                    <select
                      value={filters.company}
                      onChange={(e) => setFilters({ ...filters, company: e.target.value })}
                      className="w-full px-3 py-2 rounded-xl border border-outline-variant bg-surface text-xs text-on-surface focus:outline-none focus:ring-2 focus:ring-primary/20"
                    >
                      <option value="all">All Companies</option>
                      {uniqueCompanies.map((c) => (
                        <option key={c} value={c}>{c}</option>
                      ))}
                    </select>
                  </div>

                  {/* Industry */}
                  <div className="space-y-1">
                    <label className="block text-[11px] font-bold text-on-surface">Industry</label>
                    <select
                      value={filters.industry}
                      onChange={(e) => setFilters({ ...filters, industry: e.target.value })}
                      className="w-full px-3 py-2 rounded-xl border border-outline-variant bg-surface text-xs text-on-surface focus:outline-none focus:ring-2 focus:ring-primary/20"
                    >
                      <option value="all">All Industries</option>
                      {uniqueIndustries.map((ind) => (
                        <option key={ind} value={ind}>{ind}</option>
                      ))}
                    </select>
                  </div>

                  {/* Deal Value Range */}
                  <div className="space-y-1">
                    <label className="block text-[11px] font-bold text-on-surface">Deal Value Range</label>
                    <select
                      value={filters.dealValueRange}
                      onChange={(e) => setFilters({ ...filters, dealValueRange: e.target.value })}
                      className="w-full px-3 py-2 rounded-xl border border-outline-variant bg-surface text-xs text-on-surface focus:outline-none focus:ring-2 focus:ring-primary/20"
                    >
                      <option value="all">All Deal Sizes</option>
                      <option value="<25k">Under $25,000</option>
                      <option value="25k-50k">$25,000 – $50,000</option>
                      <option value="50k-100k">$50,000 – $100,000</option>
                      <option value=">100k">Enterprise ($100,000+)</option>
                    </select>
                  </div>

                  {/* Last Contacted */}
                  <div className="space-y-1">
                    <label className="block text-[11px] font-bold text-on-surface">Last Contact Cadence</label>
                    <select
                      value={filters.lastContacted}
                      onChange={(e) => setFilters({ ...filters, lastContacted: e.target.value })}
                      className="w-full px-3 py-2 rounded-xl border border-outline-variant bg-surface text-xs text-on-surface focus:outline-none focus:ring-2 focus:ring-primary/20"
                    >
                      <option value="all">Any Last Contact Time</option>
                      <option value="today">Contacted Today</option>
                      <option value="7d">Last 7 Days</option>
                      <option value="30d">Last 30 Days</option>
                      <option value=">30d">More than 30 Days Ago</option>
                      <option value="never">Never Contacted</option>
                    </select>
                  </div>
                </div>

                <div className="pt-2 border-t border-outline-variant/60 flex items-center justify-between">
                  <span className="text-[11px] text-on-surface-variant font-medium">
                    {filteredAndSortedProspects.length} matches
                  </span>
                  <button
                    type="button"
                    onClick={() => setIsFilterOpen(false)}
                    className="px-4 py-1.5 bg-primary text-on-primary font-bold text-xs rounded-xl shadow-xs hover:bg-primary/90 transition-all cursor-pointer"
                  >
                    Apply Filters
                  </button>
                </div>
              </div>
            )}
          </div>

          {/* Add Prospect Primary Action */}
          <button
            type="button"
            onClick={onOpenCreateModal}
            className="inline-flex items-center justify-center gap-1.5 px-3.5 py-2 text-xs font-bold text-on-primary bg-primary hover:bg-primary/90 active:scale-95 rounded-xl shadow-xs transition-all whitespace-nowrap shrink-0 cursor-pointer"
          >
            <Plus className="w-4 h-4 font-bold" />
            <span className="whitespace-nowrap">Add Prospect</span>
          </button>
        </div>
      </div>

      {/* Active Filter Chips Strip */}
      {activeFilterList.length > 0 && (
        <div className="flex items-center gap-2 flex-wrap text-xs bg-surface p-2.5 rounded-xl border border-outline-variant/60">
          <span className="text-on-surface-variant font-bold text-[11px] mr-1">Active Filters:</span>
          {activeFilterList.map((f) => (
            <span
              key={f.key}
              className="inline-flex items-center gap-1 px-2.5 py-1 rounded-lg bg-surface-container-high border border-outline-variant/70 text-on-surface text-[11px] font-bold shadow-2xs"
            >
              <span>{f.label}: {f.value}</span>
              <button
                type="button"
                onClick={() => removeSingleFilter(f.key)}
                className="text-on-surface-variant hover:text-on-surface p-0.5 rounded hover:bg-surface-container-highest cursor-pointer"
                title={`Remove ${f.label} filter`}
              >
                <X className="w-3 h-3" />
              </button>
            </span>
          ))}

          <button
            type="button"
            onClick={handleClearAllFilters}
            className="text-[11px] font-bold text-primary hover:underline ml-auto cursor-pointer"
          >
            Clear All
          </button>
        </div>
      )}

      {/* Data Table Container */}
      <div className="bg-surface rounded-2xl shadow-sm border border-outline-variant/70 overflow-hidden">
        <div className="overflow-x-auto">
          <table className="min-w-full divide-y divide-outline-variant/60">
            <thead className="bg-surface-container-high/60 select-none">
              <tr>
                {/* Checkbox & Prospect Name Column */}
                <th
                  onClick={() => handleSort('name')}
                  className="px-5 py-3.5 text-left text-[11px] font-bold text-on-surface uppercase tracking-wider cursor-pointer group hover:bg-surface-container-high transition-colors"
                  scope="col"
                >
                  <div className="flex items-center">
                    <input
                      type="checkbox"
                      checked={
                        filteredAndSortedProspects.length > 0 &&
                        Object.keys(selectedIds).length === filteredAndSortedProspects.length
                      }
                      onChange={toggleSelectAll}
                      onClick={(e) => e.stopPropagation()}
                      className="h-4 w-4 text-primary rounded border-outline-variant focus:ring-primary mr-3 cursor-pointer"
                    />
                    <div className="flex items-center gap-1.5">
                      <span>Prospect / Contact</span>
                      {getSortIcon('name')}
                    </div>
                  </div>
                </th>

                {/* Company & Industry Column */}
                <th
                  onClick={() => handleSort('company')}
                  className="px-5 py-3.5 text-left text-[11px] font-bold text-on-surface uppercase tracking-wider cursor-pointer group hover:bg-surface-container-high transition-colors"
                  scope="col"
                >
                  <div className="flex items-center gap-1.5">
                    <span>Company &amp; Industry</span>
                    {getSortIcon('company')}
                  </div>
                </th>

                {/* Pipeline Stage Column */}
                <th
                  onClick={() => handleSort('stage')}
                  className="px-5 py-3.5 text-left text-[11px] font-bold text-on-surface uppercase tracking-wider cursor-pointer group hover:bg-surface-container-high transition-colors"
                  scope="col"
                >
                  <div className="flex items-center gap-1.5">
                    <span>Pipeline Stage</span>
                    {getSortIcon('stage')}
                  </div>
                </th>

                {/* AI Lead Score Column */}
                <th
                  onClick={() => handleSort('score')}
                  className="px-5 py-3.5 text-left text-[11px] font-bold text-on-surface uppercase tracking-wider cursor-pointer group hover:bg-surface-container-high transition-colors"
                  scope="col"
                >
                  <div className="flex items-center gap-1.5">
                    <span>Lead Score</span>
                    {getSortIcon('score')}
                  </div>
                </th>

                {/* Deal Value Column */}
                <th
                  onClick={() => handleSort('deal_value')}
                  className="px-5 py-3.5 text-left text-[11px] font-bold text-on-surface uppercase tracking-wider cursor-pointer group hover:bg-surface-container-high transition-colors"
                  scope="col"
                >
                  <div className="flex items-center gap-1.5">
                    <span>Deal Value</span>
                    {getSortIcon('deal_value')}
                  </div>
                </th>

                {/* Priority Column */}
                <th
                  onClick={() => handleSort('priority')}
                  className="px-5 py-3.5 text-left text-[11px] font-bold text-on-surface uppercase tracking-wider cursor-pointer group hover:bg-surface-container-high transition-colors"
                  scope="col"
                >
                  <div className="flex items-center gap-1.5">
                    <span>Priority</span>
                    {getSortIcon('priority')}
                  </div>
                </th>

                {/* Last Contacted Column */}
                <th
                  onClick={() => handleSort('last_contacted')}
                  className="px-5 py-3.5 text-left text-[11px] font-bold text-on-surface uppercase tracking-wider cursor-pointer group hover:bg-surface-container-high transition-colors"
                  scope="col"
                >
                  <div className="flex items-center gap-1.5">
                    <span>Last Contact</span>
                    {getSortIcon('last_contacted')}
                  </div>
                </th>

                {/* Next Action & Mark Done Column */}
                <th scope="col" className="px-5 py-3.5 text-right text-[11px] font-bold text-on-surface uppercase tracking-wider">
                  Next Action
                </th>
              </tr>
            </thead>

            <tbody className="bg-surface divide-y divide-outline-variant/50 text-xs">
              {filteredAndSortedProspects.length === 0 ? (
                <tr>
                  <td colSpan={8} className="text-center py-12 text-on-surface-variant">
                    <span className="material-symbols-outlined text-4xl text-outline-variant block mb-2">person_search</span>
                    <p className="font-semibold">No matching prospects found</p>
                    <p className="text-[11px] text-outline mt-1">Try clearing search filters or add a new prospect</p>
                  </td>
                </tr>
              ) : (
                filteredAndSortedProspects.map((row) => {
                  const isSelected = selectedProspect?.id === row.id;
                  const isChecked = !!selectedIds[row.id];

                  return (
                    <tr
                      key={row.id}
                      onClick={() => setSelectedProspect(row)}
                      className={`hover:bg-surface-container-low transition-colors cursor-pointer ${
                        isSelected ? 'bg-primary-container/20 font-medium' : ''
                      }`}
                    >
                      {/* Name & Avatar */}
                      <td className="px-5 py-4 whitespace-nowrap">
                        <div className="flex items-center">
                          <input
                            type="checkbox"
                            checked={isChecked}
                            onClick={(e) => e.stopPropagation()}
                            onChange={(e) => {
                              e.stopPropagation();
                              toggleSelectOne(row.id);
                            }}
                            className="h-4 w-4 text-primary rounded border-outline-variant focus:ring-primary mr-3.5 cursor-pointer"
                          />
                          <div className="w-10 h-10 rounded-full bg-primary-container text-on-primary-container flex items-center justify-center font-bold text-xs shrink-0 shadow-sm border border-primary/20">
                            {row.first_name[0]}{row.last_name[0]}
                          </div>
                          <div className="ml-3.5 min-w-0">
                            <div className="font-bold text-on-surface hover:text-primary transition-colors flex items-center gap-1.5">
                              <span>{row.first_name} {row.last_name}</span>
                              {row.priority === 'critical' && (
                                <span className="w-2 h-2 rounded-full bg-rose-500 animate-ping" title="Critical Lead" />
                              )}
                            </div>
                            <div className="text-[11px] text-on-surface-variant truncate">{row.email}</div>
                          </div>
                        </div>
                      </td>

                      {/* Company & Industry */}
                      <td className="px-5 py-4 whitespace-nowrap">
                        <div className="font-bold text-on-surface">{row.company}</div>
                        <div className="text-[11px] text-on-surface-variant">{row.industry || 'Technology'}</div>
                      </td>

                      {/* Stage Badge */}
                      <td className="px-5 py-4 whitespace-nowrap">
                        <span className={`px-2.5 py-1 text-[11px] font-bold rounded-full border uppercase tracking-wider ${getStageBadge(row.stage)}`}>
                          {row.stage.replace('_', ' ')}
                        </span>
                      </td>

                      {/* Lead Score Progress */}
                      <td className="px-5 py-4 whitespace-nowrap">
                        <div className="flex items-center gap-3">
                          <span className={`font-bold text-xs ${getScoreColor(row.score).split(' ')[1]}`}>
                            {row.score}
                          </span>
                          <div className="w-20 bg-surface-container-highest rounded-full h-2 overflow-hidden shadow-inner">
                            <div
                              className={`h-full rounded-full transition-all duration-500 ${getScoreColor(row.score).split(' ')[0]}`}
                              style={{ width: `${Math.min(100, row.score)}%` }}
                            />
                          </div>
                        </div>
                      </td>

                      {/* Deal Value */}
                      <td className="px-5 py-4 whitespace-nowrap font-bold text-on-surface text-xs">
                        ${(row.deal_value || 0).toLocaleString()}
                      </td>

                      {/* Priority */}
                      <td className="px-5 py-4 whitespace-nowrap">
                        <span className={`px-2 py-0.5 text-[10px] font-bold rounded-md border uppercase ${getPriorityBadge(row.priority)}`}>
                          {row.priority}
                        </span>
                      </td>

                      {/* Last Contacted */}
                      <td className="px-5 py-4 whitespace-nowrap text-on-surface-variant text-[11px] font-medium">
                        {formatLastContact(row.last_contacted_at)}
                      </td>

                      {/* Next Action / Mark Done Action */}
                      <td className="px-5 py-4 whitespace-nowrap text-right" onClick={(e) => e.stopPropagation()}>
                        {row.next_action && !row.next_action_completed ? (
                          <button
                            type="button"
                            onClick={(e) => handleMarkDone(row, e)}
                            className="inline-flex items-center gap-1 px-2.5 py-1 text-[11px] font-bold text-emerald-700 bg-emerald-50 hover:bg-emerald-100 border border-emerald-300 rounded-lg transition-all active:scale-95 shadow-2xs cursor-pointer"
                            title={`Mark "${row.next_action}" completed`}
                          >
                            <Check className="w-3.5 h-3.5 text-emerald-600" />
                            <span>Mark Done</span>
                          </button>
                        ) : (
                          <span className="text-[11px] text-on-surface-variant/60 font-medium italic">
                            {row.next_action_completed ? 'Done' : '—'}
                          </span>
                        )}
                      </td>
                    </tr>
                  );
                })
              )}
            </tbody>
          </table>
        </div>

        {/* Footer info */}
        <div className="bg-surface-container-high/40 px-5 py-3 border-t border-outline-variant/60 flex items-center justify-between text-xs text-on-surface-variant">
          <div>
            Showing <strong className="text-on-surface">{filteredAndSortedProspects.length}</strong> of{' '}
            <strong className="text-on-surface">{prospects.length}</strong> leads in CRM database
          </div>
          <div className="flex items-center gap-1.5 text-on-surface-variant/80 text-[11px]">
            <span>Updated {lastUpdatedTime}</span>
          </div>
        </div>
      </div>

      {/* Slide-over Detail Drawer */}
      <ProspectDetailDrawer
        prospect={selectedProspect}
        onClose={() => setSelectedProspect(null)}
        onUpdateProspect={(updated) => {
          setProspects((prev) => prev.map((p) => (p.id === updated.id ? updated : p)));
          setSelectedProspect(updated);
        }}
        onOpenEmailModal={onOpenEmailModal}
        onSelectRelatedProspect={(id) => {
          const found = prospects.find((p) => p.id === id);
          if (found) {
            setSelectedProspect(found);
          } else {
            prospectService.getProspectById(id).then(setSelectedProspect);
          }
        }}
      />
    </div>
  );
};
