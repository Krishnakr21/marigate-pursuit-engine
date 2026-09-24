"use client";

import { useEffect, useState } from "react";
import { LoadError } from "@/components/Notice";
import { fetchApi } from "@/lib/api";
import { Users, Mail, Linkedin, Sparkles, Search, ExternalLink, FileSpreadsheet, ShieldCheck, ChevronLeft, ChevronRight } from "lucide-react";
import { isHttpUrl } from "@/lib/format";
import Link from "next/link";

const ITEMS_PER_PAGE = 12;
const OPEN_ROLE = "ROLE_TO_FILL";

export default function ContactsPage() {
  const [contacts, setContacts] = useState<any[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [searchQuery, setSearchQuery] = useState("");
  const [currentPage, setCurrentPage] = useState(1);

  useEffect(() => {
    async function loadData() {
      try {
        const cData = await fetchApi("/contacts");
        setContacts(cData || []);
      } catch (err: any) {
        setError(err.message);
      } finally {
        setLoading(false);
      }
    }
    loadData();
  }, []);

  const filteredContacts = contacts.filter((c) => {
    const q = searchQuery.toLowerCase();
    return (
      (c.first_name || "").toLowerCase().includes(q) ||
      (c.last_name || "").toLowerCase().includes(q) ||
      (c.title || "").toLowerCase().includes(q) ||
      (c.email || "").toLowerCase().includes(q)
    );
  });

  const people = contacts.filter((c) => c.relationship_status !== OPEN_ROLE).length;

  const totalPages = Math.max(1, Math.ceil(filteredContacts.length / ITEMS_PER_PAGE));
  const pageIndex = Math.min(currentPage, totalPages);
  const startIdx = (pageIndex - 1) * ITEMS_PER_PAGE;
  const paginatedContacts = filteredContacts.slice(startIdx, startIdx + ITEMS_PER_PAGE);

  if (loading) {
    return (
      <div className="flex flex-col items-center justify-center h-80 space-y-4 text-accent font-medium">
        <Sparkles className="w-8 h-8 animate-spin text-accent" />
        <p className="text-sm font-semibold tracking-wide">Loading contacts...</p>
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
              Contacts
            </h1>
          </div>
          <p className="text-xs md:text-sm text-muted mt-1 max-w-2xl">
            {people} named people and {contacts.length - people} open roles. An open role is a job title your workbook lists without a name yet, so no message can be drafted for it.
          </p>
        </div>

        <Link
          href="/excel"
          className="px-5 py-2.5 text-xs font-semibold text-on-accent bg-accent hover:bg-accent-strong rounded-md transition flex items-center gap-2 shrink-0 relative z-10"
        >
          <FileSpreadsheet className="w-4 h-4" /> Import Excel Workbook
        </Link>
      </div>

      {/* Search Input & Pagination Info Bar */}
      {contacts.length > 0 && (
        <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
          <div className="relative max-w-md w-full">
            <Search className="w-4 h-4 text-muted absolute left-3.5 top-3" />
            <input
              type="text"
              placeholder="Search decision makers by name, title, or email..."
              value={searchQuery}
              onChange={(e) => {
                setSearchQuery(e.target.value);
                setCurrentPage(1);
              }}
              className="w-full pl-10 pr-4 py-2.5 rounded-md bg-well text-xs text-ink border border-line focus:outline-none focus:border-accent font-sans"
            />
          </div>

          <div className="flex items-center gap-3 text-xs text-muted font-semibold shrink-0">
            <span>
              Showing <strong className="text-ink">{filteredContacts.length > 0 ? startIdx + 1 : 0}</strong>-
              <strong className="text-ink">{Math.min(startIdx + ITEMS_PER_PAGE, filteredContacts.length)}</strong> of{" "}
              <strong className="text-ink">{filteredContacts.length}</strong> Contacts
            </span>
          </div>
        </div>
      )}

      {/* Empty State vs Contacts Grid */}
      {contacts.length === 0 ? (
        <div className="p-12 rounded-lg panel border-accent/25 text-center space-y-4">
          <div className="w-16 h-16 rounded-lg bg-accent/10 border border-accent/25 flex items-center justify-center mx-auto text-accent">
            <Users className="w-8 h-8" />
          </div>
          <div className="max-w-md mx-auto space-y-1">
            <h2 className="text-lg font-semibold text-ink">Upload your pursuit workbook to get started.</h2>
            <p className="text-xs text-muted">No contact records loaded. Import your Named Contacts or Role Coverage sheets to display decision makers.</p>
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
            {paginatedContacts.map((c) => (
              <div key={c.id} className="p-6 rounded-lg panel panel-hover space-y-4 flex flex-col justify-between">
                <div className="space-y-3">
                  <div className="flex items-start justify-between">
                    <div>
                      <h3 className="font-semibold text-base text-ink">
                        {c.relationship_status === OPEN_ROLE ? "Open role" : `${c.first_name} ${c.last_name}`}
                      </h3>
                      <p className="text-xs text-accent font-semibold">{c.title}</p>
                    </div>
                    {c.priority && (
                      <span className="px-2.5 py-0.5 text-xs font-semibold bg-accent/10 text-accent rounded-md border border-accent/25">
                        {c.priority}
                      </span>
                    )}
                  </div>

                  {c.why_this_person && (
                    <div className="p-3 rounded-md bg-well border border-line space-y-1">
                      <span className="text-xs font-semibold text-info uppercase tracking-widest block">Why This Person</span>
                      <p className="text-xs text-ink-soft line-clamp-2">{c.why_this_person}</p>
                    </div>
                  )}

                  {c.next_best_action && (
                    <div className="p-3 rounded-md bg-accent/10 border border-accent/25 space-y-1">
                      <span className="text-xs font-semibold text-accent uppercase tracking-widest block">Next Action</span>
                      <p className="text-xs text-ink font-medium line-clamp-2">{c.next_best_action}</p>
                    </div>
                  )}

                  <div className="space-y-1 text-xs text-muted pt-2 border-t border-line">
                    {c.email && (
                      <div className="flex items-center gap-2 truncate">
                        <Mail className="w-3.5 h-3.5 text-faint shrink-0" />
                        <a href={`mailto:${c.email}`} className="hover:text-ink transition truncate">{c.email}</a>
                      </div>
                    )}
                    {isHttpUrl(c.public_profile) && (
                      <div className="flex items-center gap-2 truncate">
                        <Linkedin className="w-3.5 h-3.5 text-info shrink-0" />
                        <a href={c.public_profile} target="_blank" rel="noreferrer" className="hover:text-info transition truncate">
                          {c.public_profile.includes("linkedin.com") ? "LinkedIn profile" : "Public profile"} <ExternalLink className="w-3 h-3 inline ml-0.5" />
                        </a>
                      </div>
                    )}
                  </div>
                </div>

                <div className="pt-3 border-t border-line flex items-center justify-between">
                  <span className="text-xs font-semibold text-faint uppercase tracking-wider">
                    Contact status: <span className="text-human-ink font-semibold">{(c.linkedin_status || "NOT_STARTED").replace(/_/g, " ")}</span>
                  </span>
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
