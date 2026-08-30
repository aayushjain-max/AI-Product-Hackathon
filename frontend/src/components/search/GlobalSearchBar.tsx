import React, { useState, useEffect, useRef, useCallback } from 'react';
import { searchService } from '../../services/search';
import {
  GlobalSearchResponse,
  GlobalSearchResultProspect,
  GlobalSearchResultDeal,
  GlobalSearchResultActivity,
  GlobalSearchResultCall,
  GlobalSearchResultNote,
} from '../../types/crm';

interface GlobalSearchBarProps {
  onNavigateToProspect?: (prospectId: number) => void;
  onNavigateToPipeline?: (prospectId?: number) => void;
  onNavigateToTab?: (tab: 'dashboard' | 'manager' | 'followup' | 'prospects' | 'pipeline' | 'analytics' | 'settings') => void;
  className?: string;
}

type ResultItem =
  | { kind: 'prospect'; item: GlobalSearchResultProspect }
  | { kind: 'deal'; item: GlobalSearchResultDeal }
  | { kind: 'activity'; item: GlobalSearchResultActivity }
  | { kind: 'call'; item: GlobalSearchResultCall }
  | { kind: 'note'; item: GlobalSearchResultNote };

export const GlobalSearchBar: React.FC<GlobalSearchBarProps> = ({
  onNavigateToProspect,
  onNavigateToPipeline,
  onNavigateToTab,
  className = '',
}) => {
  const [query, setQuery] = useState('');
  const [isOpen, setIsOpen] = useState(false);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [results, setResults] = useState<GlobalSearchResponse | null>(null);
  const [highlightedIndex, setHighlightedIndex] = useState<number>(-1);

  const containerRef = useRef<HTMLDivElement>(null);
  const inputRef = useRef<HTMLInputElement>(null);
  const debounceTimerRef = useRef<any>(null);

  // Flattened list for keyboard navigation
  const flatItems: ResultItem[] = React.useMemo(() => {
    if (!results) return [];
    const list: ResultItem[] = [];
    results.prospects.forEach((p) => list.push({ kind: 'prospect', item: p }));
    results.deals.forEach((d) => list.push({ kind: 'deal', item: d }));
    results.activities.forEach((a) => list.push({ kind: 'activity', item: a }));
    results.calls.forEach((c) => list.push({ kind: 'call', item: c }));
    results.notes.forEach((n) => list.push({ kind: 'note', item: n }));
    return list;
  }, [results]);

  const performSearch = useCallback(async (searchTerm: string) => {
    if (!searchTerm.trim()) {
      setResults(null);
      setLoading(false);
      setError(null);
      return;
    }

    setLoading(true);
    setError(null);

    try {
      const data = await searchService.search(searchTerm, 5);
      setResults(data);
      setHighlightedIndex(-1);
    } catch (err: any) {
      console.error('[GlobalSearch error]:', err);
      setError('Unable to fetch search results. Please try again.');
    } finally {
      setLoading(false);
    }
  }, []);

  const handleInputChange = (e: React.ChangeEvent<HTMLInputElement>) => {
    const val = e.target.value;
    setQuery(val);
    setIsOpen(true);

    if (debounceTimerRef.current) {
      clearTimeout(debounceTimerRef.current);
    }

    if (!val.trim()) {
      setResults(null);
      setLoading(false);
      return;
    }

    setLoading(true);
    debounceTimerRef.current = setTimeout(() => {
      performSearch(val);
    }, 220);
  };

  const handleClear = () => {
    setQuery('');
    setResults(null);
    setIsOpen(false);
    setHighlightedIndex(-1);
    inputRef.current?.focus();
  };

  const handleSelectItem = (selected: ResultItem) => {
    setIsOpen(false);
    setQuery('');
    setResults(null);

    if (selected.kind === 'prospect') {
      if (onNavigateToProspect) {
        onNavigateToProspect(selected.item.id);
      } else if (onNavigateToTab) {
        onNavigateToTab('prospects');
      }
    } else if (selected.kind === 'deal') {
      if (onNavigateToProspect) {
        onNavigateToProspect(selected.item.id);
      } else if (onNavigateToPipeline) {
        onNavigateToPipeline(selected.item.id);
      } else if (onNavigateToTab) {
        onNavigateToTab('pipeline');
      }
    } else if (selected.kind === 'activity' || selected.kind === 'call' || selected.kind === 'note') {
      if (onNavigateToProspect) {
        onNavigateToProspect(selected.item.prospect_id);
      } else if (onNavigateToTab) {
        onNavigateToTab('prospects');
      }
    }
  };

  const handleKeyDown = (e: React.KeyboardEvent<HTMLInputElement>) => {
    if (!isOpen && (e.key === 'ArrowDown' || e.key === 'ArrowUp')) {
      setIsOpen(true);
      return;
    }

    if (e.key === 'Escape') {
      setIsOpen(false);
      inputRef.current?.blur();
      return;
    }

    if (e.key === 'ArrowDown') {
      e.preventDefault();
      if (flatItems.length === 0) return;
      setHighlightedIndex((prev) => (prev < flatItems.length - 1 ? prev + 1 : 0));
    } else if (e.key === 'ArrowUp') {
      e.preventDefault();
      if (flatItems.length === 0) return;
      setHighlightedIndex((prev) => (prev > 0 ? prev - 1 : flatItems.length - 1));
    } else if (e.key === 'Enter') {
      e.preventDefault();
      if (highlightedIndex >= 0 && highlightedIndex < flatItems.length) {
        handleSelectItem(flatItems[highlightedIndex]);
      }
    }
  };

  // Close when clicking outside
  useEffect(() => {
    const handleClickOutside = (event: MouseEvent) => {
      if (containerRef.current && !containerRef.current.contains(event.target as Node)) {
        setIsOpen(false);
      }
    };
    document.addEventListener('mousedown', handleClickOutside);
    return () => document.removeEventListener('mousedown', handleClickOutside);
  }, []);

  // Global shortcut (Ctrl+K / Cmd+K)
  useEffect(() => {
    const handleGlobalKey = (e: KeyboardEvent) => {
      if ((e.metaKey || e.ctrlKey) && e.key === 'k') {
        e.preventDefault();
        inputRef.current?.focus();
        setIsOpen(true);
      }
    };
    window.addEventListener('keydown', handleGlobalKey);
    return () => window.removeEventListener('keydown', handleGlobalKey);
  }, []);

  const totalResults = results?.total ?? 0;

  return (
    <div ref={containerRef} className={`relative w-full ${className}`}>
      {/* Search Input Container */}
      <div className="relative flex items-center">
        <span className="material-symbols-outlined absolute left-3.5 top-1/2 -translate-y-1/2 text-on-surface-variant text-base pointer-events-none">
          search
        </span>

        <input
          ref={inputRef}
          type="text"
          value={query}
          onChange={handleInputChange}
          onFocus={() => {
            if (query.trim()) setIsOpen(true);
          }}
          onKeyDown={handleKeyDown}
          placeholder="Search prospects, companies, deals, activities..."
          className="w-full pl-9 pr-16 py-2 rounded-xl border border-outline-variant bg-surface-container-low focus:bg-surface text-on-surface placeholder:text-on-surface-variant/70 focus:outline-none focus:ring-2 focus:ring-primary/25 focus:border-primary text-xs shadow-xs transition-all"
          aria-label="Search CRM records"
          aria-expanded={isOpen}
          aria-autocomplete="list"
          role="combobox"
        />

        <div className="absolute right-2.5 top-1/2 -translate-y-1/2 flex items-center gap-1.5">
          {loading && (
            <span className="material-symbols-outlined text-xs text-primary animate-spin">
              progress_activity
            </span>
          )}

          {query && !loading && (
            <button
              type="button"
              onClick={handleClear}
              className="text-on-surface-variant hover:text-on-surface p-0.5 rounded-md hover:bg-surface-container-high transition-colors"
              title="Clear search"
              aria-label="Clear search"
            >
              <span className="material-symbols-outlined text-sm">close</span>
            </button>
          )}

          <kbd className="hidden sm:inline-flex items-center px-1.5 py-0.5 text-[10px] font-semibold text-on-surface-variant/70 bg-surface-container-high border border-outline-variant/60 rounded-md shadow-2xs">
            ⌘K
          </kbd>
        </div>
      </div>

      {/* Search Results Popover Dropdown */}
      {isOpen && query.trim() && (
        <div className="absolute left-0 right-0 top-full mt-1.5 bg-surface rounded-2xl shadow-2xl border border-outline-variant/80 overflow-hidden z-50 animate-in fade-in slide-in-from-top-2 duration-150 max-h-[75vh] flex flex-col w-[calc(100vw-2.5rem)] max-w-lg sm:w-[480px]">
          {/* Header Summary */}
          <div className="px-4 py-2.5 bg-surface-container-high/40 border-b border-outline-variant/50 flex items-center justify-between text-xs text-on-surface-variant shrink-0">
            <span>
              {loading ? (
                'Searching CRM database...'
              ) : (
                <>
                  Found <strong className="text-on-surface font-bold">{totalResults}</strong> results for &ldquo;{query}&rdquo;
                </>
              )}
            </span>
            <span className="text-[11px] text-on-surface-variant/70 hidden sm:inline">
              ↑↓ navigate · ↵ select
            </span>
          </div>

          {/* Results Scroll Area */}
          <div className="overflow-y-auto p-2 divide-y divide-outline-variant/40 space-y-2">
            {error && (
              <div className="p-4 text-center text-xs text-error">
                <span className="material-symbols-outlined text-2xl block mb-1">error</span>
                {error}
              </div>
            )}

            {!loading && !error && totalResults === 0 && (
              <div className="p-6 text-center text-on-surface-variant text-xs space-y-1">
                <span className="material-symbols-outlined text-3xl text-outline-variant block mb-1">
                  search_off
                </span>
                <p className="font-semibold text-on-surface">No CRM records found</p>
                <p className="text-[11px] text-on-surface-variant/70">
                  No prospects, deals, notes, or activities matched &ldquo;{query}&rdquo;
                </p>
              </div>
            )}

            {/* 1. Prospects Section */}
            {results && results.prospects.length > 0 && (
              <div className="pt-1 first:pt-0">
                <div className="px-3 py-1 text-[10px] font-bold text-on-surface-variant uppercase tracking-wider flex items-center gap-1.5">
                  <span className="material-symbols-outlined text-sm text-primary">person</span>
                  <span>Prospects ({results.prospects.length})</span>
                </div>
                <div className="mt-1 space-y-1">
                  {results.prospects.map((p) => {
                    const itemIndex = flatItems.findIndex(
                      (f) => f.kind === 'prospect' && f.item.id === p.id
                    );
                    const isHighlighted = itemIndex === highlightedIndex;

                    return (
                      <div
                        key={`search-prospect-${p.id}`}
                        onClick={() => handleSelectItem({ kind: 'prospect', item: p })}
                        onMouseEnter={() => setHighlightedIndex(itemIndex)}
                        className={`px-3 py-2 rounded-xl cursor-pointer transition-colors flex items-center justify-between gap-3 ${
                          isHighlighted
                            ? 'bg-primary-container/35 text-on-primary-container'
                            : 'hover:bg-surface-container-low text-on-surface'
                        }`}
                      >
                        <div className="flex items-center gap-2.5 min-w-0 flex-1">
                          <div className="w-7 h-7 rounded-lg bg-primary-container text-on-primary-container flex items-center justify-center font-bold text-xs shrink-0 shadow-2xs">
                            {p.name.split(' ').map((n) => n[0]).join('')}
                          </div>
                          <div className="min-w-0 flex-1">
                            <div className="font-bold text-xs truncate flex items-center gap-1.5">
                              <span>{p.name}</span>
                              <span className="text-on-surface-variant font-normal text-[11px] truncate">
                                · {p.company}
                              </span>
                            </div>
                            <div className="text-[11px] text-on-surface-variant truncate">
                              {p.email} {p.phone ? `· ${p.phone}` : ''}
                            </div>
                          </div>
                        </div>

                        <div className="flex items-center gap-2 shrink-0">
                          <span className="text-[10px] font-bold px-2 py-0.5 rounded-md bg-surface-container-high border border-outline-variant/60">
                            Score {p.score}
                          </span>
                          <span className="material-symbols-outlined text-base text-on-surface-variant">
                            chevron_right
                          </span>
                        </div>
                      </div>
                    );
                  })}
                </div>
              </div>
            )}

            {/* 2. Deals Section */}
            {results && results.deals.length > 0 && (
              <div className="pt-2">
                <div className="px-3 py-1 text-[10px] font-bold text-on-surface-variant uppercase tracking-wider flex items-center gap-1.5">
                  <span className="material-symbols-outlined text-sm text-indigo-600">account_tree</span>
                  <span>Deals ({results.deals.length})</span>
                </div>
                <div className="mt-1 space-y-1">
                  {results.deals.map((d) => {
                    const itemIndex = flatItems.findIndex(
                      (f) => f.kind === 'deal' && f.item.id === d.id
                    );
                    const isHighlighted = itemIndex === highlightedIndex;

                    return (
                      <div
                        key={`search-deal-${d.id}`}
                        onClick={() => handleSelectItem({ kind: 'deal', item: d })}
                        onMouseEnter={() => setHighlightedIndex(itemIndex)}
                        className={`px-3 py-2 rounded-xl cursor-pointer transition-colors flex items-center justify-between gap-3 ${
                          isHighlighted
                            ? 'bg-primary-container/35 text-on-primary-container'
                            : 'hover:bg-surface-container-low text-on-surface'
                        }`}
                      >
                        <div className="flex items-center gap-2.5 min-w-0 flex-1">
                          <div className="w-7 h-7 rounded-lg bg-indigo-50 text-indigo-700 flex items-center justify-center font-bold text-xs shrink-0">
                            <span className="material-symbols-outlined text-sm">monetization_on</span>
                          </div>
                          <div className="min-w-0 flex-1">
                            <div className="font-bold text-xs truncate">
                              {d.deal_name}
                            </div>
                            <div className="text-[11px] text-on-surface-variant truncate">
                              Contact: {d.contact} · {d.stage.replace('_', ' ').toUpperCase()}
                            </div>
                          </div>
                        </div>

                        <div className="flex items-center gap-2 shrink-0">
                          <span className="text-xs font-bold text-indigo-700 bg-indigo-50 px-2 py-0.5 rounded-md border border-indigo-200">
                            ${(d.deal_value || 0).toLocaleString()}
                          </span>
                          <span className="material-symbols-outlined text-base text-on-surface-variant">
                            chevron_right
                          </span>
                        </div>
                      </div>
                    );
                  })}
                </div>
              </div>
            )}

            {/* 3. Activities Section */}
            {results && results.activities.length > 0 && (
              <div className="pt-2">
                <div className="px-3 py-1 text-[10px] font-bold text-on-surface-variant uppercase tracking-wider flex items-center gap-1.5">
                  <span className="material-symbols-outlined text-sm text-emerald-600">task_alt</span>
                  <span>Activities &amp; Tasks ({results.activities.length})</span>
                </div>
                <div className="mt-1 space-y-1">
                  {results.activities.map((a) => {
                    const itemIndex = flatItems.findIndex(
                      (f) => f.kind === 'activity' && f.item.id === a.id
                    );
                    const isHighlighted = itemIndex === highlightedIndex;

                    return (
                      <div
                        key={`search-activity-${a.id}`}
                        onClick={() => handleSelectItem({ kind: 'activity', item: a })}
                        onMouseEnter={() => setHighlightedIndex(itemIndex)}
                        className={`px-3 py-2 rounded-xl cursor-pointer transition-colors flex items-center justify-between gap-3 ${
                          isHighlighted
                            ? 'bg-primary-container/35 text-on-primary-container'
                            : 'hover:bg-surface-container-low text-on-surface'
                        }`}
                      >
                        <div className="flex items-center gap-2.5 min-w-0 flex-1">
                          <div className="w-7 h-7 rounded-lg bg-emerald-50 text-emerald-700 flex items-center justify-center font-bold text-xs shrink-0">
                            <span className="material-symbols-outlined text-sm">
                              {a.activity_type === 'call' ? 'call' : a.activity_type === 'email' ? 'mail' : a.activity_type === 'meeting' ? 'calendar_month' : 'task'}
                            </span>
                          </div>
                          <div className="min-w-0 flex-1">
                            <div className="font-bold text-xs truncate">
                              {a.title}
                            </div>
                            <div className="text-[11px] text-on-surface-variant truncate">
                              {a.company} ({a.prospect_name}) · {a.status.toUpperCase()}
                            </div>
                          </div>
                        </div>

                        <span className="material-symbols-outlined text-base text-on-surface-variant">
                          chevron_right
                        </span>
                      </div>
                    );
                  })}
                </div>
              </div>
            )}

            {/* 4. Calls Section */}
            {results && results.calls.length > 0 && (
              <div className="pt-2">
                <div className="px-3 py-1 text-[10px] font-bold text-on-surface-variant uppercase tracking-wider flex items-center gap-1.5">
                  <span className="material-symbols-outlined text-sm text-blue-600">phone_in_talk</span>
                  <span>Call Intelligence ({results.calls.length})</span>
                </div>
                <div className="mt-1 space-y-1">
                  {results.calls.map((c) => {
                    const itemIndex = flatItems.findIndex(
                      (f) => f.kind === 'call' && f.item.id === c.id
                    );
                    const isHighlighted = itemIndex === highlightedIndex;

                    return (
                      <div
                        key={`search-call-${c.id}`}
                        onClick={() => handleSelectItem({ kind: 'call', item: c })}
                        onMouseEnter={() => setHighlightedIndex(itemIndex)}
                        className={`px-3 py-2 rounded-xl cursor-pointer transition-colors flex items-center justify-between gap-3 ${
                          isHighlighted
                            ? 'bg-primary-container/35 text-on-primary-container'
                            : 'hover:bg-surface-container-low text-on-surface'
                        }`}
                      >
                        <div className="flex items-center gap-2.5 min-w-0 flex-1">
                          <div className="w-7 h-7 rounded-lg bg-blue-50 text-blue-700 flex items-center justify-center font-bold text-xs shrink-0">
                            <span className="material-symbols-outlined text-sm">mic</span>
                          </div>
                          <div className="min-w-0 flex-1">
                            <div className="font-bold text-xs truncate">
                              {c.title}
                            </div>
                            <div className="text-[11px] text-on-surface-variant truncate">
                              {c.company} · {c.summary}
                            </div>
                          </div>
                        </div>

                        <span className="text-[10px] font-bold text-emerald-800 bg-emerald-100 px-2 py-0.5 rounded-md capitalize">
                          {c.sentiment}
                        </span>
                      </div>
                    );
                  })}
                </div>
              </div>
            )}

            {/* 5. Notes Section */}
            {results && results.notes.length > 0 && (
              <div className="pt-2">
                <div className="px-3 py-1 text-[10px] font-bold text-on-surface-variant uppercase tracking-wider flex items-center gap-1.5">
                  <span className="material-symbols-outlined text-sm text-amber-600">description</span>
                  <span>Notes ({results.notes.length})</span>
                </div>
                <div className="mt-1 space-y-1">
                  {results.notes.map((n) => {
                    const itemIndex = flatItems.findIndex(
                      (f) => f.kind === 'note' && f.item.id === n.id
                    );
                    const isHighlighted = itemIndex === highlightedIndex;

                    return (
                      <div
                        key={`search-note-${n.id}`}
                        onClick={() => handleSelectItem({ kind: 'note', item: n })}
                        onMouseEnter={() => setHighlightedIndex(itemIndex)}
                        className={`px-3 py-2 rounded-xl cursor-pointer transition-colors flex items-center justify-between gap-3 ${
                          isHighlighted
                            ? 'bg-primary-container/35 text-on-primary-container'
                            : 'hover:bg-surface-container-low text-on-surface'
                        }`}
                      >
                        <div className="flex items-center gap-2.5 min-w-0 flex-1">
                          <div className="w-7 h-7 rounded-lg bg-amber-50 text-amber-700 flex items-center justify-center font-bold text-xs shrink-0">
                            <span className="material-symbols-outlined text-sm">sticky_note_2</span>
                          </div>
                          <div className="min-w-0 flex-1">
                            <div className="font-bold text-xs truncate">
                              {n.title}
                            </div>
                            <div className="text-[11px] text-on-surface-variant truncate">
                              {n.company} · {n.content}
                            </div>
                          </div>
                        </div>

                        <span className="material-symbols-outlined text-base text-on-surface-variant">
                          chevron_right
                        </span>
                      </div>
                    );
                  })}
                </div>
              </div>
            )}
          </div>
        </div>
      )}
    </div>
  );
};
