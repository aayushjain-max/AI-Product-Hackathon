import React from 'react';
import { AlertTriangle, Clock, ArrowRight, ShieldAlert, CheckCircle2 } from 'lucide-react';
import { Prospect, StaleReasonResult } from '../../types/crm';
import { AISourceIndicator } from '../ai/ExplainableBadge';

interface StaleReasonCardProps {
  prospect: Prospect;
  staleData?: StaleReasonResult | null;
  onTakeAction?: (actionText: string) => void;
  className?: string;
}

export const StaleReasonCard: React.FC<StaleReasonCardProps> = ({
  prospect,
  staleData,
  onTakeAction,
  className = '',
}) => {
  if (!prospect.is_stale && !staleData?.is_stale) return null;

  const reason = staleData?.reason || prospect.stale_reason || 'No recent activity or touchpoints recorded.';
  const code = staleData?.reason_code || prospect.stale_reason_code || 'UNANSWERED_STAGNATION';
  const severity = staleData?.severity || prospect.stale_severity || 'high';
  const action = staleData?.recommended_action || prospect.next_action || 'Follow up with stakeholder today';
  const mode = staleData?.analysis_mode || 'llm';
  const model = staleData?.model;

  // Format evidence
  let evidenceObj: Record<string, any> = {};
  if (staleData?.evidence) {
    evidenceObj = staleData.evidence;
  } else if (prospect.stale_evidence) {
    try {
      evidenceObj = typeof prospect.stale_evidence === 'string' ? JSON.parse(prospect.stale_evidence) : prospect.stale_evidence;
    } catch {
      evidenceObj = {};
    }
  }

  const getSeverityBadge = () => {
    switch (severity.toLowerCase()) {
      case 'critical':
        return 'bg-rose-100 text-rose-800 border-rose-300';
      case 'high':
        return 'bg-amber-100 text-amber-800 border-amber-300';
      default:
        return 'bg-amber-50 text-amber-700 border-amber-200';
    }
  };

  return (
    <div className={`p-4 bg-amber-50/70 border border-amber-200/80 rounded-2xl space-y-3 shadow-xs ${className}`}>
      {/* Header */}
      <div className="flex items-center justify-between flex-wrap gap-2">
        <div className="flex items-center gap-2">
          <AlertTriangle className="w-4 h-4 text-amber-600 shrink-0" />
          <h4 className="text-xs font-headline font-bold text-amber-950 uppercase tracking-wider">
            Why is this stale?
          </h4>
          <span className={`text-[10px] font-bold px-2 py-0.5 rounded-full border uppercase ${getSeverityBadge()}`}>
            {severity} Severity
          </span>
        </div>

        <AISourceIndicator mode={mode} model={model} />
      </div>

      {/* Main Reason Statement */}
      <div className="bg-white p-3 rounded-xl border border-amber-200/60 shadow-2xs space-y-1.5">
        <p className="text-xs font-bold text-slate-900 leading-snug">
          {reason}
        </p>

        {/* Evidence Data Points */}
        {Object.keys(evidenceObj).length > 0 && (
          <div className="pt-1.5 border-t border-slate-100 grid grid-cols-2 gap-2 text-[11px] text-slate-600">
            {evidenceObj.days_unanswered && (
              <div>• Unanswered: <strong>{evidenceObj.days_unanswered} days</strong></div>
            )}
            {evidenceObj.days_elapsed && (
              <div>• Elapsed: <strong>{evidenceObj.days_elapsed} days</strong></div>
            )}
            {evidenceObj.meeting_title && (
              <div className="col-span-2 truncate">• Meeting: <em>{evidenceObj.meeting_title}</em></div>
            )}
            {evidenceObj.email_subject && (
              <div className="col-span-2 truncate">• Email: <em>{evidenceObj.email_subject}</em></div>
            )}
          </div>
        )}
      </div>

      {/* Recommended Action CTA */}
      <div className="flex items-center justify-between flex-wrap gap-2 pt-0.5 text-xs">
        <div className="flex items-center gap-1.5 text-slate-700 text-[11px]">
          <ArrowRight className="w-3.5 h-3.5 text-indigo-600 shrink-0" />
          <span>
            Recommended action: <strong>{action}</strong>
          </span>
        </div>

        {onTakeAction && (
          <button
            type="button"
            onClick={() => onTakeAction(action)}
            className="px-2.5 py-1 bg-indigo-600 hover:bg-indigo-700 text-white rounded-lg text-xs font-bold shadow-xs transition-all cursor-pointer"
          >
            Take Action
          </button>
        )}
      </div>
    </div>
  );
};
