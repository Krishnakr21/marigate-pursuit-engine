"use client";

import { useEffect, useRef, useState } from "react";
import Link from "next/link";
import { Activity, Bot, Play, Radio, Send, ShieldCheck, Sparkles, Square } from "lucide-react";
import { AccountInput } from "@/components/AccountInput";
import { Notice } from "@/components/Notice";
import { fetchApi, streamApi } from "@/lib/api";
import { writtenBy } from "@/lib/format";

interface StreamStep {
  event_id: string;
  step?: number;
  total_steps?: number;
  phase: string;
  agent_name?: string;
  message: string;
  data: Record<string, any>;
  progress?: number;
  timestamp: string;
}

interface TeamEvent {
  event_id?: string;
  event_type: string;
  timestamp?: string;
  data?: { message?: string; source?: string };
}

const labelFor = (key: string) => {
  const words = key.replace(/_/g, " ");
  return words.charAt(0).toUpperCase() + words.slice(1);
};

const isEmpty = (value: unknown) =>
  value === null || value === undefined || value === "" || (Array.isArray(value) && value.length === 0);

/** An agent's result as labelled rows. Ids and links are handled separately. */
function StepData({ data }: { data: Record<string, any> }) {
  const hidden = ["approval_id", "company_id", "correlation_id", "requires_review", "drafted", "status"];
  const rows = Object.entries(data || {}).filter(([key, value]) => !hidden.includes(key) && !isEmpty(value));
  if (!rows.length) return null;
  return (
    <dl className="bg-well rounded-md p-3 border border-line text-xs grid grid-cols-[9rem_1fr] gap-x-4 gap-y-1.5">
      {rows.map(([key, value]) => (
        <div key={key} className="contents">
          <dt className="text-muted">{labelFor(key)}</dt>
          <dd className="text-ink whitespace-pre-wrap break-words">
            {key === "generated_by" ? writtenBy(value) : Array.isArray(value) ? value.map(labelFor).join(", ") : String(value)}
          </dd>
        </div>
      ))}
    </dl>
  );
}

