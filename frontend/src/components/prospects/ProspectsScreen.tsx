import React, { useState } from 'react';

interface ProspectsScreenProps {
  onNavigate: (screen: 'dashboard' | 'prospects' | 'pipeline' | 'analytics') => void;
}

interface ProspectRecord {
  name: string;
  email: string;
  company: string;
  industry: string;
  status: string;
  statusBadge: string;
  score: number;
  scoreBg: string;
  lastContacted: string;
  avatar: string;
}

export const ProspectsScreen: React.FC<ProspectsScreenProps> = ({ onNavigate }) => {
  const [selectedProspect, setSelectedProspect] = useState<ProspectRecord | null>(null);
  const [currentPage, setCurrentPage] = useState(1);
  const [showFilters, setShowFilters] = useState(false);
  const [uploadedFiles, setUploadedFiles] = useState<string[]>([]);
  const uploadInputRef = React.useRef<HTMLInputElement>(null);


  const prospects: ProspectRecord[] = [
    {
      name: 'Alex Smith',
      email: 'alex.smith@example.com',
      company: 'TechCorp Inc.',
      industry: 'Software',
      status: 'Active',
      statusBadge: 'bg-green-100 text-green-800',
      score: 85,
      scoreBg: 'bg-green-500',
      lastContacted: 'Oct 24, 2023',
      avatar:
        'https://lh3.googleusercontent.com/aida-public/AB6AXuC6OjE9ODqtF70A03JFi9B2wOc61yXIfbLdh3VoYxbCKzj4riRl5QtC47QxIJqzZ8SgXtvIpC0OYuIM8_X73RkgVtLzoykzPmdTkqfWXoo-95Cpnuc3-ZISUNYTZu4uFTo62yMHc2qpqjpUkA05EtgQuvtfwX9Ebso00xhFmZyRSLNVYrNfRKYK3eIDKHK6RbSvgNs8ksBfJSu3JyI9Tu4cGo_9j-gRuribWEKK2ZqkRxTqnO9-omMRjQ',
    },
    {
      name: 'Maria Johnson',
      email: 'maria.j@logistics.com',
      company: 'Global Logistics',
      industry: 'Shipping',
      status: 'Pending',
      statusBadge: 'bg-yellow-100 text-yellow-800',
      score: 62,
      scoreBg: 'bg-yellow-500',
      lastContacted: 'Oct 20, 2023',
      avatar:
        'https://lh3.googleusercontent.com/aida-public/AB6AXuDMRwd8n0ZEQviB43rREsd0EPOA_6ltOgr-ll6HbLqw7TrW4dlpFGgqTrfOyynVjpdJTpyI59Rl2FnlGJcYtrioDMJyEB2r7eiTUgc-GtEZVB1_v6P_WdIidrFbgbor306JnK-dM_nnAdmG-jUwYaEX_8zfM582BIzWN8atnl15CdkNQOiHOyfKy7a62tPhK2MMbUiYmxDA7_VYPIFuW3La3k-1tfksgPNddGV-TRugirPAEfbAm7euig',
    },
    {
      name: 'Kevin Lee',
      email: 'kevin@nexushealth.net',
      company: 'Nexus Health',
      industry: 'Healthcare',
      status: 'Cold',
      statusBadge: 'bg-red-100 text-red-800',
      score: 24,
      scoreBg: 'bg-red-500',
      lastContacted: 'Sep 15, 2023',
      avatar:
        'https://lh3.googleusercontent.com/aida-public/AB6AXuC7_9cbeerzgaTRrmJW6uidB1rC5vouZBc6lvwU49Q_1TCK60f0FSdp2t67NT2QgPbyLftPdBc3CbfECPnZMHFaKLb_HJuBh3fcEgq6KtqwwoQTtC7Uhuvthl2JCq7T4V2gPi7C5oD1rwCb9GuTtqkHo418dOLTQO6bnxbr0Ay8qybzDDqWH4Wh3RpQrPsZGybt9lAElVVzpYDzwR8nfWhCUKDZiQeUJkjhLGxjnRHuGQtoQ1XKZoUPGw',
    },
  ];

  return (
    <div className="bg-gray-50 text-gray-800 font-sans antialiased h-screen flex overflow-hidden max-h-screen">
      {/* Sidebar Navigation */}
      <aside className="w-64 bg-slate-900 text-white flex flex-col hidden md:flex h-screen shrink-0" data-purpose="sidebar">
        {/* Brand / Logo Area */}
        <div className="h-16 flex items-center px-6 border-b border-slate-800">
          <span className="material-symbols-outlined mr-2 text-indigo-400">stacked_line_chart</span>
          <span className="text-lg font-bold tracking-wider">CRM Pro</span>
        </div>
        {/* Navigation Links */}
        <nav className="flex-1 px-4 py-6 space-y-1 overflow-y-auto">
          <a
            onClick={() => onNavigate('dashboard')}
            className="flex items-center px-3 py-2.5 text-sm font-medium rounded-md text-slate-300 hover:text-white hover:bg-slate-800 group transition-colors cursor-pointer"
          >
            <span className="material-symbols-outlined mr-3 text-slate-400 group-hover:text-white">dashboard</span>
            Dashboard
          </a>
          <a
            onClick={() => onNavigate('prospects')}
            className="flex items-center px-3 py-2.5 text-sm font-medium rounded-md bg-indigo-600 text-white group transition-colors cursor-pointer"
          >
            <span className="material-symbols-outlined mr-3 text-white">groups</span>
            Prospects
          </a>
          <a
            onClick={() => onNavigate('pipeline')}
            className="flex items-center px-3 py-2.5 text-sm font-medium rounded-md text-slate-300 hover:text-white hover:bg-slate-800 group transition-colors cursor-pointer"
          >
            <span className="material-symbols-outlined mr-3 text-slate-400 group-hover:text-white">account_tree</span>
            Pipeline
          </a>
          <a
            onClick={() => onNavigate('analytics')}
            className="flex items-center px-3 py-2.5 text-sm font-medium rounded-md text-slate-300 hover:text-white hover:bg-slate-800 group transition-colors cursor-pointer"
          >
            <span className="material-symbols-outlined mr-3 text-slate-400 group-hover:text-white">bar_chart</span>
            Analytics
          </a>
          <button
            type="button"
            onClick={() => onNavigate('dashboard')}
            className="w-full flex items-center px-3 py-2.5 text-sm font-medium rounded-md text-slate-300 hover:text-white hover:bg-slate-800 group transition-colors cursor-pointer text-left"
          >
            <span className="material-symbols-outlined mr-3 text-slate-400 group-hover:text-white">campaign</span>
            Campaigns
          </button>
        </nav>
        {/* Bottom Settings Link */}
        <div className="p-4 border-t border-slate-800">
          <button
            type="button"
            onClick={() => onNavigate('dashboard')}
            className="w-full flex items-center px-3 py-2.5 text-sm font-medium rounded-md text-slate-300 hover:text-white hover:bg-slate-800 transition-colors text-left cursor-pointer"
          >
            <span className="material-symbols-outlined mr-3 text-slate-400">settings</span>
            Settings
          </button>
        </div>
      </aside>

      {/* Main Content Area */}
      <div className="flex-1 flex flex-col overflow-hidden">
        {/* Top Header */}
        <header className="h-16 bg-white border-b border-gray-200 flex items-center justify-between px-4 sm:px-6 lg:px-8 z-10 shrink-0">
          <div className="flex items-center flex-1">
            <div className="max-w-md w-full lg:max-w-xs relative hidden sm:block">
              <div className="absolute inset-y-0 left-0 pl-3 flex items-center pointer-events-none">
                <span className="material-symbols-outlined text-gray-400 text-sm">search</span>
              </div>
              <input
                className="block w-full pl-10 pr-3 py-2 border border-gray-300 rounded-md leading-5 bg-gray-50 placeholder-gray-500 focus:outline-none focus:placeholder-gray-400 focus:ring-1 focus:ring-indigo-500 focus:border-indigo-500 sm:text-sm transition duration-150 ease-in-out"
                placeholder="Search prospects..."
                type="text"
              />
            </div>
          </div>
          <div className="flex items-center space-x-4">
            <button
              aria-label="Calendar"
              onClick={() => onNavigate('dashboard')}
              className="p-1 text-gray-400 hover:text-gray-500 rounded-full focus:outline-none focus:ring-2 focus:ring-indigo-500"
            >
              <span className="material-symbols-outlined">calendar_today</span>
            </button>
            <button
              type="button"
              aria-label="Help"
              onClick={() => onNavigate('dashboard')}
              className="p-1 text-gray-400 hover:text-gray-500 rounded-full focus:outline-none focus:ring-2 focus:ring-indigo-500 cursor-pointer"
            >
              <span className="material-symbols-outlined">help_outline</span>
            </button>
            <button
              type="button"
              aria-label="Notifications"
              onClick={() => onNavigate('dashboard')}
              className="p-1 text-gray-400 hover:text-gray-500 rounded-full focus:outline-none focus:ring-2 focus:ring-indigo-500 relative cursor-pointer"
            >
              <span className="material-symbols-outlined">notifications_none</span>
              <span className="absolute top-1 right-1 block h-2 w-2 rounded-full bg-red-400 ring-2 ring-white"></span>
            </button>
            <div className="relative ml-3 border-l pl-4 border-gray-200">
              <button
                type="button"
                aria-haspopup="true"
                onClick={() => onNavigate('dashboard')}
                className="flex items-center max-w-xs text-sm rounded-full focus:outline-none focus:ring-2 focus:ring-indigo-500 cursor-pointer"
              >
                <img
                  alt="User Avatar"
                  className="h-8 w-8 rounded-full object-cover"
                  src="https://lh3.googleusercontent.com/aida-public/AB6AXuDqJf5DCZn2QPt2YpYeUknSXmNFxLCPb05miV4ciF3G_52Nvkz_HIhqk6R7J-yJ-xb0O27BzZOznrOR9n1cl3zOlkjR2wTdYkqUWecmSd1pJwS0G5F51SbPoiagsQzJD1MeUVrXrW5KT7tdKMeWR_0GS-0BLVLJF7_MsvdOvqJFncZhcxO9tgMBGnD2uB6QdgbbErGCn7skLClwUS30u2UJAN15zBNc-aUKU5W3c4qWsyZ4gjC3DmwFAA"
                />
                <span className="ml-2 hidden sm:block text-gray-700 font-medium text-sm">Jane Doe</span>
                <span className="material-symbols-outlined ml-1 text-gray-400 hidden sm:block">expand_more</span>
              </button>
            </div>
          </div>
        </header>

        {/* Main Page Content */}
        <main className="flex-1 overflow-y-auto bg-gray-50 p-4 sm:p-6 lg:p-8 relative h-full min-h-0 flex-col">
          <div className="sm:flex sm:items-center sm:justify-between mb-6">
            <div>
              <h1 className="text-2xl font-bold text-gray-900">Prospects</h1>
              <p className="mt-1 text-sm text-gray-500">A list of all active prospects in your pipeline.</p>
            </div>
            <div className="mt-4 sm:mt-0 flex space-x-3">
              <button
                type="button"
                onClick={() => setShowFilters(!showFilters)}
                className={`inline-flex items-center px-4 py-2 border shadow-sm text-sm font-medium rounded-md transition-colors cursor-pointer ${
                  showFilters
                    ? 'border-indigo-500 bg-indigo-50 text-indigo-700'
                    : 'border-gray-300 text-gray-700 bg-white hover:bg-gray-50'
                }`}
              >
                <span className="material-symbols-outlined mr-2 text-gray-400 -ml-1">filter_list</span>
                Filters
              </button>
              <button
                type="button"
                onClick={() => onNavigate('prospects')}
                className="inline-flex items-center px-4 py-2 border border-transparent shadow-sm text-sm font-medium rounded-md text-white bg-indigo-600 hover:bg-indigo-700 focus:outline-none focus:ring-2 focus:ring-offset-2 focus:ring-indigo-500 cursor-pointer"
              >
                <span className="material-symbols-outlined mr-2 text-white -ml-1">add</span>
                Add Prospect
              </button>
            </div>
          </div>

          {/* Data Table Container */}
          <div className="bg-white shadow overflow-hidden sm:rounded-lg border border-gray-200">
            <div className="overflow-x-auto">
              <table className="min-w-full divide-y divide-gray-200">
                <thead className="bg-gray-50">
                  <tr>
                    <th className="px-6 py-3 text-left text-xs font-medium text-gray-500 uppercase tracking-wider" scope="col">
                      <div className="flex items-center">
                        <input className="focus:ring-indigo-500 h-4 w-4 text-indigo-600 border-gray-300 rounded mr-3" type="checkbox" />
                        Name
                      </div>
                    </th>
                    <th className="px-6 py-3 text-left text-xs font-medium text-gray-500 uppercase tracking-wider" scope="col">
                      Company
                    </th>
                    <th className="px-6 py-3 text-left text-xs font-medium text-gray-500 uppercase tracking-wider" scope="col">
                      Status
                    </th>
                    <th className="px-6 py-3 text-left text-xs font-medium text-gray-500 uppercase tracking-wider" scope="col">
                      Lead Score
                    </th>
                    <th className="px-6 py-3 text-left text-xs font-medium text-gray-500 uppercase tracking-wider" scope="col">
                      Last Contacted
                    </th>
                    <th className="relative px-6 py-3 text-right" scope="col">
                      <span className="sr-only">Actions</span>
                    </th>
                  </tr>
                </thead>
                <tbody className="bg-white divide-y divide-gray-200">
                  {prospects.map((p, idx) => (
                    <tr
                      key={idx}
                      onClick={() => setSelectedProspect(p)}
                      className="hover:bg-gray-50 transition-colors cursor-pointer prospect-row"
                    >
                      <td className="px-6 py-4 whitespace-nowrap">
                        <div className="flex items-center">
                          <input
                            onClick={(e) => e.stopPropagation()}
                            className="focus:ring-indigo-500 h-4 w-4 text-indigo-600 border-gray-300 rounded mr-4"
                            type="checkbox"
                          />
                          <div className="flex-shrink-0 h-10 w-10">
                            <img alt="Avatar" className="h-10 w-10 rounded-full object-cover" src={p.avatar} />
                          </div>
                          <div className="ml-4">
                            <div className="text-sm font-medium text-indigo-600 hover:text-indigo-900">{p.name}</div>
                            <div className="text-sm text-gray-500">{p.email}</div>
                          </div>
                        </div>
                      </td>
                      <td className="px-6 py-4 whitespace-nowrap">
                        <div className="text-sm text-gray-900">{p.company}</div>
                        <div className="text-sm text-gray-500">{p.industry}</div>
                      </td>
                      <td className="px-6 py-4 whitespace-nowrap">
                        <span className={`px-2 inline-flex text-xs leading-5 font-semibold rounded-full ${p.statusBadge}`}>
                          {p.status}
                        </span>
                      </td>
                      <td className="px-6 py-4 whitespace-nowrap">
                        <div className="flex items-center">
                          <span className="text-sm text-gray-900 font-medium mr-2">{p.score}</span>
                          <div className="w-16 bg-gray-200 rounded-full h-1.5">
                            <div className={`${p.scoreBg} h-1.5 rounded-full`} style={{ width: `${p.score}%` }}></div>
                          </div>
                        </div>
                      </td>
                      <td className="px-6 py-4 whitespace-nowrap text-sm text-gray-500">{p.lastContacted}</td>
                      <td className="px-6 py-4 whitespace-nowrap text-right text-sm font-medium">
                        <button
                          onClick={(e) => {
                            e.stopPropagation();
                            setSelectedProspect(p);
                          }}
                          className="text-gray-400 hover:text-indigo-600 focus:outline-none"
                        >
                          <span className="material-symbols-outlined">more_vert</span>
                        </button>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>

            {/* Pagination / Footer */}
            <div className="bg-white px-4 py-3 border-t border-gray-200 flex items-center justify-between sm:px-6">
              <div className="hidden sm:flex-1 sm:flex sm:items-center sm:justify-between">
                <div>
                  <p className="text-sm text-gray-700">
                    Showing <span className="font-medium">1</span> to <span className="font-medium">3</span> of{' '}
                    <span className="font-medium">24</span> results
                  </p>
                </div>
                <div>
                  <nav aria-label="Pagination" className="relative z-0 inline-flex rounded-md shadow-sm -space-x-px">
                    <button
                      type="button"
                      onClick={() => setCurrentPage((p) => Math.max(1, p - 1))}
                      disabled={currentPage === 1}
                      className="relative inline-flex items-center px-2 py-2 rounded-l-md border border-gray-300 bg-white text-sm font-medium text-gray-500 hover:bg-gray-50 disabled:opacity-50 cursor-pointer"
                    >
                      <span className="sr-only">Previous</span>
                      <span className="material-symbols-outlined text-sm">chevron_left</span>
                    </button>
                    {[1, 2, 3].map((page) => (
                      <button
                        key={page}
                        type="button"
                        onClick={() => setCurrentPage(page)}
                        aria-current={currentPage === page ? 'page' : undefined}
                        className={`relative inline-flex items-center px-4 py-2 border text-sm font-medium cursor-pointer ${
                          currentPage === page
                            ? 'z-10 bg-indigo-50 border-indigo-500 text-indigo-600'
                            : 'bg-white border-gray-300 text-gray-500 hover:bg-gray-50'
                        }`}
                      >
                        {page}
                      </button>
                    ))}
                    <button
                      type="button"
                      onClick={() => setCurrentPage((p) => Math.min(3, p + 1))}
                      disabled={currentPage === 3}
                      className="relative inline-flex items-center px-2 py-2 rounded-r-md border border-gray-300 bg-white text-sm font-medium text-gray-500 hover:bg-gray-50 disabled:opacity-50 cursor-pointer"
                    >
                      <span className="sr-only">Next</span>
                      <span className="material-symbols-outlined text-sm">chevron_right</span>
                    </button>
                  </nav>
                </div>
              </div>
            </div>
          </div>
        </main>
      </div>

      {/* Slide-over Drawer */}
      {selectedProspect && (
        <>
          <div
            onClick={() => setSelectedProspect(null)}
            className="fixed inset-0 overflow-hidden z-50 bg-gray-500 bg-opacity-75 transition-opacity duration-300 ease-in-out"
          />
          <div className="fixed inset-y-0 right-0 max-w-sm w-full flex z-50 h-screen transition-transform duration-300 ease-in-out">
            <div className="w-full h-full bg-white shadow-xl flex flex-col overflow-y-scroll border-l border-gray-200 max-h-full">
              {/* Drawer Header */}
              <div className="px-4 py-6 sm:px-6 bg-gray-50 border-b border-gray-200 flex items-start justify-between">
                <div className="flex items-center space-x-4">
                  <img
                    alt="Avatar"
                    className="h-12 w-12 rounded-full object-cover shadow-sm border border-gray-200"
                    src={selectedProspect.avatar}
                  />
                  <div>
                    <h2 className="text-lg font-bold text-gray-900">{selectedProspect.name}</h2>
                    <p className="text-sm font-medium text-indigo-600">{selectedProspect.company}</p>
                  </div>
                </div>
                <div className="ml-3 h-7 flex items-center">
                  <button
                    onClick={() => setSelectedProspect(null)}
                    className="bg-white rounded-md text-gray-400 hover:text-gray-500 focus:outline-none focus:ring-2 focus:ring-indigo-500 p-1 border border-transparent hover:border-gray-200 transition-colors"
                  >
                    <span className="sr-only">Close panel</span>
                    <span className="material-symbols-outlined">close</span>
                  </button>
                </div>
              </div>

              {/* Drawer Content */}
              <div className="px-4 py-6 sm:px-6 space-y-8 flex-1">
                {/* Contact Info */}
                <div>
                  <h3 className="text-sm font-semibold text-gray-900 tracking-wide uppercase border-b border-gray-200 pb-2 mb-4">
                    Contact Information
                  </h3>
                  <dl className="space-y-3">
                    <div className="flex justify-between items-center text-sm">
                      <dt className="text-gray-500 flex items-center">
                        <span className="material-symbols-outlined text-[18px] mr-2">mail</span> Email
                      </dt>
                      <dd className="text-gray-900 font-medium">{selectedProspect.email}</dd>
                    </div>
                    <div className="flex justify-between items-center text-sm">
                      <dt className="text-gray-500 flex items-center">
                        <span className="material-symbols-outlined text-[18px] mr-2">call</span> Phone
                      </dt>
                      <dd className="text-gray-900 font-medium">+1 (555) 123-4567</dd>
                    </div>
                  </dl>
                </div>

                {/* Lead Score */}
                <div>
                  <h3 className="text-sm font-semibold text-gray-900 tracking-wide uppercase border-b border-gray-200 pb-2 mb-4">
                    Lead Status
                  </h3>
                  <div className="bg-gray-50 rounded-lg p-4 border border-gray-200">
                    <div className="flex justify-between items-center mb-2">
                      <span className="text-sm font-medium text-gray-700">Current Score</span>
                      <span className="text-lg font-bold text-indigo-600">{selectedProspect.score}</span>
                    </div>
                    <div className="w-full bg-gray-200 rounded-full h-2.5">
                      <div
                        className="bg-indigo-600 h-2.5 rounded-full"
                        style={{ width: `${selectedProspect.score}%` }}
                      ></div>
                    </div>
                  </div>
                </div>

                {/* Timeline */}
                <div>
                  <h3 className="text-sm font-semibold text-gray-900 tracking-wide uppercase border-b border-gray-200 pb-2 mb-4">
                    Recent Activity
                  </h3>
                  <ul className="-mb-8" role="list">
                    <li>
                      <div className="relative pb-8">
                        <span aria-hidden="true" className="absolute top-4 left-4 -ml-px h-full w-0.5 bg-gray-200"></span>
                        <div className="relative flex space-x-3">
                          <div>
                            <span className="h-8 w-8 rounded-full bg-indigo-50 flex items-center justify-center ring-8 ring-white">
                              <span className="material-symbols-outlined text-indigo-600 text-[18px]">email</span>
                            </span>
                          </div>
                          <div className="min-w-0 flex-1 pt-1.5 flex justify-between space-x-4">
                            <div>
                              <p className="text-sm text-gray-500">Sent initial outreach email</p>
                            </div>
                            <div className="text-right text-sm whitespace-nowrap text-gray-500">
                              <time dateTime="2023-10-24">Oct 24</time>
                            </div>
                          </div>
                        </div>
                      </div>
                    </li>
                    <li>
                      <div className="relative pb-8">
                        <div className="relative flex space-x-3">
                          <div>
                            <span className="h-8 w-8 rounded-full bg-green-50 flex items-center justify-center ring-8 ring-white">
                              <span className="material-symbols-outlined text-green-600 text-[18px]">ads_click</span>
                            </span>
                          </div>
                          <div className="min-w-0 flex-1 pt-1.5 flex justify-between space-x-4">
                            <div>
                              <p className="text-sm text-gray-500">Clicked pricing page link</p>
                            </div>
                            <div className="text-right text-sm whitespace-nowrap text-gray-500">
                              <time dateTime="2023-10-25">Oct 25</time>
                            </div>
                          </div>
                        </div>
                      </div>
                    </li>
                  </ul>
                </div>

                {/* Documents & Attachments */}
                <div>
                  <h3 className="text-sm font-semibold text-gray-900 tracking-wide uppercase border-b border-gray-200 pb-2 mb-4">
                    Documents &amp; Attachments
                  </h3>
                  <input
                    ref={uploadInputRef}
                    type="file"
                    className="hidden"
                    onChange={(e) => {
                      if (e.target.files && e.target.files.length > 0) {
                        const newFileName = e.target.files[0].name;
                        setUploadedFiles((prev) => [...prev, newFileName]);
                        e.target.value = '';
                      }
                    }}
                  />
                  <button
                    type="button"
                    onClick={() => uploadInputRef.current?.click()}
                    className="w-full flex items-center justify-center px-4 py-2 border border-gray-300 shadow-sm text-sm font-medium rounded-md text-gray-700 bg-white hover:bg-gray-50 mb-4 cursor-pointer"
                  >
                    <span className="material-symbols-outlined mr-2 text-gray-400">upload_file</span>
                    Upload Document
                  </button>
                  <ul className="space-y-2">
                    <li className="flex items-center justify-between p-2 bg-gray-50 rounded-md border border-gray-200">
                      <div className="flex items-center">
                        <span className="material-symbols-outlined text-gray-400 mr-2">description</span>
                        <span className="text-xs font-medium text-gray-700">Meeting_Notes_Oct24.pdf</span>
                      </div>
                      <span className="text-[10px] text-gray-400">1.2 MB</span>
                    </li>
                    <li className="flex items-center justify-between p-2 bg-gray-50 rounded-md border border-gray-200">
                      <div className="flex items-center">
                        <span className="material-symbols-outlined text-gray-400 mr-2">description</span>
                        <span className="text-xs font-medium text-gray-700">Project_Requirements.docx</span>
                      </div>
                      <span className="text-[10px] text-gray-400">850 KB</span>
                    </li>
                    {uploadedFiles.map((fn, idx) => (
                      <li key={idx} className="flex items-center justify-between p-2 bg-indigo-50/50 rounded-md border border-indigo-200">
                        <div className="flex items-center">
                          <span className="material-symbols-outlined text-indigo-500 mr-2">description</span>
                          <span className="text-xs font-medium text-indigo-900">{fn}</span>
                        </div>
                        <span className="text-[10px] text-indigo-600 font-bold">Uploaded</span>
                      </li>
                    ))}
                  </ul>
                </div>

                {/* Pending Tasks */}
                <div>
                  <h3 className="text-sm font-semibold text-gray-900 tracking-wide uppercase border-b border-gray-200 pb-2 mb-4">
                    Pending Tasks
                  </h3>
                  <ul className="space-y-3">
                    <li className="flex items-center">
                      <input className="h-4 w-4 text-indigo-600 border-gray-300 rounded focus:ring-indigo-500 cursor-pointer" type="checkbox" />
                      <span className="ml-3 text-sm text-gray-700">Prepare proposal</span>
                    </li>
                    <li className="flex items-center">
                      <input className="h-4 w-4 text-indigo-600 border-gray-300 rounded focus:ring-indigo-500 cursor-pointer" type="checkbox" />
                      <span className="ml-3 text-sm text-gray-700">Follow-up call</span>
                    </li>
                  </ul>
                </div>

                {/* Associates */}
                <div>
                  <h3 className="text-sm font-semibold text-gray-900 tracking-wide uppercase border-b border-gray-200 pb-2 mb-4">
                    Associates
                  </h3>
                  <div className="space-y-3">
                    <div className="flex items-center">
                      <img
                        alt="Associate"
                        className="h-8 w-8 rounded-full border border-gray-200 object-cover"
                        src="https://lh3.googleusercontent.com/aida-public/AB6AXuDMRwd8n0ZEQviB43rREsd0EPOA_6ltOgr-ll6HbLqw7TrW4dlpFGgqTrfOyynVjpdJTpyI59Rl2FnlGJcYtrioDMJyEB2r7eiTUgc-GtEZVB1_v6P_WdIidrFbgbor306JnK-dM_nnAdmG-jUwYaEX_8zfM582BIzWN8atnl15CdkNQOiHOyfKy7a62tPhK2MMbUiYmxDA7_VYPIFuW3La3k-1tfksgPNddGV-TRugirPAEfbAm7euig"
                      />
                      <div className="ml-3">
                        <p className="text-sm font-medium text-gray-900">Maria Johnson</p>
                        <p className="text-xs text-gray-500">Operations Manager</p>
                      </div>
                    </div>
                    <div className="flex items-center">
                      <img
                        alt="Associate"
                        className="h-8 w-8 rounded-full border border-gray-200 object-cover"
                        src="https://lh3.googleusercontent.com/aida-public/AB6AXuC7_9cbeerzgaTRrmJW6uidB1rC5vouZBc6lvwU49Q_1TCK60f0FSdp2t67NT2QgPbyLftPdBc3CbfECPnZMHFaKLb_HJuBh3fcEgq6KtqwwoQTtC7Uhuvthl2JCq7T4V2gPi7C5oD1rwCb9GuTtqkHo418dOLTQO6bnxbr0Ay8qybzDDqWH4Wh3RpQrPsZGybt9lAElVVzpYDzwR8nfWhCUKDZiQeUJkjhLGxjnRHuGQtoQ1XKZoUPGw"
                      />
                      <div className="ml-3">
                        <p className="text-sm font-medium text-gray-900">Kevin Lee</p>
                        <p className="text-xs text-gray-500">Technical Lead</p>
                      </div>
                    </div>
                  </div>
                </div>
              </div>

              {/* Bottom Action */}
              <div className="p-4 border-t border-gray-200 bg-gray-50">
                <button
                  type="button"
                  onClick={() => onNavigate('prospects')}
                  className="w-full flex justify-center py-2 px-4 border border-transparent rounded-md shadow-sm text-sm font-medium text-white bg-indigo-600 hover:bg-indigo-700 focus:outline-none focus:ring-2 focus:ring-offset-2 focus:ring-indigo-500 cursor-pointer"
                >
                  View Full Profile
                </button>
              </div>
            </div>
          </div>
        </>
      )}
    </div>
  );
};
