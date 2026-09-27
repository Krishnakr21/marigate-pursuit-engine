"use client";

import { useEffect, useState } from "react";
import { LoadError } from "@/components/Notice";
import { fetchApi } from "@/lib/api";
import { ShieldCheck, Clock, User, Sparkles, Filter, Code2, Lock, CheckCircle2 } from "lucide-react";

export default function AuditLogsPage() {
  const [logs, setLogs] = useState<any[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [selectedLog, setSelectedLog] = useState<any | null>(null);
  const [filterAction, setFilterAction] = useState<string>("ALL");

  useEffect(() => {
    async function loadLogs() {
      try {
        const data = await fetchApi("/audit-logs");
        setLogs(data);
      } catch (err: any) {
        setError(err.message);
      } finally {
        setLoading(false);
      }
    }
    loadLogs();
  }, []);

  const filteredLogs = logs.filter((log) => {
    if (filterAction === "ALL") return true;
    return log.action.includes(filterAction);
  });

  const getActionBadge = (action: string) => {
    if (action.includes("APPROVAL") || action.includes("APPROVE")) {
      return "bg-accent/10 text-accent border-accent/25";
    } else if (action.includes("REJECT")) {
      return "bg-danger/10 text-danger border-danger/25";
    } else if (action.includes("PURSUIT") || action.includes("CREATE")) {
      return "bg-info/10 text-info border-info/25";
    } else if (action.includes("AUTH") || action.includes("LOGIN")) {
      return "bg-ok/10 text-ok border-ok/25";
    }
    return "bg-well text-ink-soft border-line-strong";
  };

  if (loading) {
    return (
      <div className="flex flex-col items-center justify-center h-80 space-y-4 text-accent font-medium">
        <Sparkles className="w-8 h-8 animate-spin text-accent" />
        <p className="text-sm font-semibold tracking-wide">Loading the audit trail...</p>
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
              Audit trail
            </h1>
          </div>
          <p className="text-xs md:text-sm text-muted mt-1">
            The last 100 sign-ins, runs, approvals, edits and rejections in this workspace.
          </p>
        </div>
      </div>

      {/* Audit Log Table Container */}
      <div className="p-6 rounded-lg panel space-y-4">
        <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4 border-b border-line pb-4">
          <div className="flex items-center gap-2">
            <Filter className="w-4 h-4 text-muted" />
            <span className="text-xs font-semibold text-ink-soft">Filter Event Category:</span>
          </div>
          <div className="flex items-center gap-2 overflow-x-auto">
            {["ALL", "APPROVAL", "PURSUIT", "AUTH"].map((cat) => (
              <button
                key={cat}
                onClick={() => setFilterAction(cat)}
                className={`px-3 py-1.5 text-xs font-semibold rounded-md transition ${
                  filterAction === cat
                    ? "bg-accent text-on-accent"
                    : "bg-well text-muted hover:text-ink border border-line"
                }`}
              >
                {cat}
              </button>
            ))}
          </div>
        </div>

        <div className="overflow-x-auto">
          <table className="w-full text-left text-xs text-ink-soft">
            <thead className="bg-well text-muted font-semibold border-b border-line">
              <tr>
                <th className="py-3.5 px-4">Time</th>
                <th className="py-3.5 px-4">Event Action</th>
                <th className="py-3.5 px-4">Target Resource</th>
                <th className="py-3.5 px-4">User / Actor</th>
                <th className="py-3.5 px-4">Audit Payload Details</th>
                <th className="py-3.5 px-4 text-right">Inspect</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-line font-mono text-xs">
              {filteredLogs.length === 0 ? (
                <tr>
                  <td colSpan={6} className="py-8 text-center text-faint font-sans text-xs">
                    No audit records match the selected category filter.
                  </td>
                </tr>
              ) : (
                filteredLogs.map((log) => (
                  <tr key={log.id} className="hover:bg-well transition">
                    <td className="py-3.5 px-4 text-muted flex items-center gap-1.5 font-sans">
                      <Clock className="w-3 h-3 text-faint shrink-0" />
                      {log.timestamp ? new Date(log.timestamp).toLocaleString() : "Unknown"}
                    </td>
                    <td className="py-3.5 px-4">
                      <span className={`px-2.5 py-1 text-xs font-semibold rounded-lg border uppercase tracking-wider ${getActionBadge(log.action)}`}>
                        {log.action}
                      </span>
                    </td>
                    <td className="py-3.5 px-4 text-ink">
                      {log.resource_type} <code className="text-info text-xs">({log.resource_id})</code>
                    </td>
                    <td className="py-3.5 px-4 text-ink-soft font-sans flex items-center gap-1.5">
                      <User className="w-3 h-3 text-accent" /> {log.user_id || "System"}
                    </td>
                    <td className="py-3.5 px-4 text-muted max-w-xs truncate">
                      {JSON.stringify(log.details || {})}
                    </td>
                    <td className="py-3.5 px-4 text-right font-sans">
                      <button
                        onClick={() => setSelectedLog(log)}
                        className="px-2.5 py-1 text-xs font-semibold text-info bg-info/10 hover:bg-info/20 rounded-md border border-info/25 transition flex items-center gap-1 ml-auto"
                      >
                        <Code2 className="w-3 h-3" /> Details
                      </button>
                    </td>
                  </tr>
                ))
              )}
            </tbody>
          </table>
        </div>
      </div>

      {/* Details JSON Modal */}
      {selectedLog && (
        <div className="fixed inset-0 z-50 !mt-0 bg-ink/50 flex items-center justify-center p-4">
          <div className="w-full max-w-xl panel p-6 rounded-lg border-accent/25 space-y-4 relative">
            <div className="flex items-center justify-between border-b border-line pb-3">
              <div className="flex items-center gap-2">
                <Code2 className="w-4 h-4 text-accent" />
                <h3 className="text-sm font-semibold text-ink">Audit Event Inspection Payload</h3>
              </div>
              <button
                onClick={() => setSelectedLog(null)}
                className="text-muted hover:text-ink text-xs font-semibold"
              >
                ✕
              </button>
            </div>

            <div className="p-4 rounded-lg bg-well border border-line font-mono text-xs text-ok overflow-x-auto max-h-96">
              <pre>{JSON.stringify(selectedLog, null, 2)}</pre>
            </div>

            <div className="flex justify-end pt-2">
              <button
                onClick={() => setSelectedLog(null)}
                className="px-4 py-2 text-xs font-semibold text-on-accent bg-accent hover:bg-accent-strong rounded-md"
              >
                Close Inspector
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
