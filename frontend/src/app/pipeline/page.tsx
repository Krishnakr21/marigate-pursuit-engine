"use client";

import { useEffect, useState } from "react";
import { Notice } from "@/components/Notice";
import { usePursuit } from "@/components/usePursuit";
import { fetchApi } from "@/lib/api";
import {
  Sparkles,
  Target,
  Search,
  Award,
  Send,
  Calendar,
  Trophy,
  RefreshCw,
  Play,
  CheckCircle2,
  FileSpreadsheet,
  Layers,
  FileText,
  ChevronDown,
  ChevronUp,
  Filter
} from "lucide-react";
import Link from "next/link";

const PIPELINE_STAGES = [
  {
    key: "IDENTIFIED",
    label: "Identified",
    color: "text-muted",
    badge: "bg-line text-ink-soft",
    dot: "bg-faint",
    icon: Target,
  },
  {
    key: "RESEARCHED",
    label: "Researched",
    color: "text-info",
    badge: "bg-info/10 text-info",
    dot: "bg-info",
    icon: Search,
  },
  {
    key: "QUALIFIED",
    label: "Qualified",
    color: "text-accent",
    badge: "bg-accent/10 text-accent",
    dot: "bg-accent",
    icon: Award,
  },
  {
    key: "HUMAN_REVIEW",
    label: "Human Review",
    color: "text-human-ink",
    badge: "bg-human/10 text-human-ink",
    dot: "bg-human animate-pulse",
    icon: CheckCircle2,
  },
  {
    key: "CONTACTED",
    label: "Contacted",
    color: "text-plum",
    badge: "bg-plum/10 text-plum",
    dot: "bg-plum",
    icon: Send,
  },
  {
    key: "MEETING_SCHEDULED",
    label: "Meeting Scheduled",
    color: "text-ok",
    badge: "bg-ok/10 text-ok",
    dot: "bg-ok",
    icon: Calendar,
  },
  {
    key: "TRANSCRIPT_ANALYZED",
    label: "Transcript Analyzed",
    color: "text-ok",
    badge: "bg-ok/10 text-ok",
    dot: "bg-ok",
    icon: FileText,
  },
  {
    key: "WON",
    label: "Closed / Won",
    color: "text-human-ink",
    badge: "bg-human/10 text-human-ink",
    dot: "bg-human",
    icon: Trophy,
  },
];

function normalizeStage(stage: string): string {
  const upper = (stage || "").toUpperCase().trim();
  if (upper === "TARGET" || upper === "IDENTIFIED") return "IDENTIFIED";
  if (upper === "RESEARCHING" || upper === "RESEARCHED") return "RESEARCHED";
  if (upper === "QUALIFIED") return "QUALIFIED";
  if (upper === "HUMAN_REVIEW" || upper === "PENDING_APPROVAL") return "HUMAN_REVIEW";
  if (upper === "APPROVED" || upper === "CONTACTED" || upper === "OUTREACH_SENT") return "CONTACTED";
  if (upper === "MEETING_SCHEDULED" || upper === "MEETING_BOOKED") return "MEETING_SCHEDULED";
  if (upper === "TRANSCRIPT_ANALYZED" || upper === "ANALYZED") return "TRANSCRIPT_ANALYZED";
  if (upper === "WON" || upper === "CLOSED") return "WON";
  return "IDENTIFIED";
}

