import React, { useState } from 'react';

interface PipelineScreenProps {
  onNavigate: (screen: 'dashboard' | 'prospects' | 'pipeline' | 'analytics') => void;
}

interface DealCard {
  id: string;
  name: string;
  desc: string;
  value: number;
  status: 'lead' | 'contacted' | 'proposal' | 'negotiation' | 'closed';
  badge: string;
  badgeClass: string;
  avatar?: string;
  isWon?: boolean;
}

export const PipelineScreen: React.FC<PipelineScreenProps> = ({ onNavigate }) => {
  const [deals, setDeals] = useState<DealCard[]>([
    {
      id: 'd1',
      name: 'TechCorp SaaS Renewal',
      desc: 'Enterprise software licensing for 500 seats.',
      value: 50000,
      status: 'lead',
      badge: 'New',
      badgeClass: 'bg-blue-100 text-blue-700',
      avatar:
        'https://lh3.googleusercontent.com/aida-public/AB6AXuA7Bi73dFMabjVznOuwntQQ5GZPGy8L-D9_gwnw1vUcJ43Z8at8DsYuPrCW2fCc65aoLbX0vGmYTLp7JqAD-AMg5_tVqmp3CCTswEJNvJZ_1tcfJSzSHRaQvLLv6hkPqw3zfqCTAggLdc67IFeeGLekSFPpxnyWld8RlXjP0N8mVAP_cRTiosfZH-sfHm-UJ5bCS79EGwCVuiqE03ebpV3r6pDMXAYDDrtp4YP4IbbzRe-m6xvjXlWAjA',
    },
    {
      id: 'd2',
      name: 'Acme Corp Expansion',
      desc: 'Additional warehouse management modules.',
      value: 12500,
      status: 'lead',
      badge: 'High Priority',
      badgeClass: 'bg-orange-100 text-orange-700',
      avatar:
        'https://lh3.googleusercontent.com/aida-public/AB6AXuATKuIOPAw4InZuNmwr5THL9gqj97cCBQidaApTF7qcsokCRC8wG5Kcb98Xapa96ZBAPt2Iszxa-fvoGA3xMYrL8-o3zMxlH__6EuHLzHjsg1AxgtNl9H6T5YGA_92EnJA_52OYTjfAZjLnTUO3ab7Q60f8xB-XtsAQHPMhTmQJOytk4CmHSOibCGViwALZ0gDN41CVt8A5jjUf0rfdUVl_ODjGqI-uTQmlWyLS1bglvwGGFjWPxtzg1A',
    },
    {
      id: 'd3',
      name: 'Global Logistics API',
      desc: 'Custom integration for freight tracking.',
      value: 20000,
      status: 'contacted',
      badge: 'Follow-up',
      badgeClass: 'bg-purple-100 text-purple-700',
      avatar:
        'https://lh3.googleusercontent.com/aida-public/AB6AXuCVnA9gq6YS0WUi_jakTTD59fkT-Ym6u3LyS9YmMd5eH5qAiCq7p6ClMj-2Aqv3V7_ZrrlmWScl17Yp0Wl7UjRFpKJMBm8XwPabndrKQgi9f4NNCVYLC7jGCaiTKEI3oaXdYM9POgJUwFOOuFTDFJAkGF5illKKbrr2dXgBmDXRMb87WU5-hA2mH7yaK1BjrMMy_eNclSQKDjDo8bFSM5Zw6LzmE12fjNdkonuccAj7ieqW69Hsif8q9w',
    },
    {
      id: 'd4',
      name: 'Stark Industries Setup',
      desc: 'Full CRM deployment and training.',
      value: 120000,
      status: 'negotiation',
      badge: 'Final Review',
      badgeClass: 'bg-yellow-100 text-yellow-800',
      avatar:
        'https://lh3.googleusercontent.com/aida-public/AB6AXuATJBsarfcHSs1bYgiT3ceSSNn1AgZ8KjrybagxSb9STXQHgDaLpy2CPs3MMF1_gf22uljrHCOOFLcRBoku2Cv8I5pSvqAq5RrJ7TEtkBAXQiTrCMfGHsbQKQLbPG8a54nAgbTLq1tWzXMZf-jdVYyLNt-3tKhsz04WOtmk52RVMX5V626qTDabNpmn0GgAi-MOcwhtK-1K9smDvHQiB8alZn81HBGmW8OHpMzDdfE4YRbI5TuiZBqukA',
    },
    {
      id: 'd5',
      name: 'Skyline Analytics',
      desc: 'Enterprise data platform setup.',
      value: 45000,
      status: 'negotiation',
      badge: 'Final Review',
      badgeClass: 'bg-yellow-100 text-yellow-800',
    },
    {
      id: 'd6',
      name: 'CloudSync Integration',
      desc: 'API middleware development.',
      value: 12000,
      status: 'negotiation',
      badge: 'Active',
      badgeClass: 'bg-blue-100 text-blue-700',
    },
    {
      id: 'd7',
      name: 'Wayne Ent Consulting',
      desc: 'Q3 Strategy planning sessions.',
      value: 15000,
      status: 'closed',
      badge: 'Won',
      badgeClass: 'bg-green-100 text-green-700',
      avatar:
        'https://lh3.googleusercontent.com/aida-public/AB6AXuABqRWZxTyJNcy3hXULtvCt2ZuMslP0yZFOlmhd2gid1f4mY-9tt9ZXusYWtwX2grC0NwE7fc-8HBUS2ErUzyHsam9DToT6k36H7HzKhBY42-jDNNUpXN6kBHuA5EwlqwYzmoiogqdqdi7tYX6qfsWJev83CfmbrqmhXoc-M1an2acPZj-6ij1L3fzQbiE7Zp4EspwJAQT4CzxSXh60PWyAT4i0QO0loXvdczOff6QMZIcuRrfA1QQMkw',
      isWon: true,
    },
    {
      id: 'd8',
      name: 'Terraform Ltd',
      desc: 'Infrastructure consulting.',
      value: 85000,
      status: 'closed',
      badge: 'Won',
      badgeClass: 'bg-green-100 text-green-700',
      isWon: true,
    },
    {
      id: 'd9',
      name: 'Vortex Media',
      desc: 'Content delivery network.',
      value: 30000,
      status: 'closed',
      badge: 'Won',
      badgeClass: 'bg-green-100 text-green-700',
      isWon: true,
    },
  ]);

  const [searchQuery, setSearchQuery] = useState('');
  const [selectedDealForModal, setSelectedDealForModal] = useState<DealCard | null>(null);
  const [newDealModalOpen, setNewDealModalOpen] = useState(false);
  const [newDealCol, setNewDealCol] = useState<'lead' | 'contacted' | 'proposal' | 'negotiation' | 'closed'>('lead');
  const [newDealForm, setNewDealForm] = useState({ name: '', value: 0, desc: '' });
  const [draggedDealId, setDraggedDealId] = useState<string | null>(null);
  const [dragOverCol, setDragOverCol] = useState<string | null>(null);

  const columns: { id: 'lead' | 'contacted' | 'proposal' | 'negotiation' | 'closed'; label: string }[] = [
    { id: 'lead', label: 'Lead' },
    { id: 'contacted', label: 'Contacted' },
    { id: 'proposal', label: 'Proposal' },
    { id: 'negotiation', label: 'Negotiation' },
    { id: 'closed', label: 'Closed' },
  ];

  const handleCreateDealSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    if (!newDealForm.name) return;
    const newDeal: DealCard = {
      id: `d-${Date.now()}`,
      name: newDealForm.name,
      value: Number(newDealForm.value) || 0,
      desc: newDealForm.desc || 'New deal created',
      status: newDealCol,
      badge: newDealCol === 'closed' ? 'Won' : 'New Deal',
      badgeClass: newDealCol === 'closed' ? 'bg-green-100 text-green-700' : 'bg-gray-100 text-gray-700',
      isWon: newDealCol === 'closed',
    };
    setDeals([...deals, newDeal]);
    setNewDealModalOpen(false);
    setNewDealForm({ name: '', value: 0, desc: '' });
  };

  const handleDrop = (colId: 'lead' | 'contacted' | 'proposal' | 'negotiation' | 'closed') => {
    if (!draggedDealId) return;
    setDeals((prev) =>
      prev.map((d) => (d.id === draggedDealId ? { ...d, status: colId } : d))
    );
    setDraggedDealId(null);
    setDragOverCol(null);
  };

  const filteredDeals = deals.filter((d) =>
    d.name.toLowerCase().includes(searchQuery.toLowerCase())
  );

  return (
    <div className="bg-gray-50 text-gray-900 font-sans antialiased h-screen flex overflow-hidden max-h-screen">
      {/* SideNavBar */}
      <nav className="docked left-0 top-0 h-full w-64 bg-white border-r border-gray-200 flex flex-col p-4 z-20 shrink-0">
        <div className="mb-8 flex items-center gap-4">
          <div className="w-10 h-10 rounded-lg bg-blue-600 flex items-center justify-center text-white font-bold text-xl">
            N
          </div>
          <div>
            <h1 className="text-base font-bold text-gray-900 leading-tight">Nexus CRM</h1>
            <p className="text-xs text-gray-500">Sales Enterprise</p>
          </div>
        </div>

        <div className="flex-1 flex flex-col gap-1">
          <a
            onClick={() => onNavigate('dashboard')}
            className="flex items-center gap-3 px-3 py-2 rounded-lg text-gray-600 hover:bg-gray-100 transition-colors text-sm font-medium cursor-pointer"
          >
            <span className="material-symbols-outlined text-gray-500">dashboard</span>
            <span>Dashboard</span>
          </a>
          <a
            onClick={() => onNavigate('prospects')}
            className="flex items-center gap-3 px-3 py-2 rounded-lg text-gray-600 hover:bg-gray-100 transition-colors text-sm font-medium cursor-pointer"
          >
            <span className="material-symbols-outlined text-gray-500">group</span>
            <span>Prospects</span>
          </a>
          <a
            onClick={() => onNavigate('pipeline')}
            className="flex items-center gap-3 px-3 py-2 rounded-lg bg-blue-50 text-blue-700 font-semibold border-l-4 border-blue-600 text-sm cursor-pointer"
          >
            <span className="material-symbols-outlined text-blue-600">account_tree</span>
            <span>Pipeline</span>
          </a>
          <a
            onClick={() => onNavigate('analytics')}
            className="flex items-center gap-3 px-3 py-2 rounded-lg text-gray-600 hover:bg-gray-100 transition-colors text-sm font-medium cursor-pointer"
          >
            <span className="material-symbols-outlined text-gray-500">analytics</span>
            <span>Analytics</span>
          </a>
          <button
            type="button"
            className="flex items-center gap-3 px-3 py-2 rounded-lg text-gray-600 hover:bg-gray-100 transition-colors text-sm font-medium cursor-pointer text-left w-full"
            onClick={() => onNavigate('dashboard')}
          >
            <span className="material-symbols-outlined text-gray-500">settings</span>
            <span>Settings</span>
          </button>
        </div>

        <div className="mt-auto border-t border-gray-200 pt-4 flex flex-col gap-1">
          <button
            type="button"
            className="flex items-center gap-3 px-3 py-2 rounded-lg text-gray-600 hover:bg-gray-100 transition-colors text-sm font-medium cursor-pointer text-left w-full"
            onClick={() => onNavigate('dashboard')}
          >
            <span className="material-symbols-outlined text-gray-500">account_circle</span>
            <span>Profile</span>
          </button>
          <button
            type="button"
            className="flex items-center gap-3 px-3 py-2 rounded-lg text-red-600 hover:bg-red-50 transition-colors text-sm font-medium cursor-pointer text-left w-full"
            onClick={() => onNavigate('dashboard')}
          >
            <span className="material-symbols-outlined text-red-600">logout</span>
            <span>Log Out</span>
          </button>
        </div>
      </nav>

      {/* Main Content Area */}
      <div className="flex-1 flex flex-col overflow-hidden">
        {/* Top Header */}
        <header className="docked full-width top-0 border-b border-gray-200 bg-white flex justify-between items-center w-full h-16 px-6 z-10 shrink-0">
          <div className="flex items-center gap-4 flex-1">
            <div className="relative w-64">
              <span className="material-symbols-outlined absolute left-3 top-1/2 -translate-y-1/2 text-gray-400 text-sm">
                search
              </span>
              <input
                className="w-full pl-9 pr-4 py-1.5 text-sm border border-gray-200 rounded-md focus:outline-none focus:ring-1 focus:ring-blue-500 focus:border-blue-500"
                id="pipeline-search"
                placeholder="Search pipeline..."
                type="text"
                value={searchQuery}
                onChange={(e) => setSearchQuery(e.target.value)}
              />
            </div>
          </div>
          <div className="flex items-center gap-3">
            <button
              type="button"
              onClick={() => onNavigate('dashboard')}
              title="Help & Documentation"
              className="p-2 text-gray-500 hover:bg-gray-100 rounded-full transition-colors cursor-pointer"
            >
              <span className="material-symbols-outlined">help</span>
            </button>
            <button
              type="button"
              onClick={() => onNavigate('pipeline')}
              title="Pipeline Apps"
              className="p-2 text-gray-500 hover:bg-gray-100 rounded-full transition-colors cursor-pointer"
            >
              <span className="material-symbols-outlined">apps</span>
            </button>
            <button
              type="button"
              onClick={() => onNavigate('dashboard')}
              className="flex items-center gap-2 px-3 py-1.5 bg-gray-100 hover:bg-gray-200 text-gray-700 text-sm font-medium rounded-md transition-colors cursor-pointer"
            >
              <span className="material-symbols-outlined text-sm">notifications</span>
              Notifications
            </button>
            <button
              type="button"
              onClick={() => {
                setNewDealCol('lead');
                setNewDealModalOpen(true);
              }}
              className="flex items-center gap-2 px-3 py-1.5 bg-blue-600 hover:bg-blue-700 text-white text-sm font-medium rounded-md transition-colors shadow-sm cursor-pointer"
            >
              <span className="material-symbols-outlined text-sm">add</span>
              Create New
            </button>
            <div
              onClick={() => onNavigate('dashboard')}
              title="User Profile"
              className="h-8 w-8 ml-2 rounded-full bg-gray-200 overflow-hidden border border-gray-300 cursor-pointer hover:opacity-80 transition-opacity"
            >
              <img
                alt="User Profile"
                className="w-full h-full object-cover"
                src="https://lh3.googleusercontent.com/aida-public/AB6AXuCmuo_RUD_U7ALIampoXgPKTHH1S5WA_e4O8MaLHJcsbszPryu2I3BUqihe34xC3gDPavujdMzm906sCT_5uLZs7aU2xsU8fCpPMV1mMUjguXBt7cclLL2o3g5g-8bsjP6eied14GaHzJXfvun5HEj6G-TTOLp8s2quT1o-YXobtPS7zyYEW2xZMoCx5EhASTC5EVt5he7spz46ilvQpPP8-vtOjbPDAaYzry8gihAy-4NPR4tag4F77w"
              />
            </div>
          </div>
        </header>

        {/* Kanban Board Grid */}
        <main className="flex-1 p-6 bg-gray-50 grid grid-cols-1 md:grid-cols-2 lg:grid-cols-5 gap-4 items-start overflow-y-auto">
          {columns.map((col) => {
            const colDeals = filteredDeals.filter((d) => d.status === col.id);
            const colTotal = colDeals.reduce((sum, d) => sum + d.value, 0);
            const isOver = dragOverCol === col.id;

            return (
              <div
                key={col.id}
                onDragOver={(e) => {
                  e.preventDefault();
                  setDragOverCol(col.id);
                }}
                onDragLeave={() => setDragOverCol(null)}
                onDrop={() => handleDrop(col.id)}
                className={`flex flex-col shrink-0 h-full rounded-xl bg-gray-100/50 border p-3 w-full transition-colors ${
                  isOver ? 'border-blue-500 bg-blue-50/50' : 'border-gray-200/60'
                }`}
              >
                <div className="flex justify-between items-start mb-2 px-2">
                  <div>
                    <h3 className="text-sm font-bold text-gray-700 uppercase tracking-wider flex items-center gap-2">
                      {col.label}{' '}
                      <span className="col-count text-xs font-medium bg-gray-200 text-gray-600 px-2 py-0.5 rounded-full">
                        {colDeals.length}
                      </span>
                    </h3>
                    <div className="col-total text-xs font-semibold text-gray-500 mt-1">
                      ${colTotal.toLocaleString()}
                    </div>
                  </div>
                  <button
                    onClick={() => {
                      setNewDealCol(col.id);
                      setNewDealModalOpen(true);
                    }}
                    className="add-card-btn p-1 text-gray-400 hover:bg-gray-200 hover:text-gray-700 rounded transition-colors"
                  >
                    <span className="material-symbols-outlined text-sm">add</span>
                  </button>
                </div>

                <div className="kanban-col flex-1 space-y-3 overflow-y-auto pr-1 rounded-lg">
                  {colDeals.length === 0 && (
                    <div className="empty-state border-2 border-dashed border-gray-300 rounded-lg p-6 text-center text-gray-400 text-sm mx-1 mt-2">
                      No deals here
                    </div>
                  )}

                  {colDeals.map((deal) => (
                    <div
                      key={deal.id}
                      draggable
                      onDragStart={() => setDraggedDealId(deal.id)}
                      onClick={() => setSelectedDealForModal(deal)}
                      className={`kanban-card bg-white p-4 rounded-lg shadow-sm border border-gray-200 cursor-grab hover:shadow-md transition-all space-y-2 ${
                        deal.isWon ? 'opacity-70' : ''
                      }`}
                    >
                      <div className="flex justify-between items-start mb-1">
                        <span className={`text-xs font-medium px-2 py-0.5 rounded ${deal.badgeClass}`}>
                          {deal.badge}
                        </span>
                        <button
                          onClick={(e) => {
                            e.stopPropagation();
                            setSelectedDealForModal(deal);
                          }}
                          className="text-gray-400 hover:text-gray-600"
                        >
                          <span className="material-symbols-outlined text-sm">more_horiz</span>
                        </button>
                      </div>

                      <h4 className="deal-name font-semibold text-gray-900 mb-1">{deal.name}</h4>
                      <p className="deal-desc text-sm text-gray-500 mb-3">{deal.desc}</p>

                      <div className="flex justify-between items-center mt-auto">
                        <span className="deal-value text-sm font-bold text-gray-700">
                          ${deal.value.toLocaleString()}
                        </span>
                        <div className="flex -space-x-2">
                          {deal.avatar ? (
                            <img
                              className="w-6 h-6 rounded-full border-2 border-white object-cover"
                              alt="Avatar"
                              src={deal.avatar}
                            />
                          ) : (
                            <div className="w-6 h-6 rounded-full bg-gray-200 border-2 border-white flex items-center justify-center text-[10px] text-gray-500 font-bold">
                              U
                            </div>
                          )}
                        </div>
                      </div>
                    </div>
                  ))}
                </div>
              </div>
            );
          })}
        </main>
      </div>

      {/* Deal Details Modal */}
      {selectedDealForModal && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-gray-900/50 backdrop-blur-sm p-4">
          <div className="bg-white rounded-xl shadow-xl w-full max-w-md p-6 relative">
            <button
              onClick={() => setSelectedDealForModal(null)}
              className="absolute top-4 right-4 text-gray-400 hover:text-gray-700"
            >
              <span className="material-symbols-outlined">close</span>
            </button>
            <h2 className="text-xl font-bold text-gray-900 mb-2">{selectedDealForModal.name}</h2>
            <div className="flex items-center gap-2 mb-4">
              <span className={`text-xs font-medium px-2 py-0.5 rounded ${selectedDealForModal.badgeClass}`}>
                {selectedDealForModal.badge}
              </span>
              <span className="text-sm font-bold text-green-700 bg-green-50 px-2 py-0.5 rounded">
                ${selectedDealForModal.value.toLocaleString()}
              </span>
            </div>
            <div className="mb-4">
              <h4 className="text-sm font-semibold text-gray-700 mb-1">Description</h4>
              <p className="text-sm text-gray-600">{selectedDealForModal.desc}</p>
            </div>
          </div>
        </div>
      )}

      {/* New Deal Modal */}
      {newDealModalOpen && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-gray-900/50 backdrop-blur-sm p-4">
          <div className="bg-white rounded-xl shadow-xl w-full max-w-md p-6 relative">
            <button
              onClick={() => setNewDealModalOpen(false)}
              className="absolute top-4 right-4 text-gray-400 hover:text-gray-700"
            >
              <span className="material-symbols-outlined">close</span>
            </button>
            <h2 className="text-xl font-bold text-gray-900 mb-4">Create New Deal</h2>
            <form onSubmit={handleCreateDealSubmit} className="space-y-4">
              <div>
                <label className="block text-sm font-medium text-gray-700 mb-1">Deal Name</label>
                <input
                  className="w-full px-3 py-2 border border-gray-300 rounded-md focus:outline-none focus:ring-1 focus:ring-blue-500"
                  required
                  type="text"
                  value={newDealForm.name}
                  onChange={(e) => setNewDealForm({ ...newDealForm, name: e.target.value })}
                />
              </div>
              <div>
                <label className="block text-sm font-medium text-gray-700 mb-1">Value ($)</label>
                <input
                  className="w-full px-3 py-2 border border-gray-300 rounded-md focus:outline-none focus:ring-1 focus:ring-blue-500"
                  required
                  type="number"
                  value={newDealForm.value}
                  onChange={(e) => setNewDealForm({ ...newDealForm, value: Number(e.target.value) })}
                />
              </div>
              <div>
                <label className="block text-sm font-medium text-gray-700 mb-1">Description</label>
                <textarea
                  className="w-full px-3 py-2 border border-gray-300 rounded-md focus:outline-none focus:ring-1 focus:ring-blue-500"
                  rows={3}
                  value={newDealForm.desc}
                  onChange={(e) => setNewDealForm({ ...newDealForm, desc: e.target.value })}
                />
              </div>
              <div className="flex justify-end gap-3 mt-6">
                <button
                  onClick={() => setNewDealModalOpen(false)}
                  className="px-4 py-2 text-sm font-medium text-gray-700 bg-white border border-gray-300 rounded-md hover:bg-gray-50"
                  type="button"
                >
                  Cancel
                </button>
                <button
                  className="px-4 py-2 text-sm font-medium text-white bg-blue-600 rounded-md hover:bg-blue-700"
                  type="submit"
                >
                  Add Deal
                </button>
              </div>
            </form>
          </div>
        </div>
      )}
    </div>
  );
};
