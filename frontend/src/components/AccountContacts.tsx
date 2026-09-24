"use client";

import { useCallback, useEffect, useState } from "react";
import { Mail, Plus } from "lucide-react";
import { Notice } from "@/components/Notice";
import { fetchApi } from "@/lib/api";
import { isHttpUrl } from "@/lib/format";

const OPEN_ROLE = "ROLE_TO_FILL";
const BLANK = { first_name: "", last_name: "", title: "", email: "", linkedin_url: "" };

// The API applies the same two patterns. `title` is what the browser shows when one does not match.
const FIELDS: ({ name: keyof typeof BLANK; label: string } & React.InputHTMLAttributes<HTMLInputElement>)[] = [
  { name: "first_name", label: "First name", type: "text", required: true, maxLength: 128 },
  { name: "last_name", label: "Last name", type: "text", required: true, maxLength: 128 },
  { name: "title", label: "Job title", type: "text", required: true, maxLength: 255 },
  { name: "email", label: "Email (optional)", type: "email", maxLength: 255, pattern: "[^@\\s]+@[^@\\s]+\\.[^@\\s]+", title: "An email address, such as name@example.com" },
  {
    name: "linkedin_url",
    label: "LinkedIn profile (optional)",
    type: "url",
    maxLength: 512,
    pattern: "https?://([a-zA-Z0-9\\-]+\\.)*linkedin\\.com/\\S+",
    title: "A LinkedIn address that starts with https://www.linkedin.com/",
    placeholder: "https://www.linkedin.com/in/...",
  },
];

/** The people on file for one account, and a form to add one. A draft needs at least one person. */
export function AccountContacts({ accountId }: { accountId: string }) {
  const [contacts, setContacts] = useState<any[] | null>(null);
  const [adding, setAdding] = useState(false);
  const [form, setForm] = useState(BLANK);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const load = useCallback(
    async () => setContacts(await fetchApi(`/contacts?company_id=${encodeURIComponent(accountId)}`)),
    [accountId]
  );

  useEffect(() => {
    load().catch((err) => setError(err.message));
  }, [load]);

  const save = async (event: React.FormEvent) => {
    event.preventDefault();
    setSaving(true);
    setError(null);
    try {
      const filled = Object.fromEntries(Object.entries(form).filter(([, value]) => value.trim()));
      await fetchApi("/contacts", { method: "POST", body: JSON.stringify({ ...filled, company_id: accountId }) });
      setForm(BLANK);
      setAdding(false);
      await load();
    } catch (err: any) {
      setError(err.message);
    } finally {
      setSaving(false);
    }
  };

  const people = (contacts || []).filter((c) => c.relationship_status !== OPEN_ROLE);
  const openRoles = (contacts || []).filter((c) => c.relationship_status === OPEN_ROLE);

  return (
    <section className="p-6 rounded-lg panel space-y-4">
      <div className="flex items-center justify-between gap-3">
        <h2 className="text-lg font-semibold text-ink">People</h2>
        {!adding && (
          <button
            onClick={() => setAdding(true)}
            className="px-3 py-2 text-sm font-semibold text-ink bg-surface hover:bg-well border border-line-strong rounded-md flex items-center gap-2 transition"
          >
            <Plus className="w-4 h-4" /> Add a contact
          </button>
        )}
      </div>

      {error && <Notice tone="danger" onDismiss={() => setError(null)}>{error}</Notice>}

      {adding && (
        <form onSubmit={save} className="p-4 rounded-md bg-well border border-line space-y-4">
          <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
            {FIELDS.map(({ name, label, ...input }, index) => (
              <label key={name} className="block text-xs font-semibold text-ink-soft space-y-1">
                <span>{label}</span>
                <input
                  {...input}
                  name={name}
                  autoFocus={index === 0}
                  value={form[name]}
                  onChange={(e) => setForm({ ...form, [name]: e.target.value })}
                  className="w-full px-3 py-2 rounded-md bg-surface text-sm font-normal text-ink border border-line-strong placeholder:text-faint focus:outline-none focus:border-accent"
                />
              </label>
            ))}
          </div>
          <div className="flex gap-3">
            <button
              type="submit"
              disabled={saving}
              className="px-4 py-2 text-sm font-semibold text-on-accent bg-accent hover:bg-accent-strong rounded-md transition disabled:opacity-50"
            >
              {saving ? "Saving..." : "Save contact"}
            </button>
            <button type="button" onClick={() => setAdding(false)} className="px-3 py-2 text-sm font-semibold text-muted hover:text-ink">
              Cancel
            </button>
          </div>
        </form>
      )}

      {contacts && people.length === 0 && (
        <p className="text-sm text-muted">Nobody is on file yet. Add a contact, and a message can be drafted to them.</p>
      )}
      {people.length > 0 && (
        <ul className="grid grid-cols-1 md:grid-cols-2 gap-4">
          {people.map((person) => (
            <li key={person.id} className="p-4 rounded-md bg-well border border-line min-w-0">
              <p className="text-sm font-semibold text-ink">{person.first_name} {person.last_name}</p>
              <p className="text-xs text-ink-soft">{person.title}</p>
              <p className="text-xs text-muted mt-2 flex flex-wrap gap-x-4 gap-y-1">
                {person.email && (
                  <a href={`mailto:${person.email}`} className="flex items-center gap-1.5 hover:text-ink break-all">
                    <Mail className="w-3.5 h-3.5 shrink-0" /> {person.email}
                  </a>
                )}
                {isHttpUrl(person.public_profile) && (
                  <a href={person.public_profile} target="_blank" rel="noreferrer" className="text-accent font-semibold hover:underline">
                    {person.public_profile.includes("linkedin.com") ? "LinkedIn profile" : "Public profile"}
                  </a>
                )}
                {!person.email && !isHttpUrl(person.public_profile) && "No email or profile on file"}
              </p>
            </li>
          ))}
        </ul>
      )}
      {openRoles.length > 0 && (
        <p className="text-xs text-muted">
          <span className="font-semibold">Open roles, no name yet:</span> {openRoles.map((role) => role.title).join(", ")}
        </p>
      )}
    </section>
  );
}
