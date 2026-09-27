"use client";

import { useEffect, useState } from "react";
import { LoadError } from "@/components/Notice";
import { fetchApi } from "@/lib/api";
import { Bot, Cpu, Sparkles, CheckCircle2, Zap, UserCheck, ShieldCheck } from "lucide-react";

/** Status from the runs since the backend started. An agent that has not run yet has no health to report. */
function runStatus(agent: any): { label: string; tone: string } {
  if (!agent.total_invocations) return { label: "Not run yet", tone: "bg-well text-muted border-line" };
  if (agent.status === "HEALTHY") return { label: "Last run succeeded", tone: "bg-ok/10 text-ok border-ok/25" };
  return { label: "Last run failed", tone: "bg-danger/10 text-danger border-danger/25" };
}

export default function AgentRegistryPage() {
  const [agents, setAgents] = useState<any[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    async function loadAgents() {
      try {
        const data = await fetchApi("/agents");
        setAgents(data || []);
      } catch (err: any) {
        setError(err.message);
      } finally {
        setLoading(false);
      }
    }
    loadAgents();
  }, []);

  if (loading) {
    return (
      <div className="flex flex-col items-center justify-center h-80 space-y-4 text-accent font-medium">
        <Sparkles className="w-8 h-8 animate-spin text-accent" />
        <p className="text-sm font-semibold tracking-wide">Loading agents...</p>
      </div>
    );
  }

  if (error) return <LoadError message={error} />;

  return (
    <div className="space-y-8 pb-12">
      {/* Header Banner */}
      <div className="page-head">
        <div>
          <div className="flex items-center gap-3">
            <h1 className="text-2xl md:text-3xl font-semibold text-ink tracking-tight">
              Agents and people
            </h1>
          </div>
          <p className="text-xs md:text-sm text-muted mt-1">
            What each agent does, and what stays with a person.
          </p>
        </div>
      </div>

      {/* Agents Grid */}
      <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-2 gap-6">
        {/* Active AI Agents Column */}
        <div className="space-y-4">
          <h2 className="text-base font-semibold text-ink flex items-center gap-2">
            <Bot className="w-5 h-5 text-accent" /> Agents ({agents.length})
          </h2>
          <div className="space-y-4">
            {agents.map((agent) => (
              <div
                key={agent.id || agent.agent_id}
                className="p-5 rounded-lg panel space-y-3 border-l-4 border-l-accent"
              >
                <div className="flex items-start justify-between">
                  <div className="flex items-center gap-3">
                    <div className="w-9 h-9 rounded-lg bg-accent/10 text-accent flex items-center justify-center border border-accent/25 shrink-0">
                      <Bot className="w-4 h-4" />
                    </div>
                    <div>
                      <h3 className="font-semibold text-sm text-ink">{agent.name}</h3>
                      <span className="text-xs text-muted font-mono">ID: {agent.id || agent.agent_id}</span>
                    </div>
                  </div>

                  <span className={`px-2.5 py-0.5 text-xs font-semibold rounded-md border shrink-0 ${runStatus(agent).tone}`}>
                    {runStatus(agent).label}
                  </span>
                </div>

                <div className="flex flex-wrap gap-1.5">
                  {(agent.capabilities || []).map((cap: string, idx: number) => (
                    <span key={idx} className="px-2 py-0.5 text-xs font-mono font-semibold bg-well text-ink-soft rounded border border-line">
                      {cap.replace(/_/g, " ")}
                    </span>
                  ))}
                </div>

                {agent.total_invocations > 0 && (
                  <p className="text-xs text-muted">
                    {agent.total_invocations} {agent.total_invocations === 1 ? "run" : "runs"} since the backend started,{" "}
                    {agent.failed_invocations} failed.
                  </p>
                )}
              </div>
            ))}
          </div>
        </div>

        {/* Human Task Boundaries Column */}
        <div className="space-y-4">
          <h2 className="text-base font-semibold text-ink flex items-center gap-2">
            <UserCheck className="w-5 h-5 text-human-ink" /> Always done by a person
          </h2>
          <div className="space-y-4">
            <div className="p-5 rounded-lg panel space-y-3 border-l-4 border-l-human">
              <div className="flex items-center gap-3">
                <ShieldCheck className="w-5 h-5 text-human-ink" />
                <h3 className="font-semibold text-sm text-ink">Sending messages</h3>
              </div>
              <p className="text-xs text-ink-soft leading-relaxed">
                Agents write drafts. Nothing counts as sent until a person approves it, and delivery is simulated until an email or LinkedIn account is connected.
              </p>
            </div>

            <div className="p-5 rounded-lg panel space-y-3 border-l-4 border-l-info">
              <div className="flex items-center gap-3">
                <ShieldCheck className="w-5 h-5 text-info" />
                <h3 className="font-semibold text-sm text-ink">Meetings and calls</h3>
              </div>
              <p className="text-xs text-ink-soft leading-relaxed">
                People choose the time, send the invitation and hold the call. An agent can only propose a meeting.
              </p>
            </div>

            <div className="p-5 rounded-lg panel space-y-3 border-l-4 border-l-ok">
              <div className="flex items-center gap-3">
                <ShieldCheck className="w-5 h-5 text-ok" />
                <h3 className="font-semibold text-sm text-ink">Deals and contracts</h3>
              </div>
              <p className="text-xs text-ink-soft leading-relaxed">
                No agent marks a deal as won or closed.
              </p>
            </div>
          </div>
        </div>
      </div>
    </div>
  );
}
