import React, { useState, useEffect } from 'react';
import { AppLayout } from './components/layout/AppLayout';
import { DashboardView } from './components/dashboard/DashboardView';
import { ManagerDashboard } from './components/dashboard/ManagerDashboard';
import { ProspectsView } from './components/prospects/ProspectsView';
import { PipelineView } from './components/pipeline/PipelineView';
import { AnalyticsView } from './components/analytics/AnalyticsView';
import { FollowUpCommandCenter } from './components/followup/FollowUpCommandCenter';
import { CreateProspectModal } from './components/modals/CreateProspectModal';
import { SendEmailModal } from './components/modals/SendEmailModal';
import { AILabModal } from './components/ai/AILabModal';
import { CalendarModal } from './components/modals/CalendarModal';
import { EmailIntegrationSettings } from './components/settings/EmailIntegrationSettings';
import { CalendarIntegrationSettings } from './components/settings/CalendarIntegrationSettings';
import { DigestSettings } from './components/settings/DigestSettings';
import { Prospect, User } from './types/crm';
import { prospectService } from './services/prospects';
import { authService } from './services/auth';
import { SignInView } from './components/auth/SignInView';
import { SignUpView, SignUpFormData } from './components/auth/SignUpView';
import { SetPasswordView } from './components/auth/SetPasswordView';
import { themeService, ThemeMode } from './services/theme';
import { getSelectedModel, setSelectedModel } from './services/api';

