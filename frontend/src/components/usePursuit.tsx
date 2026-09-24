"use client";

import { useState } from "react";
import { Notice, PursuitNotice, type Pursuit } from "@/components/Notice";
import { fetchApi } from "@/lib/api";

type Target = { company_id: string } | { company_name: string };

/** Runs a pursuit from a list page and renders how it ended. */
export function usePursuit(onDone: () => Promise<void>) {
  const [running, setRunning] = useState<string | null>(null);
  const [result, setResult] = useState<Pursuit | null>(null);
  const [error, setError] = useState<string | null>(null);

  const pursue = async (target: Target) => {
    setRunning(Object.values(target)[0]);
    setResult(null);
    setError(null);
    try {
      setResult(await fetchApi("/accounts/pursue", { method: "POST", body: JSON.stringify(target) }));
      await onDone();
    } catch (err: any) {
      setError(err.message);
    } finally {
      setRunning(null);
    }
  };

  const outcome = (
    <>
      {error && <Notice tone="danger" onDismiss={() => setError(null)}>{error}</Notice>}
      {result && <PursuitNotice pursuit={result} onDismiss={() => setResult(null)} />}
    </>
  );

  return { running, pursue, outcome };
}
