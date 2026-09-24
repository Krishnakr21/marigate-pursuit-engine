"use client";

import { useEffect, useState } from "react";
import { Calendar, ExternalLink, FileText, Plus, Sparkles, X } from "lucide-react";
import { AccountSelect } from "@/components/AccountSelect";
import { Notice } from "@/components/Notice";
import { fetchApi } from "@/lib/api";
import { isHttpUrl, writtenBy } from "@/lib/format";

const statusStyle: Record<string, { label: string; style: string }> = {
  PROPOSED: { label: "Proposed, not confirmed", style: "bg-human/10 text-human-ink border-human/50" },
  SCHEDULED: { label: "Scheduled", style: "bg-ok/10 text-ok border-ok/25" },
  BOOKED: { label: "Booked", style: "bg-ok/10 text-ok border-ok/25" },
  ANALYZED: { label: "Transcript analyzed", style: "bg-accent/10 text-accent border-accent/25" },
};

const intentLabels: Record<string, string> = { HIGH: "high", MEDIUM: "medium", LOW: "low", UNKNOWN: "not clear from the transcript" };

const listFields: [string, string][] = [
  ["pain_points", "Pain points"],
  ["deal_signals", "Deal signals"],
  ["business_requirements", "Requirements"],
  ["priorities", "Priorities"],
  ["objections", "Objections"],
  ["risks", "Risks"],
  ["next_actions", "Next actions"],
  ["participants", "Speakers"],
];

const textFields: [string, string][] = [
  ["budget_signals", "Budget"],
  ["timeline", "Timeline"],
  ["decision_process", "Decision process"],
  ["current_solution", "Current solution"],
  ["desired_outcome", "Desired outcome"],
  ["recommended_followup", "Recommended follow-up"],
];

const field =
  "w-full px-3 py-2 text-sm font-normal bg-surface border border-line-strong rounded-md text-ink focus:outline-none focus:border-accent";

function Analysis({ analysis }: { analysis: any }) {
  const lists = listFields.filter(([key]) => analysis[key]?.length);
  return (
    <div className="p-5 rounded-md bg-well border border-line space-y-4 text-sm">
      <div>
        <p className="text-ink leading-relaxed">{analysis.summary}</p>
        <p className="text-xs text-muted mt-1">
          Buying intent: {intentLabels[analysis.buying_intent] || intentLabels.UNKNOWN}. {writtenBy(analysis.generated_by)}.
        </p>
      </div>
      {(analysis.warnings || []).map((warning: string) => (
        <Notice key={warning} tone="human">{warning}</Notice>
      ))}
      {lists.length > 0 && (
        <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
          {lists.map(([key, label]) => (
            <div key={key}>
              <h4 className="text-xs font-semibold text-ink-soft mb-1">{label}</h4>
              <ul className="list-disc pl-4 text-ink-soft space-y-0.5">
                {analysis[key].map((item: string, index: number) => (
                  <li key={index}>{item}</li>
                ))}
              </ul>
            </div>
          ))}
        </div>
      )}
      <dl className="grid grid-cols-1 md:grid-cols-2 gap-x-4 gap-y-2 pt-3 border-t border-line">
        {textFields.map(([key, label]) => (
          <div key={key}>
            <dt className="text-xs font-semibold text-ink-soft">{label}</dt>
            <dd className={analysis[key] === "Not stated" ? "text-faint" : "text-ink-soft"}>{analysis[key]}</dd>
          </div>
        ))}
      </dl>
    </div>
  );
}

