"use client";

import { useEffect, useState } from "react";
import { fetchApi } from "@/lib/api";

/** Picks one of the accounts on file, by id. */
export function AccountSelect({
  id,
  value,
  onChange,
}: {
  id: string;
  value: string;
  onChange: (accountId: string) => void;
}) {
  const [accounts, setAccounts] = useState<{ id: string; name: string }[] | null>(null);
  const [failed, setFailed] = useState(false);

  useEffect(() => {
    fetchApi("/accounts")
      .then((items) => setAccounts(items.sort((a: any, b: any) => a.name.localeCompare(b.name))))
      .catch(() => setFailed(true));
  }, []);

  const placeholder = failed
    ? "Could not load accounts"
    : !accounts
    ? "Loading accounts..."
    : accounts.length
    ? "Choose an account"
    : "No accounts yet. Import a workbook first.";

  return (
    <select
      id={id}
      value={value}
      onChange={(e) => onChange(e.target.value)}
      disabled={!accounts?.length}
      className="w-full px-4 py-2.5 rounded-md bg-surface border border-line-strong text-ink text-sm focus:outline-none focus:border-accent disabled:text-muted"
    >
      <option value="">{placeholder}</option>
      {(accounts || []).map((account) => (
        <option key={account.id} value={account.id}>
          {account.name}
        </option>
      ))}
    </select>
  );
}
