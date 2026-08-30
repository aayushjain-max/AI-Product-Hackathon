import React, { useState, useEffect, useMemo } from 'react';
import { createPortal } from 'react-dom';
import { Prospect, PipelineStage, PriorityLevel } from '../../types/crm';
import { prospectService } from '../../services/prospects';
import { syncEngine, emitDataChange } from '../../services/sync';
import { ProspectDetailDrawer } from '../prospects/ProspectDetailDrawer';
import { ExplainableBadge } from '../ai/ExplainableBadge';
import { Sparkles, Trophy, XCircle, Search, Plus, Filter, ArrowRight, DollarSign, ChevronDown, Layers } from 'lucide-react';

interface PipelineViewProps {
  onOpenProspect?: (prospect: Prospect) => void;
  onOpenCreateModal?: () => void;
  onOpenEmailModal?: (prospect?: Prospect) => void;
}

type PipelineCategory = 'enterprise' | 'strategic' | 'midmarket' | 'all';

interface PipelineOption {
  id: PipelineCategory;
  name: string;
  shortName: string;
  description: string;
}

const pipelineOptions: PipelineOption[] = [
  {
    id: 'enterprise',
    name: 'Enterprise Sales Pipeline',
    shortName: 'Enterprise Sales',
    description: 'Core commercial revenue pipeline across enterprise accounts',
  },
  {
    id: 'strategic',
    name: 'Strategic Accounts (>$50k)',
    shortName: 'Strategic Deals',
    description: 'High-value enterprise opportunities exceeding $50,000 in committed value',
  },
  {
    id: 'midmarket',
    name: 'Mid-Market & Inbound Pipeline',
    shortName: 'Mid-Market',
    description: 'High-velocity inbound prospects and scaling corporate accounts',
  },
  {
    id: 'all',
    name: 'All Commercial Opportunities',
    shortName: 'All Opportunities',
    description: 'Comprehensive pipeline overview across all active deal stages',
  },
];

