"use client";

import { useEffect, useState } from "react";
import { LoadError } from "@/components/Notice";
import { fetchApi } from "@/lib/api";
import { Send, Sparkles, Linkedin, Mail, ShieldAlert, Layers, FileSpreadsheet } from "lucide-react";
import Link from "next/link";

const messageStatus: Record<string, { label: string; border: string; badge: string }> = {
  PENDING: { label: "Waiting for review", border: "border-l-human", badge: "bg-human/10 text-human-ink border-human/50" },
  APPROVED: { label: "Approved", border: "border-l-ok", badge: "bg-ok/10 text-ok border-ok/25" },
  REJECTED: { label: "Rejected", border: "border-l-danger", badge: "bg-danger/10 text-danger border-danger/25" },
  EXPIRED: { label: "Expired", border: "border-l-line-strong", badge: "bg-well text-muted border-line-strong" },
};

export default function OutreachPage() {
  const [messages, setMessages] = useState<any[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    async function loadData() {
      try {
        const data = await fetchApi("/outreach");
        setMessages(data || []);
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
      <div className="flex flex-col items-center justify-center h-80 space-y-4 text-accent font-medium">
        <Sparkles className="w-8 h-8 animate-spin text-accent" />
        <p className="text-sm font-semibold tracking-wide">Loading messages...</p>
      </div>
    );
  }

  if (error) return <LoadError message={error} />;

  return (
    <div className="space-y-8 pb-12">
      {/* Header Banner */}
      <div className="page-head">
        <div className="relative z-10">
          <div className="flex items-center gap-3">
            <h1 className="text-2xl md:text-3xl font-semibold text-ink tracking-tight">
              Outreach
            </h1>
          </div>
          <p className="text-xs md:text-sm text-muted mt-1 max-w-2xl">
            Every message drafted so far and what was decided about it. Delivery is simulated: no email or LinkedIn account is connected.
          </p>
        </div>

        <Link
          href="/excel"
          className="px-5 py-2.5 text-xs font-semibold text-on-accent bg-accent hover:bg-accent-strong rounded-md transition flex items-center gap-2 shrink-0 relative z-10"
        >
          <FileSpreadsheet className="w-4 h-4" /> Import Excel Workbook
        </Link>
      </div>

      {/* Messages List / Empty State */}
      {messages.length === 0 ? (
        <div className="p-12 rounded-lg panel border-accent/25 text-center space-y-4">
          <div className="w-16 h-16 rounded-lg bg-accent/10 border border-accent/25 flex items-center justify-center mx-auto text-accent">
            <Layers className="w-8 h-8" />
          </div>
          <div className="max-w-md mx-auto space-y-1">
            <h2 className="text-lg font-semibold text-ink">No messages yet.</h2>
            <p className="text-xs text-muted">Import a workbook, then use Score and draft on an account.</p>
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
          {messages.map((msg) => {
            const { label, border, badge } = messageStatus[msg.approval_status] || messageStatus.EXPIRED;

            return (
              <div
                key={msg.id}
                className={`p-6 rounded-lg panel space-y-4 border-l-4 transition-all ${
                  border
                }`}
              >
                <div className="flex flex-wrap items-center justify-between gap-4 border-b border-line pb-4">
                  <div className="flex items-center gap-3">
                    <span className="px-3 py-1 text-xs font-semibold rounded-lg bg-accent/10 text-accent border border-accent/25 font-mono flex items-center gap-1.5">
                      {msg.channel === "LINKEDIN" ? <Linkedin className="w-3.5 h-3.5 text-info" /> : <Mail className="w-3.5 h-3.5 text-human-ink" />}
                      {msg.channel}
                    </span>
                    <h3 className="font-semibold text-sm md:text-base text-ink">{msg.subject || "LinkedIn message"}</h3>
                  </div>

                  <span
                    className={`px-3 py-1 text-xs font-semibold rounded-lg border ${
                      badge
                    }`}
                  >
                    {label}
                  </span>
                </div>

                <div className="p-4 rounded-lg bg-well border border-line space-y-2 font-mono text-xs text-ink-soft whitespace-pre-wrap leading-relaxed">
                  {msg.body_text}
                </div>

                {msg.reasoning && (
                  <div className="p-3 rounded-md bg-accent/10 border border-accent/25 text-xs text-accent">
                    <span className="font-semibold text-accent block mb-0.5">Why this draft</span>
                    {msg.reasoning}
                  </div>
                )}
              </div>
            );
          })}
        </div>
      )}
    </div>
  );
}
