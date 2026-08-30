import React, { useState } from 'react';

interface AnalyticsScreenProps {
  onNavigate: (screen: 'dashboard' | 'prospects' | 'pipeline' | 'analytics') => void;
}

export const AnalyticsScreen: React.FC<AnalyticsScreenProps> = ({ onNavigate }) => {
  const [timeRange, setTimeRange] = useState('Last 30 Days');

  return (
    <div className="bg-surface text-on-surface font-body antialiased flex h-screen overflow-hidden">
      {/* SideNavBar */}
      <nav className="bg-surface fixed left-0 top-0 h-full w-64 border-r border-outline-variant flex flex-col p-4 z-20">
        <div className="mb-8 flex items-center gap-4">
          <div className="w-12 h-12 rounded-full bg-primary-container text-on-primary-container flex items-center justify-center font-bold text-xl">
            N
          </div>
          <div>
            <h1 className="text-headline-md font-headline font-bold text-on-surface leading-tight text-xl">Nexus CRM</h1>
            <p className="text-label-md font-label text-on-surface-variant">Sales Enterprise</p>
          </div>
        </div>

        <div className="flex-1 flex flex-col gap-2">
          <a
            onClick={() => onNavigate('dashboard')}
            className="flex items-center gap-3 px-3 py-2 rounded-lg text-on-surface-variant hover:bg-surface-container-high transition-colors scale-95 active:scale-90 transition-transform duration-150 cursor-pointer"
          >
            <span className="material-symbols-outlined">dashboard</span>
            <span className="text-label-md font-label text-sm">Dashboard</span>
          </a>
          <a
            onClick={() => onNavigate('prospects')}
            className="flex items-center gap-3 px-3 py-2 rounded-lg text-on-surface-variant hover:bg-surface-container-high transition-colors scale-95 active:scale-90 transition-transform duration-150 cursor-pointer"
          >
            <span className="material-symbols-outlined">group</span>
            <span className="text-label-md font-label text-sm">Prospects</span>
          </a>
          <a
            onClick={() => onNavigate('pipeline')}
            className="flex items-center gap-3 px-3 py-2 rounded-lg text-on-surface-variant hover:bg-surface-container-high transition-colors scale-95 active:scale-90 transition-transform duration-150 cursor-pointer"
          >
            <span className="material-symbols-outlined">account_tree</span>
            <span className="text-label-md font-label text-sm">Pipeline</span>
          </a>
          <a
            onClick={() => onNavigate('analytics')}
            className="flex items-center gap-3 px-3 py-2 rounded-lg bg-secondary-container text-on-secondary-container font-bold border-l-4 border-primary scale-95 active:scale-90 transition-transform duration-150 cursor-pointer"
          >
            <span className="material-symbols-outlined" style={{ fontVariationSettings: '"FILL" 1' }}>
              analytics
            </span>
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

      {/* Main Content Area */}
      <div className="flex-1 flex flex-col ml-64 min-h-screen bg-surface-bright">
        {/* TopNavBar */}
        <header className="bg-surface border-b border-outline-variant flex justify-between items-center w-full h-16 px-6 z-10 sticky top-0 shadow-sm">
          <div className="flex items-center w-1/3">
            <div className="relative w-full max-w-md hidden md:block">
              <span className="material-symbols-outlined absolute left-3 top-1/2 -translate-y-1/2 text-on-surface-variant">
                search
              </span>
              <input
                className="w-full pl-10 pr-4 py-2 rounded-full border border-outline-variant bg-surface-container-low focus:outline-none focus:ring-2 focus:ring-primary focus:border-transparent text-body-md"
                placeholder="Search analytics..."
                type="text"
              />
            </div>
          </div>
          <div className="flex items-center justify-center w-1/3"></div>
          <div className="flex items-center justify-end w-1/3 gap-4">
            <button
              type="button"
              onClick={() => onNavigate('analytics')}
              className="bg-primary text-on-primary px-4 py-2 rounded-lg text-label-md font-bold hover:opacity-90 transition-opacity hidden md:block cursor-pointer"
            >
              Create Report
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
              title="Analytics Apps"
              className="text-on-surface-variant hover:text-primary transition-colors cursor-pointer"
            >
              <span className="material-symbols-outlined">apps</span>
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
            <div
              onClick={() => onNavigate('dashboard')}
              title="Profile"
              className="w-8 h-8 rounded-full bg-primary-container text-on-primary-container flex items-center justify-center font-bold text-sm ml-2 cursor-pointer hover:opacity-80 transition-opacity"
            >
              JD
            </div>
          </div>
        </header>

        {/* Main Canvas */}
        <main className="flex-1 p-8 max-w-7xl mx-auto w-full space-y-8 overflow-y-auto">
          {/* Top Header */}
          <div className="flex justify-between items-end mb-6">
            <div>
              <h2 className="text-display font-display text-on-surface">Performance Analytics</h2>
              <p className="text-body-lg font-body-lg text-on-surface-variant mt-2">
                Overview of pipeline health and sales velocity.
              </p>
            </div>
            <div className="flex gap-2">
              <select
                value={timeRange}
                onChange={(e) => setTimeRange(e.target.value)}
                className="bg-surface border border-outline-variant rounded-lg px-4 py-2 text-body-md font-body-md focus:border-primary focus:ring focus:ring-primary/20"
              >
                <option>Last 30 Days</option>
                <option>This Quarter</option>
                <option>Year to Date</option>
              </select>
            </div>
          </div>

          {/* Overview Stats Grid */}
          <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-6">
            {/* Stat Card 1 */}
            <div className="bg-surface border border-outline-variant rounded-xl p-6 hover:shadow-md transition-shadow group relative overflow-hidden">
              <div className="absolute top-0 right-0 p-4 opacity-10 group-hover:opacity-20 transition-opacity">
                <span className="material-symbols-outlined text-6xl text-primary">group</span>
              </div>
              <p className="text-label-md font-label-md text-on-surface-variant mb-1">Total Prospects</p>
              <p className="text-display font-display text-on-surface">248</p>
              <div className="mt-4 flex items-center gap-1 text-sm text-green-600">
                <span className="material-symbols-outlined text-sm">trending_up</span>
                <span className="font-medium">+12%</span>
                <span className="text-on-surface-variant ml-1">vs last month</span>
              </div>
            </div>

            {/* Stat Card 2 */}
            <div className="bg-surface border border-outline-variant rounded-xl p-6 hover:shadow-md transition-shadow group relative overflow-hidden">
              <div className="absolute top-0 right-0 p-4 opacity-10 group-hover:opacity-20 transition-opacity">
                <span className="material-symbols-outlined text-6xl text-primary">work</span>
              </div>
              <p className="text-label-md font-label-md text-on-surface-variant mb-1">Open Deals</p>
              <p className="text-display font-display text-on-surface">42</p>
              <div className="mt-4 flex items-center gap-1 text-sm text-on-surface-variant">
                <span className="material-symbols-outlined text-sm">horizontal_rule</span>
                <span className="font-medium">Stable</span>
              </div>
            </div>

            {/* Stat Card 3 */}
            <div className="bg-surface border border-outline-variant rounded-xl p-6 hover:shadow-md transition-shadow group relative overflow-hidden">
              <div className="absolute top-0 right-0 p-4 opacity-10 group-hover:opacity-20 transition-opacity">
                <span className="material-symbols-outlined text-6xl text-primary">pie_chart</span>
              </div>
              <p className="text-label-md font-label-md text-on-surface-variant mb-1">Conversion Rate</p>
              <p className="text-display font-display text-on-surface">24%</p>
              <div className="mt-4 flex items-center gap-1 text-sm text-green-600">
                <span className="material-symbols-outlined text-sm">trending_up</span>
                <span className="font-medium">+2.4%</span>
              </div>
            </div>

            {/* Stat Card 4 */}
            <div className="bg-surface border border-outline-variant rounded-xl p-6 hover:shadow-md transition-shadow group relative overflow-hidden">
              <div className="absolute top-0 right-0 p-4 opacity-10 group-hover:opacity-20 transition-opacity">
                <span className="material-symbols-outlined text-6xl text-error">assignment_late</span>
              </div>
              <p className="text-label-md font-label-md text-on-surface-variant mb-1">Overdue Tasks</p>
              <p className="text-display font-display text-on-surface">13</p>
              <div className="mt-4 flex items-center gap-1 text-sm text-error">
                <span className="material-symbols-outlined text-sm">trending_down</span>
                <span className="font-medium">-5</span>
                <span className="text-on-surface-variant ml-1">needs attention</span>
              </div>
            </div>
          </div>

          {/* Charts Bento Grid */}
          <div className="grid grid-cols-1 lg:grid-cols-3 gap-6 mt-8">
            {/* Main Chart (Line) */}
            <div className="lg:col-span-2 bg-surface border border-outline-variant rounded-xl p-6">
              <div className="flex justify-between items-center mb-6">
                <h3 className="text-headline-md font-headline-md text-on-surface font-bold">Activity Over Time</h3>
                <button
                  type="button"
                  onClick={() => onNavigate('analytics')}
                  title="More Options"
                  className="text-on-surface-variant hover:text-primary cursor-pointer p-1 rounded-lg hover:bg-surface-container-high transition-colors"
                >
                  <span className="material-symbols-outlined">more_vert</span>
                </button>
              </div>
              <div className="h-64 flex items-end gap-2 border-l border-b border-outline-variant p-4 relative">
                {/* Y Axis labels */}
                <div className="absolute left-[-30px] top-0 h-full flex flex-col justify-between text-xs text-on-surface-variant py-4">
                  <span>100</span>
                  <span>75</span>
                  <span>50</span>
                  <span>25</span>
                  <span>0</span>
                </div>
                {/* Graph Lines */}
                <div className="absolute inset-0 p-4 pb-0 pl-0">
                  <svg className="w-full h-full" preserveAspectRatio="none" viewBox="0 0 100 100">
                    <polyline
                      className="text-primary opacity-20"
                      fill="none"
                      points="0,80 20,60 40,70 60,30 80,40 100,10"
                      stroke="currentColor"
                      strokeWidth="2"
                    />
                    <polyline
                      className="text-primary"
                      fill="none"
                      points="0,90 20,70 40,50 60,60 80,20 100,30"
                      stroke="currentColor"
                      strokeWidth="3"
                    />
                  </svg>
                </div>
                {/* X Axis Labels */}
                <div className="absolute bottom-[-25px] w-full flex justify-between text-xs text-on-surface-variant pr-8">
                  <span>Mon</span>
                  <span>Tue</span>
                  <span>Wed</span>
                  <span>Thu</span>
                  <span>Fri</span>
                  <span>Sat</span>
                  <span>Sun</span>
                </div>
              </div>
            </div>

            {/* Donut Chart */}
            <div className="bg-surface border border-outline-variant rounded-xl p-6">
              <div className="flex justify-between items-center mb-6">
                <h3 className="text-headline-md font-headline-md text-on-surface font-bold">Task Status</h3>
              </div>
              <div className="h-64 flex flex-col items-center justify-center relative">
                <div className="w-40 h-40 rounded-full border-[16px] border-surface-container-highest relative overflow-hidden">
                  <div
                    className="absolute inset-[-16px] rounded-full"
                    style={{
                      background:
                        'conic-gradient(#6750A4 0% 70%, #B3261E 70% 85%, transparent 85% 100%)',
                    }}
                  />
                  <div className="absolute inset-[16px] bg-surface rounded-full flex flex-col items-center justify-center">
                    <span className="text-headline-lg font-headline-lg font-bold">152</span>
                    <span className="text-label-sm text-on-surface-variant">Total</span>
                  </div>
                </div>
                <div className="mt-6 flex justify-center gap-4 w-full">
                  <div className="flex items-center gap-2">
                    <div className="w-3 h-3 rounded-full bg-primary" />
                    <span className="text-sm">Completed</span>
                  </div>
                  <div className="flex items-center gap-2">
                    <div className="w-3 h-3 rounded-full bg-error" />
                    <span className="text-sm">Overdue</span>
                  </div>
                </div>
              </div>
            </div>

            {/* Bar Chart */}
            <div className="lg:col-span-2 bg-surface border border-outline-variant rounded-xl p-6">
              <div className="flex justify-between items-center mb-6">
                <h3 className="text-headline-md font-headline-md text-on-surface font-bold">Deals by Stage</h3>
              </div>
              <div className="h-64 flex items-end justify-around border-b border-outline-variant pb-2 relative mt-4">
                <div className="absolute inset-0 flex flex-col justify-between pointer-events-none opacity-10">
                  <div className="border-t border-on-surface w-full" />
                  <div className="border-t border-on-surface w-full" />
                  <div className="border-t border-on-surface w-full" />
                  <div className="border-t border-on-surface w-full" />
                </div>
                <div className="w-12 bg-primary rounded-t-sm h-[80%] hover:opacity-80 transition-opacity cursor-pointer relative group">
                  <div className="absolute -top-8 left-1/2 -translate-x-1/2 bg-on-surface text-surface text-xs py-1 px-2 rounded opacity-0 group-hover:opacity-100 transition-opacity whitespace-nowrap">
                    $45k
                  </div>
                  <div className="absolute -bottom-6 w-full text-center text-xs text-on-surface-variant">Lead</div>
                </div>
                <div className="w-12 bg-primary rounded-t-sm h-[60%] hover:opacity-80 transition-opacity cursor-pointer relative group">
                  <div className="absolute -bottom-6 w-full text-center text-xs text-on-surface-variant">Qual.</div>
                </div>
                <div className="w-12 bg-primary/70 rounded-t-sm h-[45%] hover:opacity-80 transition-opacity cursor-pointer relative group">
                  <div className="absolute -bottom-6 w-full text-center text-xs text-on-surface-variant">Prop.</div>
                </div>
                <div className="w-12 bg-primary/50 rounded-t-sm h-[30%] hover:opacity-80 transition-opacity cursor-pointer relative group">
                  <div className="absolute -bottom-6 w-full text-center text-xs text-on-surface-variant">Neg.</div>
                </div>
                <div className="w-12 bg-green-500 rounded-t-sm h-[70%] hover:opacity-80 transition-opacity cursor-pointer relative group">
                  <div className="absolute -bottom-6 w-full text-center text-xs text-on-surface-variant">Won</div>
                </div>
              </div>
            </div>

            {/* Funnel Chart */}
            <div className="bg-surface border border-outline-variant rounded-xl p-6">
              <div className="flex justify-between items-center mb-6">
                <h3 className="text-headline-md font-headline-md text-on-surface font-bold">Conversion</h3>
              </div>
              <div className="h-64 flex flex-col items-center justify-center gap-2">
                <div className="w-full h-12 bg-primary/20 rounded relative flex items-center justify-center">
                  <span className="text-sm font-medium z-10 text-on-surface">Leads (1000)</span>
                  <div className="absolute inset-y-0 left-0 bg-primary/40 rounded w-full" />
                </div>
                <div className="w-4/5 h-12 bg-primary/20 rounded relative flex items-center justify-center">
                  <span className="text-sm font-medium z-10 text-on-surface">MQLs (450)</span>
                  <div className="absolute inset-y-0 left-0 bg-primary/60 rounded w-full" />
                </div>
                <div className="w-3/5 h-12 bg-primary/20 rounded relative flex items-center justify-center">
                  <span className="text-sm font-medium z-10 text-white">SQLs (200)</span>
                  <div className="absolute inset-y-0 left-0 bg-primary/80 rounded w-full" />
                </div>
                <div className="w-2/5 h-12 bg-primary rounded relative flex items-center justify-center">
                  <span className="text-sm font-medium z-10 text-white">Customers (45)</span>
                </div>
              </div>
            </div>
          </div>
        </main>
      </div>
    </div>
  );
};