export default function PipelinePage() {
  const [accounts, setAccounts] = useState<any[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [searchQuery, setSearchQuery] = useState("");
  const [expandedStages, setExpandedStages] = useState<Record<string, boolean>>({});

  const loadData = async () => setAccounts(await fetchApi("/accounts"));
  const { running, pursue, outcome } = usePursuit(loadData);

  useEffect(() => {
    loadData()
      .catch((err) => setError(err.message))
      .finally(() => setLoading(false));
  }, []);

  const toggleExpand = (stageKey: string) => {
    setExpandedStages((prev) => ({ ...prev, [stageKey]: !prev[stageKey] }));
  };

  if (loading) {
    return (
      <div className="flex flex-col items-center justify-center h-80 space-y-4 text-accent font-medium">
        <Sparkles className="w-8 h-8 animate-spin text-accent" />
        <p className="text-sm font-semibold tracking-wide">Loading the pipeline...</p>
      </div>
    );
  }

  const filteredAccounts = accounts.filter((acc) => {
    if (!searchQuery) return true;
    const q = searchQuery.toLowerCase();
    return (
      acc.name?.toLowerCase().includes(q) ||
      acc.sector?.toLowerCase().includes(q) ||
      acc.industry?.toLowerCase().includes(q)
    );
  });

  const columnsMap: Record<string, any[]> = {};
  PIPELINE_STAGES.forEach((s) => (columnsMap[s.key] = []));

  filteredAccounts.forEach((acc) => {
    const stageKey = normalizeStage(acc.pipeline_stage);
    if (columnsMap[stageKey]) {
      columnsMap[stageKey].push(acc);
    } else {
      columnsMap["IDENTIFIED"].push(acc);
    }
  });

  return (
    <div className="space-y-6 pb-12">
      {/* Header Banner */}
      <div className="page-head">
        <div className="relative z-10">
          <div className="flex items-center gap-3">
            <h1 className="text-2xl md:text-3xl font-semibold text-ink tracking-tight">
              Pipeline
            </h1>
            <span className="px-2.5 py-1 text-xs font-semibold text-accent bg-accent/10 rounded border border-accent/25">
              {accounts.length} Total Accounts
            </span>
          </div>
          <p className="text-xs md:text-sm text-muted mt-1 max-w-xl">
            Where each imported account stands.
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-3 relative z-10 shrink-0">
          {/* Search bar */}
          <div className="relative">
            <Search className="w-3.5 h-3.5 absolute left-3 top-3 text-muted" />
            <input
              type="text"
              placeholder="Search company or sector..."
              value={searchQuery}
              onChange={(e) => setSearchQuery(e.target.value)}
              className="pl-8 pr-3 py-2 bg-well border border-line-strong rounded-md text-xs text-ink placeholder-faint focus:outline-none focus:border-accent w-48 md:w-60"
            />
          </div>

          <Link
            href="/excel"
            className="px-4 py-2 text-xs font-semibold text-on-accent bg-accent hover:bg-accent-strong rounded-md transition flex items-center gap-2"
          >
            <FileSpreadsheet className="w-4 h-4" /> Import Excel Workbook
          </Link>
        </div>
      </div>

      {error && <Notice tone="danger">{error}</Notice>}
      {outcome}

      {accounts.length === 0 ? (
        <div className="p-12 rounded-lg panel border-accent/25 text-center space-y-4">
          <div className="w-16 h-16 rounded-lg bg-accent/10 border border-accent/25 flex items-center justify-center mx-auto text-accent">
            <Layers className="w-8 h-8" />
          </div>
          <div className="max-w-md mx-auto space-y-1">
            <h2 className="text-lg font-semibold text-ink">No pursuit pipeline cards yet.</h2>
            <p className="text-xs text-muted">Upload your pursuit workbook to populate target companies and pipeline stages automatically.</p>
          </div>
          <Link
            href="/excel"
            className="inline-flex items-center gap-2 px-6 py-3 text-xs font-semibold text-on-accent bg-accent hover:bg-accent-strong rounded-md transition"
          >
            <FileSpreadsheet className="w-4 h-4" /> Upload Workbook →
          </Link>
        </div>
      ) : (
        /* Kanban Board Grid */
        <div className="flex gap-4 items-start overflow-x-auto pb-4">
          {PIPELINE_STAGES.map((col) => {
            const IconComp = col.icon;
            const allCards = columnsMap[col.key] || [];
            const isExpanded = !!expandedStages[col.key];
            const visibleCards = isExpanded ? allCards : allCards.slice(0, 6);
            const remainingCount = allCards.length - visibleCards.length;

            return (
              <div
                key={col.key}
                className={`p-3.5 rounded-lg bg-line/40 border border-line flex flex-col space-y-3 w-60 shrink-0`}
              >
                <div className="flex items-center justify-between border-b border-line pb-2.5">
                  <div className="flex items-center gap-2">
                    <span className={`w-2 h-2 rounded-full ${col.dot}`} />
                    <IconComp className={`w-3.5 h-3.5 ${col.color}`} />
                    <h3 className="text-xs font-semibold text-ink tracking-tight">{col.label}</h3>
                  </div>
                  <span className={`px-2 py-0.5 text-xs font-semibold rounded ${col.badge}`}>
                    {allCards.length}
                  </span>
                </div>

                <div className="space-y-3 min-h-[120px]">
                  {visibleCards.map((acc: any) => (
                    <div
                      key={acc.id}
                      className="p-3.5 rounded-md bg-surface border border-line hover:border-accent/50 transition-all space-y-2 group"
                    >
                      <div className="flex items-start justify-between">
                        <Link href={`/accounts/${acc.id}`} className="font-semibold text-xs text-ink hover:text-accent transition line-clamp-1">
                          {acc.name}
                        </Link>
                        {acc.priority && (
                          <span className="text-xs font-semibold px-1.5 py-0.5 rounded bg-accent/10 text-accent border border-accent/25 shrink-0">
                            {acc.priority}
                          </span>
                        )}
                      </div>

                      <p className="text-xs text-muted line-clamp-2">
                        {acc.why_now_signal || "No why-now signal on file"}
                      </p>

                      <div className="pt-2 border-t border-line flex items-center justify-between text-xs">
                        <span className="text-faint font-semibold truncate max-w-[110px]">{acc.sector || acc.industry || "Sector not on file"}</span>
                        <button
                          onClick={() => pursue({ company_id: acc.id })}
                          disabled={!!running}
                          className="text-accent hover:text-accent font-semibold flex items-center gap-1 disabled:opacity-50 shrink-0"
                        >
                          {running === acc.id ? (
                            <RefreshCw className="w-3 h-3 animate-spin" />
                          ) : (
                            <Play className="w-3 h-3" />
                          )}
                          Score and draft
                        </button>
                      </div>
                    </div>
                  ))}

                  {/* Expand / Collapse Button */}
                  {allCards.length > 6 && (
                    <button
                      onClick={() => toggleExpand(col.key)}
                      className="w-full py-2 px-3 text-xs font-semibold text-accent bg-accent/10 hover:bg-accent/20 rounded-md border border-accent/25 transition flex items-center justify-center gap-1.5 mt-2"
                    >
                      {isExpanded ? (
                        <>
                          Collapse <ChevronUp className="w-3.5 h-3.5" />
                        </>
                      ) : (
                        <>
                          + Show {remainingCount} More <ChevronDown className="w-3.5 h-3.5" />
                        </>
                      )}
                    </button>
                  )}
                </div>
              </div>
            );
          })}
        </div>
      )}
    </div>
  );
}
