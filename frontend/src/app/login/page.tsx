"use client";

import { useState } from "react";
import { signIn } from "@/lib/api";
import { brand } from "@/lib/brand";
import { BrandMark } from "@/components/BrandMark";

/** Only paths inside this app, so a crafted link cannot send someone elsewhere after login. */
function nextPath(): string {
  const next = new URLSearchParams(window.location.search).get("next") || "/";
  return /^\/(?![\/\\])/.test(next) && !next.startsWith("/login") ? next : "/";
}

export default function LoginPage() {
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  const handleSubmit = async (event: React.FormEvent) => {
    event.preventDefault();
    setBusy(true);
    setError(null);
    try {
      await signIn(email.trim(), password);
      window.location.assign(nextPath());
    } catch (err: any) {
      setError(err instanceof TypeError ? "Cannot reach the server. Check that the backend is running." : err.message);
      setBusy(false);
    }
  };

  const field =
    "w-full px-3 py-2.5 text-sm bg-surface border border-line-strong rounded-md text-ink focus:outline-none focus:border-accent";

  return (
    <main className="flex-1 min-h-screen flex items-center justify-center p-6">
      <form onSubmit={handleSubmit} className="w-full max-w-sm panel rounded-lg p-8 space-y-6">
        <div className="flex items-center gap-3">
          <BrandMark className="w-9 h-9 shrink-0" posts="fill-accent" />
          <div>
            <h1 className="font-display font-semibold text-2xl text-ink leading-none">{brand.name}</h1>
            <p className="text-sm text-muted mt-1">Sign in to your workspace</p>
          </div>
        </div>

        <div className="space-y-4">
          <div>
            <label htmlFor="email" className="block text-sm font-semibold text-ink-soft mb-1.5">Email</label>
            <input
              id="email"
              type="email"
              autoComplete="username"
              autoFocus
              required
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              className={field}
            />
          </div>
          <div>
            <label htmlFor="password" className="block text-sm font-semibold text-ink-soft mb-1.5">Password</label>
            <input
              id="password"
              type="password"
              autoComplete="current-password"
              required
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              className={field}
            />
          </div>
        </div>

        {error && (
          <p role="alert" className="text-sm text-danger bg-danger/10 border border-danger/25 rounded-md px-3 py-2">
            {error}
          </p>
        )}

        <button
          type="submit"
          disabled={busy}
          className="w-full px-5 py-2.5 text-sm font-semibold text-on-accent bg-accent hover:bg-accent-strong rounded-md transition disabled:opacity-50"
        >
          {busy ? "Signing in..." : "Sign in"}
        </button>
      </form>
    </main>
  );
}
