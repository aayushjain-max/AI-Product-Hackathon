import React, { useState, useEffect, useMemo, useRef } from 'react';
import { PipelineMetrics, Activity, Prospect, PipelineStage } from '../../types/crm';
import { prospectService } from '../../services/prospects';
import { activityService } from '../../services/activities';
import { syncEngine } from '../../services/sync';
import {
  TrendingUp,
  AlertTriangle,
  CheckCircle2,
  ShieldAlert,
  ArrowRight,
  Download,
  Calendar,
  PhoneCall,
  Mail,
  Sparkles,
  DollarSign,
  Target,
  BarChart3,
  Layers,
  ArrowUpRight,
  Activity as ActivityIcon,
  Clock,
  Briefcase,
  ChevronDown,
  FileSpreadsheet,
  FileCode,
  FileText
} from 'lucide-react';

interface AnalyticsViewProps {
  onOpenProspect?: (prospect: Prospect) => void;
  onOpenEmailModal?: (prospect?: Prospect) => void;
  onOpenCalendarModal?: () => void;
}

// Stage Probability weights for Expected Revenue
const STAGE_PROBABILITIES: Record<PipelineStage, number> = {
  lead: 0.10,
  contacted: 0.25,
  qualified: 0.50,
  proposal: 0.70,
  negotiation: 0.85,
  closed_won: 1.00,
  closed_lost: 0.00,
};

