"use client";

import { useEffect, useState } from "react";
import { Notice } from "@/components/Notice";
import { usePursuit } from "@/components/usePursuit";
import { fetchApi } from "@/lib/api";
import { Building2, Search, Sparkles, ExternalLink, Play, FileSpreadsheet, RefreshCw, ChevronLeft, ChevronRight } from "lucide-react";
import Link from "next/link";

const ITEMS_PER_PAGE = 9;

export default function AccountsPage() {
  const [accounts, setAccounts] = useState<any[]>([]);
  const [loading, setLoading] = useState(true);
  const [searchTerm, setSearchTerm] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [currentPage, setCurrentPage] = useState(1);

  const loadAccounts = async () => setAccounts(await fetchApi("/accounts"));
  const { running, pursue, outcome } = usePursuit(loadAccounts);

  useEffect(() => {
    loadAccounts()
      .catch((err) => setError(err.message))
      .finally(() => setLoading(false));
  }, []);

  const filtered = accounts.filter((a) =>
    (a.name || "").toLowerCase().includes(searchTerm.toLowerCase()) ||
    (a.sector || a.industry || "").toLowerCase().includes(searchTerm.toLowerCase())
  );

  const totalPages = Math.max(1, Math.ceil(filtered.length / ITEMS_PER_PAGE));
  const pageIndex = Math.min(currentPage, totalPages);
  const startIdx = (pageIndex - 1) * ITEMS_PER_PAGE;
  const paginatedAccounts = filtered.slice(startIdx, startIdx + ITEMS_PER_PAGE);

  if (loading) {
    return (
      <div className="flex items-center justify-center h-64 text-accent font-medium">
        <Sparkles className="w-6 h-6 animate-spin mr-2" /> Loading accounts...
      </div>
    );
  }

  return (
    <div className="space-y-8 pb-12">
      {/* Title Banner */}
      <div className="page-head">
        <div>
          <h1 className="text-2xl md:text-3xl font-semibold text-ink tracking-tight">Accounts</h1>
          <p className="text-xs md:text-sm text-muted mt-1">Everything on file about each company you are pursuing.</p>
        </div>
        <Link
          href="/excel"
          className="px-5 py-2.5 text-xs font-semibold text-on-accent bg-accent hover:bg-accent-strong rounded-md transition flex items-center gap-2 shrink-0"
        >
          <FileSpreadsheet className="w-4 h-4" /> Import Excel Workbook
        </Link>
      </div>

      {error && <Notice tone="danger">{error}</Notice>}
      {outcome}

      {/* Search & Pagination Info Bar */}
      {accounts.length > 0 && (
        <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
          <div className="relative max-w-md w-full">
            <Search className="w-4 h-4 text-muted absolute left-3.5 top-3" />
            <input
              type="text"
              placeholder="Filter target accounts by name or sector..."
              value={searchTerm}
              onChange={(e) => {
                setSearchTerm(e.target.value);
                setCurrentPage(1);
              }}
              className="w-full pl-10 pr-4 py-2.5 rounded-md bg-well text-xs text-ink border border-line focus:outline-none focus:border-accent font-sans"
            />
          </div>

          <div className="flex items-center gap-3 text-xs text-muted font-semibold shrink-0">
            <span>
              Showing <strong className="text-ink">{filtered.length > 0 ? startIdx + 1 : 0}</strong>-
              <strong className="text-ink">{Math.min(startIdx + ITEMS_PER_PAGE, filtered.length)}</strong> of{" "}
              <strong className="text-ink">{filtered.length}</strong> Accounts
            </span>
          </div>
        </div>
      )}

      {/* Empty State vs Grid */}
      {accounts.length === 0 ? (
        <div className="p-12 rounded-lg panel border-accent/25 text-center space-y-4">
          <div className="w-16 h-16 rounded-lg bg-accent/10 border border-accent/25 flex items-center justify-center mx-auto text-accent">
            <Building2 className="w-8 h-8" />
          </div>
          <div className="max-w-md mx-auto space-y-1">
            <h2 className="text-lg font-semibold text-ink">Upload your pursuit workbook to get started.</h2>
            <p className="text-xs text-muted">No account data loaded. Import your XLSX business workbook to populate target companies and projects.</p>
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
          <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-6">
            {paginatedAccounts.map((acc) => (
              <div key={acc.id} className="p-6 rounded-lg panel panel-hover flex flex-col justify-between space-y-4">
                <div className="space-y-3">
                  <div className="flex items-start justify-between">
                    <div>
                      <h3 className="font-semibold text-base text-ink">{acc.name}</h3>
                      {acc.domain && <p className="text-xs text-accent">{acc.domain}</p>}
                    </div>
                    <span className="px-2.5 py-1 text-xs font-semibold bg-accent/10 text-accent rounded-lg border border-accent/25">
                      {acc.pipeline_stage || "IDENTIFIED"}
                    </span>
                  </div>

                  <div className="grid grid-cols-2 gap-2 text-xs text-muted pt-2 border-t border-line">
                    <div>
                      <span className="text-faint block">Sector / Industry:</span>
                      <span className="text-ink font-semibold">{acc.sector || acc.industry || "Not on file"}</span>
                    </div>
                    <div>
                      <span className="text-faint block">Location / HQ:</span>
                      <span className="text-ink font-semibold">{acc.location || acc.hq_focus || "Not on file"}</span>
                    </div>
                  </div>

                  {acc.why_now_signal && (
                    <div className="p-3 rounded-md bg-well border border-line space-y-1">
                      <span className="text-xs font-semibold text-info uppercase tracking-widest block">Why-Now Signal</span>
                      <p className="text-xs text-ink-soft line-clamp-2">{acc.why_now_signal}</p>
                    </div>
                  )}

                  {acc.recommended_next_action && (
                    <div className="p-3 rounded-md bg-accent/10 border border-accent/25 space-y-1">
                      <span className="text-xs font-semibold text-accent uppercase tracking-widest block">Recommended Next Action</span>
                      <p className="text-xs text-ink font-medium line-clamp-2">{acc.recommended_next_action}</p>
                    </div>
                  )}
                </div>

                <div className="pt-3 border-t border-line flex items-center justify-between">
                  <Link href={`/accounts/${acc.id}`} className="text-xs text-muted hover:text-ink font-semibold flex items-center gap-1">
                    Details <ExternalLink className="w-3 h-3" />
                  </Link>

                  <button
                    onClick={() => pursue({ company_id: acc.id })}
                    disabled={!!running}
                    className="px-4 py-2 text-xs font-semibold text-on-accent bg-accent hover:bg-accent-strong rounded-md transition flex items-center gap-1.5 disabled:opacity-50"
                  >
                    {running === acc.id ? (
                      <RefreshCw className="w-3.5 h-3.5 animate-spin" />
                    ) : (
                      <Play className="w-3.5 h-3.5 fill-current" />
                    )}
                    Score and draft
                  </button>
                </div>
              </div>
            ))}
          </div>

          {/* Pagination Controls */}
          {totalPages > 1 && (
            <div className="flex items-center justify-between p-4 panel rounded-lg border-line">
              <button
                onClick={() => setCurrentPage((p) => Math.max(1, p - 1))}
                disabled={currentPage === 1}
                className="px-4 py-2 text-xs font-semibold text-ink-soft bg-well hover:bg-well rounded-md border border-line-strong transition flex items-center gap-1 disabled:opacity-40"
              >
                <ChevronLeft className="w-4 h-4" /> Previous
              </button>

              <span className="text-xs font-mono text-muted">
                Page <strong className="text-ink">{currentPage}</strong> of <strong className="text-ink">{totalPages}</strong>
              </span>

              <button
                onClick={() => setCurrentPage((p) => Math.min(totalPages, p + 1))}
                disabled={currentPage === totalPages}
                className="px-4 py-2 text-xs font-semibold text-ink-soft bg-well hover:bg-well rounded-md border border-line-strong transition flex items-center gap-1 disabled:opacity-40"
              >
                Next <ChevronRight className="w-4 h-4" />
              </button>
            </div>
          )}
        </div>
      )}
    </div>
  );
}
