import React, { useState } from 'react';
import { createPortal } from 'react-dom';
import { Prospect } from '../../types/crm';
import { prospectService } from '../../services/prospects';

interface SnoozeReminderModalProps {
  isOpen: boolean;
  prospect: Prospect | null;
  onClose: () => void;
  onReminderSet: () => void;
}

export const SnoozeReminderModal: React.FC<SnoozeReminderModalProps> = ({
  isOpen,
  prospect,
  onClose,
  onReminderSet,
}) => {
  const getTomorrowDate = () => {
    const d = new Date();
    d.setDate(d.getDate() + 1);
    return d.toISOString().split('T')[0];
  };

  const getNextWeekDate = () => {
    const d = new Date();
    d.setDate(d.getDate() + 7);
    return d.toISOString().split('T')[0];
  };

  const getIn3DaysDate = () => {
    const d = new Date();
    d.setDate(d.getDate() + 3);
    return d.toISOString().split('T')[0];
  };

  const [reminderDate, setReminderDate] = useState<string>(getTomorrowDate());
  const [reminderTime, setReminderTime] = useState<string>('10:00 AM');
  const [reminderTitle, setReminderTitle] = useState<string>('');
  const [reminderNotes, setReminderNotes] = useState<string>('');
  const [selectedQuickPreset, setSelectedQuickPreset] = useState<'tomorrow' | '3days' | 'nextweek' | 'custom'>('tomorrow');
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState<string | null>(null);

  if (!isOpen || !prospect) return null;

  const handleSelectPreset = (preset: 'tomorrow' | '3days' | 'nextweek' | 'custom') => {
    setSelectedQuickPreset(preset);
    if (preset === 'tomorrow') {
      setReminderDate(getTomorrowDate());
      setReminderTime('10:00 AM');
    } else if (preset === '3days') {
      setReminderDate(getIn3DaysDate());
      setReminderTime('10:00 AM');
    } else if (preset === 'nextweek') {
      setReminderDate(getNextWeekDate());
      setReminderTime('09:00 AM');
    }
  };

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setSaving(true);
    setError(null);

    try {
      const [year, month, day] = reminderDate.split('-').map(Number);
      let hours = 10;
      let minutes = 0;

      if (reminderTime.includes(':')) {
        const parts = reminderTime.split(' ');
        const [h, m] = parts[0].split(':').map(Number);
        const isPM = parts[1]?.toUpperCase() === 'PM' || reminderTime.toLowerCase().includes('pm');
        hours = isPM && h < 12 ? h + 12 : (!isPM && h === 12 ? 0 : h);
        minutes = m || 0;
      }

      const remindAtDate = new Date(year, month - 1, day, hours, minutes);

      const title = reminderTitle.trim() || `Follow up with ${prospect.first_name} ${prospect.last_name}`;

      await prospectService.setReminder(prospect.id, {
        title,
        remind_at: remindAtDate.toISOString(),
        description: reminderNotes || `Snoozed follow-up for ${prospect.company}`,
        status: 'snoozed',
      });

      onReminderSet();
      onClose();
    } catch (err: any) {
      console.error('[Failed to set reminder]:', err);
      setError(err?.message || 'Failed to schedule reminder');
    } finally {
      setSaving(false);
    }
  };

  return createPortal(
    <div className="fixed inset-0 z-[200] flex items-center justify-center bg-slate-950/70 backdrop-blur-md p-4 animate-in fade-in duration-200">
      <div className="bg-surface rounded-2xl sm:rounded-3xl shadow-2xl w-full max-w-md p-6 relative border border-outline-variant overflow-hidden z-10">
        {/* Header */}
        <div className="flex items-center justify-between pb-4 border-b border-outline-variant/60">
          <div className="flex items-center gap-3">
            <div className="w-10 h-10 rounded-xl bg-amber-100 text-amber-800 flex items-center justify-center font-bold">
              <span className="material-symbols-outlined text-xl">snooze</span>
            </div>
            <div>
              <span className="text-[10px] font-bold uppercase tracking-wider text-amber-800">
                Snooze &amp; Reminder
              </span>
              <h2 className="text-base font-headline font-bold text-on-surface">
                Snooze Follow-up
              </h2>
            </div>
          </div>
          <button
            onClick={onClose}
            className="text-on-surface-variant hover:text-on-surface p-1.5 rounded-xl hover:bg-surface-container-high transition-colors cursor-pointer"
          >
            <span className="material-symbols-outlined text-xl">close</span>
          </button>
        </div>

        <form onSubmit={handleSubmit} className="mt-4 space-y-4 text-xs">
          {error && (
            <div className="p-3 text-xs bg-rose-50 text-rose-800 border border-rose-200 rounded-xl flex items-center gap-2">
              <span className="material-symbols-outlined text-rose-600 text-sm">error</span>
              <span>{error}</span>
            </div>
          )}

          {/* Target Prospect Info */}
          <div className="p-3 bg-surface-container-low rounded-xl border border-outline-variant/60 flex items-center justify-between">
            <div>
              <span className="font-bold text-on-surface block">
                {prospect.first_name} {prospect.last_name}
              </span>
              <span className="text-[11px] text-on-surface-variant">{prospect.company}</span>
            </div>
            <span className="px-2.5 py-0.5 rounded-full text-[10px] font-bold bg-primary-container text-on-primary-container uppercase">
              ${prospect.deal_value.toLocaleString()}
            </span>
          </div>

          {/* Quick Preset Buttons */}
          <div>
            <label className="block font-bold text-on-surface mb-2 uppercase tracking-wider">
              Quick Options
            </label>
            <div className="grid grid-cols-3 gap-2">
              <button
                type="button"
                onClick={() => handleSelectPreset('tomorrow')}
                className={`py-2 px-2 rounded-xl border text-xs font-bold text-center transition-all cursor-pointer ${
                  selectedQuickPreset === 'tomorrow'
                    ? 'bg-amber-500 text-white border-amber-500 shadow-sm'
                    : 'bg-surface border-outline-variant/60 text-on-surface-variant hover:bg-surface-container-low'
                }`}
              >
                Tomorrow
              </button>
              <button
                type="button"
                onClick={() => handleSelectPreset('3days')}
                className={`py-2 px-2 rounded-xl border text-xs font-bold text-center transition-all cursor-pointer ${
                  selectedQuickPreset === '3days'
                    ? 'bg-amber-500 text-white border-amber-500 shadow-sm'
                    : 'bg-surface border-outline-variant/60 text-on-surface-variant hover:bg-surface-container-low'
                }`}
              >
                In 3 Days
              </button>
              <button
                type="button"
                onClick={() => handleSelectPreset('nextweek')}
                className={`py-2 px-2 rounded-xl border text-xs font-bold text-center transition-all cursor-pointer ${
                  selectedQuickPreset === 'nextweek'
                    ? 'bg-amber-500 text-white border-amber-500 shadow-sm'
                    : 'bg-surface border-outline-variant/60 text-on-surface-variant hover:bg-surface-container-low'
                }`}
              >
                Next Week
              </button>
            </div>
          </div>

          {/* Date & Time Picker */}
          <div className="grid grid-cols-2 gap-3">
            <div>
              <label className="block font-bold text-on-surface mb-1 uppercase tracking-wider">Date</label>
              <input
                type="date"
                value={reminderDate}
                onChange={(e) => {
                  setReminderDate(e.target.value);
                  setSelectedQuickPreset('custom');
                }}
                className="w-full px-3 py-2 text-xs border border-outline-variant rounded-xl bg-surface focus:outline-none focus:ring-2 focus:ring-amber-500/20 focus:border-amber-500"
                required
              />
            </div>
            <div>
              <label className="block font-bold text-on-surface mb-1 uppercase tracking-wider">Time</label>
              <input
                type="text"
                value={reminderTime}
                placeholder="10:00 AM"
                onChange={(e) => {
                  setReminderTime(e.target.value);
                  setSelectedQuickPreset('custom');
                }}
                className="w-full px-3 py-2 text-xs border border-outline-variant rounded-xl bg-surface focus:outline-none focus:ring-2 focus:ring-amber-500/20 focus:border-amber-500"
              />
            </div>
          </div>

          {/* Reminder Title & Note */}
          <div>
            <label className="block font-bold text-on-surface mb-1 uppercase tracking-wider">Reminder Reason / Goal</label>
            <input
              type="text"
              value={reminderTitle}
              onChange={(e) => setReminderTitle(e.target.value)}
              placeholder={`e.g. Check in on legal review with ${prospect.first_name}`}
              className="w-full px-3 py-2 text-xs border border-outline-variant rounded-xl bg-surface focus:outline-none focus:ring-2 focus:ring-amber-500/20 focus:border-amber-500"
            />
          </div>

          <div>
            <label className="block font-bold text-on-surface mb-1 uppercase tracking-wider">Optional Notes</label>
            <textarea
              rows={2}
              value={reminderNotes}
              onChange={(e) => setReminderNotes(e.target.value)}
              placeholder="Additional context to display when reminder triggers..."
              className="w-full px-3 py-2 text-xs border border-outline-variant rounded-xl bg-surface focus:outline-none focus:ring-2 focus:ring-amber-500/20 focus:border-amber-500 leading-relaxed"
            />
          </div>

          {/* Action Buttons */}
          <div className="flex justify-end gap-3 pt-3 border-t border-outline-variant/60">
            <button
              type="button"
              onClick={onClose}
              className="px-4 py-2 text-xs font-semibold text-on-surface-variant hover:bg-surface-container-high rounded-xl transition-colors cursor-pointer"
            >
              Cancel
            </button>
            <button
              type="submit"
              disabled={saving}
              className="px-5 py-2 text-xs font-bold text-white bg-amber-600 hover:bg-amber-700 active:scale-95 rounded-xl shadow-sm transition-all disabled:opacity-50 flex items-center gap-1.5 cursor-pointer"
            >
              {saving ? (
                <>
                  <span className="material-symbols-outlined text-xs animate-spin">progress_activity</span>
                  <span>Scheduling...</span>
                </>
              ) : (
                <>
                  <span className="material-symbols-outlined text-xs font-bold">alarm_on</span>
                  <span>Set Reminder</span>
                </>
              )}
            </button>
          </div>
        </form>
      </div>
    </div>,
    document.body
  );
};
