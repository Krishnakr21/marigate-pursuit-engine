"use client";

import { useEffect, useState } from "react";
import { Notice } from "@/components/Notice";
import { AccountInput } from "@/components/AccountInput";
import { usePursuit } from "@/components/usePursuit";
import { fetchApi } from "@/lib/api";
import {
  Building2,
  Users,
  Send,
  CheckCircle2,
  Calendar,
  TrendingUp,
  Sparkles,
  ArrowUpRight,
  Play,
  Bot,
  ShieldAlert,
  Zap,
  RefreshCw,
  Layers,
  Check,
  FileSpreadsheet
} from "lucide-react";
import Link from "next/link";

export default function DashboardPage() {
  const [analytics, setAnalytics] = useState<any>(null);
  const [accounts, setAccounts] = useState<any[]>([]);
  const [approvals, setApprovals] = useState<any[]>([]);
  const [agents, setAgents] = useState<any[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [modalOpen, setModalOpen] = useState(false);
  const [customTarget, setCustomTarget] = useState("");
  const [dashboardPage, setDashboardPage] = useState(1);

  const loadData = async () => {
    const [analyticsData, accountData, approvalData, agentData] = await Promise.all([
      fetchApi("/analytics"),
      fetchApi("/accounts"),
      fetchApi("/approvals?status=PENDING"),
      fetchApi("/agents"),
    ]);
    setAnalytics(analyticsData);
    setAccounts(accountData);
    setApprovals(approvalData);
    setAgents(agentData);
  };

  const { running, pursue, outcome } = usePursuit(loadData);

  useEffect(() => {
    loadData()
      .catch((err) => setError(err.message))
      .finally(() => setLoading(false));
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  const handleNewTarget = async (event: React.FormEvent) => {
    event.preventDefault();
    await pursue({ company_name: customTarget.trim() });
    setModalOpen(false);
    setCustomTarget("");
  };

  if (loading) {
    return (
      <div className="flex flex-col items-center justify-center h-96 space-y-4 text-accent font-medium">
        <div className="w-12 h-12 rounded-lg bg-accent/10 border border-accent/25 flex items-center justify-center animate-bounce">
          <Zap className="w-6 h-6 text-accent animate-spin" />
        </div>
        <p className="text-sm font-semibold tracking-wide">
          Loading your workspace...
        </p>
      </div>
    );
  }

  const hasData = accounts.length > 0;

  return (
    <div className="space-y-8 pb-12">
      {/* Header Banner */}
      <div className="page-head">
        <div className="relative z-10">
          <div className="flex items-center gap-3">
            <h1 className="text-2xl md:text-3xl font-semibold text-ink tracking-tight">
              Dashboard
            </h1>
          </div>
          <p className="text-xs md:text-sm text-muted mt-1 max-w-2xl">
            Agents build briefs, score accounts and draft messages from the records you import. People approve every message.
          </p>
        </div>
        <div className="flex items-center gap-3 relative z-10 shrink-0">
          <Link
            href="/excel"
            className="px-4 py-2.5 text-xs font-semibold text-ink bg-well hover:bg-line rounded-md border border-line-strong transition flex items-center gap-2"
          >
            <FileSpreadsheet className="w-4 h-4 text-ok" /> Import Excel Workbook
          </Link>
          {hasData && (
            <button
              onClick={() => setModalOpen(true)}
              className="px-5 py-2.5 text-xs font-semibold text-on-accent bg-accent hover:bg-accent-strong rounded-md transition flex items-center gap-2"
            >
              <Play className="w-3.5 h-3.5 fill-current" />
              Pursue an account
            </button>
          )}
        </div>
      </div>

      {error && <Notice tone="danger">{error}</Notice>}
      {outcome}

      {/* Drafts waiting for a person */}
      {approvals.length > 0 && (
        <div className="p-5 rounded-lg panel-human flex flex-col md:flex-row md:items-center justify-between gap-4 text-human-ink relative overflow-hidden">
          <div className="flex items-center gap-3.5">
            <div className="p-2.5 rounded-md bg-human/10 text-human-ink shrink-0">
              <ShieldAlert className="w-5 h-5" />
            </div>
            <div>
              <p className="text-sm font-semibold text-human-ink">{approvals.length} {approvals.length === 1 ? "draft is" : "drafts are"} waiting for approval</p>
              <p className="text-xs text-human-ink mt-0.5">Nothing is sent until a person approves it.</p>
            </div>
          </div>
          <Link
            href="/approvals"
            className="px-4 py-2 text-xs font-semibold text-ink bg-human hover:bg-human-strong rounded-md transition text-center shrink-0"
          >
            Review drafts
          </Link>
        </div>
      )}

      {/* Dynamic Metric Cards Grid */}
      <div className="grid grid-cols-1 md:grid-cols-3 lg:grid-cols-6 gap-4">
        <div className="p-4 rounded-lg panel panel-hover">
          <div className="flex items-center justify-between text-muted mb-2">
            <span className="text-xs font-semibold">Target Accounts</span>
            <Building2 className="w-4 h-4 text-accent" />
          </div>
          <p className="text-2xl font-semibold text-ink">{accounts.length}</p>
          <span className="text-xs text-muted mt-1 inline-block">Imported Companies</span>
        </div>

        <div className="p-4 rounded-lg panel panel-hover">
          <div className="flex items-center justify-between text-muted mb-2">
            <span className="text-xs font-semibold">Qualified Leads</span>
            <Users className="w-4 h-4 text-info" />
          </div>
          <p className="text-2xl font-semibold text-ink">{analytics?.qualified_leads || 0}</p>
          <span className="text-xs text-info font-semibold mt-1 inline-block">At the qualified stage</span>
        </div>

        <div className="p-4 rounded-lg panel panel-hover">
          <div className="flex items-center justify-between text-muted mb-2">
            <span className="text-xs font-semibold">High fit</span>
            <Sparkles className="w-4 h-4 text-human-ink" />
          </div>
          <p className="text-2xl font-semibold text-human-ink">{analytics?.high_value_leads || 0}</p>
          <span className="text-xs text-human-ink font-semibold mt-1 inline-block">Accounts scored high</span>
        </div>

        <div className="p-4 rounded-lg panel panel-hover">
          <div className="flex items-center justify-between text-muted mb-2">
            <span className="text-xs font-semibold">Messages approved</span>
            <Send className="w-4 h-4 text-ok" />
          </div>
          <p className="text-2xl font-semibold text-ink">{analytics?.outreach_sent || 0}</p>
          <span className="text-xs text-ok font-semibold mt-1 inline-block">Approved by a person</span>
        </div>

        <div className="p-4 rounded-lg panel panel-hover">
          <div className="flex items-center justify-between text-muted mb-2">
            <span className="text-xs font-semibold">Waiting for approval</span>
            <CheckCircle2 className="w-4 h-4 text-human-ink" />
          </div>
          <p className="text-2xl font-semibold text-human-ink">{approvals.length}</p>
          <span className="text-xs text-human-ink font-semibold mt-1 inline-block">Drafts to review</span>
        </div>

        <div className="p-4 rounded-lg panel panel-hover">
          <div className="flex items-center justify-between text-muted mb-2">
            <span className="text-xs font-semibold">Meetings</span>
            <Calendar className="w-4 h-4 text-accent" />
          </div>
          <p className="text-2xl font-semibold text-ink">{analytics?.meetings_booked || 0}</p>
          <span className="text-xs text-accent font-semibold mt-1 inline-block">Scheduled or held</span>
        </div>
      </div>

      {/* Empty State Banner if 0 data uploaded */}
      {!hasData ? (
        <div className="p-12 rounded-lg panel border-accent/25 text-center space-y-5 my-8 relative overflow-hidden">
          <div className="w-16 h-16 rounded-lg bg-accent/10 border border-accent/25 flex items-center justify-center mx-auto text-accent">
            <Layers className="w-8 h-8" />
          </div>
          <div className="max-w-md mx-auto space-y-2">
            <h2 className="text-xl font-semibold text-ink">Upload your pursuit workbook to get started.</h2>
            <p className="text-xs text-muted leading-relaxed">
              No pursuit data uploaded yet. Import your XLSX business workbook to populate target accounts, projects, decision makers, and pipeline stages dynamically.
            </p>
          </div>
          <Link
            href="/excel"
            className="inline-flex items-center gap-2 px-6 py-3 text-xs font-semibold text-on-accent bg-accent hover:bg-accent-strong rounded-md transition"
          >
            <FileSpreadsheet className="w-4 h-4" /> Upload Pursuit Workbook →
          </Link>
        </div>
      ) : (
        /* Main Grid split when data exists */
        <div className="grid grid-cols-1 lg:grid-cols-3 gap-8">
          {/* Active AI Agents Box & Strategic Recs */}
          <div className="space-y-6">
            <div className="p-6 rounded-lg panel border-line space-y-4">
              <div className="flex items-center justify-between border-b border-line pb-3">
                <h2 className="text-sm font-semibold text-ink flex items-center gap-2">
                  <Bot className="w-4 h-4 text-info" /> Agents ({agents.length})
                </h2>
                <Link href="/agents" className="text-xs text-info hover:underline font-semibold">
                  Registry →
                </Link>
              </div>
              <div className="space-y-2 text-xs">
                {agents.map((ag: any) => (
                  <div key={ag.id || ag.agent_id} className="p-3 rounded-md bg-well border border-line flex items-center justify-between">
                    <div>
                      <p className="text-xs font-semibold text-ink">{ag.name}</p>
                      <p className="text-xs text-muted mt-0.5">{(ag.capabilities || []).slice(0, 2).join(", ").replace(/_/g, " ")}</p>
                    </div>
                  </div>
                ))}
              </div>
            </div>
          </div>

          {/* Target Accounts Table */}
          <div className="lg:col-span-2 p-6 rounded-lg panel space-y-4">
            <div className="flex items-center justify-between border-b border-line pb-3">
              <div>
                <h2 className="text-base font-semibold text-ink">Active Target Accounts</h2>
                <p className="text-xs text-muted">Your imported accounts and why now is a good time to contact them.</p>
              </div>
              <Link href="/accounts" className="text-xs text-accent hover:text-accent flex items-center gap-1 font-semibold">
                View All ({accounts.length}) <ArrowUpRight className="w-3.5 h-3.5" />
              </Link>
            </div>

            <div className="overflow-x-auto">
              <table className="w-full text-left text-xs text-ink-soft">
                <thead className="bg-well text-muted font-semibold border-b border-line">
                  <tr>
                    <th className="py-3 px-3">Company</th>
                    <th className="py-3 px-3">Sector</th>
                    <th className="py-3 px-3">Stage</th>
                    <th className="py-3 px-3">Why-Now Signal</th>
                    <th className="py-3 px-3 text-right">Action</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-line">
                  {accounts.slice((dashboardPage - 1) * 6, dashboardPage * 6).map((acc: any) => (
                    <tr key={acc.id} className="hover:bg-well transition">
                      <td className="py-3.5 px-3 font-semibold text-ink">
                        <Link href={`/accounts/${acc.id}`} className="hover:text-accent transition">
                          {acc.name}
                        </Link>
                      </td>
                      <td className="py-3.5 px-3 text-muted max-w-[120px] truncate">{acc.sector || acc.industry || "Not on file"}</td>
                      <td className="py-3.5 px-3">
                        <span className="px-2.5 py-1 rounded-md text-xs font-semibold bg-accent/10 text-accent border border-accent/25">
                          {acc.pipeline_stage || "IDENTIFIED"}
                        </span>
                      </td>
                      <td className="py-3.5 px-3 text-muted max-w-[180px] truncate">
                        {acc.why_now_signal || "Not on file"}
                      </td>
                      <td className="py-3.5 px-3 text-right">
                        <button
                          onClick={() => pursue({ company_id: acc.id })}
                          disabled={!!running}
                          className="px-3 py-1.5 text-xs font-semibold whitespace-nowrap text-accent bg-accent/10 hover:bg-accent/20 rounded-lg border border-accent/25 transition flex items-center gap-1.5 ml-auto disabled:opacity-50"
                        >
                          {running === acc.id ? (
                            <RefreshCw className="w-3 h-3 animate-spin" />
                          ) : (
                            <Play className="w-3 h-3 fill-current" />
                          )}
                          Score and draft
                        </button>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>

            {/* Dashboard Accounts Table Pagination */}
            {accounts.length > 6 && (
              <div className="flex items-center justify-between pt-2 text-xs border-t border-line">
                <span className="text-muted text-xs">
                  Showing Page <strong className="text-ink">{dashboardPage}</strong> of{" "}
                  <strong className="text-ink">{Math.ceil(accounts.length / 6)}</strong>
                </span>

                <div className="flex items-center gap-2">
                  <button
                    onClick={() => setDashboardPage((p) => Math.max(1, p - 1))}
                    disabled={dashboardPage === 1}
                    className="px-3 py-1 text-xs font-semibold text-ink-soft bg-well border border-line rounded-lg disabled:opacity-40 hover:bg-well"
                  >
                    ← Previous
                  </button>
                  <button
                    onClick={() => setDashboardPage((p) => Math.min(Math.ceil(accounts.length / 6), p + 1))}
                    disabled={dashboardPage === Math.ceil(accounts.length / 6)}
                    className="px-3 py-1 text-xs font-semibold text-ink-soft bg-well border border-line rounded-lg disabled:opacity-40 hover:bg-well"
                  >
                    Next →
                  </button>
                </div>
              </div>
            )}
          </div>
        </div>
      )}

      {modalOpen && (
        <div className="fixed inset-0 z-50 !mt-0 bg-ink/50 flex items-center justify-center p-4">
          <form
            role="dialog"
            aria-modal="true"
            aria-labelledby="pursue-dialog-title"
            onSubmit={handleNewTarget}
            className="w-full max-w-lg panel p-6 rounded-lg space-y-4"
          >
            <div>
              <h2 id="pursue-dialog-title" className="text-lg font-semibold text-ink">Pursue an account</h2>
              <p className="text-sm text-muted mt-1">
                Builds the brief, scores the fit and drafts a message for approval. A new company needs a contact before a
                message can be drafted. You can add one on its account page.
              </p>
            </div>
            <div>
              <label htmlFor="pursue-company" className="block text-xs font-semibold text-ink-soft mb-1">Company name</label>
              <AccountInput id="pursue-company" value={customTarget} onChange={setCustomTarget} autoFocus />
            </div>
            <div className="flex justify-end gap-3 pt-2">
              <button type="button" onClick={() => setModalOpen(false)} className="px-4 py-2 text-sm font-semibold text-muted hover:text-ink">
                Cancel
              </button>
              <button
                type="submit"
                disabled={!!running || !customTarget.trim()}
                className="px-5 py-2.5 text-sm font-semibold text-on-accent bg-accent hover:bg-accent-strong rounded-md transition disabled:opacity-50"
              >
                {running ? "Working..." : "Score and draft"}
              </button>
            </div>
          </form>
        </div>
      )}
    </div>
  );
}
