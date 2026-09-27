"use client";

import { useEffect, useState } from "react";
import { LoadError } from "@/components/Notice";
import { fetchApi } from "@/lib/api";
import {
  BarChart3,
  TrendingUp,
  Target,
  Sparkles,
  Users,
  Send,
  Calendar,
  Zap,
  Activity,
  Layers,
  FileSpreadsheet,
  Building2,
  CheckCircle2,
  ArrowUpRight,
  PieChart,
  DollarSign,
  Percent,
} from "lucide-react";
import Link from "next/link";

// Same stage colours as the pipeline board
const STAGE_STYLES: Record<string, { bar: string; text: string }> = {
  IDENTIFIED: { bar: "bg-faint", text: "text-muted" },
  RESEARCHED: { bar: "bg-info", text: "text-info" },
  QUALIFIED: { bar: "bg-accent", text: "text-accent" },
  MEETING_SCHEDULED: { bar: "bg-ok", text: "text-ok" },
  TRANSCRIPT_ANALYZED: { bar: "bg-plum", text: "text-plum" },
  WON: { bar: "bg-human", text: "text-human-ink" },
};
const DEFAULT_STAGE_STYLE = STAGE_STYLES.IDENTIFIED;

export default function AnalyticsPage() {
  const [data, setData] = useState<any>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    async function loadData() {
      try {
        const res = await fetchApi("/analytics");
        setData(res);
      } catch (err: any) {
        setError(err.message);
      } finally {
        setLoading(false);
      }
    }
    loadData();
  }, []);

  if (loading) {
    return (
      <div className="flex flex-col items-center justify-center h-96 space-y-4 text-accent font-medium">
        <div className="w-12 h-12 rounded-lg bg-accent/10 border border-accent/25 flex items-center justify-center animate-bounce">
          <Activity className="w-6 h-6 text-accent animate-spin" />
        </div>
        <p className="text-sm font-semibold tracking-wide">
          Loading analytics...
        </p>
      </div>
    );
  }

  if (error) return <LoadError message={error} />;

  const totalAccounts = data?.total_target_accounts || 0;
  const hasData = totalAccounts > 0;

  const industryBreakdown: Record<string, number> = data?.industry_breakdown || {};
  const industryEntries = Object.entries(industryBreakdown).sort((a, b) => b[1] - a[1]);
  const maxIndustryCount = Math.max(...industryEntries.map(([, v]) => v), 1);

  const stageDistribution: Record<string, number> = data?.pipeline_stage_distribution || {};
  const stageEntries = Object.entries(stageDistribution).sort((a, b) => b[1] - a[1]);

  const KPI_CARDS = [
    {
      label: "Target Accounts",
      value: data?.total_target_accounts || 0,
      sub: "Companies on file",
      icon: Building2,
      color: "text-ink",
    },
    {
      label: "Contacts",
      value: data?.total_contacts || 0,
      sub: "Named people on file",
      icon: Users,
      color: "text-ink",
    },
    {
      label: "Qualified",
      value: data?.qualified_leads || 0,
      sub: "At the qualified stage",
      icon: Sparkles,
      color: "text-ink",
    },
    {
      label: "Approved",
      value: data?.outreach_sent || 0,
      sub: "Messages people approved",
      icon: Send,
      color: "text-ink",
    },
    {
      label: "Approvals Pending",
      value: data?.approvals_pending || 0,
      sub: "Drafts to review",
      icon: CheckCircle2,
      color: "text-human-ink",
    },
    {
      label: "Meetings Booked",
      value: data?.meetings_booked || 0,
      sub: "Scheduled or held",
      icon: Calendar,
      color: "text-ink",
    },
  ];

  const funnel = [
    { label: "Target accounts", value: data?.total_target_accounts || 0 },
    { label: "Named contacts", value: data?.total_contacts || 0 },
    { label: "At the qualified stage", value: data?.qualified_leads || 0 },
    { label: "Messages approved", value: data?.outreach_sent || 0 },
    { label: "Meetings scheduled or held", value: data?.meetings_booked || 0 },
  ];
  const widestStage = Math.max(...funnel.map((stage) => stage.value), 1);

  return (
    <div className="space-y-8 pb-12">
      {/* Header Banner */}
      <div className="page-head">
        <div className="relative z-10">
          <div className="flex items-center gap-3">
            <h1 className="text-2xl md:text-3xl font-semibold text-ink tracking-tight">
              Analytics
            </h1>
          </div>
          <p className="text-xs md:text-sm text-muted mt-1 max-w-2xl">
            Counted from the accounts, contacts, drafts and meetings in this workspace.
          </p>
        </div>

        <Link
          href="/excel"
          className="px-5 py-2.5 text-xs font-semibold text-on-accent bg-accent hover:bg-accent-strong rounded-md transition flex items-center gap-2 shrink-0 relative z-10"
        >
          <FileSpreadsheet className="w-4 h-4" /> Import Excel Workbook
        </Link>
      </div>

      {!hasData ? (
        <div className="p-12 rounded-lg panel border-accent/25 text-center space-y-4">
          <div className="w-16 h-16 rounded-lg bg-accent/10 border border-accent/25 flex items-center justify-center mx-auto text-accent">
            <Layers className="w-8 h-8" />
          </div>
          <div className="max-w-md mx-auto space-y-1">
            <h2 className="text-lg font-semibold text-ink">Upload your pursuit workbook to generate analytics.</h2>
            <p className="text-xs text-muted">There is nothing to count yet. Upload an .xlsx workbook to start.</p>
          </div>
          <Link
            href="/excel"
            className="inline-flex items-center gap-2 px-6 py-3 text-xs font-semibold text-on-accent bg-accent hover:bg-accent-strong rounded-md transition"
          >
            <FileSpreadsheet className="w-4 h-4" /> Upload Workbook →
          </Link>
        </div>
      ) : (
        <div className="space-y-6">

          {/* KPI Cards Row */}
          <div className="grid grid-cols-2 md:grid-cols-3 lg:grid-cols-6 gap-4">
            {KPI_CARDS.map((kpi) => {
              const Icon = kpi.icon;
              return (
                <div key={kpi.label} className={`p-5 rounded-lg panel space-y-2`}>
                  <div className="flex items-center justify-between">
                    <span className="text-xs font-semibold text-muted">{kpi.label}</span>
                    <Icon className={`w-4 h-4 shrink-0 text-faint`} />
                  </div>
                  <p className={`text-3xl font-semibold ${kpi.color}`}>{kpi.value.toLocaleString()}</p>
                  <p className="text-xs font-semibold text-muted">{kpi.sub}</p>
                </div>
              );
            })}
          </div>

          {/* Rate Cards */}
          <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
            <div className="p-6 rounded-lg panel border-accent/25 flex items-center gap-5">
              <div className="w-14 h-14 rounded-lg bg-accent/10 border border-accent/25 flex items-center justify-center shrink-0">
                <Percent className="w-7 h-7 text-accent" />
              </div>
              <div>
                <p className="text-3xl font-semibold text-accent">{data?.response_rate == null ? "No data yet" : `${data.response_rate}%`}</p>
                <p className="text-xs font-semibold text-ink-soft mt-0.5">Response rate</p>
                <p className="text-xs text-faint mt-0.5">
                  {data?.response_rate == null ? "The app does not record replies yet" : "People who replied, out of those contacted"}
                </p>
              </div>
            </div>

            <div className="p-6 rounded-lg panel border-ok/25 flex items-center gap-5">
              <div className="w-14 h-14 rounded-lg bg-ok/10 border border-ok/25 flex items-center justify-center shrink-0">
                <TrendingUp className="w-7 h-7 text-ok" />
              </div>
              <div>
                <p className="text-3xl font-semibold text-ok">{data?.meeting_conversion_rate == null ? "No data yet" : `${data.meeting_conversion_rate}%`}</p>
                <p className="text-xs font-semibold text-ink-soft mt-0.5">Meetings per approved message</p>
                <p className="text-xs text-faint mt-0.5">Meetings scheduled or held, out of approved messages</p>
              </div>
            </div>

            <div className="p-6 rounded-lg panel border-human/25 flex items-center gap-5">
              <div className="w-14 h-14 rounded-lg bg-human/10 border border-human/25 flex items-center justify-center shrink-0">
                <DollarSign className="w-7 h-7 text-human-ink" />
              </div>
              <div>
                <p className="text-3xl font-semibold text-human-ink">
                  ${((data?.pipeline_value_usd || 0) / 1_000_000).toFixed(1)}M
                </p>
                <p className="text-xs font-semibold text-ink-soft mt-0.5">Rough pipeline size</p>
                <p className="text-xs text-faint mt-0.5">Every account counted at $75,000. Not a forecast.</p>
              </div>
            </div>
          </div>

          {/* Charts Row */}
          <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">

            {/* Industry Breakdown */}
            <div className="p-6 rounded-lg panel border-line space-y-5">
              <div className="flex items-center justify-between">
                <h2 className="text-sm font-semibold text-ink flex items-center gap-2">
                  <PieChart className="w-4 h-4 text-accent" /> Industry Segmentation
                </h2>
                <span className="text-xs text-faint font-semibold">{industryEntries.length} Sectors</span>
              </div>

              <div className="space-y-3">
                {industryEntries.map(([industry, count]) => {
                  const pct = Math.round((count / totalAccounts) * 100);
                  const barWidth = Math.round((count / maxIndustryCount) * 100);
                  return (
                    <div key={industry} className="space-y-1">
                      <div className="flex items-center justify-between text-xs">
                        <div className="flex items-center gap-2">
                          <span className="text-ink font-semibold truncate max-w-[160px]">{industry}</span>
                        </div>
                        <div className="flex items-center gap-3 shrink-0">
                          <span className="text-muted font-mono">{count}</span>
                          <span className="text-faint font-mono w-8 text-right">{pct}%</span>
                        </div>
                      </div>
                      <div className="w-full bg-well rounded-full h-2 overflow-hidden border border-line">
                        <div
                          className="bg-accent h-full rounded-full transition-all duration-700"
                          style={{ width: `${Math.max(barWidth, 4)}%` }}
                        />
                      </div>
                    </div>
                  );
                })}
              </div>
            </div>

            {/* Pipeline Stage Distribution */}
            <div className="p-6 rounded-lg panel border-line space-y-5">
              <div className="flex items-center justify-between">
                <h2 className="text-sm font-semibold text-ink flex items-center gap-2">
                  <BarChart3 className="w-4 h-4 text-info" /> Pipeline Stage Distribution
                </h2>
                <Link href="/accounts" className="text-xs text-accent hover:text-accent font-semibold flex items-center gap-1">
                  View All <ArrowUpRight className="w-3 h-3" />
                </Link>
              </div>

              <div className="space-y-4">
                {stageEntries.map(([stage, count]) => {
                  const pct = totalAccounts > 0 ? Math.round((count / totalAccounts) * 100) : 0;
                  const { bar, text: textColor } = STAGE_STYLES[stage] || DEFAULT_STAGE_STYLE;
                  return (
                    <div key={stage} className="space-y-1.5">
                      <div className="flex items-center justify-between text-xs">
                        <span className={`font-semibold uppercase tracking-wider ${textColor}`}>{stage.replace(/_/g, " ")}</span>
                        <span className="font-mono text-muted">{count} <span className="text-faint">({pct}%)</span></span>
                      </div>
                      <div className="w-full bg-well rounded-full h-3.5 overflow-hidden border border-line">
                        <div
                          className={`${bar} h-full rounded-full transition-all duration-700 flex items-center justify-end pr-2`}
                          style={{ width: `${Math.max(pct, 5)}%` }}
                        >
                          {pct >= 12 && (
                            <span className="text-xs font-semibold text-on-accent">{pct}%</span>
                          )}
                        </div>
                      </div>
                    </div>
                  );
                })}
              </div>
            </div>
          </div>

          {/* Pursuit funnel: one measure on one scale, so one colour and no legend */}
          <section aria-labelledby="funnel-title" className="p-6 rounded-lg panel border-line space-y-5">
            <div>
              <h2 id="funnel-title" className="text-sm font-semibold text-ink flex items-center gap-2">
                <Target className="w-4 h-4 text-accent" /> Pursuit funnel
              </h2>
              <p className="text-xs text-muted mt-1">
                How far the workspace has got, from accounts to meetings. An account can have several contacts and messages.
              </p>
            </div>
            <table className="w-full text-xs">
              <thead>
                <tr className="text-muted text-left">
                  <th scope="col" className="font-semibold pb-2 w-px whitespace-nowrap pr-4">Stage</th>
                  <th scope="col" className="pb-2"><span className="sr-only">Size</span></th>
                  <th scope="col" className="font-semibold pb-2 pl-4 w-px whitespace-nowrap text-right">Count</th>
                  <th scope="col" className="font-semibold pb-2 pl-4 w-px whitespace-nowrap text-right">Per 100 accounts</th>
                </tr>
              </thead>
              <tbody>
                {funnel.map((stage) => (
                  <tr key={stage.label}>
                    <th scope="row" className="py-1.5 pr-4 font-semibold text-ink text-left sm:whitespace-nowrap">{stage.label}</th>
                    <td className="py-1.5 w-full">
                      <div className="h-4 border-l border-line-strong">
                        {stage.value > 0 && (
                          <div
                            className="bg-accent h-full rounded-r transition-all duration-700"
                            style={{ width: `${(stage.value / widestStage) * 100}%`, minWidth: 3 }}
                          />
                        )}
                      </div>
                    </td>
                    <td className="py-1.5 pl-4 text-right font-mono text-ink">{stage.value.toLocaleString()}</td>
                    <td className="py-1.5 pl-4 text-right font-mono text-muted">
                      {Math.round((stage.value / totalAccounts) * 100)}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </section>

          {/* Weekly Recommendations */}
          {(data?.weekly_recommendations || []).length > 0 && (
            <div className="p-6 rounded-lg panel border-info/25 space-y-4">
              <h2 className="text-sm font-semibold text-ink flex items-center gap-2">
                <Zap className="w-4 h-4 text-info fill-current" /> Suggested next steps
              </h2>
              <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-3">
                {(data?.weekly_recommendations || []).map((rec: string, i: number) => (
                  <div key={i} className="p-4 rounded-md bg-info/5 border border-info/25 flex items-start gap-3">
                    <div className="w-6 h-6 rounded-full bg-info/10 border border-info/25 flex items-center justify-center shrink-0 mt-0.5">
                      <span className="text-xs font-semibold text-info">{i + 1}</span>
                    </div>
                    <p className="text-xs text-ink-soft font-medium leading-relaxed">{rec}</p>
                  </div>
                ))}
              </div>
            </div>
          )}
        </div>
      )}
    </div>
  );
}
