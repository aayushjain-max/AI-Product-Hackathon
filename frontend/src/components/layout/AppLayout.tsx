import React, { useState, useEffect } from 'react';
import Dock, { type DockItemData } from '../ui/Dock';
import { GlobalSearchBar } from '../search/GlobalSearchBar';
import { authService } from '../../services/auth';
import { getSelectedModel, setSelectedModel } from '../../services/api';
import { User } from '../../types/crm';

interface AppLayoutProps {
  currentTab: 'dashboard' | 'manager' | 'followup' | 'prospects' | 'pipeline' | 'analytics' | 'settings';
  onSelectTab: (tab: 'dashboard' | 'manager' | 'followup' | 'prospects' | 'pipeline' | 'analytics' | 'settings') => void;
  onOpenCreateModal?: () => void;
  onOpenAILab?: () => void;
  onOpenCalendarModal: () => void;
  onNavigateToProspect?: (prospectId: number) => void;
  currentUser?: User | null;
  onLogout?: () => void;
  children: React.ReactNode;
}


export const AppLayout: React.FC<AppLayoutProps> = ({
  currentTab,
  onSelectTab,
  onOpenCreateModal,
  onOpenAILab,
  onOpenCalendarModal,
  onNavigateToProspect,
  currentUser,
  onLogout,
  children,
}) => {
  const [mobileMenuOpen, setMobileMenuOpen] = useState(false);
  const [notificationsOpen, setNotificationsOpen] = useState(false);
  const [isSidebarCollapsed, setIsSidebarCollapsed] = useState(false);
  const [activeModel, setActiveModel] = useState<string>(getSelectedModel);

  useEffect(() => {
    const handleModelChanged = (e: any) => {
      if (e?.detail?.model) {
        setActiveModel(e.detail.model);
      }
    };
    window.addEventListener('nexus:model_changed', handleModelChanged);
    return () => window.removeEventListener('nexus:model_changed', handleModelChanged);
  }, []);

  const handleModelSelect = (newModel: string) => {
    setActiveModel(newModel);
    setSelectedModel(newModel);
  };

  const collapsedNavItems: DockItemData[] = [
    {
      icon: (
        <span
          className="material-symbols-outlined text-2xl"
          style={{ fontVariationSettings: currentTab === 'dashboard' ? '"FILL" 1' : '"FILL" 0' }}
        >
          dashboard
        </span>
      ),
      label: 'Dashboard',
      onClick: () => {
        onSelectTab('dashboard');
        setMobileMenuOpen(false);
      },
      className: currentTab === 'dashboard' ? 'is-active' : '',
    },
    {
      icon: (
        <span
          className="material-symbols-outlined text-2xl"
          style={{ fontVariationSettings: currentTab === 'followup' ? '"FILL" 1' : '"FILL" 0' }}
        >
          bolt
        </span>
      ),
      label: 'Follow-Up Command',
      onClick: () => {
        onSelectTab('followup');
        setMobileMenuOpen(false);
      },
      className: currentTab === 'followup' ? 'is-active' : '',
    },
    {
      icon: (
        <span
          className="material-symbols-outlined text-2xl"
          style={{ fontVariationSettings: currentTab === 'manager' ? '"FILL" 1' : '"FILL" 0' }}
        >
          supervisor_account
        </span>
      ),
      label: 'Manager & Team',
      onClick: () => {
        onSelectTab('manager');
        setMobileMenuOpen(false);
      },
      className: currentTab === 'manager' ? 'is-active' : '',
    },
    {
      icon: (
        <span
          className="material-symbols-outlined text-2xl"
          style={{ fontVariationSettings: currentTab === 'prospects' ? '"FILL" 1' : '"FILL" 0' }}
        >
          group
        </span>
      ),
      label: 'Prospects',
      onClick: () => {
        onSelectTab('prospects');
        setMobileMenuOpen(false);
      },
      className: currentTab === 'prospects' ? 'is-active' : '',
    },
    {
      icon: (
        <span
          className="material-symbols-outlined text-2xl"
          style={{ fontVariationSettings: currentTab === 'pipeline' ? '"FILL" 1' : '"FILL" 0' }}
        >
          account_tree
        </span>
      ),
      label: 'Pipeline',
      onClick: () => {
        onSelectTab('pipeline');
        setMobileMenuOpen(false);
      },
      className: currentTab === 'pipeline' ? 'is-active' : '',
    },
    {
      icon: (
        <span
          className="material-symbols-outlined text-2xl"
          style={{ fontVariationSettings: currentTab === 'analytics' ? '"FILL" 1' : '"FILL" 0' }}
        >
          analytics
        </span>
      ),
      label: 'Analytics',
      onClick: () => {
        onSelectTab('analytics');
        setMobileMenuOpen(false);
      },
      className: currentTab === 'analytics' ? 'is-active' : '',
    },
  ];

  const collapsedBottomItems: DockItemData[] = [
    {
      icon: <span className="material-symbols-outlined text-2xl">account_circle</span>,
      label: `Profile & Settings (${currentUser?.full_name || 'User'})`,
      onClick: () => {
        onSelectTab('settings');
        setMobileMenuOpen(false);
      },
    },
    {
      icon: <span className="material-symbols-outlined text-2xl text-error">logout</span>,
      label: 'Log Out',
      onClick: () => {
        if (onLogout) {
          onLogout();
        } else {
          authService.logout();
          window.location.reload();
        }
      },
      className: 'hover:!border-error/40 hover:!text-error',
    },
  ];

  return (
    <div className="bg-surface text-on-surface font-body antialiased flex h-screen overflow-hidden">
      {/* Mobile Menu Backdrop */}
      {mobileMenuOpen && (
        <div
          className="fixed inset-0 bg-black/40 backdrop-blur-xs z-40 md:hidden transition-opacity"
          onClick={() => setMobileMenuOpen(false)}
        />
      )}

      {/* SideNavBar */}
      <aside
        className={`bg-surface border-r border-outline-variant flex flex-col p-4 z-50 transition-all duration-300 ease-in-out shrink-0 ${
          isSidebarCollapsed ? 'w-20' : 'w-64'
        } fixed inset-y-0 left-0 md:static md:translate-x-0 ${
          mobileMenuOpen ? 'translate-x-0 shadow-2xl' : '-translate-x-full'
        }`}
      >
        {/* Header / Logo section */}
        <div className={`mb-8 flex items-center ${isSidebarCollapsed ? 'justify-center' : 'justify-between'} transition-all duration-200`}>
          {isSidebarCollapsed ? (
            /* Collapsed Logo with Hover Expand Button */
            <div className="relative group flex items-center justify-center">
              <button
                type="button"
                onClick={() => setIsSidebarCollapsed(false)}
                title="Expand sidebar"
                aria-label="Expand sidebar"
                className="w-11 h-11 rounded-xl bg-primary text-on-primary flex items-center justify-center font-bold shadow-sm shrink-0 transition-all duration-200 group-hover:shadow-md group-hover:scale-105 active:scale-95 cursor-pointer relative overflow-hidden"
              >
                <span className="material-symbols-outlined text-2xl transition-opacity duration-200 group-hover:opacity-0">
                  hub
                </span>
                <div className="absolute inset-0 flex items-center justify-center opacity-0 group-hover:opacity-100 bg-primary text-on-primary transition-all duration-200">
                  <svg
                    xmlns="http://www.w3.org/2000/svg"
                    viewBox="0 0 24 24"
                    fill="none"
                    stroke="currentColor"
                    strokeWidth="2.2"
                    strokeLinecap="round"
                    strokeLinejoin="round"
                    className="w-5 h-5 -scale-x-100"
                  >
                    <rect width="18" height="18" x="3" y="3" rx="4" />
                    <path d="M9 3v18" />
                  </svg>
                </div>
              </button>

              <div className="absolute left-full ml-3 px-2.5 py-1.5 bg-on-surface text-surface text-xs font-semibold rounded-lg shadow-xl opacity-0 group-hover:opacity-100 pointer-events-none whitespace-nowrap z-50 transition-all duration-200 translate-x-1 group-hover:translate-x-0 flex items-center gap-1.5 border border-outline/20">
                <span>Expand sidebar</span>
              </div>
            </div>
          ) : (
            /* Expanded Header with Brand and Drop/Collapse Button */
            <>
              <div className="flex items-center gap-3 overflow-hidden">
                <div className="w-10 h-10 rounded-xl bg-primary text-on-primary flex items-center justify-center font-bold shadow-sm shrink-0">
                  <span className="material-symbols-outlined text-2xl">hub</span>
                </div>
                <div className="min-w-0">
                  <h1 className="text-headline-md font-headline font-bold text-on-surface leading-tight text-xl truncate">
                    Nexus CRM
                  </h1>
                  <p className="text-label-md font-label text-primary font-semibold text-xs tracking-tight truncate">
                    AI Sales Intelligence
                  </p>
                </div>
              </div>

              <button
                type="button"
                onClick={() => setIsSidebarCollapsed(true)}
                title="Collapse sidebar"
                aria-label="Collapse sidebar"
                className="p-1.5 rounded-lg text-on-surface-variant hover:text-primary hover:bg-surface-container-high transition-colors active:scale-90 shrink-0 cursor-pointer flex items-center justify-center ml-1"
              >
                <svg
                  xmlns="http://www.w3.org/2000/svg"
                  viewBox="0 0 24 24"
                  fill="none"
                  stroke="currentColor"
                  strokeWidth="2"
                  strokeLinecap="round"
                  strokeLinejoin="round"
                  className="w-5 h-5"
                >
                  <rect width="18" height="18" x="3" y="3" rx="4" />
                  <path d="M9 3v18" />
                </svg>
              </button>
            </>
          )}
        </div>

        {/* Navigation Items */}
        {isSidebarCollapsed ? (
          <div className="flex-1 flex flex-col items-center justify-start pt-1">
            <Dock
              items={collapsedNavItems}
              direction="vertical"
              baseItemSize={44}
              magnification={58}
              distance={130}
              panelHeight={48}
            />
          </div>
        ) : (
          <div className="flex-1 flex flex-col gap-2">
            {/* Dashboard */}
            <div className="relative group">
              <button
                onClick={() => {
                  onSelectTab('dashboard');
                  setMobileMenuOpen(false);
                }}
                className={`w-full flex items-center gap-3 px-3 py-2 rounded-lg transition-all duration-150 active:scale-90 ${
                  currentTab === 'dashboard'
                    ? 'bg-secondary-container text-on-secondary-container font-bold border-l-4 border-primary'
                    : 'text-on-surface-variant hover:bg-surface-container-high'
                }`}
              >
                <span
                  className="material-symbols-outlined shrink-0"
                  style={{ fontVariationSettings: currentTab === 'dashboard' ? '"FILL" 1' : '"FILL" 0' }}
                >
                  dashboard
                </span>
                <span className="text-label-md font-label text-sm whitespace-nowrap">Dashboard</span>
              </button>
            </div>

            {/* Follow-Up Command Center */}
            <div className="relative group">
              <button
                onClick={() => {
                  onSelectTab('followup');
                  setMobileMenuOpen(false);
                }}
                className={`w-full flex items-center gap-3 px-3 py-2 rounded-lg transition-all duration-150 active:scale-90 ${
                  currentTab === 'followup'
                    ? 'bg-secondary-container text-on-secondary-container font-bold border-l-4 border-primary'
                    : 'text-on-surface-variant hover:bg-surface-container-high'
                }`}
              >
                <span
                  className="material-symbols-outlined shrink-0 text-amber-500"
                  style={{ fontVariationSettings: currentTab === 'followup' ? '"FILL" 1' : '"FILL" 0' }}
                >
                  bolt
                </span>
                <span className="text-label-md font-label text-sm whitespace-nowrap font-bold flex items-center justify-between w-full">
                  <span>Follow-Up Command</span>
                  <span className="text-[9px] px-1.5 py-0.2 rounded bg-amber-100 text-amber-900 uppercase font-black">AI</span>
                </span>
              </button>
            </div>

            {/* Manager & Team */}
            <div className="relative group">
              <button
                onClick={() => {
                  onSelectTab('manager');
                  setMobileMenuOpen(false);
                }}
                className={`w-full flex items-center gap-3 px-3 py-2 rounded-lg transition-all duration-150 active:scale-90 ${
                  currentTab === 'manager'
                    ? 'bg-secondary-container text-on-secondary-container font-bold border-l-4 border-primary'
                    : 'text-on-surface-variant hover:bg-surface-container-high'
                }`}
              >
                <span
                  className="material-symbols-outlined shrink-0"
                  style={{ fontVariationSettings: currentTab === 'manager' ? '"FILL" 1' : '"FILL" 0' }}
                >
                  supervisor_account
                </span>
                <span className="text-label-md font-label text-sm whitespace-nowrap">Manager & Team</span>
              </button>
            </div>

            {/* Prospects */}
            <div className="relative group">
              <button
                onClick={() => {
                  onSelectTab('prospects');
                  setMobileMenuOpen(false);
                }}
                className={`w-full flex items-center gap-3 px-3 py-2 rounded-lg transition-all duration-150 active:scale-90 ${
                  currentTab === 'prospects'
                    ? 'bg-secondary-container text-on-secondary-container font-bold border-l-4 border-primary'
                    : 'text-on-surface-variant hover:bg-surface-container-high'
                }`}
              >
                <span
                  className="material-symbols-outlined shrink-0"
                  style={{ fontVariationSettings: currentTab === 'prospects' ? '"FILL" 1' : '"FILL" 0' }}
                >
                  group
                </span>
                <span className="text-label-md font-label text-sm whitespace-nowrap">Prospects</span>
              </button>
            </div>

            {/* Pipeline */}
            <div className="relative group">
              <button
                onClick={() => {
                  onSelectTab('pipeline');
                  setMobileMenuOpen(false);
                }}
                className={`w-full flex items-center gap-3 px-3 py-2 rounded-lg transition-all duration-150 active:scale-90 ${
                  currentTab === 'pipeline'
                    ? 'bg-secondary-container text-on-secondary-container font-bold border-l-4 border-primary'
                    : 'text-on-surface-variant hover:bg-surface-container-high'
                }`}
              >
                <span
                  className="material-symbols-outlined shrink-0"
                  style={{ fontVariationSettings: currentTab === 'pipeline' ? '"FILL" 1' : '"FILL" 0' }}
                >
                  account_tree
                </span>
                <span className="text-label-md font-label text-sm whitespace-nowrap">Pipeline</span>
              </button>
            </div>

            {/* Analytics */}
            <div className="relative group">
              <button
                onClick={() => {
                  onSelectTab('analytics');
                  setMobileMenuOpen(false);
                }}
                className={`w-full flex items-center gap-3 px-3 py-2 rounded-lg transition-all duration-150 active:scale-90 ${
                  currentTab === 'analytics'
                    ? 'bg-secondary-container text-on-secondary-container font-bold border-l-4 border-primary'
                    : 'text-on-surface-variant hover:bg-surface-container-high'
                }`}
              >
                <span
                  className="material-symbols-outlined shrink-0"
                  style={{ fontVariationSettings: currentTab === 'analytics' ? '"FILL" 1' : '"FILL" 0' }}
                >
                  analytics
                </span>
                <span className="text-label-md font-label text-sm whitespace-nowrap">Analytics</span>
              </button>
            </div>
          </div>
        )}

        {/* Bottom Profile & Logout */}
        {isSidebarCollapsed ? (
          <div className="mt-auto border-t border-outline-variant pt-3 flex flex-col items-center">
            <Dock
              items={collapsedBottomItems}
              direction="vertical"
              baseItemSize={40}
              magnification={52}
              distance={110}
              panelHeight={44}
            />
          </div>
        ) : (
          <div className="mt-auto border-t border-outline-variant pt-4 flex flex-col gap-2">
            <div className="relative group">
              <button
                type="button"
                onClick={() => {
                  onSelectTab('settings');
                  setMobileMenuOpen(false);
                }}
                className="w-full flex items-center gap-3 px-3 py-2 rounded-lg text-on-surface-variant hover:bg-surface-container-high transition-colors active:scale-90 cursor-pointer text-left"
              >
                <span className="material-symbols-outlined shrink-0">account_circle</span>
                <span className="text-label-md font-label text-sm truncate">
                  {currentUser
                    ? `${currentUser.full_name} (${
                        currentUser.role === 'admin'
                          ? 'Admin'
                          : currentUser.role === 'manager'
                          ? 'Manager'
                          : 'Sales Rep'
                      })`
                    : 'User Profile'}
                </span>
              </button>
            </div>

            <div className="relative group">
              <button
                type="button"
                onClick={() => {
                  if (onLogout) {
                    onLogout();
                  } else {
                    authService.logout();
                    window.location.reload();
                  }
                }}
                className="w-full flex items-center gap-3 px-3 py-2 rounded-lg text-error hover:bg-error-container hover:text-on-error-container transition-colors active:scale-90 cursor-pointer text-left"
              >
                <span className="material-symbols-outlined shrink-0">logout</span>
                <span className="text-label-md font-label text-sm truncate">Log Out</span>
              </button>
            </div>
          </div>
        )}
      </aside>

      {/* Main Content Wrapper */}
      <div className="flex-1 flex flex-col h-screen min-w-0 bg-surface-container-low overflow-hidden">
        {/* TopNavBar */}
        <header className="bg-surface border-b border-outline-variant flex justify-between items-center w-full h-16 px-4 sm:px-6 z-20 shrink-0 gap-3">
          {/* Left search & mobile toggle */}
          <div className="flex items-center gap-3 min-w-0 flex-1 max-w-xl">
            <button
              onClick={() => setMobileMenuOpen(!mobileMenuOpen)}
              className="md:hidden text-on-surface-variant hover:text-primary p-1.5 rounded-xl hover:bg-surface-container-high transition-colors shrink-0"
              aria-label="Toggle mobile menu"
            >
              <span className="material-symbols-outlined text-xl">menu</span>
            </button>
            <div className="w-full">
              <GlobalSearchBar
                onNavigateToProspect={onNavigateToProspect}
                onNavigateToTab={onSelectTab}
              />
            </div>
          </div>

          {/* Right Action Items */}
          <div className="flex items-center justify-end gap-1.5 sm:gap-2 shrink-0">
            {/* Active AI Model Selector */}
            <div className="flex items-center gap-1.5 bg-surface-container-high/80 border border-outline-variant/80 rounded-xl px-2.5 py-1.5 text-xs shadow-2xs">
              <span className={`w-2 h-2 rounded-full shrink-0 ${
                activeModel === 'gemini'
                  ? 'bg-blue-500 shadow-xs shadow-blue-500/50 animate-pulse'
                  : activeModel === 'local'
                  ? 'bg-emerald-500 shadow-xs shadow-emerald-500/50'
                  : activeModel === 'openai'
                  ? 'bg-purple-500 shadow-xs shadow-purple-500/50'
                  : 'bg-slate-400'
              }`} />
              <span className="text-[10px] uppercase font-bold text-on-surface-variant hidden md:inline">Model:</span>
              <select
                value={activeModel}
                onChange={(e) => handleModelSelect(e.target.value)}
                className="bg-transparent text-on-surface font-semibold text-xs border-none focus:outline-none cursor-pointer pr-1"
                title="Active AI LLM Model"
              >
                <option value="gemini">Google Gemini 2.5 Flash</option>
                <option value="local">Local LLM (Ollama)</option>
                <option value="openai">OpenAI (GPT-4o-mini)</option>
                <option value="heuristic">Heuristic (Rule-Based)</option>
              </select>
            </div>

            {/* Calendar Schedule Trigger */}
            <button
              type="button"
              onClick={onOpenCalendarModal}
              title="Commercial Schedule & Calendar"
              aria-label="Calendar Schedule"
              className="text-on-surface-variant hover:text-primary hover:bg-surface-container-high transition-colors cursor-pointer p-2 rounded-xl shrink-0"
            >
              <span className="material-symbols-outlined text-xl">calendar_today</span>
            </button>

            {/* Notification Bell with Intelligence Popover */}
            <div className="relative shrink-0">
              <button
                type="button"
                onClick={() => setNotificationsOpen(!notificationsOpen)}
                title="Intelligence Alerts & Notifications"
                aria-label="Notifications"
                className="text-on-surface-variant hover:text-primary hover:bg-surface-container-high transition-colors cursor-pointer relative p-2 rounded-xl"
              >
                <span className="material-symbols-outlined text-xl">notifications</span>
                <span className="absolute top-1.5 right-1.5 w-2 h-2 bg-primary rounded-full" />
              </button>

              {notificationsOpen && (
                <div className="absolute right-0 mt-2 w-80 bg-surface rounded-2xl shadow-2xl border border-outline-variant p-4 space-y-3 z-50 animate-in fade-in duration-150">
                  <div className="flex items-center justify-between border-b border-outline-variant/60 pb-2">
                    <span className="text-xs font-bold text-on-surface">Intelligence Alerts</span>
                    <span className="text-[10px] text-primary font-bold bg-primary-container px-2 py-0.5 rounded-full">
                      2 Alerts
                    </span>
                  </div>
                  <div className="space-y-2 text-xs">
                    <div className="p-2.5 bg-surface-container-low rounded-xl border border-outline-variant/60">
                      <div className="font-bold text-on-surface">Priority Opportunity: Elena Rostova</div>
                      <div className="text-on-surface-variant text-[11px] mt-0.5">Lead score calibrated to 99/100 (Critical tier).</div>
                    </div>
                    <div className="p-2.5 bg-surface-container-low rounded-xl border border-outline-variant/60">
                      <div className="font-bold text-on-surface">Discovery Analysis Ready</div>
                      <div className="text-on-surface-variant text-[11px] mt-0.5">David Sterling call intelligence recorded.</div>
                    </div>
                  </div>
                </div>
              )}
            </div>

            {/* Settings Gear Icon (Beside Notifications) */}
            <button
              type="button"
              onClick={() => onSelectTab('settings')}
              title="Platform Settings & Preferences"
              aria-label="Settings"
              className={`p-2 rounded-xl transition-all cursor-pointer shrink-0 ${
                currentTab === 'settings'
                  ? 'bg-secondary-container text-on-secondary-container font-bold shadow-xs'
                  : 'text-on-surface-variant hover:text-primary hover:bg-surface-container-high'
              }`}
            >
              <span className="material-symbols-outlined text-xl">settings</span>
            </button>
          </div>
        </header>

        {/* Main Canvas Scroll Area */}
        <main className="flex-1 overflow-y-auto min-h-0 flex flex-col">
          {children}
        </main>
      </div>
    </div>
  );
};
