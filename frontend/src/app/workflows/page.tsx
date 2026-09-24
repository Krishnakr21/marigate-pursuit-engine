"use client";

import { useCallback, useEffect, useState } from "react";
import Link from "next/link";
import { CheckCircle2, ChevronRight, Clock, Layers, Pause, Play, Plus, ShieldAlert } from "lucide-react";
import { AccountInput } from "@/components/AccountInput";
import { Notice } from "@/components/Notice";
import { fetchApi } from "@/lib/api";
import { shortDateTime } from "@/lib/format";

type CadenceStatus = "ACTIVE" | "WAITING_APPROVAL" | "PAUSED" | "COMPLETED";

interface CadenceItem {
  id: string;
  title: string;
  company_id: string;
  status: CadenceStatus;
  current_step_index: number;
  total_steps: number;
  next_run_at: string | null;
}

interface CadenceDetails extends CadenceItem {
  steps_config: Array<{
    name: string;
    channel: string;
    description: string;
    requires_hitl: boolean;
  }>;
  execution_history: Array<{
    step_name: string;
    executed_at: string;
    status: "SUCCESS" | "MANUAL" | "WAITING_APPROVAL" | "APPROVED" | "REJECTED" | "EXPIRED";
    note?: string;
    channel_note?: string;
  }>;
}

const cadenceStatus: Record<CadenceStatus, { label: string; style: string }> = {
  ACTIVE: { label: "Active", style: "bg-ok/10 text-ok border-ok/25" },
  WAITING_APPROVAL: { label: "Waiting for approval", style: "bg-human/10 text-human-ink border-human/50" },
  PAUSED: { label: "Paused", style: "bg-line text-ink-soft border-line-strong" },
  COMPLETED: { label: "Completed", style: "bg-accent/10 text-accent border-accent/25" },
};

const historyStatus: Record<string, { label: string; style: string }> = {
  SUCCESS: { label: "Done", style: "text-ok" },
  APPROVED: { label: "Approved", style: "text-ok" },
  MANUAL: { label: "Manual", style: "text-ink-soft" },
  WAITING_APPROVAL: { label: "Waiting for approval", style: "text-human-ink" },
  REJECTED: { label: "Rejected", style: "text-danger" },
  EXPIRED: { label: "Expired", style: "text-danger" },
};

function StatusBadge({ status }: { status: CadenceStatus }) {
  const { label, style } = cadenceStatus[status];
  return <span className={`px-2 py-0.5 text-xs font-semibold rounded border whitespace-nowrap ${style}`}>{label}</span>;
}

