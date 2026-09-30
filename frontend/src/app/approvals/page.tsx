"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import { CheckCircle2, Edit3, Linkedin, Mail, Sparkles, XCircle } from "lucide-react";
import { Notice } from "@/components/Notice";
import { canReview, fetchApi, getSession } from "@/lib/api";
import { isHttpUrl, shortDateTime, writtenBy } from "@/lib/format";

interface Draft {
  recipient_name?: string;
  recipient_title?: string;
  recipient_url?: string;
  to_email?: string;
  company_id?: string;
  company_name?: string;
  channel?: string;
  subject?: string;
  body_text?: string;
  reasoning?: string;
  source_context?: Record<string, string | null>;
  generated_by?: string;
  warnings?: string[];
  step_name?: string;
}

interface ApprovalItem {
  id: string;
  status: "PENDING" | "APPROVED" | "REJECTED" | "EXPIRED";
  risk_level: string;
  rejection_reason?: string;
  approved_at?: string;
  created_at: string;
  draft_payload: Draft;
  audit_changes?: { previous_payload: Draft } | null;
}

const statusStyle = {
  PENDING: { label: "Waiting for review", border: "border-l-human", badge: "bg-human/10 text-human-ink border-human/50" },
  APPROVED: { label: "Approved", border: "border-l-ok", badge: "bg-ok/10 text-ok border-ok/25" },
  REJECTED: { label: "Rejected", border: "border-l-danger", badge: "bg-danger/10 text-danger border-danger/25" },
  EXPIRED: { label: "Expired", border: "border-l-line-strong", badge: "bg-well text-muted border-line-strong" },
};

const contextLabels: Record<string, string> = {
  why_now: "Why now",
  project: "Project",
  why_this_person: "Why this person",
  opening_context: "Opening context",
  playbook_notes: "Playbook notes the model was given",
};

const field =
  "w-full px-3 py-2 rounded-md bg-surface text-sm font-normal text-ink border border-line-strong focus:outline-none focus:border-accent";

