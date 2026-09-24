"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import { useParams } from "next/navigation";
import { ArrowLeft, ExternalLink, Play, Sparkles } from "lucide-react";
import { AccountContacts } from "@/components/AccountContacts";
import { Notice, PursuitNotice, type Pursuit } from "@/components/Notice";
import { fetchApi } from "@/lib/api";
import { isHttpUrl, writtenBy } from "@/lib/format";

const NOT_ON_FILE = "Not on file";

function Fact({ label, value }: { label: string; value?: string | null }) {
  return (
    <div>
      <dt className="text-xs text-muted">{label}</dt>
      <dd className={value ? "text-sm text-ink" : "text-sm text-faint"}>{value || NOT_ON_FILE}</dd>
    </div>
  );
}

export default function AccountDetailPage() {
  const accountId = useParams()?.id as string;
  const [account, setAccount] = useState<any>(null);
  const [brief, setBrief] = useState<any>(null);
  const [pursuit, setPursuit] = useState<Pursuit | null>(null);
  const [loading, setLoading] = useState(true);
  const [busy, setBusy] = useState<"research" | "pursue" | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    fetchApi(`/accounts/${accountId}`)
      .then(setAccount)
      .catch((err) => setError(err.message))
      .finally(() => setLoading(false));
  }, [accountId]);

  const attempt = async (name: "research" | "pursue", work: () => Promise<void>) => {
    setBusy(name);
    setError(null);
    try {
      await work();
      setAccount(await fetchApi(`/accounts/${accountId}`));
    } catch (err: any) {
      setError(err.message);
    } finally {
      setBusy(null);
    }
  };

  const research = () =>
    attempt("research", async () => setBrief(await fetchApi(`/accounts/${accountId}/research`, { method: "POST" })));

  const pursue = () =>
    attempt("pursue", async () => {
      const result = await fetchApi("/accounts/pursue", {
        method: "POST",
        body: JSON.stringify({ company_id: accountId }),
      });
      setPursuit(result);
      setBrief(result.research);
    });

  if (loading) return <p className="text-sm text-muted">Loading account...</p>;
  if (!account) return <Notice tone="danger">{error || "Account not found."}</Notice>;

  const subtitle = [account.domain, account.sector || account.industry].filter(Boolean).join(" | ");

  return (
    <div className="space-y-8 pb-12">
      <div className="page-head">
        <div className="flex items-center gap-3">
          <Link
            href="/accounts"
            aria-label="Back to accounts"
            className="p-2 rounded-md bg-surface border border-line text-muted hover:text-ink transition"
          >
            <ArrowLeft className="w-4 h-4" />
          </Link>
          <div>
            <h1 className="text-2xl md:text-3xl font-semibold text-ink tracking-tight">{account.name}</h1>
            {subtitle && <p className="text-sm text-muted">{subtitle}</p>}
          </div>
        </div>
        <div className="flex gap-3 shrink-0">
          <button
            onClick={research}
            disabled={!!busy}
            className="px-4 py-2.5 text-sm font-semibold text-ink bg-surface hover:bg-well border border-line-strong rounded-md flex items-center gap-2 transition disabled:opacity-50"
          >
            <Sparkles className="w-4 h-4" /> {busy === "research" ? "Updating..." : "Update the brief"}
          </button>
          <button
            onClick={pursue}
            disabled={!!busy}
            className="px-4 py-2.5 text-sm font-semibold text-on-accent bg-accent hover:bg-accent-strong rounded-md flex items-center gap-2 transition disabled:opacity-50"
          >
            <Play className="w-4 h-4 fill-current" /> {busy === "pursue" ? "Working..." : "Score and draft a message"}
          </button>
        </div>
      </div>

      {error && <Notice tone="danger" onDismiss={() => setError(null)}>{error}</Notice>}
      {pursuit && <PursuitNotice pursuit={pursuit} onDismiss={() => setPursuit(null)} />}

      <div className="grid grid-cols-1 md:grid-cols-3 gap-6 items-start">
        <div className="md:col-span-2 p-6 rounded-lg panel space-y-4">
          <h2 className="text-lg font-semibold text-ink">Account brief</h2>
          {account.research_summary ? (
            <p className="text-sm text-ink-soft leading-relaxed whitespace-pre-line">{account.research_summary}</p>
          ) : (
            <p className="text-sm text-muted">No brief yet. Update the brief to build one from the records on file.</p>
          )}
          {brief && (
            <p className="text-xs text-muted">
              {writtenBy(brief.generated_by)}. Only the records on file were used; nothing was looked up on the web.
            </p>
          )}
          {brief?.warnings?.map((warning: string) => (
            <Notice key={warning} tone="human">{warning}</Notice>
          ))}
          {brief?.missing_fields?.length > 0 && (
            <p className="text-sm text-ink-soft">
              <span className="font-semibold">Still missing:</span>{" "}
              {brief.missing_fields.map((name: string) => name.replace(/_/g, " ")).join(", ")}
            </p>
          )}
          <div className="p-4 rounded-md bg-accent/10 border border-accent/25">
            <h3 className="text-xs font-semibold text-accent mb-1">Why now</h3>
            <p className={account.why_now_signal ? "text-sm text-ink" : "text-sm text-muted"}>
              {account.why_now_signal || NOT_ON_FILE}
            </p>
          </div>
        </div>

        <div className="p-6 rounded-lg panel">
          <h2 className="text-lg font-semibold text-ink mb-4">On file</h2>
          <dl className="space-y-3">
            <Fact label="Pipeline stage" value={account.pipeline_stage?.replace(/_/g, " ").toLowerCase()} />
            <Fact label="Priority" value={account.priority} />
            <Fact label="Location" value={account.location || account.hq_focus} />
            <Fact label="Size" value={account.size} />
            <Fact label="Recommended service" value={account.recommended_service} />
            <Fact label="Next action" value={account.recommended_next_action} />
            {account.research_summary && (
              <Fact label="Brief fields on file" value={`${Math.round(account.research_confidence * 100)}%`} />
            )}
          </dl>
        </div>
      </div>

      <AccountContacts accountId={accountId} />

      <div className="p-6 rounded-lg panel space-y-4">
        <h2 className="text-lg font-semibold text-ink">Projects</h2>
        {account.projects.length === 0 && <p className="text-sm text-muted">No projects are on file for this account.</p>}
        <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
          {account.projects.map((project: any) => {
            const link = [project.source_url, project.source].find(isHttpUrl);
            const facts = [
              ["Stage", project.stage || project.status],
              ["Budget", project.budget],
              ["Timing", project.timeframe || project.expected_completion],
              ["Location", project.location],
            ].filter(([, value]) => value);
            return (
              <div key={project.id} className="p-4 rounded-md bg-well border border-line space-y-2">
                <div className="flex items-start justify-between gap-3">
                  <h3 className="font-semibold text-sm text-ink">{project.project_name}</h3>
                  {link ? (
                    <a href={link} target="_blank" rel="noreferrer" className="text-xs font-semibold text-accent hover:underline flex items-center gap-1 shrink-0">
                      Source <ExternalLink className="w-3 h-3" />
                    </a>
                  ) : (
                    <span className="text-xs text-muted shrink-0">No source link</span>
                  )}
                </div>
                {(project.description || project.scale_context) && (
                  <p className="text-xs text-ink-soft leading-relaxed">{project.description || project.scale_context}</p>
                )}
                {facts.length > 0 && (
                  <p className="text-xs text-muted">{facts.map(([label, value]) => `${label}: ${value}`).join(" | ")}</p>
                )}
              </div>
            );
          })}
        </div>
      </div>
    </div>
  );
}
