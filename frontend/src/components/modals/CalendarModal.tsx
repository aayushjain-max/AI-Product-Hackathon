import React, { useState, useEffect } from 'react';
import { createPortal } from 'react-dom';
import { CalendarEvent, User } from '../../types/crm';
import { calendarService } from '../../services/calendar';
import { ensureAbsoluteUrl } from '../../lib/utils';


interface CalendarModalProps {
  isOpen: boolean;
  onClose: () => void;
  currentUser?: User | null;
  onSelectProspect?: (prospectName: string) => void;
}

type ViewMode = 'month' | 'week' | 'agenda';

export const CalendarModal: React.FC<CalendarModalProps> = ({ isOpen, onClose, currentUser }) => {
  const [events, setEvents] = useState<CalendarEvent[]>([]);
  const [loading, setLoading] = useState(false);
  const [copiedToast, setCopiedToast] = useState<string | null>(null);

  // Active view & date state
  const [viewMode, setViewMode] = useState<ViewMode>('month');
  const [currentMonthDate, setCurrentMonthDate] = useState<Date>(new Date());
  const [selectedDate, setSelectedDate] = useState<Date>(new Date());
  const [selectedCategory, setSelectedCategory] = useState<string>('all');
  const [selectedEventForDetail, setSelectedEventForDetail] = useState<CalendarEvent | null>(null);

  // Add event modal state
  const [isAddingEvent, setIsAddingEvent] = useState(false);
  const [newEventTitle, setNewEventTitle] = useState('');
  const [newEventCompany, setNewEventCompany] = useState('');
  const [newEventDate, setNewEventDate] = useState(new Date().toISOString().split('T')[0]);
  const [newEventTime, setNewEventTime] = useState('11:00 AM – 11:45 AM');
  const [newEventType, setNewEventType] = useState<'demo' | 'meeting' | 'call' | 'internal' | 'review'>('demo');
  const [newEventLocation, setNewEventLocation] = useState('Google Meet');
  const [newEventNotes, setNewEventNotes] = useState('');

  useEffect(() => {
    if (isOpen) {
      loadEvents();
    }
  }, [isOpen]);

  const loadEvents = async () => {
    setLoading(true);
    try {
      const data = await calendarService.getUpcomingEvents();
      setEvents(data);
    } catch {
      setEvents([]);
    } finally {
      setLoading(false);
    }
  };


  const handleCreateEvent = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!newEventTitle.trim()) return;

    try {
      const [year, month, day] = newEventDate.split('-').map(Number);
      const dateObj = new Date(Date.UTC(year, month - 1, day, 14, 0, 0));

      const created = await calendarService.addEvent({
        title: newEventTitle.trim(),
        company: newEventCompany.trim() || undefined,
        date: new Date(year, month - 1, day).toLocaleDateString('en-US', { weekday: 'short', month: 'short', day: 'numeric' }),
        time: newEventTime,
        type: newEventType,
        status: 'confirmed',
        attendees: [currentUser?.full_name || 'Account Representative', `${newEventCompany.trim() || 'Prospect'} Representative`],
        location: newEventLocation || 'Google Meet',
        description: newEventNotes || 'Scheduled in Nexus CRM internal calendar.',
        start_iso: dateObj.toISOString(),
        end_iso: new Date(dateObj.getTime() + 45 * 60000).toISOString(),
        priority: 'high',
        duration_minutes: 45,
      });

      await loadEvents();
      setSelectedDate(new Date(year, month - 1, day));
      setSelectedEventForDetail(created);
      setIsAddingEvent(false);
      setNewEventTitle('');
      setNewEventCompany('');
      setNewEventNotes('');
      setCopiedToast('Meeting saved & scheduled on CRM calendar.');
      setTimeout(() => setCopiedToast(null), 3000);
    } catch (err: any) {
      setCopiedToast(`Failed to schedule meeting: ${err?.message || 'Server error'}`);
      setTimeout(() => setCopiedToast(null), 4000);
    }
  };

  const handleDeleteEvent = async (evt: CalendarEvent) => {
    const activityId = evt.activity_id || (typeof evt.id === 'string' && evt.id.startsWith('event-') ? parseInt(evt.id.replace('event-', ''), 10) : undefined);
    if (!activityId) return;

    try {
      await calendarService.deleteEvent(activityId);
      await loadEvents();
      if (selectedEventForDetail?.id === evt.id) {
        setSelectedEventForDetail(null);
      }
      setCopiedToast('Meeting cancelled & removed.');
      setTimeout(() => setCopiedToast(null), 2500);
    } catch (err: any) {
      setCopiedToast(`Failed to delete event: ${err?.message || 'Error'}`);
      setTimeout(() => setCopiedToast(null), 3000);
    }
  };

  if (!isOpen) return null;

  // Calendar calculations
  const year = currentMonthDate.getFullYear();
  const month = currentMonthDate.getMonth();
  const monthName = currentMonthDate.toLocaleString('en-US', { month: 'long' });

  // First day of current month (0 = Sunday, 1 = Monday, ...)
  const firstDayIndex = new Date(year, month, 1).getDay();
  const daysInCurrentMonth = new Date(year, month + 1, 0).getDate();
  const daysInPrevMonth = new Date(year, month, 0).getDate();
  const nextMonthTrailingDays = 42 - (firstDayIndex + daysInCurrentMonth);

  // Navigation handlers with month-day clamping to prevent 30/31-day overflow & desync
  const handlePrevMonth = () => {
    const targetMonth = month - 1;
    const newMonthDate = new Date(year, targetMonth, 1);
    const newYear = newMonthDate.getFullYear();
    const newMonth = newMonthDate.getMonth();
    const daysInNewMonth = new Date(newYear, newMonth + 1, 0).getDate();
    const clampedDay = Math.min(selectedDate.getDate(), daysInNewMonth);

    setCurrentMonthDate(newMonthDate);
    setSelectedDate(new Date(newYear, newMonth, clampedDay));
  };

  const handleNextMonth = () => {
    const targetMonth = month + 1;
    const newMonthDate = new Date(year, targetMonth, 1);
    const newYear = newMonthDate.getFullYear();
    const newMonth = newMonthDate.getMonth();
    const daysInNewMonth = new Date(newYear, newMonth + 1, 0).getDate();
    const clampedDay = Math.min(selectedDate.getDate(), daysInNewMonth);

    setCurrentMonthDate(newMonthDate);
    setSelectedDate(new Date(newYear, newMonth, clampedDay));
  };

  const handleGoToday = () => {
    const today = new Date();
    setCurrentMonthDate(new Date(today.getFullYear(), today.getMonth(), 1));
    setSelectedDate(today);
  };

  const handleSelectPrevMonthDay = (prevDay: number) => {
    const targetMonth = month - 1;
    const newMonthDate = new Date(year, targetMonth, 1);
    const prevDate = new Date(newMonthDate.getFullYear(), newMonthDate.getMonth(), prevDay);
    setCurrentMonthDate(newMonthDate);
    setSelectedDate(prevDate);
    const dayEvents = getEventsForDay(prevDate.getFullYear(), prevDate.getMonth(), prevDate.getDate());
    if (dayEvents.length > 0) {
      setSelectedEventForDetail(dayEvents[0]);
    } else {
      setSelectedEventForDetail(null);
    }
  };

  const handleSelectNextMonthDay = (nextDay: number) => {
    const targetMonth = month + 1;
    const newMonthDate = new Date(year, targetMonth, 1);
    const nextDate = new Date(newMonthDate.getFullYear(), newMonthDate.getMonth(), nextDay);
    setCurrentMonthDate(newMonthDate);
    setSelectedDate(nextDate);
    const dayEvents = getEventsForDay(nextDate.getFullYear(), nextDate.getMonth(), nextDate.getDate());
    if (dayEvents.length > 0) {
      setSelectedEventForDetail(dayEvents[0]);
    } else {
      setSelectedEventForDetail(null);
    }
  };

  // Helper to match events to a given calendar day
  const getEventsForDay = (checkYear: number, checkMonth: number, checkDay: number) => {
    return events.filter((evt) => {
      // Filter by category if selected
      if (selectedCategory !== 'all' && evt.type !== selectedCategory) {
        return false;
      }

      if (evt.start_iso) {
        const d = new Date(evt.start_iso);
        if (!isNaN(d.getTime())) {
          const localMatch = d.getFullYear() === checkYear && d.getMonth() === checkMonth && d.getDate() === checkDay;
          const utcMatch = d.getUTCFullYear() === checkYear && d.getUTCMonth() === checkMonth && d.getUTCDate() === checkDay;
          if (localMatch || utcMatch) return true;
        }
      }

      // Fallback matching relative labels if ISO isn't provided
      const today = new Date();
      if (evt.date === 'Today') {
        return (
          today.getFullYear() === checkYear &&
          today.getMonth() === checkMonth &&
          today.getDate() === checkDay
        );
      }
      if (evt.date === 'Tomorrow') {
        const tom = new Date(today);
        tom.setDate(today.getDate() + 1);
        return (
          tom.getFullYear() === checkYear &&
          tom.getMonth() === checkMonth &&
          tom.getDate() === checkDay
        );
      }
      if (evt.date === 'Yesterday') {
        const yest = new Date(today);
        yest.setDate(today.getDate() - 1);
        return (
          yest.getFullYear() === checkYear &&
          yest.getMonth() === checkMonth &&
          yest.getDate() === checkDay
        );
      }
      return false;
    });
  };

  // Helper to get styling by event type
  const getEventBadgeClass = (type: string) => {
    switch (type) {
      case 'demo':
        return 'bg-purple-100 text-purple-800 border-purple-200 hover:bg-purple-200';
      case 'meeting':
        return 'bg-indigo-100 text-indigo-800 border-indigo-200 hover:bg-indigo-200';
      case 'internal':
        return 'bg-amber-100 text-amber-800 border-amber-200 hover:bg-amber-200';
      case 'call':
        return 'bg-blue-100 text-blue-800 border-blue-200 hover:bg-blue-200';
      case 'review':
        return 'bg-emerald-100 text-emerald-800 border-emerald-200 hover:bg-emerald-200';
      default:
        return 'bg-slate-100 text-slate-800 border-slate-200';
    }
  };

  const getEventIcon = (type: string) => {
    switch (type) {
      case 'demo':
        return 'present_to_all';
      case 'meeting':
        return 'videocam';
      case 'internal':
        return 'groups';
      case 'call':
        return 'call';
      case 'review':
        return 'assignment_turned_in';
      default:
        return 'calendar_today';
    }
  };

  // Selected date events
  const selectedDayEvents = getEventsForDay(
    selectedDate.getFullYear(),
    selectedDate.getMonth(),
    selectedDate.getDate()
  );

  const formattedSelectedDateHeader = selectedDate.toLocaleDateString('en-US', {
    weekday: 'long',
    month: 'short',
    day: 'numeric',
    year: 'numeric',
  });

  const isSelectedToday =
    selectedDate.toDateString() === new Date().toDateString();

  return createPortal(
    <div className="fixed inset-0 z-[200] flex items-center justify-center bg-slate-950/70 backdrop-blur-md p-2 sm:p-4 md:p-6 animate-in fade-in duration-200">
      <div className="bg-surface w-full max-w-7xl max-h-[92vh] rounded-2xl sm:rounded-3xl shadow-2xl border border-outline-variant flex flex-col overflow-hidden relative z-10">
        {/* Top Header Bar */}
        {/* Top Header Bar */}
        <div className="px-5 py-4 sm:px-6 sm:py-5 border-b border-outline-variant/70 flex flex-col md:flex-row md:items-center justify-between gap-3 shrink-0 bg-surface">
          <div className="flex items-center gap-3.5">
            <div className="w-11 h-11 rounded-2xl bg-primary-container text-on-primary-container flex items-center justify-center font-bold shadow-sm">
              <span className="material-symbols-outlined text-primary text-2xl">calendar_month</span>
            </div>
            <div>
              <div className="flex items-center gap-2">
                <h2 className="text-xl font-headline font-bold text-on-surface tracking-tight">
                  Commercial Schedule &amp; Meetings
                </h2>
              </div>
              <div className="flex items-center gap-2 text-xs text-on-surface-variant mt-0.5">
                <span>{events.length} meetings &amp; discovery sessions scheduled</span>
              </div>
            </div>
          </div>

          {/* Header Action Controls */}
          <div className="flex items-center flex-wrap gap-2 sm:gap-3">
            {/* View Mode Toggle */}
            <div className="inline-flex p-1 bg-surface-container-high rounded-xl border border-outline-variant/60">
              <button
                type="button"
                onClick={() => setViewMode('month')}
                className={`px-3 py-1 text-xs font-bold rounded-lg transition-all ${
                  viewMode === 'month'
                    ? 'bg-surface text-primary shadow-xs'
                    : 'text-on-surface-variant hover:text-on-surface'
                }`}
              >
                Month
              </button>
              <button
                type="button"
                onClick={() => setViewMode('week')}
                className={`px-3 py-1 text-xs font-bold rounded-lg transition-all ${
                  viewMode === 'week'
                    ? 'bg-surface text-primary shadow-xs'
                    : 'text-on-surface-variant hover:text-on-surface'
                }`}
              >
                Week
              </button>
              <button
                type="button"
                onClick={() => setViewMode('agenda')}
                className={`px-3 py-1 text-xs font-bold rounded-lg transition-all ${
                  viewMode === 'agenda'
                    ? 'bg-surface text-primary shadow-xs'
                    : 'text-on-surface-variant hover:text-on-surface'
                }`}
              >
                Agenda List
              </button>
            </div>

            {/* Add Meeting CTA */}
            <button
              type="button"
              onClick={() => setIsAddingEvent(true)}
              className="px-3.5 py-1.5 bg-primary text-on-primary hover:bg-primary/90 text-xs font-bold rounded-xl shadow-sm transition-all flex items-center gap-1 active:scale-95"
            >
              <span className="material-symbols-outlined text-base">add</span>
              <span>Schedule Meeting</span>
            </button>

            {/* Close Modal Button */}
            <button
              type="button"
              onClick={onClose}
              className="text-on-surface-variant hover:text-on-surface p-1.5 rounded-xl hover:bg-surface-container-high transition-colors"
            >
              <span className="material-symbols-outlined text-xl">close</span>
            </button>
          </div>
        </div>

        {/* Sub-Header: Month Navigation & Filter Pills */}
        {copiedToast && (
          <div className="px-5 py-2 bg-primary/10 border-b border-primary/20 text-primary text-xs font-bold flex items-center justify-between animate-in fade-in">
            <span className="flex items-center gap-1.5">
              <span className="material-symbols-outlined text-sm">info</span>
              {copiedToast}
            </span>
            <button type="button" onClick={() => setCopiedToast(null)} className="text-primary hover:opacity-75 cursor-pointer">
              <span className="material-symbols-outlined text-sm">close</span>
            </button>
          </div>
        )}
        <div className="px-5 py-3 sm:px-6 border-b border-outline-variant/50 bg-surface-container-low/40 flex flex-col sm:flex-row sm:items-center justify-between gap-3 shrink-0">
          <div className="flex items-center gap-2">
            <button
              type="button"
              onClick={handlePrevMonth}
              className="w-8 h-8 rounded-lg bg-surface border border-outline-variant/70 text-on-surface hover:bg-surface-container-high flex items-center justify-center transition-colors shadow-xs"
              title="Previous Month"
            >
              <span className="material-symbols-outlined text-lg">chevron_left</span>
            </button>
            <h3 className="text-base sm:text-lg font-headline font-bold text-on-surface min-w-[150px] text-center">
              {monthName} {year}
            </h3>
            <button
              type="button"
              onClick={handleNextMonth}
              className="w-8 h-8 rounded-lg bg-surface border border-outline-variant/70 text-on-surface hover:bg-surface-container-high flex items-center justify-center transition-colors shadow-xs"
              title="Next Month"
            >
              <span className="material-symbols-outlined text-lg">chevron_right</span>
            </button>
            <button
              type="button"
              onClick={handleGoToday}
              className="ml-2 px-2.5 py-1 text-xs font-bold text-primary bg-primary/10 hover:bg-primary/20 rounded-lg transition-colors border border-primary/20"
            >
              Today
            </button>
          </div>

          {/* Category Filter Pills */}
          <div className="flex items-center gap-1.5 overflow-x-auto pb-1 sm:pb-0">
            {[
              { key: 'all', label: 'All Events', count: events.length },
              { key: 'demo', label: 'Demos', count: events.filter((e) => e.type === 'demo').length },
              { key: 'meeting', label: 'Client Meetings', count: events.filter((e) => e.type === 'meeting').length },
              { key: 'internal', label: 'Internal Syncs', count: events.filter((e) => e.type === 'internal').length },
              { key: 'call', label: 'Calls', count: events.filter((e) => e.type === 'call').length },
            ].map((cat) => (
              <button
                key={cat.key}
                type="button"
                onClick={() => setSelectedCategory(cat.key)}
                className={`px-2.5 py-1 rounded-lg text-xs font-bold transition-colors whitespace-nowrap flex items-center gap-1.5 ${
                  selectedCategory === cat.key
                    ? 'bg-primary text-on-primary shadow-xs'
                    : 'bg-surface border border-outline-variant/60 text-on-surface-variant hover:text-on-surface'
                }`}
              >
                <span>{cat.label}</span>
                <span className={`text-[10px] px-1.5 py-0.2 rounded-full ${
                  selectedCategory === cat.key ? 'bg-white/20 text-white' : 'bg-surface-container-high text-on-surface-variant'
                }`}>
                  {cat.count}
                </span>
              </button>
            ))}
          </div>
        </div>

        {/* Main Content Area (Split Grid & Details View) */}
        <div className="flex-1 overflow-y-auto flex flex-col lg:flex-row divide-y lg:divide-y-0 lg:divide-x divide-outline-variant/60">
          {/* Left / Center: The Actual Calendar Grid or View */}
          <div className="flex-1 p-4 sm:p-6 overflow-y-auto">
            {viewMode === 'month' && (
              <div className="w-full flex flex-col">
                {/* Weekday Headers */}
                <div className="grid grid-cols-7 gap-1 sm:gap-2 mb-2 text-center text-xs font-bold text-on-surface-variant uppercase tracking-wider">
                  <div>Sun</div>
                  <div>Mon</div>
                  <div>Tue</div>
                  <div>Wed</div>
                  <div>Thu</div>
                  <div>Fri</div>
                  <div>Sat</div>
                </div>

                {/* Calendar Month Grid */}
                <div className="grid grid-cols-7 gap-1 sm:gap-2 auto-rows-fr">
                  {/* Previous Month Trailing Days */}
                  {Array.from({ length: firstDayIndex }).map((_, i) => {
                    const prevDay = daysInPrevMonth - firstDayIndex + i + 1;
                    return (
                      <div
                        key={`prev-${prevDay}`}
                        onClick={() => handleSelectPrevMonthDay(prevDay)}
                        className="min-h-[85px] sm:min-h-[105px] p-1.5 sm:p-2 rounded-xl bg-surface-container-low/30 border border-outline-variant/30 opacity-40 hover:opacity-75 transition-all cursor-pointer flex flex-col justify-between group select-none"
                      >
                        <span className="text-xs font-semibold text-on-surface-variant group-hover:text-primary transition-colors">{prevDay}</span>
                      </div>
                    );
                  })}

                  {/* Current Month Active Days */}
                  {Array.from({ length: daysInCurrentMonth }).map((_, i) => {
                    const dayNum = i + 1;
                    const dateInstance = new Date(year, month, dayNum);
                    const isToday = dateInstance.toDateString() === new Date().toDateString();
                    const isSelected = dateInstance.toDateString() === selectedDate.toDateString();
                    const dayEvents = getEventsForDay(year, month, dayNum);

                    return (
                      <div
                        key={`curr-${dayNum}`}
                        onClick={() => {
                          setSelectedDate(dateInstance);
                          if (dayEvents.length > 0) {
                            setSelectedEventForDetail(dayEvents[0]);
                          } else {
                            setSelectedEventForDetail(null);
                          }
                        }}
                        className={`min-h-[85px] sm:min-h-[105px] p-1.5 sm:p-2 rounded-xl border transition-all cursor-pointer flex flex-col justify-between group relative ${
                          isSelected
                            ? 'bg-primary-50/70 border-primary shadow-sm ring-2 ring-primary/20'
                            : isToday
                            ? 'bg-amber-50/50 border-amber-300 hover:bg-amber-50'
                            : 'bg-surface border-outline-variant/60 hover:bg-surface-container-low hover:border-outline-variant'
                        }`}
                      >
                        {/* Day Header */}
                        <div className="flex items-center justify-between">
                          <span
                            className={`text-xs font-bold w-6 h-6 rounded-full flex items-center justify-center ${
                              isToday
                                ? 'bg-primary text-on-primary shadow-xs'
                                : isSelected
                                ? 'bg-primary/20 text-primary font-bold'
                                : 'text-on-surface group-hover:text-primary'
                            }`}
                          >
                            {dayNum}
                          </span>

                          {dayEvents.length > 0 && (
                            <span className="text-[10px] font-bold text-on-surface-variant px-1.5 py-0.5 rounded-md bg-surface-container-high">
                              {dayEvents.length}
                            </span>
                          )}
                        </div>

                        {/* Events list inside cell */}
                        <div className="space-y-1 my-1 overflow-hidden">
                          {dayEvents.slice(0, 2).map((evt) => (
                            <div
                              key={evt.id}
                              onClick={(e) => {
                                e.stopPropagation();
                                setSelectedDate(dateInstance);
                                setSelectedEventForDetail(evt);
                              }}
                              className={`px-1.5 py-0.5 rounded-md text-[10px] font-bold truncate border flex items-center gap-1 transition-all ${getEventBadgeClass(
                                evt.type
                              )}`}
                              title={`${evt.title} (${evt.time})`}
                            >
                              <span className="material-symbols-outlined text-[11px] shrink-0">
                                {getEventIcon(evt.type)}
                              </span>
                              <span className="truncate">{evt.title}</span>
                            </div>
                          ))}

                          {dayEvents.length > 2 && (
                            <div className="text-[9px] font-bold text-primary px-1 truncate">
                              +{dayEvents.length - 2} more
                            </div>
                          )}
                        </div>

                        {/* Bottom date micro indicator */}
                        <div className="h-1 flex gap-0.5">
                          {dayEvents.map((evt, idx) => (
                            <span
                              key={idx}
                              className={`h-1 flex-1 rounded-full ${
                                evt.type === 'demo'
                                  ? 'bg-purple-500'
                                  : evt.type === 'internal'
                                  ? 'bg-amber-500'
                                  : evt.type === 'meeting'
                                  ? 'bg-indigo-500'
                                  : 'bg-emerald-500'
                              }`}
                            />
                          ))}
                        </div>
                      </div>
                    );
                  })}

                  {/* Next Month Trailing Days - Fixed 42 slots grid */}
                  {Array.from({ length: nextMonthTrailingDays }).map((_, i) => {
                    const nextDay = i + 1;
                    return (
                      <div
                        key={`next-${nextDay}`}
                        onClick={() => handleSelectNextMonthDay(nextDay)}
                        className="min-h-[85px] sm:min-h-[105px] p-1.5 sm:p-2 rounded-xl bg-surface-container-low/30 border border-outline-variant/30 opacity-40 hover:opacity-75 transition-all cursor-pointer flex flex-col justify-between group select-none"
                      >
                        <span className="text-xs font-semibold text-on-surface-variant group-hover:text-primary transition-colors">{nextDay}</span>
                      </div>
                    );
                  })}
                </div>
              </div>
            )}

            {viewMode === 'week' && (
              <div className="space-y-4">
                <div className="grid grid-cols-1 md:grid-cols-7 gap-3">
                  {Array.from({ length: 7 }).map((_, idx) => {
                    const startOfWeek = new Date(selectedDate);
                    startOfWeek.setDate(selectedDate.getDate() - selectedDate.getDay() + idx);
                    const isSelected = startOfWeek.toDateString() === selectedDate.toDateString();
                    const isToday = startOfWeek.toDateString() === new Date().toDateString();
                    const dayEvents = getEventsForDay(
                      startOfWeek.getFullYear(),
                      startOfWeek.getMonth(),
                      startOfWeek.getDate()
                    );

                    return (
                      <div
                        key={idx}
                        onClick={() => {
                          setSelectedDate(startOfWeek);
                          if (dayEvents.length > 0) setSelectedEventForDetail(dayEvents[0]);
                        }}
                        className={`p-3 rounded-2xl border flex flex-col transition-all cursor-pointer ${
                          isSelected
                            ? 'bg-primary-50/70 border-primary ring-2 ring-primary/20 shadow-sm'
                            : isToday
                            ? 'bg-amber-50/50 border-amber-300'
                            : 'bg-surface border-outline-variant/60 hover:bg-surface-container-low'
                        }`}
                      >
                        <div className="text-center pb-2 border-b border-outline-variant/40 mb-2">
                          <p className="text-[11px] font-bold text-on-surface-variant uppercase">
                            {startOfWeek.toLocaleDateString('en-US', { weekday: 'short' })}
                          </p>
                          <p
                            className={`text-base font-bold inline-block px-2 py-0.5 rounded-full mt-0.5 ${
                              isToday ? 'bg-primary text-on-primary' : 'text-on-surface'
                            }`}
                          >
                            {startOfWeek.getDate()}
                          </p>
                        </div>

                        <div className="space-y-2 flex-1">
                          {dayEvents.length === 0 ? (
                            <p className="text-[11px] text-on-surface-variant/60 text-center py-4">No events</p>
                          ) : (
                            dayEvents.map((evt) => (
                              <div
                                key={evt.id}
                                onClick={(e) => {
                                  e.stopPropagation();
                                  setSelectedDate(startOfWeek);
                                  setSelectedEventForDetail(evt);
                                }}
                                className={`p-2 rounded-xl border text-xs font-bold transition-all shadow-2xs ${getEventBadgeClass(
                                  evt.type
                                )}`}
                              >
                                <p className="truncate font-bold">{evt.title}</p>
                                <p className="text-[10px] opacity-80 mt-0.5">{evt.time}</p>
                              </div>
                            ))
                          )}
                        </div>
                      </div>
                    );
                  })}
                </div>
              </div>
            )}

            {viewMode === 'agenda' && (
              <div className="space-y-3">
                <div className="flex items-center justify-between mb-2">
                  <h4 className="text-sm font-bold text-on-surface uppercase tracking-wider">
                    All Scheduled Commercial Engagements
                  </h4>
                  <span className="text-xs text-on-surface-variant">{events.length} upcoming items</span>
                </div>

                <div className="space-y-3">
                  {events.map((evt) => (
                    <div
                      key={evt.id}
                      onClick={() => {
                        setSelectedEventForDetail(evt);
                        if (evt.start_iso) {
                          setSelectedDate(new Date(evt.start_iso));
                        }
                      }}
                      className="p-4 rounded-2xl bg-surface border border-outline-variant/70 hover:border-primary/60 hover:shadow-md transition-all cursor-pointer flex flex-col sm:flex-row sm:items-center justify-between gap-3 group"
                    >
                      <div className="flex items-start gap-3.5">
                        <div
                          className={`w-10 h-10 rounded-xl flex items-center justify-center shrink-0 shadow-xs ${
                            evt.type === 'demo'
                              ? 'bg-purple-100 text-purple-800'
                              : evt.type === 'meeting'
                              ? 'bg-indigo-100 text-indigo-800'
                              : evt.type === 'internal'
                              ? 'bg-amber-100 text-amber-800'
                              : 'bg-emerald-100 text-emerald-800'
                          }`}
                        >
                          <span className="material-symbols-outlined text-xl">
                            {getEventIcon(evt.type)}
                          </span>
                        </div>
                        <div>
                          <div className="flex items-center gap-2 flex-wrap">
                            <h4 className="font-bold text-sm text-on-surface group-hover:text-primary transition-colors">
                              {evt.title}
                            </h4>
                            {evt.deal_value && (
                              <span className="px-2 py-0.5 rounded-full text-[10px] font-bold bg-emerald-100 text-emerald-800 border border-emerald-200">
                                ${(evt.deal_value / 1000).toFixed(0)}k Deal
                              </span>
                            )}
                          </div>
                          <p className="text-xs text-on-surface-variant mt-0.5">
                            {evt.date} • {evt.time} • <strong className="text-on-surface">{evt.location || 'Google Meet'}</strong>
                          </p>
                        </div>
                      </div>

                      <div className="flex items-center gap-2 shrink-0 self-end sm:self-auto">
                        <span
                          className={`px-2.5 py-1 text-[11px] font-bold rounded-full border uppercase tracking-wider ${getEventBadgeClass(
                            evt.type
                          )}`}
                        >
                          {evt.type === 'internal' ? 'Internal Team' : evt.type === 'demo' ? 'Confirmed Demo' : 'Meeting'}
                        </span>
                        {evt.meeting_url && (
                          <a
                            href={ensureAbsoluteUrl(evt.meeting_url)}
                            target="_blank"
                            rel="noreferrer"
                            onClick={(e) => e.stopPropagation()}
                            className="px-3 py-1 bg-primary text-on-primary hover:bg-primary/90 text-xs font-bold rounded-lg shadow-2xs flex items-center gap-1 cursor-pointer"
                          >
                            <span className="material-symbols-outlined text-sm">videocam</span>
                            <span>Join</span>
                          </a>
                        )}
                        <button
                          type="button"
                          onClick={(e) => {
                            e.stopPropagation();
                            handleDeleteEvent(evt);
                          }}
                          className="p-1 text-on-surface-variant hover:text-rose-600 hover:bg-rose-50 rounded-lg transition-colors cursor-pointer"
                          title="Cancel meeting"
                        >
                          <span className="material-symbols-outlined text-base">delete</span>
                        </button>
                      </div>
                    </div>
                  ))}
                </div>
              </div>
            )}
          </div>

          {/* Right Column: Selected Day / Detailed Meeting Panel */}
          <div className="w-full lg:w-96 p-5 sm:p-6 bg-surface-container-low/40 flex flex-col justify-between shrink-0 space-y-6">
            <div className="space-y-5">
              {/* Selected Date Header */}
              <div className="border-b border-outline-variant/60 pb-3">
                <div className="flex items-center justify-between">
                  <span className="text-xs font-bold uppercase tracking-wider text-primary">
                    Day Schedule
                  </span>
                  {isSelectedToday && (
                    <span className="px-2 py-0.5 rounded-full text-[10px] font-bold bg-primary text-on-primary">
                      Today
                    </span>
                  )}
                </div>
                <h3 className="text-base sm:text-lg font-headline font-bold text-on-surface mt-1">
                  {formattedSelectedDateHeader}
                </h3>
                <p className="text-xs text-on-surface-variant mt-0.5">
                  {selectedDayEvents.length === 0
                    ? 'No events scheduled for this day'
                    : `${selectedDayEvents.length} session${selectedDayEvents.length > 1 ? 's' : ''} on calendar`}
                </p>
              </div>

              {/* Day Events List */}
              <div className="space-y-3 max-h-[380px] overflow-y-auto pr-1">
                {selectedDayEvents.length === 0 ? (
                  <div className="p-6 text-center rounded-2xl bg-surface border border-outline-variant/50 space-y-3">
                    <div className="w-12 h-12 rounded-2xl bg-surface-container-high text-on-surface-variant mx-auto flex items-center justify-center">
                      <span className="material-symbols-outlined text-2xl">event_available</span>
                    </div>
                    <div>
                      <h4 className="text-xs font-bold text-on-surface">No Meetings Booked</h4>
                      <p className="text-[11px] text-on-surface-variant mt-1">
                        Your calendar is open for prospect demos or focused pipeline prospecting.
                      </p>
                    </div>
                    <button
                      type="button"
                      onClick={() => {
                        setNewEventDate(selectedDate.toISOString().split('T')[0]);
                        setIsAddingEvent(true);
                      }}
                      className="px-3 py-1.5 bg-primary/10 text-primary hover:bg-primary/20 rounded-xl text-xs font-bold transition-colors inline-flex items-center gap-1"
                    >
                      <span className="material-symbols-outlined text-sm">add</span>
                      <span>Schedule On This Date</span>
                    </button>
                  </div>
                ) : (
                  selectedDayEvents.map((evt) => {
                    const isSelected = selectedEventForDetail?.id === evt.id;
                    return (
                      <div
                        key={evt.id}
                        onClick={() => setSelectedEventForDetail(evt)}
                        className={`p-4 rounded-2xl border transition-all cursor-pointer space-y-2.5 ${
                          isSelected
                            ? 'bg-surface border-primary shadow-md ring-1 ring-primary/30'
                            : 'bg-surface border-outline-variant/60 hover:border-outline-variant hover:shadow-xs'
                        }`}
                      >
                        <div className="flex items-start justify-between gap-2">
                          <div className="flex items-center gap-2">
                            <span
                              className={`p-1.5 rounded-lg text-sm material-symbols-outlined ${
                                evt.type === 'demo'
                                  ? 'bg-purple-100 text-purple-800'
                                  : evt.type === 'internal'
                                  ? 'bg-amber-100 text-amber-800'
                                  : 'bg-indigo-100 text-indigo-800'
                              }`}
                            >
                              {getEventIcon(evt.type)}
                            </span>
                            <div>
                              <h4 className="text-xs font-bold text-on-surface">{evt.title}</h4>
                              <p className="text-[11px] text-on-surface-variant font-medium">{evt.time}</p>
                            </div>
                          </div>
                          <span
                            className={`px-2 py-0.5 rounded-full text-[10px] font-bold uppercase tracking-wider shrink-0 ${getEventBadgeClass(
                              evt.type
                            )}`}
                          >
                            {evt.type === 'internal' ? 'Team Sync' : evt.type === 'demo' ? 'Product Demo' : 'Meeting'}
                          </span>
                        </div>

                        {/* Attendees & Company */}
                        <div className="pt-2 border-t border-outline-variant/40 text-xs space-y-1">
                          {evt.company && (
                            <div className="flex items-center justify-between text-[11px]">
                              <span className="text-on-surface-variant">Account / Prospect:</span>
                              <strong className="text-on-surface">{evt.company}</strong>
                            </div>
                          )}
                          {evt.location && (
                            <div className="flex items-center justify-between text-[11px]">
                              <span className="text-on-surface-variant">Location:</span>
                              <span className="text-on-surface font-medium">{evt.location}</span>
                            </div>
                          )}
                        </div>

                        {/* Action buttons */}
                        <div className="pt-2 flex items-center justify-between gap-2">
                          {evt.meeting_url ? (
                            <a
                              href={ensureAbsoluteUrl(evt.meeting_url)}
                              target="_blank"
                              rel="noreferrer"
                              onClick={(e) => e.stopPropagation()}
                              className="px-3 py-1.5 bg-primary text-on-primary hover:bg-primary/90 text-xs font-bold rounded-xl shadow-xs flex items-center gap-1.5 transition-all"
                            >
                              <span className="material-symbols-outlined text-sm">videocam</span>
                              <span>Join Call</span>
                            </a>
                          ) : (
                            <span className="text-[11px] text-on-surface-variant">In-Person</span>
                          )}

                          <div className="flex items-center gap-1.5">
                            <button
                              type="button"
                              onClick={(e) => {
                                e.stopPropagation();
                                navigator.clipboard.writeText(evt.meeting_url || evt.title);
                                setCopiedToast(`Copied meeting details to clipboard!`);
                                setTimeout(() => setCopiedToast(null), 2500);
                              }}
                              className="px-2.5 py-1.5 bg-surface-container-high hover:bg-surface-container-highest text-on-surface-variant rounded-xl text-xs font-semibold transition-colors flex items-center gap-1 cursor-pointer"
                              title="Copy link"
                            >
                              <span className="material-symbols-outlined text-sm">content_copy</span>
                              <span>Copy</span>
                            </button>

                            <button
                              type="button"
                              onClick={(e) => {
                                e.stopPropagation();
                                handleDeleteEvent(evt);
                              }}
                              className="p-1.5 text-on-surface-variant hover:text-rose-600 hover:bg-rose-50 rounded-xl transition-colors cursor-pointer"
                              title="Cancel & delete meeting"
                            >
                              <span className="material-symbols-outlined text-base">delete</span>
                            </button>
                          </div>
                        </div>
                      </div>
                    );
                  })
                )}
              </div>
            </div>
          </div>
        </div>

        {/* Schedule Meeting Sub-Modal Form */}
        {isAddingEvent && (
          <div className="absolute inset-0 z-20 bg-slate-950/60 backdrop-blur-xs flex items-center justify-center p-4 animate-in fade-in duration-150">
            <div className="bg-surface w-full max-w-lg rounded-2xl shadow-2xl border border-outline-variant p-6 space-y-4 animate-in zoom-in-95 duration-150">
              <div className="flex justify-between items-center pb-3 border-b border-outline-variant/60">
                <div className="flex items-center gap-2.5">
                  <div className="w-9 h-9 rounded-xl bg-primary-container text-on-primary-container flex items-center justify-center font-bold">
                    <span className="material-symbols-outlined text-primary text-xl">event_available</span>
                  </div>
                  <div>
                    <h3 className="text-base font-bold text-on-surface">Schedule New Engagement</h3>
                    <p className="text-xs text-on-surface-variant">Create commercial meeting and log to CRM timeline</p>
                  </div>
                </div>
                <button
                  onClick={() => setIsAddingEvent(false)}
                  className="text-on-surface-variant hover:text-on-surface p-1 rounded-lg hover:bg-surface-container-high"
                >
                  <span className="material-symbols-outlined">close</span>
                </button>
              </div>

              <form onSubmit={handleCreateEvent} className="space-y-3.5">
                <div>
                  <label className="block text-xs font-bold text-on-surface mb-1">Meeting Title *</label>
                  <input
                    type="text"
                    required
                    placeholder="e.g., Enterprise Architecture Walkthrough"
                    value={newEventTitle}
                    onChange={(e) => setNewEventTitle(e.target.value)}
                    className="w-full px-3.5 py-2 text-xs rounded-xl border border-outline-variant bg-surface focus:outline-none focus:ring-2 focus:ring-primary"
                    autoFocus
                  />
                </div>

                <div className="grid grid-cols-2 gap-3">
                  <div>
                    <label className="block text-xs font-bold text-on-surface mb-1">Prospect / Account</label>
                    <input
                      type="text"
                      value={newEventCompany}
                      onChange={(e) => setNewEventCompany(e.target.value)}
                      className="w-full px-3.5 py-2 text-xs rounded-xl border border-outline-variant bg-surface focus:outline-none focus:ring-2 focus:ring-primary"
                    />
                  </div>

                  <div>
                    <label className="block text-xs font-bold text-on-surface mb-1">Meeting Category</label>
                    <select
                      value={newEventType}
                      onChange={(e) => setNewEventType(e.target.value as any)}
                      className="w-full px-3.5 py-2 text-xs rounded-xl border border-outline-variant bg-surface focus:outline-none focus:ring-2 focus:ring-primary"
                    >
                      <option value="demo">Product Demo</option>
                      <option value="meeting">Client Meeting</option>
                      <option value="internal">Internal Team Sync</option>
                      <option value="call">Discovery Call</option>
                      <option value="review">Contract Review</option>
                    </select>
                  </div>
                </div>

                <div className="grid grid-cols-2 gap-3">
                  <div>
                    <label className="block text-xs font-bold text-on-surface mb-1">Date *</label>
                    <input
                      type="date"
                      required
                      value={newEventDate}
                      onChange={(e) => setNewEventDate(e.target.value)}
                      className="w-full px-3.5 py-2 text-xs rounded-xl border border-outline-variant bg-surface focus:outline-none focus:ring-2 focus:ring-primary"
                    />
                  </div>

                  <div>
                    <label className="block text-xs font-bold text-on-surface mb-1">Time Slot *</label>
                    <input
                      type="text"
                      required
                      placeholder="10:30 AM – 11:15 AM"
                      value={newEventTime}
                      onChange={(e) => setNewEventTime(e.target.value)}
                      className="w-full px-3.5 py-2 text-xs rounded-xl border border-outline-variant bg-surface focus:outline-none focus:ring-2 focus:ring-primary"
                    />
                  </div>
                </div>

                <div>
                  <label className="block text-xs font-bold text-on-surface mb-1">Meeting Platform / Location</label>
                  <select
                    value={newEventLocation}
                    onChange={(e) => setNewEventLocation(e.target.value)}
                    className="w-full px-3.5 py-2 text-xs rounded-xl border border-outline-variant bg-surface focus:outline-none focus:ring-2 focus:ring-primary"
                  >
                    <option value="Google Meet">Google Meet (Auto-generated link)</option>
                    <option value="Microsoft Teams">Microsoft Teams</option>
                    <option value="Zoom">Zoom Video</option>
                    <option value="Phone Call">Direct Phone Call</option>
                    <option value="Onsite Meeting">Onsite HQ Conference Room</option>
                  </select>
                </div>

                <div>
                  <label className="block text-xs font-bold text-on-surface mb-1">Agenda &amp; AI Prep Notes</label>
                  <textarea
                    rows={2}
                    placeholder="Key objectives, demo sequencing, compliance topics..."
                    value={newEventNotes}
                    onChange={(e) => setNewEventNotes(e.target.value)}
                    className="w-full px-3.5 py-2 text-xs rounded-xl border border-outline-variant bg-surface focus:outline-none focus:ring-2 focus:ring-primary"
                  />
                </div>

                <div className="pt-3 border-t border-outline-variant/60 flex justify-end gap-2">
                  <button
                    type="button"
                    onClick={() => setIsAddingEvent(false)}
                    className="px-4 py-2 text-xs font-bold text-on-surface-variant hover:bg-surface-container-high rounded-xl transition-colors"
                  >
                    Cancel
                  </button>
                  <button
                    type="submit"
                    className="px-4 py-2 bg-primary text-on-primary hover:bg-primary/90 text-xs font-bold rounded-xl shadow-sm transition-all"
                  >
                    Save &amp; Mark on Calendar
                  </button>
                </div>
              </form>
            </div>
          </div>
        )}

        {/* Bottom Footer */}
        <div className="px-5 py-3 sm:px-6 border-t border-outline-variant/60 flex items-center justify-between bg-surface shrink-0">
          <div className="flex items-center gap-3 text-xs text-on-surface-variant">
            <span className="inline-flex items-center gap-1 font-semibold text-on-surface">
              <span className="w-2 h-2 rounded-full bg-primary" />
              Nexus Scheduler
            </span>
            <span className="hidden sm:inline">Timezone: America/New_York (EST)</span>
          </div>

          <button
            type="button"
            onClick={onClose}
            className="px-5 py-2 text-xs font-bold text-on-surface bg-surface-container-high hover:bg-surface-container-highest rounded-xl transition-colors"
          >
            Done
          </button>
        </div>
      </div>
    </div>,
    document.body
  );
};