export default function WorkflowsPage() {
  const [cadences, setCadences] = useState<CadenceItem[]>([]);
  const [selected, setSelected] = useState<CadenceDetails | null>(null);
  const [loading, setLoading] = useState(true);
  const [creating, setCreating] = useState(false);
  const [newCompany, setNewCompany] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const refresh = useCallback(async (selectId?: string) => {
    const items: CadenceItem[] = await fetchApi("/workflows/cadence");
    setCadences(items);
    const id = selectId || items[0]?.id;
    setSelected(id ? await fetchApi(`/workflows/cadence/${id}`) : null);
  }, []);

  useEffect(() => {
    refresh()
      .catch((err) => setError(err.message))
      .finally(() => setLoading(false));
  }, [refresh]);

  const attempt = async (work: () => Promise<void>) => {
    setBusy(true);
    setError(null);
    try {
      await work();
    } catch (err: any) {
      setError(err.message);
    } finally {
      setBusy(false);
    }
  };

  const act = (action: "step" | "pause" | "resume") =>
    attempt(async () => {
      await fetchApi(`/workflows/cadence/${selected!.id}/${action}`, { method: "POST" });
      await refresh(selected!.id);
    });

  const create = () =>
    attempt(async () => {
      const created = await fetchApi("/workflows/cadence", {
        method: "POST",
        body: JSON.stringify({ company_name: newCompany }),
      });
      setCreating(false);
      setNewCompany("");
      await refresh(created.id);
    });

  return (
    <div className="space-y-8 pb-12">
      <div className="page-head">
        <div>
          <h1 className="text-2xl md:text-3xl font-semibold text-ink tracking-tight flex items-center gap-3">
            <Layers className="w-7 h-7 text-accent" />
            Cadences
          </h1>
          <p className="text-sm text-muted mt-1 max-w-2xl">
            A planned series of touches for one account. You start each step. A step that contacts a customer stops here
            until someone approves its draft.
          </p>
        </div>
        <button
          onClick={() => setCreating(!creating)}
          className="px-4 py-2.5 bg-accent hover:bg-accent-strong text-on-accent text-sm font-semibold rounded-md flex items-center gap-2 transition shrink-0"
        >
          <Plus className="w-4 h-4" /> New cadence
        </button>
      </div>

      {error && <Notice tone="danger" onDismiss={() => setError(null)}>{error}</Notice>}

      {creating && (
        <form
          onSubmit={(event) => {
            event.preventDefault();
            create();
          }}
          className="panel p-6 rounded-lg"
        >
          <label htmlFor="cadence-account" className="block text-sm font-semibold text-ink-soft mb-1.5">Company</label>
          <div className="flex flex-col md:flex-row md:items-start gap-3">
            <div className="flex-1">
              <AccountInput id="cadence-account" value={newCompany} onChange={setNewCompany} autoFocus />
            </div>
            <button
              type="submit"
              disabled={!newCompany.trim() || busy}
              className="px-5 py-2.5 bg-accent hover:bg-accent-strong text-on-accent text-sm font-semibold rounded-md transition disabled:opacity-50"
            >
              Create 10-day cadence
            </button>
            <button
              type="button"
              onClick={() => setCreating(false)}
              className="px-4 py-2.5 bg-well hover:bg-line text-ink-soft text-sm font-semibold rounded-md transition"
            >
              Cancel
            </button>
          </div>
        </form>
      )}

      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6 items-start">
        <div className="space-y-3">
          <h2 className="text-base font-semibold text-ink">All cadences ({cadences.length})</h2>
          {cadences.length === 0 && (
            <div className="panel p-8 rounded-lg text-center text-muted text-sm">
              {loading ? "Loading..." : "No cadences yet. Create one for an account to start."}
            </div>
          )}
          {cadences.map((cadence) => (
            <button
              key={cadence.id}
              onClick={() => attempt(async () => setSelected(await fetchApi(`/workflows/cadence/${cadence.id}`)))}
              aria-current={selected?.id === cadence.id}
              className={`w-full text-left p-4 rounded-md border transition ${
                selected?.id === cadence.id
                  ? "border-accent/50 bg-accent/5"
                  : "bg-surface border-line hover:border-line-strong"
              }`}
            >
              <span className="block text-sm font-semibold text-ink mb-2">{cadence.title}</span>
              <span className="flex items-center justify-between gap-2 text-xs text-muted">
                <StatusBadge status={cadence.status} />
                <span className="flex items-center gap-1">
                  {cadence.current_step_index} of {cadence.total_steps} done
                  <ChevronRight className="w-4 h-4 text-faint" />
                </span>
              </span>
            </button>
          ))}
        </div>

        <div className="lg:col-span-2">
          {!selected ? (
            <div className="panel p-12 rounded-lg text-center text-muted text-sm">
              Choose a cadence to see its steps and history.
            </div>
          ) : (
            <div className="panel p-6 rounded-lg space-y-6">
              <div className="flex flex-col md:flex-row md:items-center justify-between gap-4 pb-4 border-b border-line">
                <div className="space-y-1.5">
                  <h2 className="text-lg font-semibold text-ink">{selected.title}</h2>
                  <div className="flex items-center gap-3 text-xs text-muted">
                    <StatusBadge status={selected.status} />
                    <Link href={`/accounts/${selected.company_id}`} className="text-accent font-semibold hover:underline">
                      Open the account
                    </Link>
                  </div>
                </div>

                <div className="flex gap-2 shrink-0">
                  {selected.status === "ACTIVE" && (
                    <button
                      onClick={() => act("step")}
                      disabled={busy}
                      className="px-4 py-2 bg-accent hover:bg-accent-strong disabled:opacity-50 text-on-accent text-sm font-semibold rounded-md flex items-center gap-1.5 transition"
                    >
                      <Play className="w-3.5 h-3.5 fill-current" /> {busy ? "Running..." : "Run this step"}
                    </button>
                  )}
                  {selected.status === "WAITING_APPROVAL" && (
                    <Link
                      href="/approvals"
                      className="px-4 py-2 bg-human hover:bg-human-strong text-ink text-sm font-semibold rounded-md flex items-center gap-1.5 transition"
                    >
                      <ShieldAlert className="w-4 h-4" /> Review the draft
                    </Link>
                  )}
                  {selected.status === "PAUSED" && (
                    <button
                      onClick={() => act("resume")}
                      disabled={busy}
                      className="px-4 py-2 bg-accent hover:bg-accent-strong disabled:opacity-50 text-on-accent text-sm font-semibold rounded-md flex items-center gap-1.5 transition"
                    >
                      <Play className="w-3.5 h-3.5" /> Resume
                    </button>
                  )}
                  {(selected.status === "ACTIVE" || selected.status === "WAITING_APPROVAL") && (
                    <button
                      onClick={() => act("pause")}
                      disabled={busy}
                      className="px-3 py-2 bg-well hover:bg-line disabled:opacity-50 text-ink-soft text-sm font-semibold rounded-md border border-line-strong flex items-center gap-1.5 transition"
                    >
                      <Pause className="w-3.5 h-3.5" /> Pause
                    </button>
                  )}
                </div>
              </div>

              <ol className="space-y-3">
                {selected.steps_config.map((step, index) => {
                  const done = index < selected.current_step_index;
                  const current = index === selected.current_step_index;
                  const waiting = current && selected.status === "WAITING_APPROVAL";
                  return (
                    <li
                      key={index}
                      aria-current={current ? "step" : undefined}
                      className={`p-4 rounded-md border flex gap-3 ${
                        waiting
                          ? "border-human bg-human/10"
                          : done
                          ? "border-ok/25 bg-ok/5"
                          : current
                          ? "border-accent/50 bg-accent/5"
                          : "border-line bg-well"
                      }`}
                    >
                      {done ? (
                        <CheckCircle2 className="w-5 h-5 text-ok shrink-0" />
                      ) : waiting ? (
                        <ShieldAlert className="w-5 h-5 text-human-ink shrink-0" />
                      ) : current ? (
                        <Clock className="w-5 h-5 text-accent shrink-0" />
                      ) : (
                        <span className="w-5 h-5 rounded-full border border-line-strong flex items-center justify-center text-xs text-faint shrink-0">
                          {index + 1}
                        </span>
                      )}
                      <div className="flex-1 min-w-0">
                        <div className="flex items-center justify-between gap-3">
                          <span className="font-semibold text-sm text-ink">{step.name}</span>
                          <span className="text-xs text-muted">{step.channel}</span>
                        </div>
                        <p className="text-xs text-muted mt-1">{step.description}</p>
                      </div>
                    </li>
                  );
                })}
              </ol>

              {selected.execution_history.length > 0 && (
                <div className="pt-4 border-t border-line">
                  <h3 className="text-sm font-semibold text-ink mb-3">History</h3>
                  <ul className="divide-y divide-line">
                    {selected.execution_history.map((entry, index) => {
                      const { label, style } = historyStatus[entry.status] || { label: entry.status, style: "text-ink-soft" };
                      return (
                        <li key={index} className="py-3 text-sm flex items-start justify-between gap-4">
                          <div>
                            <p className="font-semibold text-ink">{entry.step_name}</p>
                            <p className="text-muted text-xs mt-0.5">
                              {entry.note} {entry.channel_note}
                            </p>
                          </div>
                          <div className="text-right shrink-0 text-xs">
                            <p className={`font-semibold ${style}`}>{label}</p>
                            <p className="text-muted mt-0.5">{shortDateTime(entry.executed_at)}</p>
                          </div>
                        </li>
                      );
                    })}
                  </ul>
                </div>
              )}
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
