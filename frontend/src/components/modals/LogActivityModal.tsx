import React, { useState, useRef } from 'react';
import { createPortal } from 'react-dom';
import { Prospect, ActivityType } from '../../types/crm';
import { activityService } from '../../services/activities';
import { prospectService } from '../../services/prospects';

interface LogActivityModalProps {
  isOpen: boolean;
  prospect: Prospect | null;
  onClose: () => void;
  onActivityCreated: () => void;
}

export const LogActivityModal: React.FC<LogActivityModalProps> = ({
  isOpen,
  prospect,
  onClose,
  onActivityCreated,
}) => {
  const [activityType, setActivityType] = useState<ActivityType>('call');
  const [date, setDate] = useState<string>(new Date().toISOString().split('T')[0]);
  const [time, setTime] = useState<string>('03:30 PM');
  const [description, setDescription] = useState<string>('');

  // Call specific
  const [callOutcome, setCallOutcome] = useState<'Connected' | 'No Answer' | 'Voicemail' | 'Follow-up Required'>('Connected');
  const [callNotes, setCallNotes] = useState<string>('');
  const [callDuration, setCallDuration] = useState<string>('15 min');

  // Email specific
  const [emailSubject, setEmailSubject] = useState<string>('');
  const [emailDirection, setEmailDirection] = useState<'sent' | 'received'>('sent');

  // Meeting specific
  const [meetingTitle, setMeetingTitle] = useState<string>('');
  const [meetingLocation, setMeetingLocation] = useState<string>('Google Meet');

  // Task / Note specific
  const [taskTitle, setTaskTitle] = useState<string>('');
  const [taskPriority, setTaskPriority] = useState<'low' | 'medium' | 'high' | 'critical'>('high');

  // Attachment state
  const [attachedFile, setAttachedFile] = useState<File | null>(null);
  const fileInputRef = useRef<HTMLInputElement>(null);

  const [saving, setSaving] = useState(false);
  const [error, setError] = useState<string | null>(null);

  if (!isOpen || !prospect) return null;

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setSaving(true);
    setError(null);

    try {
      let title = '';
      let desc = description;
      let meta: any = { date, time };

      // If file was attached, upload to backend and link to prospect
      if (attachedFile) {
        try {
          const uploaded = await prospectService.uploadProspectFile(prospect.id, attachedFile);
          meta.attached_file_id = uploaded?.id;
          meta.attached_file_name = attachedFile.name;
          meta.attached_file_size = attachedFile.size;
        } catch (upErr) {
          console.warn('[File upload warning in activity]:', upErr);
          meta.attached_file_name = attachedFile.name;
        }
      }

      if (activityType === 'call') {
        title = `Call with ${prospect.first_name} ${prospect.last_name}`;
        desc = `${callOutcome} · ${callNotes || description || 'Sales discovery discussion'}`;
        meta = { ...meta, outcome: callOutcome.toLowerCase().replace(' ', '_'), duration: callDuration, notes: callNotes };
      } else if (activityType === 'email') {
        title = emailDirection === 'received' ? 'Email Received' : 'Email Sent';
        desc = emailSubject ? `${emailSubject}: ${description}` : description || 'Outreach correspondence';
        meta = { ...meta, direction: emailDirection, subject: emailSubject || 'Commercial Discussion' };
      } else if (activityType === 'meeting') {
        title = meetingTitle || `Meeting with ${prospect.first_name} ${prospect.last_name}`;
        desc = description || `Commercial demonstration via ${meetingLocation}`;
        meta = { ...meta, platform: meetingLocation, location: meetingLocation };
      } else if (activityType === 'task') {
        title = taskTitle || 'Follow-up Task';
        desc = description || 'Scheduled task';
        meta = { ...meta, priority: taskPriority };
      } else {
        title = taskTitle || `Note for ${prospect.company}`;
        desc = description || 'Account note';
      }

      await activityService.createActivity({
        prospect_id: prospect.id,
        type: activityType,
        title,
        description: desc,
        source: activityType === 'email' ? 'gmail' : activityType === 'meeting' ? 'calendar' : 'manual',
        activity_metadata: JSON.stringify(meta),
        status: 'completed',
      });

      onActivityCreated();
      onClose();
      // Reset
      setDescription('');
      setCallNotes('');
      setEmailSubject('');
      setMeetingTitle('');
      setTaskTitle('');
      setAttachedFile(null);
    } catch (err: any) {
      console.error('[Failed to log activity]:', err);
      setError(err?.message || 'Failed to save activity');
    } finally {
      setSaving(false);
    }
  };

  return createPortal(
    <div className="fixed inset-0 z-[200] flex items-center justify-center bg-slate-950/70 backdrop-blur-md p-4 animate-in fade-in duration-200">
      <div className="bg-surface rounded-2xl sm:rounded-3xl shadow-2xl w-full max-w-lg p-6 relative border border-outline-variant overflow-hidden z-10">
        {/* Header */}
        <div className="flex items-center justify-between pb-4 border-b border-outline-variant/60">
          <div>
            <span className="text-[10px] font-bold uppercase tracking-wider text-primary">
              Log Interaction
            </span>
            <h2 className="text-lg font-headline font-bold text-on-surface">
              Log Activity · {prospect.first_name} {prospect.last_name}
            </h2>
            <p className="text-xs text-on-surface-variant">{prospect.company}</p>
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

          {/* Activity Type Selector */}
          <div>
            <label className="block font-bold text-on-surface mb-2 uppercase tracking-wider">
              Activity Type
            </label>
            <div className="grid grid-cols-5 gap-2">
              {[
                { type: 'call', label: 'Call', icon: 'call' },
                { type: 'email', label: 'Email', icon: 'mail' },
                { type: 'meeting', label: 'Meeting', icon: 'videocam' },
                { type: 'note', label: 'Note', icon: 'edit_note' },
                { type: 'task', label: 'Task', icon: 'check_circle' },
              ].map((item) => (
                <button
                  key={item.type}
                  type="button"
                  onClick={() => setActivityType(item.type as ActivityType)}
                  className={`py-2 px-1 rounded-xl border font-bold text-xs flex flex-col items-center gap-1 transition-all cursor-pointer ${
                    activityType === item.type
                      ? 'bg-primary text-on-primary border-primary shadow-sm ring-2 ring-primary/20'
                      : 'bg-surface border-outline-variant/60 text-on-surface-variant hover:text-on-surface hover:bg-surface-container-low'
                  }`}
                >
                  <span className="material-symbols-outlined text-lg">{item.icon}</span>
                  <span>{item.label}</span>
                </button>
              ))}
            </div>
          </div>

          {/* Date & Time Picker */}
          <div className="grid grid-cols-2 gap-3">
            <div>
              <label className="block font-bold text-on-surface mb-1 uppercase tracking-wider">Date</label>
              <input
                type="date"
                value={date}
                onChange={(e) => setDate(e.target.value)}
                className="w-full px-3 py-2 text-xs border border-outline-variant rounded-xl bg-surface focus:outline-none focus:ring-2 focus:ring-primary/20 focus:border-primary"
                required
              />
            </div>
            <div>
              <label className="block font-bold text-on-surface mb-1 uppercase tracking-wider">Time</label>
              <input
                type="text"
                value={time}
                placeholder="e.g. 03:30 PM"
                onChange={(e) => setTime(e.target.value)}
                className="w-full px-3 py-2 text-xs border border-outline-variant rounded-xl bg-surface focus:outline-none focus:ring-2 focus:ring-primary/20 focus:border-primary"
              />
            </div>
          </div>

          {/* Dynamic Content by Activity Type */}
          {activityType === 'call' && (
            <div className="space-y-3 bg-surface-container-low/50 p-3.5 rounded-2xl border border-outline-variant/60">
              <div>
                <label className="block font-bold text-on-surface mb-1.5 uppercase tracking-wider">Call Outcome</label>
                <div className="grid grid-cols-2 sm:grid-cols-4 gap-2">
                  {(['Connected', 'No Answer', 'Voicemail', 'Follow-up Required'] as const).map((outcome) => (
                    <button
                      key={outcome}
                      type="button"
                      onClick={() => setCallOutcome(outcome)}
                      className={`px-2.5 py-1.5 rounded-xl border text-[11px] font-bold text-center transition-all cursor-pointer ${
                        callOutcome === outcome
                          ? 'bg-primary-container text-on-primary-container border-primary/40 shadow-xs'
                          : 'bg-surface border-outline-variant/60 text-on-surface-variant hover:text-on-surface'
                      }`}
                    >
                      {outcome}
                    </button>
                  ))}
                </div>
              </div>

              <div className="grid grid-cols-2 gap-3">
                <div>
                  <label className="block font-bold text-on-surface mb-1 uppercase tracking-wider">Duration</label>
                  <select
                    value={callDuration}
                    onChange={(e) => setCallDuration(e.target.value)}
                    className="w-full px-3 py-2 text-xs border border-outline-variant rounded-xl bg-surface"
                  >
                    <option value="5 min">5 minutes</option>
                    <option value="15 min">15 minutes</option>
                    <option value="30 min">30 minutes</option>
                    <option value="45 min">45 minutes</option>
                    <option value="60 min">1 hour</option>
                  </select>
                </div>
              </div>

              <div>
                <label className="block font-bold text-on-surface mb-1 uppercase tracking-wider">Call Notes</label>
                <textarea
                  rows={2}
                  value={callNotes}
                  onChange={(e) => setCallNotes(e.target.value)}
                  placeholder="Discussed requirements, objections, next steps..."
                  className="w-full px-3 py-2 text-xs border border-outline-variant rounded-xl bg-surface focus:outline-none focus:ring-2 focus:ring-primary/20 focus:border-primary leading-relaxed"
                />
              </div>
            </div>
          )}

          {activityType === 'email' && (
            <div className="space-y-3 bg-surface-container-low/50 p-3.5 rounded-2xl border border-outline-variant/60">
              <div className="flex items-center gap-3">
                <label className="flex items-center gap-1.5 cursor-pointer">
                  <input
                    type="radio"
                    name="emailDirection"
                    checked={emailDirection === 'sent'}
                    onChange={() => setEmailDirection('sent')}
                    className="text-primary focus:ring-primary"
                  />
                  <span className="font-bold">Email Sent</span>
                </label>
                <label className="flex items-center gap-1.5 cursor-pointer">
                  <input
                    type="radio"
                    name="emailDirection"
                    checked={emailDirection === 'received'}
                    onChange={() => setEmailDirection('received')}
                    className="text-primary focus:ring-primary"
                  />
                  <span className="font-bold">Email Received</span>
                </label>
              </div>

              <div>
                <label className="block font-bold text-on-surface mb-1 uppercase tracking-wider">Subject</label>
                <input
                  type="text"
                  value={emailSubject}
                  onChange={(e) => setEmailSubject(e.target.value)}
                  placeholder="e.g. Enterprise Plan Pricing & Next Steps"
                  className="w-full px-3 py-2 text-xs border border-outline-variant rounded-xl bg-surface focus:outline-none focus:ring-2 focus:ring-primary/20 focus:border-primary"
                />
              </div>

              <div>
                <label className="block font-bold text-on-surface mb-1 uppercase tracking-wider">Email Content / Summary</label>
                <textarea
                  rows={2}
                  value={description}
                  onChange={(e) => setDescription(e.target.value)}
                  placeholder="Summary of email conversation..."
                  className="w-full px-3 py-2 text-xs border border-outline-variant rounded-xl bg-surface focus:outline-none focus:ring-2 focus:ring-primary/20 focus:border-primary leading-relaxed"
                  required
                />
              </div>
            </div>
          )}

          {activityType === 'meeting' && (
            <div className="space-y-3 bg-surface-container-low/50 p-3.5 rounded-2xl border border-outline-variant/60">
              <div>
                <label className="block font-bold text-on-surface mb-1 uppercase tracking-wider">Meeting Title</label>
                <input
                  type="text"
                  value={meetingTitle}
                  onChange={(e) => setMeetingTitle(e.target.value)}
                  placeholder="e.g. Product Demo & Architecture Review"
                  className="w-full px-3 py-2 text-xs border border-outline-variant rounded-xl bg-surface focus:outline-none focus:ring-2 focus:ring-primary/20 focus:border-primary"
                  required
                />
              </div>

              <div>
                <label className="block font-bold text-on-surface mb-1 uppercase tracking-wider">Platform / Location</label>
                <input
                  type="text"
                  value={meetingLocation}
                  onChange={(e) => setMeetingLocation(e.target.value)}
                  placeholder="Google Meet, Zoom, In-Person"
                  className="w-full px-3 py-2 text-xs border border-outline-variant rounded-xl bg-surface focus:outline-none focus:ring-2 focus:ring-primary/20 focus:border-primary"
                />
              </div>

              <div>
                <label className="block font-bold text-on-surface mb-1 uppercase tracking-wider">Meeting Minutes &amp; Outcome</label>
                <textarea
                  rows={2}
                  value={description}
                  onChange={(e) => setDescription(e.target.value)}
                  placeholder="Key discussion points, attendee feedback..."
                  className="w-full px-3 py-2 text-xs border border-outline-variant rounded-xl bg-surface focus:outline-none focus:ring-2 focus:ring-primary/20 focus:border-primary leading-relaxed"
                />
              </div>
            </div>
          )}

          {activityType === 'task' && (
            <div className="space-y-3 bg-surface-container-low/50 p-3.5 rounded-2xl border border-outline-variant/60">
              <div>
                <label className="block font-bold text-on-surface mb-1 uppercase tracking-wider">Task Title</label>
                <input
                  type="text"
                  value={taskTitle}
                  onChange={(e) => setTaskTitle(e.target.value)}
                  placeholder="e.g. Prepare revised security questionnaire"
                  className="w-full px-3 py-2 text-xs border border-outline-variant rounded-xl bg-surface focus:outline-none focus:ring-2 focus:ring-primary/20 focus:border-primary"
                  required
                />
              </div>

              <div>
                <label className="block font-bold text-on-surface mb-1 uppercase tracking-wider">Priority</label>
                <select
                  value={taskPriority}
                  onChange={(e) => setTaskPriority(e.target.value as any)}
                  className="w-full px-3 py-2 text-xs border border-outline-variant rounded-xl bg-surface"
                >
                  <option value="critical">Critical</option>
                  <option value="high">High</option>
                  <option value="medium">Medium</option>
                  <option value="low">Low</option>
                </select>
              </div>

              <div>
                <label className="block font-bold text-on-surface mb-1 uppercase tracking-wider">Details</label>
                <textarea
                  rows={2}
                  value={description}
                  onChange={(e) => setDescription(e.target.value)}
                  placeholder="Task details..."
                  className="w-full px-3 py-2 text-xs border border-outline-variant rounded-xl bg-surface focus:outline-none focus:ring-2 focus:ring-primary/20 focus:border-primary leading-relaxed"
                />
              </div>
            </div>
          )}

          {activityType === 'note' && (
            <div className="space-y-3 bg-surface-container-low/50 p-3.5 rounded-2xl border border-outline-variant/60">
              <div>
                <label className="block font-bold text-on-surface mb-1 uppercase tracking-wider">Note Title</label>
                <input
                  type="text"
                  value={taskTitle}
                  onChange={(e) => setTaskTitle(e.target.value)}
                  placeholder="e.g. Key Stakeholder Relationship Note"
                  className="w-full px-3 py-2 text-xs border border-outline-variant rounded-xl bg-surface focus:outline-none focus:ring-2 focus:ring-primary/20 focus:border-primary"
                />
              </div>

              <div>
                <label className="block font-bold text-on-surface mb-1 uppercase tracking-wider">Note Body</label>
                <textarea
                  rows={3}
                  value={description}
                  onChange={(e) => setDescription(e.target.value)}
                  placeholder="Add qualitative observations or commercial insights..."
                  className="w-full px-3 py-2 text-xs border border-outline-variant rounded-xl bg-surface focus:outline-none focus:ring-2 focus:ring-primary/20 focus:border-primary leading-relaxed"
                  required
                />
              </div>
            </div>
          )}

          {/* File Attachment Control */}
          <div className="bg-surface-container-low/50 p-3 rounded-2xl border border-outline-variant/60">
            <div className="flex items-center justify-between">
              <div className="flex items-center gap-2">
                <span className="material-symbols-outlined text-primary text-base">attach_file</span>
                <span className="font-bold text-on-surface text-[11px] uppercase tracking-wider">
                  Attachment (Optional)
                </span>
              </div>
              <button
                type="button"
                onClick={() => fileInputRef.current?.click()}
                className="text-xs font-bold text-primary hover:underline cursor-pointer flex items-center gap-1"
              >
                <span className="material-symbols-outlined text-sm">upload</span>
                <span>{attachedFile ? 'Change File' : 'Attach File'}</span>
              </button>
            </div>

            <input
              ref={fileInputRef}
              type="file"
              className="hidden"
              onChange={(e) => {
                if (e.target.files && e.target.files.length > 0) {
                  setAttachedFile(e.target.files[0]);
                }
              }}
              accept=".pdf,.doc,.docx,.png,.jpg,.jpeg,.txt,.csv,.mp3,.wav,.m4a"
            />

            {attachedFile && (
              <div className="mt-2.5 p-2 bg-surface rounded-xl border border-outline-variant/70 flex items-center justify-between gap-2">
                <div className="flex items-center gap-2 min-w-0">
                  <span className="material-symbols-outlined text-primary text-base shrink-0">description</span>
                  <div className="min-w-0">
                    <p className="font-bold text-on-surface text-xs truncate">{attachedFile.name}</p>
                    <p className="text-[10px] text-on-surface-variant">{(attachedFile.size / 1024).toFixed(1)} KB</p>
                  </div>
                </div>
                <button
                  type="button"
                  onClick={() => setAttachedFile(null)}
                  className="text-on-surface-variant hover:text-rose-600 p-1 rounded-lg hover:bg-surface-container-high transition-colors cursor-pointer"
                  title="Remove file"
                >
                  <span className="material-symbols-outlined text-base">close</span>
                </button>
              </div>
            )}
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
              className="px-5 py-2 text-xs font-bold text-on-primary bg-primary hover:bg-primary/90 active:scale-95 rounded-xl shadow-sm transition-all disabled:opacity-50 flex items-center gap-1.5 cursor-pointer"
            >
              {saving ? (
                <>
                  <span className="material-symbols-outlined text-xs animate-spin">progress_activity</span>
                  <span>Saving Activity...</span>
                </>
              ) : (
                <>
                  <span className="material-symbols-outlined text-xs font-bold">check</span>
                  <span>Save Activity</span>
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
