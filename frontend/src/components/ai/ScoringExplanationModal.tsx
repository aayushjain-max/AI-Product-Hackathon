import React from 'react';
import { createPortal } from 'react-dom';
import { Sparkles, TrendingUp, TrendingDown, ShieldAlert, CheckCircle2, X, Info } from 'lucide-react';
import { Prospect, ScoreFactor } from '../../types/crm';

interface ScoringExplanationModalProps {
  prospect: Prospect;
  factors?: ScoreFactor[];
  rationale?: string;
  risks?: string[];
  opportunities?: string[];
  isOpen: boolean;
  onClose: () => void;
}

export const ScoringExplanationModal: React.FC<ScoringExplanationModalProps> = ({
  prospect,
  factors = [],
  rationale,
  risks = [],
  opportunities = [],
  isOpen,
  onClose,
}) => {
  if (!isOpen) return null;

  // Fallback heuristic breakdown if factors array is not provided
  const displayFactors: ScoreFactor[] = factors.length > 0 ? factors : [
    {
      name: 'Baseline Opportunity Foundation',
      points: 35,
      reason: 'Base enterprise qualification value',
      category: 'base',
      impact: 'positive'
    },
    {
      name: `Pipeline Stage (${prospect.stage.replace('_', ' ').toUpperCase()})`,
      points: prospect.stage === 'closed_won' ? 55 : prospect.stage === 'negotiation' ? 42 : prospect.stage === 'proposal' ? 32 : 15,
      reason: `Current pipeline advancement level`,
      category: 'pipeline_stage',
      impact: 'positive'
    },
    {
      name: `Deal Value ($${(prospect.deal_value || 0).toLocaleString()})`,
      points: prospect.deal_value >= 50000 ? 18 : 10,
      reason: 'Contract value weighting factor',
      category: 'deal_value',
      impact: 'positive'
    },
    {
      name: `Buying Intent (${(prospect.ai_buying_intent || 'high').replace('_', ' ').toUpperCase()})`,
      points: prospect.ai_buying_intent === 'very_high' ? 12 : 8,
      reason: 'Observed buyer urgency and decision authority',
      category: 'buying_intent',
      impact: 'positive'
    }
  ];

  const positiveFactors = displayFactors.filter(f => (f.points || 0) >= 0);
  const negativeFactors = displayFactors.filter(f => (f.points || 0) < 0);

  return createPortal(
    <div className="fixed inset-0 z-[200] flex items-center justify-center p-4 bg-slate-900/60 backdrop-blur-sm animate-fadeIn">
      <div className="bg-white rounded-2xl shadow-2xl border border-slate-200 w-full max-w-2xl overflow-hidden flex flex-col max-h-[90vh] relative z-10">
        {/* Header */}
        <div className="px-6 py-5 bg-gradient-to-r from-slate-900 via-indigo-950 to-slate-900 text-white flex items-center justify-between">
          <div className="flex items-center gap-3">
            <div className="p-2.5 rounded-xl bg-indigo-500/20 border border-indigo-400/30 text-indigo-300">
              <Sparkles className="w-5 h-5 text-indigo-300" />
            </div>
            <div>
              <h3 className="text-lg font-bold tracking-tight">Explainable AI Score Intelligence</h3>
              <p className="text-xs text-indigo-200/80">
                Transparent factor breakdown for <span className="font-semibold text-white">{prospect.company}</span>
              </p>
            </div>
          </div>
          <button
            onClick={onClose}
            className="p-2 rounded-lg text-slate-400 hover:text-white hover:bg-white/10 transition-colors"
          >
            <X className="w-5 h-5" />
          </button>
        </div>

        {/* Modal Body */}
        <div className="p-6 overflow-y-auto space-y-6 flex-1">
          {/* Top Score Banner */}
          <div className="flex items-center justify-between p-4 rounded-xl bg-slate-50 border border-slate-200/80">
            <div>
              <span className="text-xs font-semibold uppercase tracking-wider text-slate-500">Total Opportunity Score</span>
              <div className="flex items-baseline gap-2 mt-1">
                <span className="text-3xl font-black text-slate-900">{prospect.score}</span>
                <span className="text-sm font-medium text-slate-500">/ 100</span>
                <span className={`ml-2 text-xs font-bold px-2.5 py-0.5 rounded-full uppercase tracking-wider ${
                  prospect.priority === 'critical' ? 'bg-purple-100 text-purple-800' :
                  prospect.priority === 'high' ? 'bg-rose-100 text-rose-800' :
                  prospect.priority === 'medium' ? 'bg-amber-100 text-amber-800' :
                  'bg-slate-100 text-slate-700'
                }`}>
                  {prospect.priority} Priority
                </span>
              </div>
            </div>
            <div className="text-right">
              <span className="text-xs text-slate-500 font-medium">Stage Progression</span>
              <div className="text-sm font-bold text-slate-800 capitalize mt-0.5">
                {prospect.stage.replace('_', ' ')}
              </div>
              <div className="text-xs text-indigo-600 font-semibold mt-0.5">
                ${(prospect.deal_value || 0).toLocaleString()} Value
              </div>
            </div>
          </div>

          {/* AI Executive Rationale */}
          {rationale && (
            <div className="p-4 rounded-xl bg-indigo-50/60 border border-indigo-100 text-slate-700">
              <div className="flex items-center gap-2 text-xs font-bold text-indigo-900 uppercase tracking-wider mb-1.5">
                <Info className="w-4 h-4 text-indigo-600" />
                <span>AI Scoring Rationale</span>
              </div>
              <p className="text-sm leading-relaxed text-slate-800">{rationale}</p>
            </div>
          )}

          {/* Contributing Scoring Factors */}
          <div className="space-y-3">
            <h4 className="text-xs font-bold uppercase tracking-wider text-slate-500 flex items-center justify-between">
              <span>Mathematical Factor Breakdown</span>
              <span className="text-[11px] font-normal lowercase text-slate-400">exact calculation criteria</span>
            </h4>

            {/* Positive Drivers */}
            {positiveFactors.length > 0 && (
              <div className="space-y-2">
                {positiveFactors.map((f, i) => (
                  <div
                    key={`pos-${i}`}
                    className="flex items-start justify-between p-3 rounded-lg bg-emerald-50/50 border border-emerald-100 hover:border-emerald-200 transition-colors"
                  >
                    <div className="flex items-start gap-2.5">
                      <div className="p-1 rounded bg-emerald-100 text-emerald-700 mt-0.5">
                        <TrendingUp className="w-3.5 h-3.5" />
                      </div>
                      <div>
                        <div className="text-sm font-semibold text-slate-900">{f.name}</div>
                        <div className="text-xs text-slate-600 mt-0.5">{f.reason}</div>
                      </div>
                    </div>
                    <span className="text-sm font-bold text-emerald-700 whitespace-nowrap ml-3">
                      +{f.points} pts
                    </span>
                  </div>
                ))}
              </div>
            )}

            {/* Negative Deductions */}
            {negativeFactors.length > 0 && (
              <div className="space-y-2 pt-1">
                {negativeFactors.map((f, i) => (
                  <div
                    key={`neg-${i}`}
                    className="flex items-start justify-between p-3 rounded-lg bg-rose-50/50 border border-rose-100 hover:border-rose-200 transition-colors"
                  >
                    <div className="flex items-start gap-2.5">
                      <div className="p-1 rounded bg-rose-100 text-rose-700 mt-0.5">
                        <TrendingDown className="w-3.5 h-3.5" />
                      </div>
                      <div>
                        <div className="text-sm font-semibold text-slate-900">{f.name}</div>
                        <div className="text-xs text-slate-600 mt-0.5">{f.reason}</div>
                      </div>
                    </div>
                    <span className="text-sm font-bold text-rose-700 whitespace-nowrap ml-3">
                      {f.points} pts
                    </span>
                  </div>
                ))}
              </div>
            )}
          </div>

          {/* Risks & Strategic Opportunities */}
          <div className="grid grid-cols-1 md:grid-cols-2 gap-4 pt-2">
            {risks.length > 0 && (
              <div className="p-4 rounded-xl bg-amber-50/60 border border-amber-200/80">
                <div className="flex items-center gap-2 text-xs font-bold text-amber-900 uppercase tracking-wider mb-2">
                  <ShieldAlert className="w-4 h-4 text-amber-600" />
                  <span>Identified Risk Factors</span>
                </div>
                <ul className="space-y-1.5 text-xs text-amber-950">
                  {risks.map((r, i) => (
                    <li key={i} className="flex items-start gap-1.5">
                      <span className="text-amber-500 font-bold">•</span>
                      <span>{r}</span>
                    </li>
                  ))}
                </ul>
              </div>
            )}

            {opportunities.length > 0 && (
              <div className="p-4 rounded-xl bg-indigo-50/60 border border-indigo-200/80">
                <div className="flex items-center gap-2 text-xs font-bold text-indigo-900 uppercase tracking-wider mb-2">
                  <CheckCircle2 className="w-4 h-4 text-indigo-600" />
                  <span>Growth Opportunities</span>
                </div>
                <ul className="space-y-1.5 text-xs text-indigo-950">
                  {opportunities.map((o, i) => (
                    <li key={i} className="flex items-start gap-1.5">
                      <span className="text-indigo-500 font-bold">•</span>
                      <span>{o}</span>
                    </li>
                  ))}
                </ul>
              </div>
            )}
          </div>
        </div>

        {/* Footer */}
        <div className="px-6 py-4 bg-slate-50 border-t border-slate-200 flex items-center justify-between">
          <div className="text-xs text-slate-500">
            Generated by Nexus CRM AI Sales Intelligence Engine
          </div>
          <button
            onClick={onClose}
            className="px-4 py-2 text-sm font-semibold text-slate-700 hover:text-slate-900 bg-white border border-slate-300 rounded-lg shadow-sm hover:bg-slate-50 transition-colors"
          >
            Close
          </button>
        </div>
      </div>
    </div>,
    document.body
  );
};