function ApprovalCard({
  item,
  reviewer,
  onDecided,
}: {
  item: ApprovalItem;
  reviewer: boolean;
  onDecided: (message: string) => Promise<void>;
}) {
  const draft = item.draft_payload;
  const isEmail = draft.channel === "EMAIL";
  const isPending = item.status === "PENDING";
  const { label, border, badge } = statusStyle[item.status];
  const [mode, setMode] = useState<"view" | "edit" | "reject">("view");
  const [body, setBody] = useState(draft.body_text || "");
  const [subject, setSubject] = useState(draft.subject || "");
  const [toEmail, setToEmail] = useState(draft.to_email || "");
  const [reason, setReason] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const decide = async (action: "approve" | "reject", payload: object, message: string) => {
    setBusy(true);
    setError(null);
    try {
      await fetchApi(`/approvals/${item.id}/${action}`, { method: "POST", body: JSON.stringify(payload) });
      await onDecided(message);
    } catch (err: any) {
      setError(err.message);
    } finally {
      setBusy(false);
    }
  };

  const approve = (edited: boolean) =>
    decide(
      "approve",
      edited
        ? { edited_payload: { body_text: body, ...(isEmail && { subject, to_email: toEmail.trim() }) } }
        : {},
      `Approved the draft to ${draft.recipient_name}. Delivery is simulated, so nothing left this server.`
    );

  const before = item.audit_changes?.previous_payload;
  const edits = before
    ? ([["To", "to_email"], ["Subject", "subject"], ["Message", "body_text"]] as const).filter(
        ([, key]) => (before[key] || "") !== (draft[key] || "")
      )
    : [];
  const context = Object.entries(draft.source_context || {}).filter(([, value]) => value);

  return (
    <article className={`p-6 rounded-lg panel space-y-5 border-l-4 ${border}`}>
      <header className="flex flex-wrap items-start justify-between gap-4 border-b border-line pb-4">
        <div>
          <h2 className="text-lg font-semibold text-ink">{draft.recipient_name || "Recipient not on file"}</h2>
          <p className="text-sm text-muted">
            {draft.recipient_title && `${draft.recipient_title}, `}
            {draft.company_id ? (
              <Link href={`/accounts/${draft.company_id}`} className="text-accent font-semibold hover:underline">
                {draft.company_name}
              </Link>
            ) : (
              draft.company_name
            )}
          </p>
          {draft.step_name && <p className="text-xs text-muted mt-1">Cadence step: {draft.step_name}</p>}
        </div>
        <div className="flex items-center gap-2 text-xs font-semibold">
          {isPending && item.risk_level === "HIGH" && (
            <span className="px-2.5 py-1 rounded border bg-danger/10 text-danger border-danger/25">High risk</span>
          )}
          <span className={`px-2.5 py-1 rounded border ${badge}`}>{label}</span>
        </div>
      </header>

      {isPending && !!draft.warnings?.length && (
        <Notice tone="danger">
          {draft.warnings.map((warning) => (
            <p key={warning}>{warning}</p>
          ))}
        </Notice>
      )}

      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        <div className="lg:col-span-2 space-y-3">
          <p className="text-sm text-ink-soft flex items-center gap-2 min-w-0">
            {isEmail ? <Mail className="w-4 h-4 text-info shrink-0" /> : <Linkedin className="w-4 h-4 text-info shrink-0" />}
            {isEmail ? (
              <span>Email to {draft.to_email || <strong className="text-danger">no address on file</strong>}</span>
            ) : isHttpUrl(draft.recipient_url) ? (
              <a href={draft.recipient_url} target="_blank" rel="noreferrer" className="text-accent hover:underline truncate">
                LinkedIn message, open the profile
              </a>
            ) : (
              <span>LinkedIn message, no profile link on file</span>
            )}
          </p>

          {mode === "edit" ? (
            <div className="space-y-3">
              {isEmail && (
                <>
                  <label className="block text-xs font-semibold text-ink-soft space-y-1">
                    <span>To</span>
                    <input type="email" value={toEmail} onChange={(e) => setToEmail(e.target.value)} className={field} />
                  </label>
                  <label className="block text-xs font-semibold text-ink-soft space-y-1">
                    <span>Subject</span>
                    <input type="text" value={subject} onChange={(e) => setSubject(e.target.value)} className={field} />
                  </label>
                </>
              )}
              <label className="block text-xs font-semibold text-ink-soft space-y-1">
                <span>Message</span>
                <textarea value={body} onChange={(e) => setBody(e.target.value)} rows={10} className={`${field} leading-relaxed`} />
              </label>
            </div>
          ) : (
            <div className="rounded-md bg-well border border-line text-sm text-ink">
              {draft.subject && <p className="px-4 py-3 border-b border-line font-semibold">{draft.subject}</p>}
              <p className="p-4 whitespace-pre-wrap leading-relaxed">{draft.body_text}</p>
            </div>
          )}
          {edits.length > 0 && (
            <details className="rounded-md border border-line text-sm">
              <summary className="px-4 py-3 cursor-pointer font-semibold text-ink-soft hover:text-ink">
                Edited before approval. Show the original
              </summary>
              <dl className="px-4 pb-4 space-y-3">
                {edits.map(([label, key]) => (
                  <div key={key}>
                    <dt className="text-xs font-semibold text-muted">{label}</dt>
                    <dd className="text-ink-soft whitespace-pre-wrap leading-relaxed">{before![key] || "Empty"}</dd>
                  </div>
                ))}
              </dl>
            </details>
          )}
        </div>

        <aside className="text-xs text-ink-soft space-y-4">
          {draft.reasoning && (
            <div>
              <h3 className="font-semibold text-accent flex items-center gap-1.5 mb-1">
                <Sparkles className="w-3.5 h-3.5" /> Why this draft
              </h3>
              <p className="leading-relaxed">{draft.reasoning}</p>
            </div>
          )}
          {context.length > 0 && (
            <dl className="space-y-2">
              {context.map(([key, value]) => (
                <div key={key}>
                  <dt className="font-semibold text-muted">{contextLabels[key] || key}</dt>
                  <dd className="leading-relaxed">{value}</dd>
                </div>
              ))}
            </dl>
          )}
          <p className="text-muted">
            {writtenBy(draft.generated_by)}
            <br />
            Drafted {shortDateTime(item.created_at)}
          </p>
        </aside>
      </div>

      {!isPending && (
        <p className="text-sm text-muted pt-3 border-t border-line">
          {item.status === "APPROVED"
            ? `Approved ${shortDateTime(item.approved_at)}. Delivery was simulated: no email or LinkedIn account is connected.`
            : item.status === "REJECTED"
            ? `Rejected ${shortDateTime(item.approved_at)}: ${item.rejection_reason}`
            : item.rejection_reason || "Nobody reviewed this draft in time."}
        </p>
      )}

      {error && <Notice tone="danger">{error}</Notice>}

      {isPending && mode === "reject" && (
        <form
          className="space-y-3 pt-3 border-t border-line"
          onSubmit={(e) => {
            e.preventDefault();
            decide("reject", { rejection_reason: reason.trim() }, `Rejected the draft to ${draft.recipient_name}.`);
          }}
        >
          <label className="block text-xs font-semibold text-ink-soft space-y-1">
            <span>Why are you rejecting it? This is kept in the audit trail.</span>
            <textarea autoFocus value={reason} onChange={(e) => setReason(e.target.value)} rows={2} className={field} />
          </label>
          <div className="flex justify-end gap-3">
            <button type="button" onClick={() => setMode("view")} className="px-4 py-2 text-sm font-semibold text-muted hover:text-ink">
              Cancel
            </button>
            <button
              type="submit"
              disabled={busy || !reason.trim()}
              className="px-4 py-2 text-sm font-semibold text-danger bg-danger/10 hover:bg-danger/20 border border-danger/50 rounded-md transition disabled:opacity-50"
            >
              Reject draft
            </button>
          </div>
        </form>
      )}

      {isPending && mode !== "reject" && !reviewer && (
        <p className="text-sm text-muted pt-3 border-t border-line">A reviewer, sales manager or admin has to decide on this draft.</p>
      )}

      {isPending && mode !== "reject" && reviewer && (
        <div className="flex flex-wrap items-center justify-end gap-3 pt-4 border-t border-line">
          {mode === "edit" ? (
            <button onClick={() => setMode("view")} className="px-4 py-2 text-sm font-semibold text-muted hover:text-ink">
              Cancel
            </button>
          ) : (
            <>
              <button
                onClick={() => setMode("reject")}
                disabled={busy}
                className="px-4 py-2 text-sm font-semibold text-danger bg-danger/10 hover:bg-danger/20 border border-danger/25 rounded-md transition flex items-center gap-1.5 disabled:opacity-50"
              >
                <XCircle className="w-4 h-4" /> Reject
              </button>
              <button
                onClick={() => setMode("edit")}
                disabled={busy}
                className="px-4 py-2 text-sm font-semibold text-ink bg-surface hover:bg-well border border-line-strong rounded-md transition flex items-center gap-1.5 disabled:opacity-50"
              >
                <Edit3 className="w-4 h-4" /> Edit
              </button>
            </>
          )}
          <button
            onClick={() => approve(mode === "edit")}
            disabled={busy || (mode === "edit" && (!body.trim() || (isEmail && !toEmail.trim())))}
            className="px-5 py-2 text-sm font-semibold text-ink bg-human hover:bg-human-strong rounded-md transition flex items-center gap-2 disabled:opacity-50"
          >
            <CheckCircle2 className="w-4 h-4" /> {mode === "edit" ? "Save and approve" : "Approve"}
          </button>
        </div>
      )}
    </article>
  );
}