export default function StreamPage() {
  const [companyName, setCompanyName] = useState("");
  const [isStreaming, setIsStreaming] = useState(false);
  const [steps, setSteps] = useState<StreamStep[]>([]);
  const [error, setError] = useState<string | null>(null);
  const [teamEvents, setTeamEvents] = useState<TeamEvent[]>([]);
  const [listening, setListening] = useState(false);
  const [teamMessage, setTeamMessage] = useState("");
  const [teamError, setTeamError] = useState<string | null>(null);
  const run = useRef<AbortController | null>(null);

  useEffect(() => {
    const listener = new AbortController();
    streamApi<TeamEvent>("/stream/events", { signal: listener.signal }, (event) => {
      if (event.event_type === "CONNECTED") setListening(true);
      else setTeamEvents((previous) => [event, ...previous].slice(0, 20));
    })
      .catch(() => {})
      .finally(() => setListening(false));
    return () => {
      listener.abort();
      run.current?.abort();
    };
  }, []);

  const startStream = async (event: React.FormEvent) => {
    event.preventDefault();
    const controller = new AbortController();
    run.current = controller;
    setIsStreaming(true);
    setSteps([]);
    setError(null);
    let finished = false;
    try {
      await streamApi<StreamStep>(
        "/stream/pursuit",
        { method: "POST", body: JSON.stringify({ company_name: companyName }), signal: controller.signal },
        (event) => {
          if (event.phase === "ERROR") {
            finished = true;
            setError(event.message);
            return;
          }
          if (event.phase === "GOVERNANCE") finished = true;
          setSteps((previous) => [...previous, event]);
        }
      );
      if (!finished) setError("The connection closed before the run finished. No score or draft was saved.");
    } catch (err: any) {
      setError(err.name === "AbortError" ? "Stopped. No score or draft was saved." : err.message);
    } finally {
      setIsStreaming(false);
    }
  };

  const sendTeamMessage = async (event: React.FormEvent) => {
    event.preventDefault();
    setTeamError(null);
    try {
      await fetchApi("/stream/broadcast", {
        method: "POST",
        body: JSON.stringify({ event_type: "TEAM_MESSAGE", data: { message: teamMessage.trim() } }),
      });
      setTeamMessage("");
    } catch (err: any) {
      setTeamError(err.message);
    }
  };

  const progress = steps[steps.length - 1]?.progress || 0;

  return (
    <div className="space-y-8 pb-12">
      <div className="page-head">
        <div>
          <h1 className="text-2xl md:text-3xl font-semibold text-ink tracking-tight flex items-center gap-3">
            <Activity className="w-7 h-7 text-accent" />
            Live agent run
          </h1>
          <p className="text-sm text-muted mt-1 max-w-2xl">
            Run a pursuit for any company and watch each agent&apos;s result arrive as it finishes. This is a real run:
            the score and the draft are saved, and the draft goes to Approvals.
          </p>
        </div>
      </div>

      <div className="panel p-6 rounded-lg space-y-4">
        <form onSubmit={startStream} className="flex flex-col md:flex-row gap-4 md:items-start">
          <div className="flex-1">
            <label htmlFor="stream-account" className="block text-sm font-semibold text-ink-soft mb-1.5">Company</label>
            <AccountInput id="stream-account" value={companyName} onChange={setCompanyName} />
          </div>
          {isStreaming ? (
            <button
              key="stop"
              type="button"
              onClick={() => run.current?.abort()}
              className="md:mt-[1.6rem] px-5 py-2.5 bg-danger/10 hover:bg-danger/20 text-danger border border-danger/50 text-sm font-semibold rounded-md flex items-center justify-center gap-2 transition"
            >
              <Square className="w-4 h-4" /> Stop
            </button>
          ) : (
            <button
              key="start"
              type="submit"
              disabled={!companyName.trim()}
              className="md:mt-[1.6rem] px-5 py-2.5 bg-accent hover:bg-accent-strong text-on-accent text-sm font-semibold rounded-md flex items-center justify-center gap-2 transition disabled:opacity-50"
            >
              <Play className="w-4 h-4 fill-current" /> Start run
            </button>
          )}
        </form>
        <div
          role="progressbar"
          aria-label="Run progress"
          aria-valuenow={progress}
          aria-valuemin={0}
          aria-valuemax={100}
          className="w-full h-2 rounded-full bg-well overflow-hidden border border-line-strong"
        >
          <div className="h-full bg-accent transition-all duration-300" style={{ width: `${progress}%` }} />
        </div>
      </div>

      {error && <Notice tone="danger" onDismiss={() => setError(null)}>{error}</Notice>}

      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6 items-start">
        <div className="lg:col-span-2 space-y-3">
          <h2 className="text-base font-semibold text-ink flex items-center gap-2">
            <Bot className="w-4 h-4 text-accent" /> Agent results
            {isStreaming && <span className="text-xs font-semibold text-ok">Running</span>}
          </h2>

          {steps.length === 0 && (
            <div className="panel p-12 rounded-lg text-center">
              <Sparkles className="w-8 h-8 text-faint mx-auto mb-3" />
              <p className="text-sm text-muted">Name a company and start a run to see each step here.</p>
            </div>
          )}

          {steps.map((step) => {
            const isGate = step.phase === "GOVERNANCE";
            return (
              <div key={step.event_id} className={`p-5 rounded-lg space-y-3 ${isGate ? "panel-human" : "panel"}`}>
                <div className="flex items-center justify-between gap-3 text-xs">
                  <span className="font-semibold text-ink text-sm">{step.agent_name}</span>
                  <span className="text-muted">
                    Step {step.step} of {step.total_steps} · {new Date(step.timestamp).toLocaleTimeString()}
                  </span>
                </div>
                <p className="text-sm text-ink-soft leading-relaxed">{step.message}</p>
                <StepData data={step.data} />
                {isGate && (
                  <div className="flex gap-3 text-sm font-semibold">
                    {step.data.approval_id && (
                      <Link href="/approvals" className="px-4 py-2 rounded-md bg-human hover:bg-human-strong text-ink transition">
                        Review the draft
                      </Link>
                    )}
                    <Link
                      href={`/accounts/${step.data.company_id}`}
                      className="px-4 py-2 rounded-md bg-surface border border-line-strong text-ink hover:bg-well transition"
                    >
                      Open the account
                    </Link>
                  </div>
                )}
              </div>
            );
          })}
        </div>

        <div className="space-y-6">
          <div className="panel p-6 rounded-lg space-y-4">
            <h2 className="text-sm font-semibold text-ink flex items-center gap-2">
              <Radio className="w-4 h-4 text-ok" /> Team messages
            </h2>
            <p className="text-xs text-muted leading-relaxed">
              {listening
                ? "Shown to everyone in this workspace who has this page open. Messages are not stored."
                : "Not connected. Reload the page to receive messages."}
            </p>
            <form onSubmit={sendTeamMessage} className="flex gap-2">
              <input
                type="text"
                aria-label="Team message"
                value={teamMessage}
                onChange={(e) => setTeamMessage(e.target.value)}
                className="flex-1 min-w-0 px-3 py-2 rounded-md bg-surface border border-line-strong text-ink text-sm focus:outline-none focus:border-accent"
              />
              <button
                type="submit"
                aria-label="Send message"
                disabled={!teamMessage.trim()}
                className="px-3 py-2 bg-well hover:bg-line text-ink rounded-md border border-line-strong transition disabled:opacity-50"
              >
                <Send className="w-4 h-4" />
              </button>
            </form>
            {teamError && <p role="alert" className="text-xs text-danger">{teamError}</p>}
            {teamEvents.length > 0 && (
              <ul className="space-y-2">
                {teamEvents.map((event, index) => (
                  <li key={event.event_id || index} className="text-sm text-ink border-t border-line pt-2 break-words">
                    {event.data?.message || labelFor(event.event_type.toLowerCase())}
                    {event.timestamp && (
                      <span className="block text-xs text-muted">{new Date(event.timestamp).toLocaleTimeString()}</span>
                    )}
                  </li>
                ))}
              </ul>
            )}
          </div>

          <div className="panel p-6 rounded-lg space-y-3">
            <h2 className="text-sm font-semibold text-ink flex items-center gap-2">
              <ShieldCheck className="w-4 h-4 text-human-ink" /> What a run can and cannot do
            </h2>
            <ul className="text-xs text-muted space-y-2 list-disc pl-4 leading-relaxed">
              <li>Agents work from the records on file. They do not browse the web.</li>
              <li>The last step always stops at a person. A run never sends a message.</li>
              <li>With no named contact on file, the run ends without a draft. Add one on the account page.</li>
            </ul>
          </div>
        </div>
      </div>
    </div>
  );
}