export default function MeetingsPage() {
  const [meetings, setMeetings] = useState<any[]>([]);
  const [loading, setLoading] = useState(true);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const [modalOpen, setModalOpen] = useState(false);
  const [accountId, setAccountId] = useState("");
  const [title, setTitle] = useState("");
  const [link, setLink] = useState("");
  const [date, setDate] = useState("");

  const [transcriptMeetingId, setTranscriptMeetingId] = useState("");
  const [transcript, setTranscript] = useState("");
  const [result, setResult] = useState<any>(null);

  const load = async () => setMeetings(await fetchApi("/meetings"));

  useEffect(() => {
    load()
      .catch((err) => setError(err.message))
      .finally(() => setLoading(false));
  }, []);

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

  const createMeeting = (event: React.FormEvent) => {
    event.preventDefault();
    attempt(async () => {
      await fetchApi("/meetings", {
        method: "POST",
        body: JSON.stringify({
          title: title.trim(),
          company_id: accountId,
          meeting_link: link.trim() || null,
          meeting_date: date ? new Date(date).toLocaleString(undefined, { dateStyle: "medium", timeStyle: "short" }) : null,
        }),
      });
      setModalOpen(false);
      setTitle("");
      setLink("");
      setDate("");
      setAccountId("");
      await load();
    });
  };

  const analyze = () =>
    attempt(async () => {
      setResult(
        await fetchApi("/meetings/transcript", {
          method: "POST",
          body: JSON.stringify({ transcript, meeting_id: transcriptMeetingId || null }),
        })
      );
      await load();
    });

  return (
    <div className="space-y-8 pb-12">
      <div className="page-head">
        <div>
          <h1 className="text-2xl md:text-3xl font-semibold text-ink tracking-tight">Meetings</h1>
          <p className="text-sm text-muted mt-1 max-w-2xl">
            People arrange and hold the meetings. Record them here, then paste a transcript to pull out what was said. No
            calendar is connected, so nothing here sends an invitation.
          </p>
        </div>
        <button
          onClick={() => setModalOpen(true)}
          className="px-5 py-2.5 text-sm font-semibold text-on-accent bg-accent hover:bg-accent-strong rounded-md transition flex items-center gap-2 shrink-0"
        >
          <Plus className="w-4 h-4" /> Record a meeting
        </button>
      </div>

      {error && !modalOpen && <Notice tone="danger" onDismiss={() => setError(null)}>{error}</Notice>}

      <div className="p-6 rounded-lg panel space-y-4">
        <h2 className="text-lg font-semibold text-ink flex items-center gap-2">
          <FileText className="w-5 h-5 text-accent" /> Analyze a transcript
        </h2>
        <label className="block text-xs font-semibold text-ink-soft space-y-1">
          <span>Meeting</span>
          <select value={transcriptMeetingId} onChange={(e) => setTranscriptMeetingId(e.target.value)} className={field}>
            <option value="">None, just show me the result</option>
            {meetings.map((meeting) => (
              <option key={meeting.id} value={meeting.id}>
                {meeting.company_name}: {meeting.title}
              </option>
            ))}
          </select>
        </label>
        <label className="block text-xs font-semibold text-ink-soft space-y-1">
          <span>Transcript</span>
          <textarea
            rows={6}
            value={transcript}
            onChange={(e) => setTranscript(e.target.value)}
            placeholder="Name: what they said"
            className={`${field} leading-relaxed`}
          />
        </label>
        <div className="flex justify-end">
          <button
            onClick={analyze}
            disabled={busy || !transcript.trim()}
            className="px-5 py-2.5 text-sm font-semibold text-on-accent bg-accent hover:bg-accent-strong rounded-md transition flex items-center gap-2 disabled:opacity-50"
          >
            <Sparkles className="w-4 h-4" /> {busy ? "Working..." : "Analyze"}
          </button>
        </div>
        {result && (
          <>
            <Notice tone={result.saved ? "ok" : "human"}>
              {result.saved ? `Saved to the ${result.company_name} meeting.` : "Not saved, because no meeting was chosen."}
            </Notice>
            <Analysis analysis={result.analysis} />
          </>
        )}
      </div>

      {meetings.length === 0 ? (
        <div className="p-12 rounded-lg panel text-center text-sm text-muted">
          {loading ? "Loading meetings..." : "No meetings yet. Record one, or approve a draft to get a meeting proposal."}
        </div>
      ) : (
        <div className="grid grid-cols-1 lg:grid-cols-2 gap-6 items-start">
          {meetings.map((meeting) => {
            const { label, style } = statusStyle[meeting.status] || { label: meeting.status, style: "bg-well text-ink-soft border-line-strong" };
            return (
              <div key={meeting.id} className="p-6 rounded-lg panel space-y-4">
                <div className="flex items-start justify-between gap-3">
                  <div>
                    <h3 className="font-semibold text-base text-ink">{meeting.title}</h3>
                    <p className="text-sm text-muted">{meeting.company_name || "Account not on file"}</p>
                  </div>
                  <span className={`px-2.5 py-1 text-xs font-semibold rounded border whitespace-nowrap ${style}`}>{label}</span>
                </div>
                <div className="flex items-center justify-between gap-3 text-sm">
                  <span className="text-ink-soft flex items-center gap-2">
                    <Calendar className="w-4 h-4 text-accent" /> {meeting.meeting_date || "No time set"}
                  </span>
                  {isHttpUrl(meeting.meeting_link) && (
                    <a
                      href={meeting.meeting_link}
                      target="_blank"
                      rel="noreferrer"
                      className="font-semibold text-accent hover:underline flex items-center gap-1"
                    >
                      Join <ExternalLink className="w-3.5 h-3.5" />
                    </a>
                  )}
                </div>
                {meeting.transcript_analysis && (
                  <details className="text-sm">
                    <summary className="cursor-pointer font-semibold text-accent">Transcript analysis</summary>
                    <div className="mt-3">
                      <Analysis analysis={meeting.transcript_analysis} />
                    </div>
                  </details>
                )}
              </div>
            );
          })}
        </div>
      )}

      {modalOpen && (
        <div className="fixed inset-0 z-50 !mt-0 bg-ink/50 flex items-center justify-center p-4">
          <form
            role="dialog"
            aria-modal="true"
            aria-labelledby="meeting-dialog-title"
            onSubmit={createMeeting}
            className="w-full max-w-md panel p-6 rounded-lg space-y-4"
          >
            <div className="flex items-center justify-between">
              <h2 id="meeting-dialog-title" className="text-lg font-semibold text-ink">Record a meeting</h2>
              <button type="button" aria-label="Close" onClick={() => setModalOpen(false)} className="p-1 text-muted hover:text-ink">
                <X className="w-5 h-5" />
              </button>
            </div>
            {error && <Notice tone="danger">{error}</Notice>}
            <div className="text-xs font-semibold text-ink-soft space-y-1">
              <label htmlFor="meeting-account">Account</label>
              <AccountSelect id="meeting-account" value={accountId} onChange={setAccountId} />
            </div>
            <label className="block text-xs font-semibold text-ink-soft space-y-1">
              <span>Title</span>
              <input type="text" value={title} onChange={(e) => setTitle(e.target.value)} className={field} />
            </label>
            <label className="block text-xs font-semibold text-ink-soft space-y-1">
              <span>Date and time (optional)</span>
              <input type="datetime-local" value={date} onChange={(e) => setDate(e.target.value)} className={field} />
            </label>
            <label className="block text-xs font-semibold text-ink-soft space-y-1">
              <span>Video link (optional)</span>
              <input type="url" value={link} onChange={(e) => setLink(e.target.value)} placeholder="https://" className={field} />
            </label>
            <div className="flex justify-end gap-3 pt-2">
              <button type="button" onClick={() => setModalOpen(false)} className="px-4 py-2 text-sm font-semibold text-muted hover:text-ink">
                Cancel
              </button>
              <button
                type="submit"
                disabled={busy || !accountId || !title.trim()}
                className="px-5 py-2.5 text-sm font-semibold text-on-accent bg-accent hover:bg-accent-strong rounded-md disabled:opacity-50"
              >
                Save meeting
              </button>
            </div>
          </form>
        </div>
      )}
    </div>
  );
}
