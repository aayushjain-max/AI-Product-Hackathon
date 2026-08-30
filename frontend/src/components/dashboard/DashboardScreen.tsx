import React, { useState } from 'react';

interface DashboardScreenProps {
  currentUser?: { full_name?: string; email?: string } | null;
  onNavigate: (screen: 'dashboard' | 'prospects' | 'pipeline' | 'analytics') => void;
}

export const DashboardScreen: React.FC<DashboardScreenProps> = ({ onNavigate, currentUser }) => {
  const [calendarModalOpen, setCalendarModalOpen] = useState(false);
  const [completedPriorities, setCompletedPriorities] = useState<Record<number, boolean>>({});

  const togglePriority = (index: number) => {
    setCompletedPriorities((prev) => ({
      ...prev,
      [index]: !prev[index],
    }));
  };

  return (
    <div className="bg-surface text-on-surface font-body antialiased flex h-screen overflow-hidden">
      {/* SideNavBar */}
      <nav className="bg-surface fixed left-0 top-0 h-full w-64 border-r border-outline-variant flex flex-col p-4 z-20">
        <div className="mb-8 flex items-center gap-3">
          <div className="w-10 h-10 rounded-xl bg-primary text-on-primary flex items-center justify-center font-bold shadow-sm shrink-0">
            <span className="material-symbols-outlined text-2xl">hub</span>
          </div>
          <div>
            <h1 className="text-headline-md font-headline font-bold text-on-surface leading-tight text-xl">Nexus CRM</h1>
            <p className="text-label-md font-label text-on-surface-variant">Sales Enterprise</p>
          </div>
        </div>

        <div className="flex-1 flex flex-col gap-2">
          <a
            className="flex items-center gap-3 px-3 py-2 rounded-lg bg-secondary-container text-on-secondary-container font-bold border-l-4 border-primary scale-95 active:scale-90 transition-transform duration-150 cursor-pointer"
            onClick={() => onNavigate('dashboard')}
          >
            <span className="material-symbols-outlined" style={{ fontVariationSettings: '"FILL" 1' }}>
              dashboard
            </span>
            <span className="text-label-md font-label text-sm">Dashboard</span>
          </a>
          <a
            className="flex items-center gap-3 px-3 py-2 rounded-lg text-on-surface-variant hover:bg-surface-container-high transition-colors scale-95 active:scale-90 transition-transform duration-150 cursor-pointer"
            onClick={() => onNavigate('prospects')}
          >
            <span className="material-symbols-outlined">group</span>
            <span className="text-label-md font-label text-sm">Prospects</span>
          </a>
          <a
            className="flex items-center gap-3 px-3 py-2 rounded-lg text-on-surface-variant hover:bg-surface-container-high transition-colors scale-95 active:scale-90 transition-transform duration-150 cursor-pointer"
            onClick={() => onNavigate('pipeline')}
          >
            <span className="material-symbols-outlined">account_tree</span>
            <span className="text-label-md font-label text-sm">Pipeline</span>
          </a>
          <a
            className="flex items-center gap-3 px-3 py-2 rounded-lg text-on-surface-variant hover:bg-surface-container-high transition-colors scale-95 active:scale-90 transition-transform duration-150 cursor-pointer"
            onClick={() => onNavigate('analytics')}
          >
            <span className="material-symbols-outlined">analytics</span>
            <span className="text-label-md font-label text-sm">Analytics</span>
          </a>
          <button
            type="button"
            className="flex items-center gap-3 px-3 py-2 rounded-lg text-on-surface-variant hover:bg-surface-container-high transition-colors scale-95 active:scale-90 transition-transform duration-150 cursor-pointer text-left w-full"
            onClick={() => onNavigate('dashboard')}
          >
            <span className="material-symbols-outlined">settings</span>
            <span className="text-label-md font-label text-sm">Settings</span>
          </button>
        </div>

        <div className="mt-auto border-t border-outline-variant pt-4 flex flex-col gap-2">
          <button
            type="button"
            className="flex items-center gap-3 px-3 py-2 rounded-lg text-on-surface-variant hover:bg-surface-container-high transition-colors scale-95 active:scale-90 transition-transform duration-150 cursor-pointer text-left w-full"
            onClick={() => onNavigate('dashboard')}
          >
            <span className="material-symbols-outlined">account_circle</span>
            <span className="text-label-md font-label text-sm">Profile</span>
          </button>
          <button
            type="button"
            className="flex items-center gap-3 px-3 py-2 rounded-lg text-error hover:bg-error-container hover:text-on-error-container transition-colors scale-95 active:scale-90 transition-transform duration-150 cursor-pointer text-left w-full"
            onClick={() => onNavigate('dashboard')}
          >
            <span className="material-symbols-outlined">logout</span>
            <span className="text-label-md font-label text-sm">Log Out</span>
          </button>
        </div>
      </nav>

      {/* Main Content Wrapper */}
      <div className="flex-1 flex flex-col ml-64 min-h-screen h-full bg-surface-container-low max-h-screen">
        {/* TopNavBar */}
        <header className="bg-surface border-b border-outline-variant flex justify-between items-center w-full h-16 px-6 z-10 sticky top-0 shadow-sm">
          <div className="flex items-center w-1/3">
            <div className="relative w-full max-w-md hidden md:block">
              <span className="material-symbols-outlined absolute left-3 top-1/2 -translate-y-1/2 text-on-surface-variant">
                search
              </span>
              <input
                className="w-full pl-10 pr-4 py-2 rounded-full border border-outline-variant bg-surface-container-low focus:outline-none focus:ring-2 focus:ring-primary focus:border-transparent text-body-md"
                placeholder="Search..."
                type="text"
              />
            </div>
          </div>
          <div className="flex items-center justify-center w-1/3"></div>
          <div className="flex items-center justify-end w-1/3 gap-4">
            <button
              onClick={() => onNavigate('pipeline')}
              className="bg-primary text-on-primary px-4 py-2 rounded-lg text-label-md font-bold hover:opacity-90 transition-opacity hidden md:block"
            >
              Create New
            </button>
            <button
              type="button"
              onClick={() => onNavigate('dashboard')}
              title="Help & Documentation"
              className="text-on-surface-variant hover:text-primary transition-colors cursor-pointer"
            >
              <span className="material-symbols-outlined">help</span>
            </button>
            <button
              type="button"
              onClick={() => onNavigate('pipeline')}
              title="All Pipeline Apps"
              className="text-on-surface-variant hover:text-primary transition-colors cursor-pointer"
            >
              <span className="material-symbols-outlined">apps</span>
            </button>
            <button
              type="button"
              className="text-on-surface-variant hover:text-primary transition-colors cursor-pointer"
              onClick={() => setCalendarModalOpen(true)}
            >
              <span className="material-symbols-outlined">calendar_today</span>
            </button>
            <button
              type="button"
              onClick={() => onNavigate('dashboard')}
              title="Notifications"
              className="text-on-surface-variant hover:text-primary transition-colors cursor-pointer relative"
            >
              <span className="material-symbols-outlined">notifications</span>
              <span className="absolute top-0 right-0 w-2 h-2 bg-error rounded-full"></span>
            </button>
          </div>
        </header>

        {/* Main Canvas */}
        <main className="flex-1 overflow-y-auto p-8">
          <div className="max-w-7xl mx-auto flex gap-8">
            <div className="flex-1 space-y-8">
              {/* Greeting */}
              <div>
                <h2 className="text-3xl font-headline font-bold text-on-surface">
                  {new Date().getHours() < 12 ? 'Good morning' : new Date().getHours() < 18 ? 'Good afternoon' : 'Good evening'}, {currentUser?.full_name?.split(' ')[0] || 'there'}
                </h2>
                <p className="text-body-md text-on-surface-variant mt-1">
                  Here's what's happening with your pipeline today.
                </p>
              </div>

              {/* My Day Summary Grid */}
              <div>
                <h3 className="text-xl font-headline font-semibold mb-4 text-on-surface">My Day</h3>
                <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
                  {/* Overdue Card */}
                  <div
                    onClick={() => onNavigate('prospects')}
                    className="bg-error-container text-on-error-container p-6 rounded-xl shadow-sm border border-[#f5b8b5] flex flex-col justify-between transition-transform hover:scale-105 hover:shadow-lg cursor-pointer"
                  >
                    <div className="flex justify-between items-start mb-4">
                      <span className="material-symbols-outlined text-error">warning</span>
                    </div>
                    <div>
                      <p className="text-4xl font-bold font-headline mb-1">3</p>
                      <p className="text-label-md font-medium uppercase tracking-wider">Overdue</p>
                    </div>
                  </div>

                  {/* Due Today Card */}
                  <div
                    onClick={() => onNavigate('pipeline')}
                    className="bg-[#FFF8E1] text-[#FF8F00] p-6 rounded-xl shadow-sm border border-[#FFE082] flex flex-col justify-between transition-transform hover:scale-105 hover:shadow-lg cursor-pointer"
                  >
                    <div className="flex justify-between items-start mb-4">
                      <span className="material-symbols-outlined text-[#FF8F00]">today</span>
                    </div>
                    <div>
                      <p className="text-4xl font-bold font-headline mb-1 text-[#FF8F00]">5</p>
                      <p className="text-label-md font-medium uppercase tracking-wider text-[#FF8F00]">Due Today</p>
                    </div>
                  </div>

                  {/* Upcoming Card */}
                  <div
                    onClick={() => onNavigate('prospects')}
                    className="bg-[#E8F5E9] text-[#2E7D32] p-6 rounded-xl shadow-sm border border-[#A5D6A7] flex flex-col justify-between transition-transform hover:scale-105 hover:shadow-lg cursor-pointer"
                  >
                    <div className="flex justify-between items-start mb-4">
                      <span className="material-symbols-outlined text-[#2E7D32]">event_upcoming</span>
                    </div>
                    <div>
                      <p className="text-4xl font-bold font-headline mb-1 text-[#2E7D32]">8</p>
                      <p className="text-label-md font-medium uppercase tracking-wider text-[#2E7D32]">Upcoming</p>
                    </div>
                  </div>
                </div>
              </div>

              {/* Today's Priorities */}
              <div>
                <div className="flex justify-between items-center mb-4">
                  <h3 className="text-xl font-headline font-semibold text-on-surface">Today's Priorities</h3>
                  <button
                    onClick={() => onNavigate('prospects')}
                    className="text-primary text-sm font-semibold hover:underline"
                  >
                    View All
                  </button>
                </div>
                <div className="bg-surface rounded-xl shadow-sm border border-outline-variant overflow-hidden">
                  {/* Priority Item 1 */}
                  <div className="p-4 border-b border-outline-variant hover:bg-surface-container-low transition-colors flex items-center justify-between group">
                    <div className="flex items-center gap-4">
                      <div className="w-10 h-10 rounded-full bg-primary-container text-on-primary-container flex items-center justify-center font-bold">
                        SC
                      </div>
                      <div>
                        <h4
                          className={`font-bold text-on-surface ${
                            completedPriorities[1] ? 'line-through opacity-50' : ''
                          }`}
                        >
                          Follow up call with Sarah Chen
                        </h4>
                        <p className="text-sm text-on-surface-variant">TechCorp Enterprise Deal • Due 10:00 AM</p>
                      </div>
                    </div>
                    <div className="flex items-center gap-4">
                      <span className="px-2 py-1 bg-[#FFEBEE] text-[#C62828] text-xs font-bold rounded-md uppercase tracking-wide">
                        High
                      </span>
                      <button
                        onClick={() => togglePriority(1)}
                        className={`w-8 h-8 rounded-full border border-outline-variant flex items-center justify-center transition-colors ${
                          completedPriorities[1]
                            ? 'bg-primary text-on-primary border-primary'
                            : 'text-on-surface-variant hover:text-primary hover:border-primary'
                        }`}
                      >
                        <span className="material-symbols-outlined text-sm">check</span>
                      </button>
                    </div>
                  </div>

                  {/* Priority Item 2 */}
                  <div className="p-4 border-b border-outline-variant hover:bg-surface-container-low transition-colors flex items-center justify-between group">
                    <div className="flex items-center gap-4">
                      <div className="w-10 h-10 rounded-full bg-secondary-container text-on-secondary-container flex items-center justify-center font-bold">
                        JS
                      </div>
                      <div>
                        <h4
                          className={`font-bold text-on-surface ${
                            completedPriorities[2] ? 'line-through opacity-50' : ''
                          }`}
                        >
                          Send proposal to James Smith
                        </h4>
                        <p className="text-sm text-on-surface-variant">Global Logistics Inc. • Due 1:00 PM</p>
                      </div>
                    </div>
                    <div className="flex items-center gap-4">
                      <span className="px-2 py-1 bg-[#FFEBEE] text-[#C62828] text-xs font-bold rounded-md uppercase tracking-wide">
                        High
                      </span>
                      <button
                        onClick={() => togglePriority(2)}
                        className={`w-8 h-8 rounded-full border border-outline-variant flex items-center justify-center transition-colors ${
                          completedPriorities[2]
                            ? 'bg-primary text-on-primary border-primary'
                            : 'text-on-surface-variant hover:text-primary hover:border-primary'
                        }`}
                      >
                        <span className="material-symbols-outlined text-sm">check</span>
                      </button>
                    </div>
                  </div>

                  {/* Priority Item 3 */}
                  <div className="p-4 hover:bg-surface-container-low transition-colors flex items-center justify-between group">
                    <div className="flex items-center gap-4">
                      <div className="w-10 h-10 rounded-full bg-surface-variant text-on-surface-variant flex items-center justify-center font-bold">
                        RS
                      </div>
                      <div>
                        <h4
                          className={`font-bold text-on-surface ${
                            completedPriorities[3] ? 'line-through opacity-50' : ''
                          }`}
                        >
                          Quarterly review prep for Rahul Shah
                        </h4>
                        <p className="text-sm text-on-surface-variant">Innovate Solutions • Due 4:30 PM</p>
                      </div>
                    </div>
                    <div className="flex items-center gap-4">
                      <span className="px-2 py-1 bg-[#FFF3E0] text-[#EF6C00] text-xs font-bold rounded-md uppercase tracking-wide">
                        Medium
                      </span>
                      <button
                        onClick={() => togglePriority(3)}
                        className={`w-8 h-8 rounded-full border border-outline-variant flex items-center justify-center transition-colors ${
                          completedPriorities[3]
                            ? 'bg-primary text-on-primary border-primary'
                            : 'text-on-surface-variant hover:text-primary hover:border-primary'
                        }`}
                      >
                        <span className="material-symbols-outlined text-sm">check</span>
                      </button>
                    </div>
                  </div>
                </div>
              </div>
            </div>

            {/* Right Column */}
            <div className="w-80 space-y-6 border-l border-outline-variant pl-4">
              <div className="bg-surface rounded-xl shadow-sm border border-outline-variant p-4">
                <h3 className="text-lg font-headline font-semibold text-on-surface mb-4">Upcoming Meetings</h3>
                <div className="space-y-4">
                  <div className="hover:bg-surface-container-low transition-colors flex items-center justify-between group rounded-lg p-2 -mx-2">
                    <div className="flex items-center gap-3">
                      <div className="w-10 h-10 rounded-lg bg-primary-container text-on-primary-container flex items-center justify-center shrink-0">
                        <span className="material-symbols-outlined">videocam</span>
                      </div>
                      <div>
                        <h4 className="font-bold text-on-surface text-sm">Product Demo with TechCorp</h4>
                        <p className="text-xs text-on-surface-variant">Tomorrow • 10:30 AM</p>
                      </div>
                    </div>
                  </div>
                  <div className="hover:bg-surface-container-low transition-colors flex items-center justify-between group rounded-lg p-2 -mx-2">
                    <div className="flex items-center gap-3">
                      <div className="w-10 h-10 rounded-lg bg-secondary-container text-on-secondary-container flex items-center justify-center shrink-0">
                        <span className="material-symbols-outlined">groups</span>
                      </div>
                      <div>
                        <h4 className="font-bold text-on-surface text-sm">Sync with Sales Team</h4>
                        <p className="text-xs text-on-surface-variant">Tomorrow • 2:00 PM</p>
                      </div>
                    </div>
                  </div>
                </div>
              </div>

              <div className="bg-surface rounded-xl shadow-sm border border-outline-variant p-4">
                <h3 className="text-lg font-headline font-semibold text-on-surface mb-4">Recent Activity</h3>
                <div className="space-y-4">
                  <div className="flex items-center gap-4 hover:bg-surface-container-low transition-colors rounded-lg p-2 -mx-2">
                    <div className="w-8 h-8 rounded-full bg-surface-variant flex items-center justify-center shrink-0">
                      <span className="material-symbols-outlined text-sm">mail</span>
                    </div>
                    <div className="flex-1">
                      <p className="text-sm text-on-surface">
                        <span className="font-bold">Sarah Chen</span> opened email "Enterprise Proposal"
                      </p>
                      <span className="text-xs text-on-surface-variant block mt-0.5">2h ago</span>
                    </div>
                  </div>
                  <div className="flex items-center gap-4 hover:bg-surface-container-low transition-colors rounded-lg p-2 -mx-2">
                    <div className="w-8 h-8 rounded-full bg-surface-variant flex items-center justify-center shrink-0">
                      <span className="material-symbols-outlined text-sm">person_add</span>
                    </div>
                    <div className="flex-1">
                      <p className="text-sm text-on-surface">
                        New prospect added by <span className="font-bold">Alex</span>
                      </p>
                      <span className="text-xs text-on-surface-variant block mt-0.5">5h ago</span>
                    </div>
                  </div>
                </div>
              </div>
            </div>
          </div>
        </main>
      </div>

      {/* Calendar Modal */}
      {calendarModalOpen && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/50" id="calendar-modal">
          <div className="bg-surface w-full max-w-md rounded-xl shadow-sm border border-outline-variant p-6">
            <div className="flex justify-between items-center mb-6">
              <h3 className="text-xl font-headline font-semibold text-on-surface">Calendar Schedule</h3>
              <button
                className="text-on-surface-variant hover:text-primary"
                onClick={() => setCalendarModalOpen(false)}
              >
                <span className="material-symbols-outlined">close</span>
              </button>
            </div>
            <div className="space-y-4">
              <div className="p-4 rounded-lg bg-primary-container/30 border border-primary/20">
                <div className="flex items-center gap-3 mb-1">
                  <span className="material-symbols-outlined text-primary">videocam</span>
                  <h4 className="font-bold text-on-surface">Product Demo with TechCorp</h4>
                </div>
                <p className="text-sm text-on-surface-variant ml-9">Tomorrow • 10:30 AM</p>
              </div>
              <div className="p-4 rounded-lg bg-secondary-container/30 border border-secondary/20">
                <div className="flex items-center gap-3 mb-1">
                  <span className="material-symbols-outlined text-secondary">groups</span>
                  <h4 className="font-bold text-on-surface">Sync with Sales Team</h4>
                </div>
                <p className="text-sm text-on-surface-variant ml-9">Tomorrow • 2:00 PM</p>
              </div>
            </div>
          </div>
        </div>
      )}
    </div>
  );
};
