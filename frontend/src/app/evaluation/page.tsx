"use client";

import { useState } from "react";
import { Award, Play, RefreshCw } from "lucide-react";
import { Notice } from "@/components/Notice";
import { fetchApi } from "@/lib/api";
import { shortDateTime } from "@/lib/format";

interface EvalResult {
  timestamp: string;
  cases_run: number;
  drafts_checked: number;
  ai_mode: "live" | "offline";
  lead_quality_score: number;
  research_factuality_score: number | null;
  hallucination_rate: number | null;
  outreach_quality_score: number | null;
  approval_rate: number | null;
  approvals_decided: number;
  meeting_conversion: number | null;
  agent_latency_ms: number;
  overall_system_rating: "CHECKS_PASSED" | "NEEDS_REFINEMENT";
  findings: string[];
}

function Metric({ label, value, detail }: { label: string; value: number | null; detail: string }) {
  return (
    <div className="p-5 rounded-lg panel space-y-1.5">
      <h3 className="text-sm font-semibold text-ink-soft">{label}</h3>
      {value === null ? (
        <p className="text-lg text-muted py-1.5">Not measured yet</p>
      ) : (
        <p className="text-4xl font-semibold text-ink">{value}%</p>
      )}
      <p className="text-xs text-muted leading-relaxed">{detail}</p>
    </div>
  );
}

export default function EvaluationPage() {
  const [result, setResult] = useState<EvalResult | null>(null);
  const [running, setRunning] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const run = async () => {
    setRunning(true);
    setError(null);
    try {
      setResult(await fetchApi("/eval/run", { method: "POST" }));
    } catch (err: any) {
      setError(err.message);
    } finally {
      setRunning(false);
    }
  };

  return (
    <div className="space-y-8 pb-12">
      <div className="page-head">
        <div>
          <h1 className="text-2xl md:text-3xl font-semibold text-ink tracking-tight">Evaluation</h1>
          <p className="text-sm text-muted mt-1 max-w-2xl">
            Runs the research, scoring and drafting agents on built-in sample accounts with known answers, and compares
            what they produce with the facts they were given. Your own accounts are not used or changed.
          </p>
        </div>
        <button
          onClick={run}
          disabled={running}
          className="px-5 py-2.5 text-sm font-semibold text-on-accent bg-accent hover:bg-accent-strong rounded-md transition flex items-center gap-2 disabled:opacity-50 shrink-0"
        >
          {running ? <RefreshCw className="w-4 h-4 animate-spin" /> : <Play className="w-4 h-4 fill-current" />}
          {running ? "Running..." : "Run evaluation"}
        </button>
      </div>

      {error && <Notice tone="danger" onDismiss={() => setError(null)}>{error}</Notice>}

      {!result && !error && (
        <div className="p-16 rounded-lg panel text-center space-y-3">
          <Award className="w-10 h-10 mx-auto text-accent" />
          <p className="text-lg font-semibold text-ink">No results yet</p>
          <p className="text-sm text-muted">Run the evaluation to measure the agents as they are set up now.</p>
        </div>
      )}

      {result && (
        <div className="space-y-6">
          <div className={`p-6 rounded-lg ${result.overall_system_rating === "CHECKS_PASSED" ? "panel-ok" : "panel-human"}`}>
            <h2 className="text-lg font-semibold text-ink">
              {result.overall_system_rating === "CHECKS_PASSED" ? "All checks passed" : "Some checks failed"}
            </h2>
            <p className="text-sm text-ink-soft mt-1">
              {result.cases_run} sample accounts and {result.drafts_checked} drafts checked, {shortDateTime(result.timestamp)}.{" "}
              {result.ai_mode === "offline"
                ? "No AI model was connected, so this measures the built-in templates, not a model."
                : "Text was written by the connected AI model."}
            </p>
          </div>

          <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-4">
            <Metric label="Correct fit rating" value={result.lead_quality_score} detail="Sample accounts rated high, medium or low as expected." />
            <Metric label="Facts matching the record" value={result.research_factuality_score} detail="Fields and projects in the brief that match the account data." />
            <Metric label="Texts with unsupported claims" value={result.hallucination_rate} detail="Lower is better. Counts figures and claims not found in the account data." />
            <Metric label="Draft checks passed" value={result.outreach_quality_score} detail="Right name and company, asks a question, short enough, held for approval." />
          </div>

          <div>
            <h2 className="text-base font-semibold text-ink mb-3">From your workspace</h2>
            <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
              <Metric label="Drafts approved" value={result.approval_rate} detail={`Based on ${result.approvals_decided} reviewed drafts.`} />
              <Metric label="Meetings per approved message" value={result.meeting_conversion} detail="Meetings booked or held, compared with approved messages." />
              <div className="p-5 rounded-lg panel space-y-1.5">
                <h3 className="text-sm font-semibold text-ink-soft">Average time per agent</h3>
                <p className="text-4xl font-semibold text-ink">
                  {result.agent_latency_ms} <span className="text-lg text-muted">ms</span>
                </p>
                <p className="text-xs text-muted">Measured during this run.</p>
              </div>
            </div>
          </div>

          {result.findings.length > 0 && (
            <div className="p-6 rounded-lg panel space-y-3">
              <h2 className="text-base font-semibold text-ink">What failed</h2>
              <ul className="list-disc pl-5 space-y-1 text-sm text-ink-soft">
                {result.findings.map((finding) => (
                  <li key={finding}>{finding}</li>
                ))}
              </ul>
            </div>
          )}
        </div>
      )}
    </div>
  );
}
