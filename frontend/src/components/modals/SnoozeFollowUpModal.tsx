import React, { useState } from 'react';
import { createPortal } from 'react-dom';
import { Clock, Calendar, X, Sparkles, Check } from 'lucide-react';
import { Prospect, FollowUpRecommendationResponse } from '../../types/crm';
import { followUpService } from '../../services/followUp';

interface SnoozeFollowUpModalProps {
  isOpen: boolean;
  prospect: Prospect | null;
  recommendation?: FollowUpRecommendationResponse | null;
  onClose: () => void;
  onSnoozed: (snoozeUntilStr: string) => void;
}

export const SnoozeFollowUpModal: React.FC<SnoozeFollowUpModalProps> = ({
  isOpen,
  prospect,
  recommendation,
  onClose,
  onSnoozed,
}) => {
  const getTomorrowDate = () => {
    const d = new Date();
    d.setDate(d.getDate() + 1);
    return d.toISOString().split('T')[0];
  };

  const [selectedPreset, setSelectedPreset] = useState<'later_today' | 'tomorrow' | '3days' | 'nextweek' | 'custom'>('tomorrow');
  const [customDate, setCustomDate] = useState<string>(getTomorrowDate());
  const [customTime, setCustomTime] = useState<string>('09:00');
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState<string | null>(null);

  if (!isOpen || !prospect) return null;

  const handleSnooze = async () => {
    setSaving(true);
    setError(null);

    try {
      let snoozeUntilIso: string | undefined;

      if (selectedPreset === 'custom') {
        const [year, month, day] = customDate.split('-').map(Number);
        const [hours, minutes] = customTime.split(':').map(Number);
        const targetDate = new Date(year, month - 1, day, hours || 9, minutes || 0);
        snoozeUntilIso = targetDate.toISOString();
      }

      const recId = recommendation?.recommendation_id;
      if (recId) {
        await followUpService.snoozeRecommendation(recId, {
          preset: selectedPreset,
          snooze_until: snoozeUntilIso,
        });
      } else {
        // Fallback if no recommendation id yet
        await followUpService.snoozeRecommendation(prospect.id, {
          preset: selectedPreset,
          snooze_until: snoozeUntilIso,
        });
      }

      onSnoozed(snoozeUntilIso || selectedPreset);
      onClose();
    } catch (err: any) {
      console.error('[SnoozeFollowUpModal failed]:', err);
      setError(err?.message || 'Failed to snooze follow-up recommendation');
    } finally {
      setSaving(false);
    }
  };

  const presets = [
    {
      id: 'later_today' as const,
      label: 'Later Today',
      subtitle: '+4 hours from now',
      badge: 'Quick Pause',
    },
    {
      id: 'tomorrow' as const,
      label: 'Tomorrow Morning',
      subtitle: 'Tomorrow at 9:00 AM',
      badge: 'Recommended',
    },
    {
      id: '3days' as const,
      label: 'In 3 Days',
      subtitle: 'Re-evaluates urgency after 72h',
      badge: 'Standard',
    },
    {
      id: 'nextweek' as const,
      label: 'Next Week',
      subtitle: 'Next Monday at 9:00 AM',
      badge: 'Cool Off',
    },
    {
      id: 'custom' as const,
      label: 'Custom Date & Time',
      subtitle: 'Select exact date & time',
      badge: 'Precise',
    },
  ];

  return createPortal(
    <div className="fixed inset-0 z-[200] flex items-center justify-center p-4 bg-slate-950/70 backdrop-blur-md animate-in fade-in duration-150">
      <div
        className="w-full max-w-md bg-white rounded-2xl shadow-2xl border border-slate-200 overflow-hidden flex flex-col animate-in zoom-in-95 duration-200"
        onClick={(e) => e.stopPropagation()}
      >
        {/* Header */}
        <div className="px-5 py-4 border-b border-slate-100 flex items-center justify-between bg-slate-50/50">
          <div className="flex items-center gap-2.5">
            <div className="w-8 h-8 rounded-xl bg-amber-50 border border-amber-200 flex items-center justify-center text-amber-600">
              <Clock className="w-4 h-4" />
            </div>
            <div>
              <h3 className="text-sm font-headline font-bold text-slate-900">
                Snooze Follow-Up Recommendation
              </h3>
              <p className="text-[11px] text-slate-500 truncate max-w-[260px]">
                {prospect.first_name} {prospect.last_name} ({prospect.company})
              </p>
            </div>
          </div>
          <button
            onClick={onClose}
            className="p-1 text-slate-400 hover:text-slate-700 hover:bg-slate-100 rounded-lg transition-colors cursor-pointer"
          >
            <X className="w-4 h-4" />
          </button>
        </div>

        {/* Content */}
        <div className="p-5 space-y-4">
          <div className="p-3 bg-amber-50/70 border border-amber-200/80 rounded-xl text-xs text-amber-900 flex items-start gap-2">
            <Sparkles className="w-4 h-4 text-amber-600 shrink-0 mt-0.5" />
            <p className="leading-relaxed text-[11px]">
              Snoozing pauses this recommendation from your active queue until the scheduled time. When expired, the AI agent will automatically recalculate urgency and surface the latest next step.
            </p>
          </div>

          {error && (
            <div className="p-2.5 bg-rose-50 border border-rose-200 text-rose-800 rounded-xl text-xs font-medium">
              {error}
            </div>
          )}

          {/* Preset Buttons */}
          <div className="space-y-1.5">
            <label className="block text-[10px] font-headline font-bold uppercase tracking-wider text-slate-500">
              Select Snooze Duration
            </label>
            <div className="grid grid-cols-1 gap-1.5">
              {presets.map((p) => {
                const isSelected = selectedPreset === p.id;
                return (
                  <button
                    key={p.id}
                    type="button"
                    onClick={() => setSelectedPreset(p.id)}
                    className={`px-3 py-2.5 rounded-xl border text-left flex items-center justify-between transition-all cursor-pointer ${
                      isSelected
                        ? 'bg-amber-50/60 border-amber-400 ring-1 ring-amber-400 text-slate-900'
                        : 'bg-white border-slate-200 hover:bg-slate-50 text-slate-700'
                    }`}
                  >
                    <div>
                      <div className="flex items-center gap-2">
                        <span className="text-xs font-bold text-slate-900">{p.label}</span>
                        <span
                          className={`text-[9px] px-1.5 py-0.5 rounded font-bold uppercase ${
                            isSelected ? 'bg-amber-100 text-amber-800' : 'bg-slate-100 text-slate-500'
                          }`}
                        >
                          {p.badge}
                        </span>
                      </div>
                      <p className="text-[10px] text-slate-500 mt-0.5">{p.subtitle}</p>
                    </div>
                    {isSelected && <Check className="w-4 h-4 text-amber-600 shrink-0" />}
                  </button>
                );
              })}
            </div>
          </div>

          {/* Custom Date & Time Inputs */}
          {selectedPreset === 'custom' && (
            <div className="p-3 bg-slate-50 border border-slate-200 rounded-xl space-y-2 animate-in fade-in duration-150">
              <span className="text-[10px] font-bold uppercase tracking-wider text-slate-600 block">
                Custom Datetime
              </span>
              <div className="grid grid-cols-2 gap-2">
                <div>
                  <label className="block text-[9px] font-bold text-slate-500 uppercase mb-1">Date</label>
                  <input
                    type="date"
                    value={customDate}
                    onChange={(e) => setCustomDate(e.target.value)}
                    className="w-full px-2.5 py-1.5 text-xs bg-white border border-slate-300 rounded-lg focus:outline-none focus:ring-2 focus:ring-amber-500"
                  />
                </div>
                <div>
                  <label className="block text-[9px] font-bold text-slate-500 uppercase mb-1">Time</label>
                  <input
                    type="time"
                    value={customTime}
                    onChange={(e) => setCustomTime(e.target.value)}
                    className="w-full px-2.5 py-1.5 text-xs bg-white border border-slate-300 rounded-lg focus:outline-none focus:ring-2 focus:ring-amber-500"
                  />
                </div>
              </div>
            </div>
          )}
        </div>

        {/* Footer */}
        <div className="px-5 py-3.5 bg-slate-50 border-t border-slate-100 flex items-center justify-end gap-2">
          <button
            type="button"
            onClick={onClose}
            disabled={saving}
            className="px-3.5 py-1.5 text-xs font-bold text-slate-600 hover:text-slate-900 rounded-xl hover:bg-slate-200/60 transition-colors cursor-pointer"
          >
            Cancel
          </button>
          <button
            type="button"
            onClick={handleSnooze}
            disabled={saving}
            className="px-4 py-1.5 bg-amber-600 hover:bg-amber-700 text-white rounded-xl text-xs font-bold shadow-xs transition-all flex items-center gap-1.5 cursor-pointer disabled:opacity-50"
          >
            <Clock className="w-3.5 h-3.5" />
            <span>{saving ? 'Snoozing...' : 'Confirm Snooze'}</span>
          </button>
        </div>
      </div>
    </div>,
    document.body
  );
};