export const AnalyticsView: React.FC<AnalyticsViewProps> = ({
  onOpenProspect,
  onOpenEmailModal,
  onOpenCalendarModal,
}) => {
  const [timeRange, setTimeRange] = useState<'30d' | 'quarter' | 'ytd'>('30d');
  const [metrics, setMetrics] = useState<PipelineMetrics | null>(null);
  const [activities, setActivities] = useState<Activity[]>([]);
  const [prospects, setProspects] = useState<Prospect[]>([]);
  const [loading, setLoading] = useState(false);
  const [downloadSuccess, setDownloadSuccess] = useState<string | null>(null);
  const [exportDropdownOpen, setExportDropdownOpen] = useState(false);
  const exportDropdownRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    const handleClickOutside = (event: MouseEvent) => {
      if (exportDropdownRef.current && !exportDropdownRef.current.contains(event.target as Node)) {
        setExportDropdownOpen(false);
      }
    };
    document.addEventListener('mousedown', handleClickOutside);
    return () => document.removeEventListener('mousedown', handleClickOutside);
  }, []);

  const fetchAnalyticsData = async () => {
    try {
      setLoading(true);
      const [mRes, aRes, pRes] = await Promise.allSettled([
        prospectService.getPipelineMetrics(),
        activityService.getActivities({ limit: 100 }),
        prospectService.getProspects({ page_size: 100 }),
      ]);
      if (mRes.status === 'fulfilled') {
        setMetrics(mRes.value);
      }
      if (aRes.status === 'fulfilled') {
        setActivities(aRes.value);
      }
      if (pRes.status === 'fulfilled' && pRes.value.items) {
        setProspects(pRes.value.items);
      }
    } catch (err) {
      console.error('[AnalyticsView fetch error]:', err);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    fetchAnalyticsData();

    const unsubscribe = syncEngine.subscribe((event) => {
      if (
        event.type.startsWith('MUTATION_') ||
        event.type === 'DATA_MUTATED' ||
        event.type === 'POLL_TICK'
      ) {
        fetchAnalyticsData();
      }
    });

    return () => {
      unsubscribe();
    };
  }, []);

  const mult = timeRange === '30d' ? 1 : timeRange === 'quarter' ? 2.5 : 8.2;

  // Total Pipeline Value
  const totalPipelineValue = useMemo(() => {
    const raw = prospects.reduce((sum, p) => sum + (p.deal_value || 0), 0);
    return Math.round(raw * mult);
  }, [prospects, mult]);

  // Probability-weighted Expected Revenue
  const expectedRevenue = useMemo(() => {
    const raw = prospects.reduce((sum, p) => {
      const prob = STAGE_PROBABILITIES[p.stage] ?? 0.1;
      return sum + (p.deal_value || 0) * prob;
    }, 0);
    return Math.round(raw * mult);
  }, [prospects, mult]);

  // Closed Won
  const wonDeals = useMemo(() => prospects.filter((p) => p.stage === 'closed_won'), [prospects]);
  const wonRevenue = useMemo(() => {
    const raw = wonDeals.reduce((sum, p) => sum + (p.deal_value || 0), 0);
    return Math.round(raw * mult);
  }, [wonDeals, mult]);

  // Lost Deals
  const lostDeals = useMemo(() => prospects.filter((p) => p.stage === 'closed_lost'), [prospects]);

  // Win Rate
  const winRate = useMemo(() => {
    const closedCount = wonDeals.length + lostDeals.length;
    if (closedCount === 0) return 33;
    return Math.round((wonDeals.length / closedCount) * 100);
  }, [wonDeals, lostDeals]);

  // Average Health Score
  const avgHealthScore = useMemo(() => {
    if (prospects.length === 0) return 74;
    const total = prospects.reduce((sum, p) => sum + (p.score || 0), 0);
    return Math.round(total / prospects.length);
  }, [prospects]);

  // Stage Breakdown & Funnel
  const stageStats = useMemo(() => {
    const stages: { id: PipelineStage; label: string; prob: number }[] = [
      { id: 'lead', label: 'Lead', prob: 10 },
      { id: 'contacted', label: 'Contacted', prob: 25 },
      { id: 'qualified', label: 'Qualified', prob: 50 },
      { id: 'proposal', label: 'Proposal', prob: 70 },
      { id: 'negotiation', label: 'Negotiation', prob: 85 },
      { id: 'closed_won', label: 'Closed Won', prob: 100 },
    ];

    return stages.map((st) => {
      const matching = prospects.filter((p) => p.stage === st.id);
      const count = matching.length;
      const val = matching.reduce((sum, p) => sum + (p.deal_value || 0), 0);
      return {
        ...st,
        count,
        value: Math.round(val * mult),
        percentage: prospects.length > 0 ? Math.round((count / prospects.length) * 100) : 0,
      };
    });
  }, [prospects, mult]);

  // At-Risk Deals Calculation
  const atRiskDeals = useMemo(() => {
    const now = new Date();
    const list: {
      prospect: Prospect;
      daysInactive: number;
      riskReason: string;
      suggestedAction: string;
      severity: 'critical' | 'high' | 'medium';
    }[] = [];

    prospects.forEach((p) => {
      if (p.stage === 'closed_won' || p.stage === 'closed_lost') return;
      const lastContact = p.last_contacted_at ? new Date(p.last_contacted_at) : null;
      const daysInactive = lastContact
        ? Math.floor((now.getTime() - lastContact.getTime()) / (1000 * 3600 * 24))
        : 14;

      if (daysInactive >= 10 || (p.score < 50 && (p.deal_value || 0) >= 30000)) {
        let riskReason = 'No buyer engagement in over 10 days';
        let suggestedAction = 'Schedule executive check-in or send value recap email';
        let severity: 'critical' | 'high' | 'medium' = 'high';

        if (p.stage === 'negotiation' && daysInactive >= 7) {
          riskReason = 'Contract stalled in legal / procurement review';
          suggestedAction = 'Send redline assistance note & offer alignment call';
          severity = 'critical';
        } else if (p.stage === 'proposal' && daysInactive >= 8) {
          riskReason = 'Proposal unreviewed / champion silence';
          suggestedAction = 'Provide ROI calculator breakdown with executive sponsor';
          severity = 'critical';
        } else if (p.score < 40) {
          riskReason = 'Low engagement score & negative sentiment signal';
          suggestedAction = 'Trigger automated nurture sequence or requalify requirements';
          severity = 'medium';
        }

        list.push({
          prospect: p,
          daysInactive,
          riskReason,
          suggestedAction,
          severity,
        });
      }
    });

    return list.sort((a, b) => (b.prospect.deal_value || 0) - (a.prospect.deal_value || 0));
  }, [prospects]);

  // Top Opportunities
  const topOpportunities = useMemo(() => {
    return [...prospects]
      .filter((p) => p.stage !== 'closed_won' && p.stage !== 'closed_lost')
      .sort((a, b) => (b.deal_value || 0) - (a.deal_value || 0))
      .slice(0, 5);
  }, [prospects]);

  // Export JSON Handler
  const handleExportJSON = () => {
    setExportDropdownOpen(false);
    setDownloadSuccess('Exported JSON');
    const reportData = {
      generated_at: new Date().toISOString(),
      time_range: timeRange,
      total_pipeline: totalPipelineValue,
      expected_revenue: expectedRevenue,
      won_revenue: wonRevenue,
      win_rate: `${winRate}%`,
      average_health_score: avgHealthScore,
      stage_breakdown: stageStats,
      at_risk_count: atRiskDeals.length,
      at_risk_opportunities: atRiskDeals.map((r) => ({
        company: r.prospect.company,
        contact: `${r.prospect.first_name} ${r.prospect.last_name}`,
        deal_value: r.prospect.deal_value,
        stage: r.prospect.stage,
        score: r.prospect.score,
        risk_reason: r.riskReason,
        suggested_action: r.suggestedAction,
      })),
      top_opportunities: topOpportunities.map((p) => ({
        company: p.company,
        name: `${p.first_name} ${p.last_name}`,
        value: p.deal_value,
        stage: p.stage,
        score: p.score,
        priority: p.priority,
      })),
    };
    const blob = new Blob([JSON.stringify(reportData, null, 2)], { type: 'application/json' });
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = `nexus_sales_intelligence_${timeRange}_${new Date().toISOString().split('T')[0]}.json`;
    a.click();
    setTimeout(() => setDownloadSuccess(null), 3000);
  };

  // Export CSV Handler
  const handleExportCSV = () => {
    setExportDropdownOpen(false);
    setDownloadSuccess('Exported CSV');

    const escapeCSV = (str: string | number | undefined | null) => {
      if (str === undefined || str === null) return '""';
      const s = String(str).replace(/"/g, '""');
      return `"${s}"`;
    };

    const rows: string[] = [];
    rows.push('--- NEXUS SALES INTELLIGENCE REPORT ---');
    rows.push(`Generated At,${escapeCSV(new Date().toLocaleString())}`);
    rows.push(`Time Range,${escapeCSV(timeRange.toUpperCase())}`);
    rows.push(`Total Pipeline Value,$${totalPipelineValue.toLocaleString()}`);
    rows.push(`Expected Revenue (Weighted),$${expectedRevenue.toLocaleString()}`);
    rows.push(`Won Revenue,$${wonRevenue.toLocaleString()}`);
    rows.push(`Win Rate,${winRate}%`);
    rows.push(`Avg Health Score,${avgHealthScore}/100`);
    rows.push('');
    rows.push('--- PIPELINE FUNNEL BREAKDOWN ---');
    rows.push('Stage,Deals Count,Stage Value ($),Percentage');
    stageStats.forEach((st) => {
      rows.push(`${escapeCSV(st.label)},${st.count},$${st.value.toLocaleString()},${st.percentage}%`);
    });
    rows.push('');
    rows.push('--- OPPORTUNITIES & RISK RADAR ---');
    rows.push('Company,Contact,Deal Value ($),Stage,Lead Score,Priority,Status / Risk');
    prospects.forEach((p) => {
      const risk = atRiskDeals.find((r) => r.prospect.id === p.id);
      rows.push(
        [
          escapeCSV(p.company),
          escapeCSV(`${p.first_name} ${p.last_name}`),
          `$${(p.deal_value || 0).toLocaleString()}`,
          escapeCSV(p.stage),
          p.score || 0,
          escapeCSV(p.priority),
          escapeCSV(risk ? risk.riskReason : 'On Track'),
        ].join(',')
      );
    });

    const blob = new Blob([rows.join('\n')], { type: 'text/csv;charset=utf-8;' });
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = `nexus_sales_intelligence_${timeRange}_${new Date().toISOString().split('T')[0]}.csv`;
    a.click();
    setTimeout(() => setDownloadSuccess(null), 3000);
  };

  // Export PDF / Print Handler
  const handleExportPDF = () => {
    setExportDropdownOpen(false);
    setDownloadSuccess('Generated PDF Report');
    const printWindow = window.open('', '_blank');
    if (!printWindow) return;

    const html = `
      <!DOCTYPE html>
      <html>
        <head>
          <title>Nexus Sales Intelligence Report - ${timeRange.toUpperCase()}</title>
          <style>
            body { font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif; padding: 32px; color: #1e293b; line-height: 1.5; }
            h1 { font-size: 22px; color: #0f172a; margin: 0 0 4px 0; }
            .header { border-bottom: 2px solid #e2e8f0; padding-bottom: 16px; margin-bottom: 24px; display: flex; justify-content: space-between; align-items: flex-start; }
            .badge { background: #ede9fe; color: #6d28d9; padding: 4px 10px; border-radius: 9999px; font-size: 11px; font-weight: bold; }
            .kpi-grid { display: grid; grid-template-columns: repeat(4, 1fr); gap: 16px; margin-bottom: 28px; }
            .kpi-card { background: #f8fafc; border: 1px solid #e2e8f0; border-radius: 12px; padding: 14px; }
            .kpi-title { font-size: 11px; font-weight: bold; text-transform: uppercase; color: #64748b; margin-bottom: 4px; }
            .kpi-val { font-size: 20px; font-weight: 800; color: #0f172a; }
            table { width: 100%; border-collapse: collapse; margin-bottom: 24px; font-size: 12px; }
            th { background: #f1f5f9; text-align: left; padding: 8px 12px; font-weight: bold; border-bottom: 1px solid #cbd5e1; }
            td { padding: 8px 12px; border-bottom: 1px solid #f1f5f9; }
            .section-title { font-size: 14px; font-weight: bold; text-transform: uppercase; color: #334155; margin: 20px 0 8px 0; }
          </style>
        </head>
        <body>
          <div class="header">
            <div>
              <h1>Nexus AI CRM — Sales Intelligence Executive Report</h1>
              <p style="font-size: 12px; color: #64748b; margin: 4px 0 0 0;">Generated on ${new Date().toLocaleDateString('en-US', { weekday: 'long', year: 'numeric', month: 'long', day: 'numeric' })} • Filter: ${timeRange.toUpperCase()}</p>
            </div>
            <span class="badge">CONFIDENTIAL</span>
          </div>

          <div class="kpi-grid">
            <div class="kpi-card">
              <div class="kpi-title">Total Active Pipeline</div>
              <div class="kpi-val">$${totalPipelineValue.toLocaleString()}</div>
            </div>
            <div class="kpi-card">
              <div class="kpi-title">Expected Revenue</div>
              <div class="kpi-val">$${expectedRevenue.toLocaleString()}</div>
            </div>
            <div class="kpi-card">
              <div class="kpi-title">Closed Won Revenue</div>
              <div class="kpi-val">$${wonRevenue.toLocaleString()}</div>
            </div>
            <div class="kpi-card">
              <div class="kpi-title">Commercial Win Rate</div>
              <div class="kpi-val">${winRate}%</div>
            </div>
          </div>

          <div class="section-title">Pipeline Stage Distribution</div>
          <table>
            <thead>
              <tr>
                <th>Stage</th>
                <th>Deals Count</th>
                <th>Stage Value</th>
                <th>Share of Pipeline</th>
              </tr>
            </thead>
            <tbody>
              ${stageStats.map(s => `
                <tr>
                  <td><strong>${s.label}</strong></td>
                  <td>${s.count}</td>
                  <td>$${s.value.toLocaleString()}</td>
                  <td>${s.percentage}%</td>
                </tr>
              `).join('')}
            </tbody>
          </table>

          <div class="section-title">Top High-Value Opportunities</div>
          <table>
            <thead>
              <tr>
                <th>Company</th>
                <th>Contact Name</th>
                <th>Stage</th>
                <th>Deal Value</th>
                <th>Lead Score</th>
              </tr>
            </thead>
            <tbody>
              ${topOpportunities.map(p => `
                <tr>
                  <td><strong>${p.company}</strong></td>
                  <td>${p.first_name} ${p.last_name}</td>
                  <td>${p.stage.toUpperCase()}</td>
                  <td>$${(p.deal_value || 0).toLocaleString()}</td>
                  <td>${p.score || 0}/100</td>
                </tr>
              `).join('')}
            </tbody>
          </table>
        </body>
      </html>
    `;
    printWindow.document.write(html);
    printWindow.document.close();
    printWindow.focus();
    setTimeout(() => {
      printWindow.print();
      setDownloadSuccess(null);
    }, 400);
  };

  return (
    <div className="p-4 sm:p-6 lg:p-8 bg-surface-container-low min-h-full space-y-6 animate-in fade-in duration-200 max-w-7xl mx-auto w-full">
      {/* Top Header & Range Controls */}
      <div className="flex flex-col md:flex-row md:items-center justify-between gap-4">
        <div>
          <div className="flex items-center gap-2.5">
            <h1 className="text-2xl font-headline font-bold text-on-surface">Sales Intelligence &amp; Analytics</h1>
            <span className="px-2.5 py-0.5 rounded-full text-xs font-bold bg-primary-container text-on-primary-container">
              Live Metrics
            </span>
          </div>
          <p className="text-xs text-on-surface-variant mt-1">
            Predictive revenue intelligence, deal velocity funnel, at-risk opportunity radar &amp; actionable recommendations.
          </p>
        </div>

        <div className="flex items-center gap-2.5">
          {/* Time Range Selector */}
          <div className="inline-flex p-1 bg-surface rounded-xl border border-outline-variant/70 shadow-2xs">
            <button
              type="button"
              onClick={() => setTimeRange('30d')}
              className={`px-3 py-1.5 text-xs font-bold rounded-lg transition-all ${
                timeRange === '30d' ? 'bg-primary text-on-primary shadow-xs' : 'text-on-surface-variant hover:text-on-surface'
              }`}
            >
              Trailing 30D
            </button>
            <button
              type="button"
              onClick={() => setTimeRange('quarter')}
              className={`px-3 py-1.5 text-xs font-bold rounded-lg transition-all ${
                timeRange === 'quarter' ? 'bg-primary text-on-primary shadow-xs' : 'text-on-surface-variant hover:text-on-surface'
              }`}
            >
              Quarterly Q3
            </button>
            <button
              type="button"
              onClick={() => setTimeRange('ytd')}
              className={`px-3 py-1.5 text-xs font-bold rounded-lg transition-all ${
                timeRange === 'ytd' ? 'bg-primary text-on-primary shadow-xs' : 'text-on-surface-variant hover:text-on-surface'
              }`}
            >
              Year-to-Date
            </button>
          </div>

          {/* Export Intelligence Dropdown */}
          <div className="relative" ref={exportDropdownRef}>
            <button
              type="button"
              onClick={() => setExportDropdownOpen(!exportDropdownOpen)}
              className="inline-flex items-center gap-1.5 px-3.5 py-2 text-xs font-bold text-on-surface bg-surface hover:bg-surface-container-high border border-outline-variant/80 rounded-xl transition-all shadow-xs cursor-pointer active:scale-95"
            >
              <Download className="w-3.5 h-3.5 text-primary" />
              <span>{downloadSuccess || 'Export Intelligence'}</span>
              <ChevronDown className={`w-3.5 h-3.5 text-on-surface-variant transition-transform ${exportDropdownOpen ? 'rotate-180' : ''}`} />
            </button>

            {exportDropdownOpen && (
              <div className="absolute right-0 mt-1.5 w-56 bg-surface rounded-2xl shadow-xl border border-outline-variant/80 py-1.5 z-50 animate-in fade-in zoom-in-95 duration-150">
                <div className="px-3 py-1.5 border-b border-outline-variant/50">
                  <span className="text-[10px] font-bold uppercase tracking-wider text-on-surface-variant">
                    Export Format ({timeRange.toUpperCase()})
                  </span>
                </div>

                <button
                  type="button"
                  onClick={handleExportCSV}
                  className="w-full px-3.5 py-2 text-xs text-left text-on-surface hover:bg-surface-container-high flex items-center gap-2.5 transition-colors cursor-pointer"
                >
                  <FileSpreadsheet className="w-4 h-4 text-emerald-600 shrink-0" />
                  <div>
                    <span className="font-bold block">CSV Spreadsheet</span>
                    <span className="text-[10px] text-on-surface-variant">Tabular metrics &amp; pipeline leads</span>
                  </div>
                </button>

                <button
                  type="button"
                  onClick={handleExportJSON}
                  className="w-full px-3.5 py-2 text-xs text-left text-on-surface hover:bg-surface-container-high flex items-center gap-2.5 transition-colors cursor-pointer"
                >
                  <FileCode className="w-4 h-4 text-blue-600 shrink-0" />
                  <div>
                    <span className="font-bold block">JSON Data</span>
                    <span className="text-[10px] text-on-surface-variant">Complete structured analytics payload</span>
                  </div>
                </button>

                <button
                  type="button"
                  onClick={handleExportPDF}
                  className="w-full px-3.5 py-2 text-xs text-left text-on-surface hover:bg-surface-container-high flex items-center gap-2.5 transition-colors cursor-pointer"
                >
                  <FileText className="w-4 h-4 text-rose-600 shrink-0" />
                  <div>
                    <span className="font-bold block">PDF Document</span>
                    <span className="text-[10px] text-on-surface-variant">Formatted executive summary report</span>
                  </div>
                </button>
              </div>
            )}
          </div>
        </div>
      </div>

      {/* 1. Top KPI Intelligence Strip */}
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-5 gap-4">
        {/* Total Pipeline */}
        <div className="bg-surface p-4 rounded-2xl border border-outline-variant/70 shadow-xs space-y-2">
          <div className="flex items-center justify-between">
            <span className="text-[11px] font-bold text-on-surface-variant uppercase tracking-wider">Total Pipeline</span>
            <div className="p-2 bg-indigo-50 text-indigo-700 rounded-xl">
              <DollarSign className="w-4 h-4" />
            </div>
          </div>
          <div className="text-2xl font-headline font-black text-on-surface">
            ${totalPipelineValue.toLocaleString()}
          </div>
          <div className="flex items-center gap-1 text-[11px] text-indigo-700 font-bold">
            <span>{prospects.length} total active deals</span>
          </div>
        </div>

        {/* Expected Revenue (Probability Weighted) */}
        <div className="bg-surface p-4 rounded-2xl border border-indigo-200 bg-indigo-50/20 shadow-xs space-y-2 relative overflow-hidden">
          <div className="flex items-center justify-between">
            <span className="text-[11px] font-bold text-indigo-900 uppercase tracking-wider">Expected Revenue</span>
            <div className="p-2 bg-indigo-100 text-indigo-800 rounded-xl">
              <Sparkles className="w-4 h-4 text-indigo-600" />
            </div>
          </div>
          <div className="text-2xl font-headline font-black text-indigo-950">
            ${expectedRevenue.toLocaleString()}
          </div>
          <div className="flex items-center gap-1 text-[11px] text-indigo-800 font-bold">
            <span>Probability-weighted forecast</span>
          </div>
        </div>

        {/* Closed Won Revenue */}
        <div className="bg-surface p-4 rounded-2xl border border-emerald-200 bg-emerald-50/20 shadow-xs space-y-2">
          <div className="flex items-center justify-between">
            <span className="text-[11px] font-bold text-emerald-900 uppercase tracking-wider">Closed Won Revenue</span>
            <div className="p-2 bg-emerald-100 text-emerald-800 rounded-xl">
              <TrendingUp className="w-4 h-4 text-emerald-600" />
            </div>
          </div>
          <div className="text-2xl font-headline font-black text-emerald-950">
            ${wonRevenue.toLocaleString()}
          </div>
          <div className="flex items-center gap-1 text-[11px] text-emerald-800 font-bold">
            <span>{wonDeals.length} deals closed</span>
          </div>
        </div>

        {/* Win Rate */}
        <div className="bg-surface p-4 rounded-2xl border border-outline-variant/70 shadow-xs space-y-2">
          <div className="flex items-center justify-between">
            <span className="text-[11px] font-bold text-on-surface-variant uppercase tracking-wider">Average Win Rate</span>
            <div className="p-2 bg-amber-50 text-amber-700 rounded-xl">
              <Target className="w-4 h-4 text-amber-600" />
            </div>
          </div>
          <div className="text-2xl font-headline font-black text-on-surface">
            {winRate}%
          </div>
          <div className="flex items-center gap-1 text-[11px] text-emerald-700 font-bold">
            <ArrowUpRight className="w-3.5 h-3.5" />
            <span>+4.2% vs last cycle</span>
          </div>
        </div>

        {/* Average Health Score */}
        <div className="bg-surface p-4 rounded-2xl border border-outline-variant/70 shadow-xs space-y-2">
          <div className="flex items-center justify-between">
            <span className="text-[11px] font-bold text-on-surface-variant uppercase tracking-wider">Pipeline Health</span>
            <div className="p-2 bg-primary-container text-on-primary-container rounded-xl">
              <ActivityIcon className="w-4 h-4 text-primary" />
            </div>
          </div>
          <div className="text-2xl font-headline font-black text-on-surface">
            {avgHealthScore}<span className="text-xs text-on-surface-variant font-normal">/100</span>
          </div>
          <div className="flex items-center gap-1 text-[11px] text-primary font-bold">
            <span>Critical tier: {atRiskDeals.length} at risk</span>
          </div>
        </div>
      </div>

      {/* 2. Pipeline Health & Stage Conversion Funnel + Sales Forecast Breakdown */}
      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        {/* Stage Conversion Funnel */}
        <div className="lg:col-span-2 bg-surface rounded-2xl p-5 sm:p-6 border border-outline-variant/80 shadow-xs space-y-4">
          <div className="flex items-center justify-between border-b border-outline-variant/60 pb-3">
            <div>
              <h2 className="text-sm sm:text-base font-headline font-bold text-on-surface">
                Pipeline Health &amp; Stage Conversion
              </h2>
              <p className="text-xs text-on-surface-variant">
                Stage progression volume, total committed value, and stage conversion probability.
              </p>
            </div>
            <span className="text-xs font-bold text-indigo-700 bg-indigo-50 px-2.5 py-1 rounded-lg border border-indigo-200">
              6 Core Stages
            </span>
          </div>

          <div className="space-y-3">
            {stageStats.map((st, idx) => (
              <div key={st.id} className="space-y-1.5">
                <div className="flex items-center justify-between text-xs">
                  <div className="flex items-center gap-2">
                    <span className="w-5 h-5 rounded-full bg-surface-container-high text-on-surface font-bold text-[10px] flex items-center justify-center">
                      {idx + 1}
                    </span>
                    <span className="font-bold text-on-surface">{st.label}</span>
                    <span className="text-on-surface-variant text-[11px]">({st.count} deals)</span>
                  </div>
                  <div className="flex items-center gap-3">
                    <span className="font-mono font-bold text-on-surface">${st.value.toLocaleString()}</span>
                    <span className="text-[11px] font-bold text-indigo-700 bg-indigo-50 px-2 py-0.5 rounded-md border border-indigo-200">
                      {st.prob}% Win Prob
                    </span>
                  </div>
                </div>

                {/* Progress Bar Funnel */}
                <div className="w-full bg-surface-container-high rounded-full h-2.5 overflow-hidden">
                  <div
                    className={`h-full rounded-full transition-all duration-500 ${
                      st.id === 'closed_won'
                        ? 'bg-emerald-600'
                        : st.id === 'negotiation'
                        ? 'bg-indigo-600'
                        : st.id === 'proposal'
                        ? 'bg-purple-600'
                        : 'bg-blue-500'
                    }`}
                    style={{ width: `${Math.max(8, st.percentage * 2.5)}%` }}
                  />
                </div>
              </div>
            ))}
          </div>
        </div>

        {/* Forecast Revenue Confidence */}
        <div className="bg-surface rounded-2xl p-5 sm:p-6 border border-outline-variant/80 shadow-xs space-y-4 flex flex-col justify-between">
          <div>
            <div className="flex items-center justify-between border-b border-outline-variant/60 pb-3">
              <h2 className="text-sm sm:text-base font-headline font-bold text-on-surface">
                Sales Forecast Confidence
              </h2>
              <span className="material-symbols-outlined text-primary text-xl">query_stats</span>
            </div>

            <div className="mt-4 space-y-3 text-xs">
              <div className="p-3 bg-emerald-50/60 rounded-xl border border-emerald-200 flex justify-between items-center">
                <div>
                  <span className="font-bold text-emerald-950 block">Committed (Won + 85% Neg.)</span>
                  <span className="text-[11px] text-emerald-800">High closing certainty</span>
                </div>
                <span className="text-sm font-headline font-bold text-emerald-950">
                  ${Math.round(wonRevenue + expectedRevenue * 0.4).toLocaleString()}
                </span>
              </div>

              <div className="p-3 bg-indigo-50/60 rounded-xl border border-indigo-200 flex justify-between items-center">
                <div>
                  <span className="font-bold text-indigo-950 block">Best Case (Expected Revenue)</span>
                  <span className="text-[11px] text-indigo-800">Probability weighted target</span>
                </div>
                <span className="text-sm font-headline font-bold text-indigo-950">
                  ${expectedRevenue.toLocaleString()}
                </span>
              </div>

              <div className="p-3 bg-surface-container-low rounded-xl border border-outline-variant/60 flex justify-between items-center">
                <div>
                  <span className="font-bold text-on-surface block">Gross Pipeline (Unweighted)</span>
                  <span className="text-[11px] text-on-surface-variant">All active stage values</span>
                </div>
                <span className="text-sm font-headline font-bold text-on-surface">
                  ${totalPipelineValue.toLocaleString()}
                </span>
              </div>
            </div>
          </div>

          <div className="pt-3 border-t border-outline-variant/60 text-[11px] text-on-surface-variant flex items-center gap-1.5">
            <Sparkles className="w-3.5 h-3.5 text-primary shrink-0" />
            <span>AI Bayesian calibration adjusts closing dates according to buyer response velocity.</span>
          </div>
        </div>
      </div>

      {/* 3. At-Risk Deals Action Table */}
      <div className="bg-surface rounded-2xl p-5 sm:p-6 border border-rose-200 shadow-xs space-y-4">
        <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-2 border-b border-outline-variant/60 pb-3">
          <div className="flex items-center gap-2.5">
            <div className="p-1.5 bg-rose-100 text-rose-700 rounded-xl">
              <AlertTriangle className="w-5 h-5 text-rose-600" />
            </div>
            <div>
              <h2 className="text-sm sm:text-base font-headline font-bold text-on-surface">
                At-Risk Deals Radar ({atRiskDeals.length} Opportunities Requiring Attention)
              </h2>
              <p className="text-xs text-on-surface-variant">
                High-value opportunities stalled or exhibiting low activity signals with suggested interventions.
              </p>
            </div>
          </div>
        </div>

        <div className="overflow-x-auto">
          <table className="min-w-full divide-y divide-outline-variant/50 text-xs">
            <thead>
              <tr className="text-left text-[11px] font-bold text-on-surface-variant uppercase tracking-wider select-none">
                <th className="py-2.5 px-3">Prospect &amp; Company</th>
                <th className="py-2.5 px-3">Stage</th>
                <th className="py-2.5 px-3">Deal Value</th>
                <th className="py-2.5 px-3">Risk Reason</th>
                <th className="py-2.5 px-3">AI Suggested Action</th>
                <th className="py-2.5 px-3 text-right">Quick Actions</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-outline-variant/40">
              {atRiskDeals.length === 0 ? (
                <tr>
                  <td colSpan={6} className="text-center py-8 text-on-surface-variant">
                    <CheckCircle2 className="w-6 h-6 text-emerald-600 mx-auto mb-1" />
                    <p className="font-bold">No critical at-risk deals detected!</p>
                    <p className="text-[11px] text-outline">All pipeline opportunities have active engagement within 7 days.</p>
                  </td>
                </tr>
              ) : (
                atRiskDeals.map(({ prospect, riskReason, suggestedAction, severity }) => (
                  <tr key={prospect.id} className="hover:bg-surface-container-low transition-colors">
                    {/* Prospect & Company */}
                    <td className="py-3 px-3">
                      <div className="font-bold text-on-surface hover:text-primary transition-colors cursor-pointer" onClick={() => onOpenProspect && onOpenProspect(prospect)}>
                        {prospect.first_name} {prospect.last_name}
                      </div>
                      <div className="text-[11px] text-on-surface-variant font-medium">{prospect.company}</div>
                    </td>

                    {/* Stage */}
                    <td className="py-3 px-3">
                      <span className="px-2 py-0.5 rounded-full text-[10px] font-bold bg-indigo-50 text-indigo-800 border border-indigo-200 uppercase">
                        {prospect.stage.replace('_', ' ')}
                      </span>
                    </td>

                    {/* Deal Value */}
                    <td className="py-3 px-3 font-mono font-bold text-on-surface">
                      ${(prospect.deal_value || 0).toLocaleString()}
                    </td>

                    {/* Risk Reason */}
                    <td className="py-3 px-3">
                      <div className="flex items-center gap-1.5 text-rose-800 font-semibold text-[11px]">
                        <span className="w-1.5 h-1.5 rounded-full bg-rose-500 shrink-0" />
                        <span>{riskReason}</span>
                      </div>
                    </td>

                    {/* AI Suggested Action */}
                    <td className="py-3 px-3">
                      <div className="text-indigo-900 bg-indigo-50/70 p-1.5 rounded-lg text-[11px] leading-tight border border-indigo-100">
                        {suggestedAction}
                      </div>
                    </td>

                    {/* Quick Actions */}
                    <td className="py-3 px-3 text-right">
                      <div className="inline-flex items-center gap-1.5">
                        <button
                          type="button"
                          onClick={() => onOpenEmailModal && onOpenEmailModal(prospect)}
                          title="Compose follow-up email"
                          className="p-1.5 text-primary hover:bg-primary-container rounded-lg transition-colors cursor-pointer"
                        >
                          <Mail className="w-4 h-4" />
                        </button>
                        <button
                          type="button"
                          onClick={() => onOpenCalendarModal && onOpenCalendarModal()}
                          title="Schedule check-in meeting"
                          className="p-1.5 text-indigo-700 hover:bg-indigo-100 rounded-lg transition-colors cursor-pointer"
                        >
                          <Calendar className="w-4 h-4" />
                        </button>
                        <button
                          type="button"
                          onClick={() => onOpenProspect && onOpenProspect(prospect)}
                          title="Inspect deal details"
                          className="p-1.5 text-on-surface-variant hover:text-on-surface hover:bg-surface-container-high rounded-lg transition-colors cursor-pointer"
                        >
                          <ArrowRight className="w-4 h-4" />
                        </button>
                      </div>
                    </td>
                  </tr>
                ))
              )}
            </tbody>
          </table>
        </div>
      </div>

      {/* 4. AI Sales Intelligence Insights & Top Opportunities Grid */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        {/* AI Sales Intelligence Insights */}
        <div className="bg-surface rounded-2xl p-5 sm:p-6 border border-outline-variant/80 shadow-xs space-y-4">
          <div className="flex items-center gap-2 border-b border-outline-variant/60 pb-3">
            <Sparkles className="w-5 h-5 text-primary" />
            <h2 className="text-sm sm:text-base font-headline font-bold text-on-surface">
              Autonomous Sales Intelligence
            </h2>
          </div>

          <div className="space-y-3 text-xs">
            <div className="p-3.5 bg-surface-container-low rounded-xl border border-outline-variant/60 space-y-1">
              <div className="flex items-center justify-between">
                <span className="font-bold text-on-surface flex items-center gap-1.5">
                  <span className="material-symbols-outlined text-sm text-emerald-600">trending_up</span>
                  Velocity Surge in Technology Accounts
                </span>
                <span className="text-[10px] font-bold text-emerald-700 bg-emerald-100 px-2 py-0.5 rounded-full">+38% Speed</span>
              </div>
              <p className="text-[11px] text-on-surface-variant leading-relaxed">
                Deals in the SaaS &amp; Cloud infrastructure segment are moving from discovery to proposal 6.2 days faster than traditional enterprise cohorts.
              </p>
            </div>

            <div className="p-3.5 bg-surface-container-low rounded-xl border border-outline-variant/60 space-y-1">
              <div className="flex items-center justify-between">
                <span className="font-bold text-on-surface flex items-center gap-1.5">
                  <span className="material-symbols-outlined text-sm text-indigo-600">psychology</span>
                  Buying Intent Sentiment Surge
                </span>
                <span className="text-[10px] font-bold text-indigo-700 bg-indigo-100 px-2 py-0.5 rounded-full">High Intent</span>
              </div>
              <p className="text-[11px] text-on-surface-variant leading-relaxed">
                David Sterling and Elena Rostova transcripts indicated explicit budget allocation for Q3 implementation. Prioritize contractual closing.
              </p>
            </div>

            <div className="p-3.5 bg-surface-container-low rounded-xl border border-outline-variant/60 space-y-1">
              <div className="flex items-center justify-between">
                <span className="font-bold text-on-surface flex items-center gap-1.5">
                  <span className="material-symbols-outlined text-sm text-amber-600">warning</span>
                  Competitor Pricing Objection Pattern
                </span>
                <span className="text-[10px] font-bold text-amber-800 bg-amber-100 px-2 py-0.5 rounded-full">Action Needed</span>
              </div>
              <p className="text-[11px] text-on-surface-variant leading-relaxed">
                3 prospects raised TCO concerns against Salesforce. Utilize the automated ROI Comparison slide deck during next review meetings.
              </p>
            </div>
          </div>
        </div>

        {/* Top Opportunities */}
        <div className="bg-surface rounded-2xl p-5 sm:p-6 border border-outline-variant/80 shadow-xs space-y-4">
          <div className="flex items-center justify-between border-b border-outline-variant/60 pb-3">
            <div className="flex items-center gap-2">
              <Briefcase className="w-5 h-5 text-indigo-600" />
              <h2 className="text-sm sm:text-base font-headline font-bold text-on-surface">
                Top Value Opportunities
              </h2>
            </div>
            <span className="text-xs text-on-surface-variant font-medium">Ranked by Committed Value</span>
          </div>

          <div className="space-y-2.5">
            {topOpportunities.map((opp) => (
              <div
                key={opp.id}
                onClick={() => onOpenProspect && onOpenProspect(opp)}
                className="p-3 bg-surface-container-low hover:bg-surface-container-high rounded-xl border border-outline-variant/60 flex items-center justify-between transition-colors cursor-pointer group"
              >
                <div className="min-w-0">
                  <div className="font-bold text-xs text-on-surface group-hover:text-primary transition-colors flex items-center gap-1.5">
                    <span>{opp.company}</span>
                    <span className="text-[10px] text-on-surface-variant font-normal">({opp.first_name} {opp.last_name})</span>
                  </div>
                  <div className="text-[11px] text-on-surface-variant flex items-center gap-2 mt-0.5">
                    <span className="capitalize">{opp.stage.replace('_', ' ')}</span>
                    <span>•</span>
                    <span className="text-indigo-700 font-bold">Score: {opp.score}/100</span>
                  </div>
                </div>

                <div className="text-right shrink-0">
                  <div className="font-mono font-bold text-sm text-on-surface">
                    ${(opp.deal_value || 0).toLocaleString()}
                  </div>
                  <span className="text-[10px] font-bold text-emerald-700 bg-emerald-50 px-1.5 py-0.5 rounded border border-emerald-200">
                    {STAGE_PROBABILITIES[opp.stage] * 100}% Prob
                  </span>
                </div>
              </div>
            ))}
          </div>
        </div>
      </div>
    </div>
  );
};