export default function ApprovalCenterPage() {
  const [approvals, setApprovals] = useState<ApprovalItem[]>([]);
  const [showHistory, setShowHistory] = useState(false);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [done, setDone] = useState<string | null>(null);

  const load = async () => {
    try {
      setApprovals(await fetchApi("/approvals"));
      setError(null);
    } catch (err: any) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    load();
  }, []);

  const pending = approvals.filter((item) => item.status === "PENDING");
  const history = approvals.filter((item) => item.status !== "PENDING");
  const visible = showHistory ? history : pending;
  const reviewer = canReview(getSession());

  return (
    <div className="space-y-8 pb-12">
      <div className="page-head">
        <div>
          <h1 className="text-2xl md:text-3xl font-semibold text-ink tracking-tight">Approvals</h1>
          <p className="text-sm text-muted mt-1 max-w-2xl">
            Every message to a customer stops here until a person approves it. Delivery is simulated for now: no email or
            LinkedIn account is connected, so approved messages do not leave this server.
          </p>
        </div>
        <div className="flex gap-2 shrink-0">
          {[
            { label: `Waiting (${pending.length})`, value: false },
            { label: `History (${history.length})`, value: true },
          ].map((tab) => (
            <button
              key={tab.label}
              onClick={() => setShowHistory(tab.value)}
              aria-pressed={showHistory === tab.value}
              className={`px-4 py-2 text-sm font-semibold rounded-md border transition ${
                showHistory === tab.value
                  ? "bg-accent text-on-accent border-accent"
                  : "bg-surface text-ink-soft border-line-strong hover:bg-well"
              }`}
            >
              {tab.label}
            </button>
          ))}
        </div>
      </div>

      {error && <Notice tone="danger">{error}</Notice>}
      {done && <Notice tone="ok" onDismiss={() => setDone(null)}>{done}</Notice>}

      {loading && <p className="text-sm text-muted">Loading approvals...</p>}

      {!loading && !error && visible.length === 0 && (
        <div className="p-16 rounded-lg panel text-center space-y-3">
          <CheckCircle2 className="w-10 h-10 mx-auto text-ok" />
          <p className="text-lg font-semibold text-ink">{showHistory ? "Nothing decided yet" : "Nothing is waiting for you"}</p>
          <p className="text-sm text-muted">
            {showHistory
              ? "Approved, rejected and expired drafts will be listed here."
              : "New drafts appear here when someone researches an account or runs a cadence step."}
          </p>
        </div>
      )}

      <div className="space-y-6">
        {visible.map((item) => (
          <ApprovalCard
            key={item.id}
            item={item}
            reviewer={reviewer}
            onDecided={async (message) => {
              setDone(message);
              await load();
            }}
          />
        ))}
      </div>
    </div>
  );
}