export function App() {
  const [currentUser, setCurrentUser] = useState<User | null>(null);
  const [authLoading, setAuthLoading] = useState<boolean>(true);
  const [authView, setAuthView] = useState<'login' | 'signup' | 'set-password'>('login');
  const [signUpData, setSignUpData] = useState<SignUpFormData>({
    fullName: '',
    mobile: '',
    email: '',
    dob: '',
    gender: '',
  });

  const [currentTab, setCurrentTab] = useState<'dashboard' | 'manager' | 'followup' | 'prospects' | 'pipeline' | 'analytics' | 'settings'>('dashboard');
  const [settingsCategory, setSettingsCategory] = useState<'account' | 'email' | 'calendar' | 'digest' | 'preferences' | 'ai' | 'security'>('account');
  const [currentTheme, setCurrentTheme] = useState<ThemeMode>(themeService.getTheme());
  
  // Centralized Modal States
  const [isCreateProspectOpen, setIsCreateProspectOpen] = useState(false);
  const [isAILabOpen, setIsAILabOpen] = useState(false);
  const [isSendEmailOpen, setIsSendEmailOpen] = useState(false);
  const [isCalendarOpen, setIsCalendarOpen] = useState(false);
  const [activeProspectForAction, setActiveProspectForAction] = useState<Prospect | null>(null);
  const [emailModalDraft, setEmailModalDraft] = useState<{ subject?: string; body?: string }>({});
  const [savedSettingsSuccess, setSavedSettingsSuccess] = useState(false);
  const [profileSaving, setProfileSaving] = useState(false);

  // Settings form states
  const [profileFullName, setProfileFullName] = useState(currentUser?.full_name || '');
  const [prefCurrency, setPrefCurrency] = useState(() => localStorage.getItem('nexus_pref_currency') || 'USD ($)');
  const [prefStaleThreshold, setPrefStaleThreshold] = useState(() => localStorage.getItem('nexus_pref_stale_days') || '5');
  const [prefAiModel, setPrefAiModel] = useState<string>(getSelectedModel);

  // Sync profile name when currentUser changes
  useEffect(() => {
    if (currentUser?.full_name) {
      setProfileFullName(currentUser.full_name);
    }
  }, [currentUser]);

  // Sync active AI model when changed globally
  useEffect(() => {
    const handleModelChanged = (e: any) => {
      if (e?.detail?.model) {
        setPrefAiModel(e.detail.model);
      }
    };
    window.addEventListener('nexus:model_changed', handleModelChanged);
    return () => window.removeEventListener('nexus:model_changed', handleModelChanged);
  }, []);

  // Initialize theme listener
  useEffect(() => {
    const cleanup = themeService.initThemeListener();
    return cleanup;
  }, []);

  // Restore authenticated session on initial mount
  useEffect(() => {
    let isMounted = true;

    async function restoreSession() {
      if (!authService.isAuthenticated()) {
        if (isMounted) {
          setCurrentUser(null);
          setAuthLoading(false);
        }
        return;
      }

      try {
        const user = await authService.getCurrentUser();
        if (isMounted) {
          setCurrentUser(user);
        }
      } catch (err) {
        console.warn('[Session restoration error]:', err);
        authService.logout();
        if (isMounted) {
          setCurrentUser(null);
        }
      } finally {
        if (isMounted) {
          setAuthLoading(false);
        }
      }
    }

    restoreSession();

    const handleAuthCleared = () => {
      if (isMounted) {
        setCurrentUser(null);
        setAuthView('login');
      }
    };

    window.addEventListener('nexus:auth_cleared', handleAuthCleared);
    return () => {
      isMounted = false;
      window.removeEventListener('nexus:auth_cleared', handleAuthCleared);
    };
  }, []);

  const handleLogout = () => {
    authService.logout();
    setCurrentUser(null);
    setAuthView('login');
    setActiveProspectForAction(null);
    setCurrentTab('dashboard');
  };

  const handleOpenEmail = (prospect?: Prospect, initialSubject?: string, initialBody?: string) => {
    if (prospect) {
      setActiveProspectForAction(prospect);
    }
    setEmailModalDraft({ subject: initialSubject, body: initialBody });
    setIsSendEmailOpen(true);
  };

  const handleOpenProspectDetail = (prospect: Prospect) => {
    setActiveProspectForAction(prospect);
    setCurrentTab('prospects');
  };

  const handleNavigateToProspectById = async (prospectId: number) => {
    try {
      const p = await prospectService.getProspectById(prospectId);
      if (p) {
        setActiveProspectForAction(p);
        setCurrentTab('prospects');
      } else {
        setCurrentTab('prospects');
      }
    } catch {
      setCurrentTab('prospects');
    }
  };

  const handleSelectTab = (tab: 'dashboard' | 'manager' | 'followup' | 'prospects' | 'pipeline' | 'analytics' | 'settings') => {
    setActiveProspectForAction(null);
    setCurrentTab(tab);
  };

  const handleSaveAccountSettings = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!profileFullName.trim()) return;
    setProfileSaving(true);
    try {
      const updated = await authService.updateProfile({ full_name: profileFullName.trim() });
      setCurrentUser(updated);
      setSavedSettingsSuccess(true);
      setTimeout(() => setSavedSettingsSuccess(false), 2500);
    } catch (err: any) {
      console.error('[Failed to update account profile]:', err);
    } finally {
      setProfileSaving(false);
    }
  };

  const handleSavePreferences = (e: React.FormEvent) => {
    e.preventDefault();
    localStorage.setItem('nexus_pref_currency', prefCurrency);
    localStorage.setItem('nexus_pref_stale_days', String(prefStaleThreshold));
    setSavedSettingsSuccess(true);
    setTimeout(() => setSavedSettingsSuccess(false), 2500);
  };

  const handleSaveAiConfig = (e: React.FormEvent) => {
    e.preventDefault();
    setSelectedModel(prefAiModel);
    setSavedSettingsSuccess(true);
    setTimeout(() => setSavedSettingsSuccess(false), 2500);
  };

  // Loading state during initial session check
  if (authLoading) {
    return (
      <div className="min-h-screen bg-surface-container-low flex flex-col items-center justify-center gap-3">
        <span className="material-symbols-outlined animate-spin text-primary text-4xl">
          progress_activity
        </span>
        <span className="text-xs text-on-surface-variant font-medium tracking-wide">
          Connecting to Nexus CRM...
        </span>
      </div>
    );
  }

  // Unauthenticated Views: Login, Signup, Set Password
  if (!currentUser) {
    if (authView === 'signup') {
      return (
        <SignUpView
          initialData={signUpData}
          onProceedToPassword={(data) => {
            setSignUpData(data);
            setAuthView('set-password');
          }}
          onGoToSignIn={() => setAuthView('login')}
        />
      );
    }

    if (authView === 'set-password') {
      return (
        <SetPasswordView
          registrationData={signUpData}
          onSuccess={(user) => {
            setCurrentUser(user);
            setCurrentTab('dashboard');
          }}
          onBackToRegistration={() => setAuthView('signup')}
        />
      );
    }

    return (
      <SignInView
        onSuccess={(user) => {
          setCurrentUser(user);
          setCurrentTab('dashboard');
        }}
        onGoToSignUp={() => setAuthView('signup')}
      />
    );
  }

  // Authenticated Application
  return (
    <AppLayout
      currentTab={currentTab}
      onSelectTab={handleSelectTab}
      onOpenCreateModal={() => setIsCreateProspectOpen(true)}
      onOpenAILab={() => setIsAILabOpen(true)}
      onOpenCalendarModal={() => setIsCalendarOpen(true)}
      onNavigateToProspect={handleNavigateToProspectById}
      currentUser={currentUser}
      onLogout={handleLogout}
    >
      {/* View Switcher */}
      {currentTab === 'dashboard' && (
        <DashboardView
          currentUser={currentUser}
          onNavigateTab={handleSelectTab}
          onOpenCreateModal={() => setIsCreateProspectOpen(true)}
          onOpenAILab={() => setIsAILabOpen(true)}
          onOpenEmailModal={handleOpenEmail}
          onOpenProspect={handleOpenProspectDetail}
          onOpenCalendarModal={() => setIsCalendarOpen(true)}
        />
      )}

      {currentTab === 'followup' && (
        <FollowUpCommandCenter
          onOpenProspectDrawer={handleNavigateToProspectById}
          onOpenEmailModal={handleOpenEmail}
        />
      )}

      {currentTab === 'manager' && (
        <ManagerDashboard
          onSelectProspect={handleNavigateToProspectById}
        />
      )}

      {currentTab === 'prospects' && (
        <ProspectsView
          initialSelectedProspect={activeProspectForAction}
          onOpenCreateModal={() => setIsCreateProspectOpen(true)}
          onOpenEmailModal={handleOpenEmail}
          onOpenAILab={() => setIsAILabOpen(true)}
        />
      )}

      {currentTab === 'pipeline' && (
        <PipelineView
          onOpenProspect={handleOpenProspectDetail}
          onOpenCreateModal={() => setIsCreateProspectOpen(true)}
          onOpenEmailModal={handleOpenEmail}
        />
      )}

      {currentTab === 'analytics' && (
        <AnalyticsView
          onOpenProspect={handleOpenProspectDetail}
          onOpenEmailModal={handleOpenEmail}
          onOpenCalendarModal={() => setIsCalendarOpen(true)}
        />
      )}

      {currentTab === 'settings' && (
        <div className="p-4 sm:p-6 lg:p-8 max-w-5xl mx-auto w-full space-y-6 animate-in fade-in duration-200">
          <div>
            <h1 className="text-2xl font-headline font-bold text-on-surface">Platform Settings &amp; Preferences</h1>
            <p className="text-xs text-on-surface-variant mt-1">
              Manage your profile, email integrations, Slack/Teams daily digests, AI intelligence engine, and security configuration.
            </p>
          </div>

          {savedSettingsSuccess && (
            <div className="p-3 bg-emerald-50 text-emerald-800 border border-emerald-300 rounded-xl text-xs font-semibold flex items-center gap-2 animate-in fade-in">
              <span className="material-symbols-outlined text-emerald-600 text-sm">check_circle</span>
              <span>Preferences saved successfully.</span>
            </div>
          )}

          <div className="grid grid-cols-1 md:grid-cols-4 gap-6">
            {/* Sidebar Navigation */}
            <div className="space-y-1">
              {[
                { key: 'account', label: 'Account & Team Directory', icon: 'account_circle' },
                { key: 'email', label: 'Email Service Integrations', icon: 'mail' },
                { key: 'calendar', label: 'Calendar Schedule Sync', icon: 'calendar_month' },
                { key: 'digest', label: 'Daily Intelligence Digest', icon: 'notifications_active' },
                { key: 'preferences', label: 'Pipeline & Display Preferences', icon: 'tune' },
                { key: 'ai', label: 'AI Intelligence Engine & Models', icon: 'psychology' },
                { key: 'security', label: 'Security, Governance & Isolation', icon: 'shield' },
              ].map((cat) => (
                <button
                  key={cat.key}
                  type="button"
                  onClick={() => setSettingsCategory(cat.key as any)}
                  className={`w-full flex items-center gap-2.5 px-3.5 py-2.5 rounded-xl text-xs font-bold transition-all text-left cursor-pointer ${
                    settingsCategory === cat.key
                      ? 'bg-primary text-on-primary shadow-xs'
                      : 'text-on-surface-variant hover:bg-surface-container-high hover:text-on-surface'
                  }`}
                >
                  <span className="material-symbols-outlined text-base">{cat.icon}</span>
                  <span>{cat.label}</span>
                </button>
              ))}
            </div>

            {/* Main Settings Card */}
            <div className="md:col-span-3 bg-surface rounded-2xl p-6 border border-outline-variant/80 shadow-xs space-y-6">
              {settingsCategory === 'account' && (
                <div className="space-y-6">
                  <form onSubmit={handleSaveAccountSettings} className="space-y-4">
                    <div className="border-b border-outline-variant/60 pb-3">
                      <h3 className="text-sm font-bold text-on-surface">Account Profile</h3>
                      <p className="text-xs text-on-surface-variant">Your user account and organization identity</p>
                    </div>

                    <div className="grid grid-cols-1 sm:grid-cols-2 gap-4 text-xs">
                      <div>
                        <label className="block font-bold text-on-surface mb-1">Full Name</label>
                        <input
                          type="text"
                          value={profileFullName}
                          onChange={(e) => setProfileFullName(e.target.value)}
                          placeholder="Your Name"
                          required
                          className="w-full px-3 py-2 border border-outline-variant rounded-xl bg-surface-container-low focus:bg-surface focus:outline-none focus:ring-2 focus:ring-primary/20"
                        />
                      </div>
                      <div>
                        <label className="block font-bold text-on-surface mb-1">Email Address</label>
                        <input
                          type="email"
                          value={currentUser?.email || 'alex.mercer@apexcloud.io'}
                          disabled
                          className="w-full px-3 py-2 border border-outline-variant rounded-xl bg-surface-container-high text-on-surface-variant cursor-not-allowed"
                        />
                      </div>
                      <div>
                        <label className="block font-bold text-on-surface mb-1">Role &amp; Permissions</label>
                        <input
                          type="text"
                          value={
                            currentUser?.role === 'admin'
                              ? 'Admin / Executive'
                              : currentUser?.role === 'manager'
                              ? 'Commercial Sales Manager'
                              : 'Enterprise Sales Representative'
                          }
                          disabled
                          className="w-full px-3 py-2 border border-outline-variant rounded-xl bg-surface-container-high text-on-surface-variant cursor-not-allowed"
                        />
                      </div>
                      <div>
                        <label className="block font-bold text-on-surface mb-1">Organization &amp; Team</label>
                        <input
                          type="text"
                          value="Nexus Enterprise Corp (Strategic Enterprise Team)"
                          disabled
                          className="w-full px-3 py-2 border border-outline-variant rounded-xl bg-surface-container-high text-on-surface-variant cursor-not-allowed"
                        />
                      </div>
                    </div>

                    <div className="flex justify-end pt-2">
                      <button
                        type="submit"
                        disabled={profileSaving}
                        className="px-4 py-2 bg-primary text-on-primary rounded-xl text-xs font-bold shadow-xs hover:bg-primary/90 disabled:opacity-50 transition-all cursor-pointer"
                      >
                        {profileSaving ? 'Saving Changes...' : 'Save Account Changes'}
                      </button>
                    </div>
                  </form>
                </div>
              )}

              {/* Email Integrations (Gmail / Outlook) */}
              {settingsCategory === 'email' && (
                <EmailIntegrationSettings />
              )}

              {/* Calendar Integrations (Google Calendar / Outlook Calendar) */}
              {settingsCategory === 'calendar' && (
                <CalendarIntegrationSettings />
              )}

              {/* Slack & Microsoft Teams Daily Digest */}
              {settingsCategory === 'digest' && (
                <DigestSettings />
              )}

              {settingsCategory === 'preferences' && (
                <form onSubmit={handleSavePreferences} className="space-y-5">
                  <div className="border-b border-outline-variant/60 pb-3">
                    <h3 className="text-sm font-bold text-on-surface">Pipeline &amp; Display Preferences</h3>
                    <p className="text-xs text-on-surface-variant">Appearance theme, default currency display, and stale deal alerts</p>
                  </div>

                  {/* Theme Selector */}
                  <div className="space-y-2">
                    <label className="block font-bold text-on-surface text-xs uppercase tracking-wider">
                      Appearance &amp; Theme
                    </label>
                    <div className="grid grid-cols-3 gap-3">
                      {[
                        { mode: 'light' as ThemeMode, label: 'Light Mode', icon: 'light_mode', desc: 'Crisp, high-contrast' },
                        { mode: 'dark' as ThemeMode, label: 'Dark Mode', icon: 'dark_mode', desc: 'Low-glare night aesthetic' },
                        { mode: 'system' as ThemeMode, label: 'System Default', icon: 'settings_brightness', desc: 'Follows OS preference' },
                      ].map((item) => (
                        <button
                          key={item.mode}
                          type="button"
                          onClick={() => {
                            themeService.setTheme(item.mode);
                            setCurrentTheme(item.mode);
                          }}
                          className={`p-3 rounded-xl border text-left transition-all cursor-pointer ${
                            currentTheme === item.mode
                              ? 'bg-primary/10 border-primary ring-2 ring-primary/20 text-primary'
                              : 'bg-surface border-outline-variant/70 text-on-surface hover:bg-surface-container-high'
                          }`}
                        >
                          <div className="flex items-center gap-2 mb-1">
                            <span className="material-symbols-outlined text-lg">{item.icon}</span>
                            <span className="font-bold text-xs">{item.label}</span>
                          </div>
                          <p className="text-[10px] text-on-surface-variant">{item.desc}</p>
                        </button>
                      ))}
                    </div>
                  </div>

                  <div className="grid grid-cols-1 sm:grid-cols-2 gap-4 text-xs pt-2">
                    <div>
                      <label className="block font-bold text-on-surface mb-1">Default Currency</label>
                      <select
                        value={prefCurrency}
                        onChange={(e) => setPrefCurrency(e.target.value)}
                        className="w-full px-3 py-2 border border-outline-variant rounded-xl bg-surface-container-low focus:bg-surface"
                      >
                        <option value="USD ($)">USD ($)</option>
                        <option value="EUR (€)">EUR (€)</option>
                        <option value="GBP (£)">GBP (£)</option>
                      </select>
                    </div>
                    <div>
                      <label className="block font-bold text-on-surface mb-1">Stale Lead Threshold (Days)</label>
                      <input
                        type="number"
                        min={1}
                        max={90}
                        value={prefStaleThreshold}
                        onChange={(e) => setPrefStaleThreshold(e.target.value)}
                        className="w-full px-3 py-2 border border-outline-variant rounded-xl bg-surface-container-low focus:bg-surface"
                      />
                    </div>
                  </div>

                  <div className="flex justify-end pt-2">
                    <button
                      type="submit"
                      className="px-4 py-2 bg-primary text-on-primary rounded-xl text-xs font-bold shadow-xs hover:bg-primary/90 transition-all cursor-pointer"
                    >
                      Save Preferences
                    </button>
                  </div>
                </form>
              )}

              {settingsCategory === 'ai' && (
                <form onSubmit={handleSaveAiConfig} className="space-y-4">
                  <div className="border-b border-outline-variant/60 pb-3">
                    <h3 className="text-sm font-bold text-on-surface">AI Intelligence Engine</h3>
                    <p className="text-xs text-on-surface-variant">LLM routing and deterministic heuristic fallback configuration</p>
                  </div>

                  <div className="space-y-3 text-xs">
                    <div>
                      <label className="block font-bold text-on-surface mb-1">Primary LLM Provider</label>
                      <select
                        value={prefAiModel}
                        onChange={(e) => setPrefAiModel(e.target.value)}
                        className="w-full px-3 py-2 border border-outline-variant rounded-xl bg-surface-container-low focus:bg-surface font-semibold"
                      >
                        <option value="gemini">Google Gemini (Gemini 2.5 Flash)</option>
                        <option value="local">Local LLM (Ollama / Llama 3)</option>
                        <option value="openai">OpenAI (GPT-4o-mini)</option>
                        <option value="heuristic">Heuristic Rule-Based Engine (Fallback)</option>
                      </select>
                    </div>

                    <div className="p-3 bg-surface-container-low rounded-xl border border-outline-variant/60 space-y-1">
                      <span className="font-bold text-on-surface block text-[11px]">Explainable AI &amp; Audit Logging</span>
                      <p className="text-[11px] text-on-surface-variant">
                        Every scoring recommendation, email draft, and stale explanation transparently logs its analysis mode (LLM vs Rule-Based Fallback) with confidence metrics.
                      </p>
                    </div>
                  </div>

                  <div className="flex justify-end pt-2">
                    <button
                      type="submit"
                      className="px-4 py-2 bg-primary text-on-primary rounded-xl text-xs font-bold shadow-xs hover:bg-primary/90 transition-all cursor-pointer"
                    >
                      Save AI Configuration
                    </button>
                  </div>
                </form>
              )}

              {settingsCategory === 'security' && (
                <div className="space-y-4">
                  <div className="border-b border-outline-variant/60 pb-3">
                    <h3 className="text-sm font-bold text-on-surface">Security &amp; Tenant Data Isolation</h3>
                    <p className="text-xs text-on-surface-variant">Data governance, encryption standards, and session isolation</p>
                  </div>

                  <div className="space-y-2 text-xs">
                    <div className="p-3.5 bg-surface-container-low rounded-xl border border-outline-variant/60 flex items-center justify-between">
                      <div>
                        <div className="font-bold text-on-surface">Multi-Tenant Isolation</div>
                        <div className="text-[11px] text-on-surface-variant">Strict organization boundaries enforced on all database queries</div>
                      </div>
                      <span className="text-[10px] font-bold px-2 py-0.5 rounded-full bg-emerald-50 text-emerald-800 border border-emerald-200">
                        ENFORCED
                      </span>
                    </div>

                    <div className="p-3.5 bg-surface-container-low rounded-xl border border-outline-variant/60 flex items-center justify-between">
                      <div>
                        <div className="font-bold text-on-surface">OAuth Token AES-Fernet Encryption</div>
                        <div className="text-[11px] text-on-surface-variant">Gmail and Outlook tokens encrypted with cryptographic salt at rest</div>
                      </div>
                      <span className="text-[10px] font-bold px-2 py-0.5 rounded-full bg-emerald-50 text-emerald-800 border border-emerald-200">
                        ACTIVE
                      </span>
                    </div>

                    <div className="p-3.5 bg-surface-container-low rounded-xl border border-outline-variant/60 flex items-center justify-between">
                      <div>
                        <div className="font-bold text-on-surface">SOC2 / HIPAA Compliance Safeguards</div>
                        <div className="text-[11px] text-on-surface-variant">Role-based access control and token masking in API responses</div>
                      </div>
                      <span className="text-[10px] font-bold px-2 py-0.5 rounded-full bg-emerald-50 text-emerald-800 border border-emerald-200">
                        COMPLIANT
                      </span>
                    </div>
                  </div>
                </div>
              )}
            </div>
          </div>
        </div>
      )}

      {/* Centralized Modals */}
      <CreateProspectModal
        isOpen={isCreateProspectOpen}
        onClose={() => setIsCreateProspectOpen(false)}
        onCreated={(newProspect: Prospect) => {
          setIsCreateProspectOpen(false);
          setActiveProspectForAction(newProspect);
          setCurrentTab('prospects');
        }}
      />

      <AILabModal
        isOpen={isAILabOpen}
        onClose={() => setIsAILabOpen(false)}
      />

      <SendEmailModal
        isOpen={isSendEmailOpen}
        onClose={() => setIsSendEmailOpen(false)}
        currentUser={currentUser}
        prospect={activeProspectForAction}
        initialSubject={emailModalDraft.subject}
        initialBody={emailModalDraft.body}
      />

      <CalendarModal
        isOpen={isCalendarOpen}
        currentUser={currentUser}
        onClose={() => setIsCalendarOpen(false)}
      />
    </AppLayout>
  );
}

export default App;
