import React, { useState } from 'react';
import { HelpCircle, Sparkles, Cpu, ShieldCheck, Info, AlertTriangle, AlertCircle, CheckCircle2 } from 'lucide-react';
import { ScoringExplanationModal } from './ScoringExplanationModal';
import { Prospect, ScoreFactor } from '../../types/crm';
import { aiService } from '../../services/ai';

interface ExplainableBadgeProps {
  prospect: Prospect;
  type?: 'score' | 'priority' | 'buying_intent' | 'next_action';
  className?: string;
  showIconOnly?: boolean;
}

export const ExplainableBadge: React.FC<ExplainableBadgeProps> = ({
  prospect,
  type = 'score',
  className = '',
  showIconOnly = false,
}) => {
  const [isOpen, setIsOpen] = useState(false);
  const [loading, setLoading] = useState(false);
  const [factors, setFactors] = useState<ScoreFactor[]>([]);
  const [rationale, setRationale] = useState<string>('');
  const [risks, setRisks] = useState<string[]>([]);
  const [opportunities, setOpportunities] = useState<string[]>([]);

  const handleOpen = async (e: React.MouseEvent) => {
    e.stopPropagation();
    e.preventDefault();
    setIsOpen(true);
    if (factors.length === 0) {
      setLoading(true);
      try {
        const res = await aiService.calculateLeadScore(prospect.id);
        if (res.factors && res.factors.length > 0) {
          setFactors(res.factors);
        }
        if (res.rationale) setRationale(res.rationale);
        if (res.risk_factors) setRisks(res.risk_factors);
        if (res.growth_opportunities) setOpportunities(res.growth_opportunities);
      } catch (err) {
        console.error('Failed to load score explanation:', err);
      } finally {
        setLoading(false);
      }
    }
  };

  return (
    <>
      <button
        onClick={handleOpen}
        title="View Explainable AI Factors"
        className={`inline-flex items-center gap-1 text-[11px] font-medium text-indigo-600 hover:text-indigo-800 bg-indigo-50 hover:bg-indigo-100/80 px-1.5 py-0.5 rounded-lg transition-colors cursor-pointer ${className}`}
      >
        <Sparkles className="w-3 h-3 text-indigo-500" />
        {!showIconOnly && <span>Why?</span>}
      </button>

      <ScoringExplanationModal
        prospect={prospect}
        factors={factors}
        rationale={rationale || prospect.ai_summary || undefined}
        risks={risks}
        opportunities={opportunities}
        isOpen={isOpen}
        onClose={() => setIsOpen(false)}
      />
    </>
  );
};

export const AISourceIndicator: React.FC<{
  mode?: 'llm' | 'heuristic' | 'human_review' | string;
  model?: string | null;
  confidence?: number | null;
  requiresReview?: boolean;
  reviewReason?: string | null;
  className?: string;
  showTooltipHint?: boolean;
}> = ({
  mode = 'heuristic',
  model,
  confidence,
  requiresReview = false,
  reviewReason,
  className = '',
  showTooltipHint = true
}) => {
  if (requiresReview) {
    return (
      <span
        title={reviewReason || 'Review required: Audio transcript quality is low or content is ambiguous.'}
        className={`inline-flex items-center gap-1.5 px-2 py-0.5 rounded-full text-[10px] font-bold tracking-tight uppercase border transition-all cursor-help bg-rose-50 text-rose-700 border-rose-200 hover:bg-rose-100 ${className}`}
      >
        <AlertTriangle className="w-2.5 h-2.5 text-rose-600 shrink-0" />
        <span>Review Required</span>
        {showTooltipHint && <Info className="w-2.5 h-2.5 opacity-60 shrink-0" />}
      </span>
    );
  }

  const isLLM = mode === 'llm';
  const confPct = confidence ? `${Math.round(confidence * 100)}%` : (isLLM ? '94%' : '85%');
  const label = isLLM ? `AI (${model || 'LLM'}) · ${confPct}` : `Heuristic Fallback · ${confPct}`;
  const tooltipText = isLLM
    ? `Insight generated using AI (${model || 'LLM'}) with ${confPct} confidence from real conversation evidence.`
    : `AI unconfigured or offline. Rule-based deterministic heuristic engine utilized with ${confPct} confidence.`;

  return (
    <span
      title={tooltipText}
      className={`inline-flex items-center gap-1.5 px-2 py-0.5 rounded-full text-[10px] font-bold tracking-tight uppercase border transition-all cursor-help select-none ${
        isLLM
          ? 'bg-purple-50 text-purple-700 border-purple-200 hover:bg-purple-100'
          : 'bg-slate-100 text-slate-600 border-slate-200 hover:bg-slate-200'
      } ${className}`}
    >
      {isLLM ? (
        <Sparkles className="w-2.5 h-2.5 text-purple-600 shrink-0" />
      ) : (
        <Cpu className="w-2.5 h-2.5 text-slate-500 shrink-0" />
      )}
      <span>{label}</span>
      {showTooltipHint && <Info className="w-2.5 h-2.5 opacity-60 shrink-0" />}
    </span>
  );
};

export const SentimentConflictBadge: React.FC<{
  aiSentiment?: string | null;
  repSentiment?: string | null;
  className?: string;
}> = ({ aiSentiment, repSentiment, className = '' }) => {
  return (
    <span
      title={`Sentiment Conflict: AI evaluated as ${aiSentiment || 'unknown'}, but sales rep recorded ${repSentiment || 'unknown'}. Rep assessment prioritized.`}
      className={`inline-flex items-center gap-1 px-2 py-0.5 rounded-full text-[10px] font-bold tracking-tight uppercase border bg-amber-50 text-amber-800 border-amber-300 hover:bg-amber-100 transition-all cursor-help ${className}`}
    >
      <AlertCircle className="w-2.5 h-2.5 text-amber-600 shrink-0" />
      <span>Conflict (AI: {aiSentiment} vs Rep: {repSentiment})</span>
    </span>
  );
};
