"use client";

import { useEffect, useState } from "react";
import { fetchApi } from "@/lib/api";

const tidy = (name: string) => name.trim().replace(/\s+/g, " ").toLowerCase();

/** Takes any company name and suggests the accounts on file. Says so before a new account is added. */
export function AccountInput({
  id,
  value,
  onChange,
  autoFocus,
}: {
  id: string;
  value: string;
  onChange: (companyName: string) => void;
  autoFocus?: boolean;
}) {
  const [names, setNames] = useState<string[] | null>(null);

  useEffect(() => {
    fetchApi("/accounts")
      .then((items) => setNames(items.map((item: any) => item.name).sort((a: string, b: string) => a.localeCompare(b))))
      .catch(() => {}); // typing a name still works without the suggestions
  }, []);

  const isNew = !!names && !!value.trim() && !names.some((name) => tidy(name) === tidy(value));

  return (
    <>
      <input
        id={id}
        type="text"
        autoFocus={autoFocus}
        autoComplete="off"
        maxLength={255}
        list={`${id}-names`}
        value={value}
        onChange={(e) => onChange(e.target.value)}
        placeholder="Type a company name"
        aria-describedby={`${id}-note`}
        className="w-full px-4 py-2.5 rounded-md bg-surface border border-line-strong text-ink text-sm font-normal placeholder:text-faint focus:outline-none focus:border-accent"
      />
      <datalist id={`${id}-names`}>
        {(names || []).map((name) => (
          <option key={name} value={name} />
        ))}
      </datalist>
      <p id={`${id}-note`} role="status" className="text-xs font-normal text-muted mt-1.5 min-h-4">
        {isNew
          ? "Not on file. It will be added as a new account with no data."
          : "Pick an account on file, or type a new company."}
      </p>
    </>
  );
}