export const PipelineView: React.FC<PipelineViewProps> = ({ onOpenProspect, onOpenCreateModal, onOpenEmailModal }) => {
  const [prospects, setProspects] = useState<Prospect[]>([]);
  const [loading, setLoading] = useState(false);
  const [searchQuery, setSearchQuery] = useState('');
  const [selectedPipelineId, setSelectedPipelineId] = useState<PipelineCategory>('enterprise');
  const [selectedProspectForModal, setSelectedProspectForModal] = useState<Prospect | null>(null);
  const [newDealModalOpen, setNewDealModalOpen] = useState(false);
  const [newDealStage, setNewDealStage] = useState<PipelineStage>('lead');
  const [newDealForm, setNewDealForm] = useState({
    first_name: '',
    last_name: '',
    company: '',
    email: '',
    phone: '',
    deal_value: 45000,
    notes: '',
  });
  const [isSavingDeal, setIsSavingDeal] = useState(false);
  const [dealError, setDealError] = useState<string | null>(null);
  const [draggedProspectId, setDraggedProspectId] = useState<number | null>(null);
  const [dragOverCol, setDragOverCol] = useState<PipelineStage | null>(null);

  // Closed Lost Modal State
  const [lostModalOpen, setLostModalOpen] = useState(false);
  const [pendingLostProspectId, setPendingLostProspectId] = useState<number | null>(null);
  const [lostReason, setLostReason] = useState('Budget freeze / competitor evaluation');

  // Exact 7 Standardized Stages
  const columns: { id: PipelineStage; label: string; bgBadge: string }[] = [
    { id: 'lead', label: 'Lead', bgBadge: 'bg-slate-100 text-slate-700' },
    { id: 'contacted', label: 'Contacted', bgBadge: 'bg-blue-100 text-blue-800' },
    { id: 'qualified', label: 'Qualified', bgBadge: 'bg-indigo-100 text-indigo-800' },
    { id: 'proposal', label: 'Proposal', bgBadge: 'bg-purple-100 text-purple-800' },
    { id: 'negotiation', label: 'Negotiation', bgBadge: 'bg-amber-100 text-amber-800' },
    { id: 'closed_won', label: 'Closed Won', bgBadge: 'bg-emerald-100 text-emerald-800' },
    { id: 'closed_lost', label: 'Closed Lost', bgBadge: 'bg-rose-100 text-rose-800' },
  ];

  const fetchLiveProspects = async () => {
    try {
      setLoading(true);
      const res = await prospectService.getProspects({ page_size: 100 });
      setProspects(res.items || []);
    } catch (err) {
      console.error('[PipelineView fetch error]:', err);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    fetchLiveProspects();

    const unsubscribe = syncEngine.subscribe((event) => {
      if (
        event.type === 'MUTATION_PROSPECTS' ||
        event.type === 'DATA_MUTATED' ||
        event.type === 'POLL_TICK'
      ) {
        fetchLiveProspects();
      }
    });

    return () => {
      unsubscribe();
    };
  }, []);

  const activePipeline = useMemo(() => {
    return pipelineOptions.find((p) => p.id === selectedPipelineId) || pipelineOptions[0];
  }, [selectedPipelineId]);

  const handleCreateDealSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!newDealForm.company.trim() || !newDealForm.email.trim()) {
      setDealError('Please provide both Company Name and Email Address.');
      return;
    }

    try {
      setIsSavingDeal(true);
      setDealError(null);
      const firstName = newDealForm.first_name.trim() || newDealForm.company.split(' ')[0] || 'Lead';
      const lastName = newDealForm.last_name.trim() || 'Contact';

      await prospectService.createProspect({
        first_name: firstName,
        last_name: lastName,
        company: newDealForm.company,
        email: newDealForm.email,
        phone: newDealForm.phone || '+1 (555) 019-2831',
        deal_value: Number(newDealForm.deal_value) || 10000,
        stage: newDealStage,
        priority: Number(newDealForm.deal_value) >= 80000 ? 'critical' : Number(newDealForm.deal_value) >= 40000 ? 'high' : 'medium',
        notes: newDealForm.notes || 'Pipeline deal opportunity created.',
      });

      emitDataChange('prospects');
      setNewDealModalOpen(false);
      setNewDealForm({
        first_name: '',
        last_name: '',
        company: '',
        email: '',
        phone: '',
        deal_value: 45000,
        notes: '',
      });
      await fetchLiveProspects();
    } catch (err: any) {
      console.error('[Failed to create deal]:', err);
      setDealError(err?.message || 'Failed to create pipeline deal');
    } finally {
      setIsSavingDeal(false);
    }
  };

  const executeStageUpdate = async (targetId: number, targetStage: PipelineStage, reason?: string) => {
    // Immediate Optimistic UI update
    setProspects((prev) =>
      prev.map((p) => {
        if (p.id === targetId) {
          const notesAppend = reason ? `${p.notes ? p.notes + ' | ' : ''}Closed Lost Reason: ${reason}` : p.notes;
          return { ...p, stage: targetStage, notes: notesAppend };
        }
        return p;
      })
    );

    try {
      const updatePayload: any = { stage: targetStage };
      if (reason) {
        const found = prospects.find((p) => p.id === targetId);
        updatePayload.notes = found?.notes ? `${found.notes}\nClosed Lost Reason: ${reason}` : `Closed Lost Reason: ${reason}`;
      }
      await prospectService.updateProspect(targetId, updatePayload);
      emitDataChange('prospects');
    } catch (err) {
      console.error('[Stage update error]:', err);
      fetchLiveProspects();
    }
  };

  const handleDrop = async (colId: PipelineStage) => {
    if (!draggedProspectId) return;
    const prospectToMove = prospects.find((p) => p.id === draggedProspectId);
    if (!prospectToMove || prospectToMove.stage === colId) {
      setDraggedProspectId(null);
      setDragOverCol(null);
      return;
    }

    if (colId === 'closed_lost') {
      setPendingLostProspectId(draggedProspectId);
      setLostModalOpen(true);
      setDraggedProspectId(null);
      setDragOverCol(null);
      return;
    }

    const currentTargetId = draggedProspectId;
    setDraggedProspectId(null);
    setDragOverCol(null);
    await executeStageUpdate(currentTargetId, colId);
  };

  const confirmClosedLost = async () => {
    if (pendingLostProspectId) {
      await executeStageUpdate(pendingLostProspectId, 'closed_lost', lostReason);
    }
    setLostModalOpen(false);
    setPendingLostProspectId(null);
  };

  // Pipeline Filtering by category
  const categoryProspects = useMemo(() => {
    return prospects.filter((p) => {
      if (selectedPipelineId === 'strategic') {
        return (p.deal_value || 0) >= 50000;
      }
      if (selectedPipelineId === 'midmarket') {
        return (p.deal_value || 0) < 50000;
      }
      return true;
    });
  }, [prospects, selectedPipelineId]);

  // Pipeline Calculations
  const activeDeals = categoryProspects.filter((p) => p.stage !== 'closed_lost');
  const activePipelineValue = activeDeals.reduce((sum, p) => sum + (p.deal_value || 0), 0);
  const wonDeals = categoryProspects.filter((p) => p.stage === 'closed_won');
  const wonValue = wonDeals.reduce((sum, p) => sum + (p.deal_value || 0), 0);
  const lostDeals = categoryProspects.filter((p) => p.stage === 'closed_lost');
  const closedCount = wonDeals.length + lostDeals.length;
  const winRate = closedCount > 0 ? Math.round((wonDeals.length / closedCount) * 100) : 0;

  const filteredProspects = categoryProspects.filter((p) => {
    const query = searchQuery.toLowerCase();
    return (
      p.company.toLowerCase().includes(query) ||
      `${p.first_name} ${p.last_name}`.toLowerCase().includes(query) ||
      p.email.toLowerCase().includes(query)
    );
  });

  const getPriorityBadgeClass = (priority: PriorityLevel) => {
    switch (priority) {
      case 'critical':
        return 'bg-purple-100 text-purple-800 border border-purple-200';
      case 'high':
        return 'bg-rose-100 text-rose-800 border border-rose-200';
      case 'medium':
        return 'bg-amber-100 text-amber-800 border border-amber-200';
      case 'low':
        return 'bg-slate-100 text-slate-700 border border-slate-200';
      default:
        return 'bg-slate-100 text-slate-700';
    }
  };

  return (
    <div className="flex-1 flex flex-col h-full min-h-0 bg-surface-container-low overflow-hidden animate-fadeIn">
      {/* Top Pipeline Stats & Dynamic Header */}
      <div className="p-4 sm:p-5 border-b border-outline-variant/60 bg-surface flex flex-col lg:flex-row lg:items-center justify-between gap-4 shrink-0">
        <div>
          {/* Breadcrumb Navigation */}
          <div className="flex items-center gap-1.5 text-xs text-on-surface-variant mb-1 font-medium">
            <span>Pipelines</span>
            <span>/</span>
            <span className="text-primary font-bold">{activePipeline.shortName}</span>
          </div>

          <div className="flex items-center gap-3 flex-wrap">
            {/* Dynamic Page Heading */}
            <h1 className="text-xl font-headline font-bold text-on-surface">
              {activePipeline.name}
            </h1>

            {/* Pipeline Category Switcher */}
            <div className="relative inline-flex items-center">
              <select
                value={selectedPipelineId}
                onChange={(e) => setSelectedPipelineId(e.target.value as PipelineCategory)}
                className="text-xs font-bold pl-2.5 pr-7 py-1 rounded-xl border border-outline-variant bg-surface-container-low text-on-surface focus:outline-none focus:ring-2 focus:ring-primary/20 cursor-pointer shadow-2xs"
                title="Switch Pipeline View"
              >
                {pipelineOptions.map((opt) => (
                  <option key={opt.id} value={opt.id}>
                    {opt.name}
                  </option>
                ))}
              </select>
            </div>

            <div className="flex items-center gap-2">
              <span className="px-3 py-1 bg-indigo-50 text-indigo-700 text-xs font-bold rounded-full border border-indigo-200">
                ${activePipelineValue.toLocaleString()} Active Pipeline
              </span>
              <span className="px-3 py-1 bg-emerald-50 text-emerald-700 text-xs font-bold rounded-full border border-emerald-200">
                ${wonValue.toLocaleString()} Won ({winRate}% Win Rate)
              </span>
            </div>
          </div>

          <p className="text-xs text-on-surface-variant mt-1">
            {activePipeline.description}. Drag and drop opportunities across 7 pipeline stages.
          </p>
        </div>

        <div className="flex items-center gap-2.5 shrink-0 flex-wrap sm:flex-nowrap">
          <div className="relative w-44 sm:w-56 shrink-0">
            <Search className="w-3.5 h-3.5 absolute left-3 top-1/2 -translate-y-1/2 text-slate-400" />
            <input
              className="w-full pl-8 pr-3 py-1.5 text-xs border border-outline-variant rounded-xl bg-surface-container-low focus:outline-none focus:ring-2 focus:ring-primary/20 focus:border-primary"
              placeholder="Search deals..."
              type="text"
              value={searchQuery}
              onChange={(e) => setSearchQuery(e.target.value)}
            />
          </div>

          <button
            type="button"
            onClick={() => {
              setNewDealStage('lead');
              setNewDealModalOpen(true);
            }}
            className="inline-flex items-center justify-center gap-1.5 px-3 py-1.5 bg-primary hover:bg-primary/90 text-on-primary text-xs font-bold rounded-xl shadow-xs transition-all active:scale-95 whitespace-nowrap shrink-0 cursor-pointer"
          >
            <Plus className="w-3.5 h-3.5 font-bold" />
            <span>Create Deal</span>
          </button>
        </div>
      </div>

      {/* 7-Column Kanban Grid */}
      <main className="flex-1 min-h-0 p-4 overflow-x-auto overflow-y-hidden">
        <div className="flex gap-3 h-full min-w-[1440px]">
          {columns.map((col) => {
            const colProspects = filteredProspects.filter((p) => p.stage === col.id);
            const colTotal = colProspects.reduce((sum, p) => sum + (p.deal_value || 0), 0);
            const isOver = dragOverCol === col.id;
            const isWonCol = col.id === 'closed_won';
            const isLostCol = col.id === 'closed_lost';

            return (
              <div
                key={col.id}
                onDragOver={(e) => {
                  e.preventDefault();
                  setDragOverCol(col.id);
                }}
                onDragLeave={() => setDragOverCol(null)}
                onDrop={() => handleDrop(col.id)}
                className={`flex-1 flex flex-col min-w-[210px] max-w-[240px] h-full rounded-xl p-3 border transition-all duration-150 ${
                  isOver
                    ? 'border-indigo-500 bg-indigo-50/50 shadow-md ring-2 ring-indigo-500/20'
                    : isWonCol
                    ? 'bg-emerald-50/30 border-emerald-200/70'
                    : isLostCol
                    ? 'bg-rose-50/20 border-rose-200/70'
                    : 'bg-surface/90 border-slate-200/80'
                }`}
              >
                {/* Column Header */}
                <div className="flex justify-between items-start mb-2.5 pb-2 border-b border-slate-200/60">
                  <div>
                    <h3 className="text-xs font-bold text-slate-800 uppercase tracking-wider flex items-center gap-1.5">
                      {isWonCol && <Trophy className="w-3 h-3 text-emerald-600" />}
                      {isLostCol && <XCircle className="w-3 h-3 text-rose-500" />}
                      <span>{col.label}</span>
                      <span className="text-[10px] font-bold bg-slate-100 text-slate-700 px-1.5 py-0.2 rounded-full">
                        {colProspects.length}
                      </span>
                    </h3>
                    <div className={`text-xs font-bold mt-0.5 ${isWonCol ? 'text-emerald-700' : isLostCol ? 'text-slate-500 line-through' : 'text-indigo-600'}`}>
                      ${colTotal.toLocaleString()}
                    </div>
                  </div>
                  <button
                    type="button"
                    onClick={() => {
                      setNewDealStage(col.id);
                      setNewDealModalOpen(true);
                    }}
                    title={`Add deal to ${col.label}`}
                    className="p-1 text-slate-400 hover:text-indigo-600 hover:bg-slate-100 rounded-lg transition-colors"
                  >
                    <Plus className="w-3.5 h-3.5" />
                  </button>
                </div>

                {/* Column Cards Container */}
                <div className="flex-1 space-y-2.5 overflow-y-auto pr-1">
                  {colProspects.length === 0 && (
                    <div className="border-2 border-dashed border-slate-200 rounded-lg p-5 text-center text-slate-400 text-xs my-2">
                      Drop here
                    </div>
                  )}

                  {colProspects.map((prospect) => {
                    const isWon = prospect.stage === 'closed_won';
                    const isLost = prospect.stage === 'closed_lost';

                    return (
                      <div
                        key={prospect.id}
                        draggable
                        onDragStart={() => setDraggedProspectId(prospect.id)}
                        onClick={() => {
                          if (onOpenProspect) {
                            onOpenProspect(prospect);
                          } else {
                            setSelectedProspectForModal(prospect);
                          }
                        }}
                        className={`p-3 rounded-xl shadow-xs border cursor-grab hover:shadow-md transition-all space-y-2 group bg-white ${
                          isWon
                            ? 'border-emerald-300 bg-emerald-50/20'
                            : isLost
                            ? 'border-slate-200 opacity-75 bg-slate-50'
                            : 'border-slate-200 hover:border-indigo-300'
                        }`}
                      >
                        <div className="flex justify-between items-start gap-1.5">
                          <span className={`text-[10px] font-bold px-2 py-0.5 rounded-md uppercase ${getPriorityBadgeClass(prospect.priority)}`}>
                            {prospect.priority}
                          </span>
                          <span className="text-xs font-bold text-slate-900">
                            ${(prospect.deal_value || 0).toLocaleString()}
                          </span>
                        </div>

                        <div>
                          <h4 className="text-xs font-bold text-slate-900 group-hover:text-indigo-600 transition-colors leading-snug">
                            {prospect.company}
                          </h4>
                          <p className="text-[11px] text-slate-500 truncate mt-0.5">
                            {prospect.first_name} {prospect.last_name} ({prospect.title || 'Contact'})
                          </p>
                        </div>

                        {prospect.next_action_recommendation && (
                          <div className="p-2 bg-indigo-50/60 rounded-lg text-[10px] text-indigo-900 leading-tight">
                            <strong>Next:</strong> {prospect.next_action_recommendation.slice(0, 50)}...
                          </div>
                        )}

                        <div className="flex items-center justify-between pt-1 text-[11px] text-slate-400">
                          <span className="flex items-center gap-1">
                            <Sparkles className="w-3 h-3 text-indigo-600" />
                            <strong className="text-indigo-700 font-bold">{prospect.score}</strong>
                          </span>
                          <span className="text-[10px] capitalize text-slate-500">
                            {prospect.industry || 'Technology'}
                          </span>
                        </div>
                      </div>
                    );
                  })}
                </div>
              </div>
            );
          })}
        </div>
      </main>

      {/* Modal: New Opportunity */}
      {newDealModalOpen && createPortal(
        <div className="fixed inset-0 z-[200] bg-slate-950/60 backdrop-blur-xs flex items-center justify-center p-4">
          <div className="bg-white rounded-2xl shadow-2xl max-w-md w-full p-6 border border-slate-200 space-y-4 animate-in fade-in duration-150 relative z-10">
            <div className="flex items-center justify-between border-b border-slate-100 pb-3">
              <h3 className="font-headline font-bold text-base text-slate-900">
                Create Deal in {columns.find((c) => c.id === newDealStage)?.label}
              </h3>
              <button
                onClick={() => setNewDealModalOpen(false)}
                className="text-slate-400 hover:text-slate-600 p-1 cursor-pointer"
              >
                ✕
              </button>
            </div>

            {dealError && (
              <div className="p-3 bg-rose-50 text-rose-700 text-xs rounded-xl border border-rose-200">
                {dealError}
              </div>
            )}

            <form onSubmit={handleCreateDealSubmit} className="space-y-3 text-xs">
              <div>
                <label className="block font-bold text-slate-700 mb-1">Company Name *</label>
                <input
                  type="text"
                  required
                  placeholder="e.g. Apex Global"
                  value={newDealForm.company}
                  onChange={(e) => setNewDealForm({ ...newDealForm, company: e.target.value })}
                  className="w-full px-3 py-2 border border-slate-200 rounded-xl bg-slate-50 focus:bg-white focus:outline-none focus:ring-2 focus:ring-indigo-500"
                />
              </div>

              <div className="grid grid-cols-2 gap-2">
                <div>
                  <label className="block font-bold text-slate-700 mb-1">First Name</label>
                  <input
                    type="text"
                    placeholder="Contact First Name"
                    value={newDealForm.first_name}
                    onChange={(e) => setNewDealForm({ ...newDealForm, first_name: e.target.value })}
                    className="w-full px-3 py-2 border border-slate-200 rounded-xl bg-slate-50 focus:bg-white focus:outline-none focus:ring-2 focus:ring-indigo-500"
                  />
                </div>
                <div>
                  <label className="block font-bold text-slate-700 mb-1">Last Name</label>
                  <input
                    type="text"
                    placeholder="Contact Last Name"
                    value={newDealForm.last_name}
                    onChange={(e) => setNewDealForm({ ...newDealForm, last_name: e.target.value })}
                    className="w-full px-3 py-2 border border-slate-200 rounded-xl bg-slate-50 focus:bg-white focus:outline-none focus:ring-2 focus:ring-indigo-500"
                  />
                </div>
              </div>

              <div>
                <label className="block font-bold text-slate-700 mb-1">Work Email *</label>
                <input
                  type="email"
                  required
                  placeholder="executive@company.com"
                  value={newDealForm.email}
                  onChange={(e) => setNewDealForm({ ...newDealForm, email: e.target.value })}
                  className="w-full px-3 py-2 border border-slate-200 rounded-xl bg-slate-50 focus:bg-white focus:outline-none focus:ring-2 focus:ring-indigo-500"
                />
              </div>

              <div className="grid grid-cols-2 gap-2">
                <div>
                  <label className="block font-bold text-slate-700 mb-1">Deal Value ($)</label>
                  <input
                    type="number"
                    min="1000"
                    step="1000"
                    value={newDealForm.deal_value}
                    onChange={(e) => setNewDealForm({ ...newDealForm, deal_value: Number(e.target.value) })}
                    className="w-full px-3 py-2 border border-slate-200 rounded-xl bg-slate-50 focus:bg-white focus:outline-none focus:ring-2 focus:ring-indigo-500"
                  />
                </div>
                <div>
                  <label className="block font-bold text-slate-700 mb-1">Pipeline Stage</label>
                  <select
                    value={newDealStage}
                    onChange={(e) => setNewDealStage(e.target.value as PipelineStage)}
                    className="w-full px-3 py-2 border border-slate-200 rounded-xl bg-slate-50 focus:bg-white focus:outline-none focus:ring-2 focus:ring-indigo-500"
                  >
                    {columns.map((c) => (
                      <option key={c.id} value={c.id}>{c.label}</option>
                    ))}
                  </select>
                </div>
              </div>

              <div className="flex justify-end gap-2 pt-2 border-t border-slate-100">
                <button
                  type="button"
                  onClick={() => setNewDealModalOpen(false)}
                  className="px-3 py-1.5 text-slate-600 hover:bg-slate-100 rounded-xl cursor-pointer"
                >
                  Cancel
                </button>
                <button
                  type="submit"
                  disabled={isSavingDeal}
                  className="px-4 py-1.5 bg-indigo-600 text-white font-bold rounded-xl shadow-sm hover:bg-indigo-700 disabled:opacity-50 cursor-pointer"
                >
                  {isSavingDeal ? 'Saving...' : 'Create Deal'}
                </button>
              </div>
            </form>
          </div>
        </div>,
        document.body
      )}

      {/* Modal: Closed Lost Reason */}
      {lostModalOpen && createPortal(
        <div className="fixed inset-0 z-[200] bg-slate-950/60 backdrop-blur-xs flex items-center justify-center p-4">
          <div className="bg-white rounded-2xl shadow-2xl max-w-md w-full p-6 border border-slate-200 space-y-4 animate-in fade-in duration-150 relative z-10">
            <div className="flex items-center gap-2 text-rose-600">
              <XCircle className="w-5 h-5" />
              <h3 className="font-headline font-bold text-base text-slate-900">Mark Opportunity Closed Lost</h3>
            </div>

            <p className="text-xs text-slate-600 leading-relaxed">
              Recording a loss reason helps AI intelligence analyze competitor win/loss patterns and improve future opportunity probability.
            </p>

            <div className="space-y-2 text-xs">
              <label className="block font-bold text-slate-700">Reason for Loss</label>
              <select
                value={lostReason}
                onChange={(e) => setLostReason(e.target.value)}
                className="w-full px-3 py-2 border border-slate-200 rounded-xl bg-slate-50 focus:outline-none focus:ring-2 focus:ring-rose-500"
              >
                <option value="Competitor selected (Pricing / TCO)">Competitor selected (Pricing / TCO)</option>
                <option value="Budget freeze / Project cancelled">Budget freeze / Project cancelled</option>
                <option value="Missing security certification">Missing security certification</option>
                <option value="Lack of internal champion">Lack of internal champion</option>
                <option value="Timing / Postponed to next fiscal year">Timing / Postponed to next fiscal year</option>
              </select>
            </div>

            <div className="flex justify-end gap-2 pt-2 border-t border-slate-100">
              <button
                type="button"
                onClick={() => setLostModalOpen(false)}
                className="px-3 py-1.5 text-slate-600 hover:bg-slate-100 rounded-xl text-xs font-semibold cursor-pointer"
              >
                Cancel
              </button>
              <button
                type="button"
                onClick={confirmClosedLost}
                className="px-4 py-1.5 bg-rose-600 text-white font-bold rounded-xl shadow-sm hover:bg-rose-700 text-xs cursor-pointer"
              >
                Confirm Closed Lost
              </button>
            </div>
          </div>
        </div>,
        document.body
      )}

      {/* Prospect Slide-over Modal */}
      {selectedProspectForModal && (
        <ProspectDetailDrawer
          prospect={selectedProspectForModal}
          onClose={() => setSelectedProspectForModal(null)}
          onUpdateProspect={(updated) => {
            setProspects((prev) => prev.map((p) => (p.id === updated.id ? updated : p)));
            setSelectedProspectForModal(updated);
          }}
          onOpenEmailModal={onOpenEmailModal}
        />
      )}
    </div>
  );
};
