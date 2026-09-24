import Link from "next/link";
import { AlertTriangle, CheckCircle2, X } from "lucide-react";

const tones = {
  ok: "bg-ok/10 border-ok/25 text-ok",
  human: "bg-human/10 border-human/50 text-human-ink",
  danger: "bg-danger/10 border-danger/25 text-danger",
};

export function Notice({
  tone,
  children,
  onDismiss,
}: {
  tone: keyof typeof tones;
  children: React.ReactNode;
  onDismiss?: () => void;
}) {
  const Icon = tone === "ok" ? CheckCircle2 : AlertTriangle;
  return (
    <div
      role={tone === "danger" ? "alert" : "status"}
      className={`p-4 rounded-md border text-sm font-medium flex items-start gap-3 ${tones[tone]}`}
    >
      <Icon className="w-4 h-4 mt-0.5 shrink-0" />
      <div className="flex-1 min-w-0">{children}</div>
      {onDismiss && (
        <button onClick={onDismiss} aria-label="Dismiss" className="p-0.5 rounded hover:bg-ink/10">
          <X className="w-4 h-4" />
        </button>
      )}
    </div>
  );
}

/** Shown in place of a page whose data did not load, so that a failure never looks like an empty list. */
export function LoadError({ message }: { message: string }) {
  return (
    <Notice tone="danger">
      <p>This page could not be loaded. {message}</p>
      <button onClick={() => window.location.reload()} className="mt-2 underline font-semibold">
        Try again
      </button>
    </Notice>
  );
}

/** What the API returns after researching, scoring and drafting for one account. */
export interface Pursuit {
  status: "APPROVAL_REQUIRED" | "NEEDS_CONTACT";
  message: string;
  company_id: string;
  scoring: { fit_score: number; fit_classification: string };
}

export function PursuitNotice({ pursuit, onDismiss }: { pursuit: Pursuit; onDismiss: () => void }) {
  const { fit_classification, fit_score } = pursuit.scoring;
  return (
    <Notice tone="human" onDismiss={onDismiss}>
      <p>{pursuit.message}</p>
      <p className="mt-1 font-normal">
        Fit: {fit_classification.toLowerCase()} ({fit_score}/100).{" "}
        <Link href={`/accounts/${pursuit.company_id}`} className="underline font-semibold">
          Open the account
        </Link>
        {pursuit.status === "APPROVAL_REQUIRED" && (
          <>
            {" or "}
            <Link href="/approvals" className="underline font-semibold">
              review the draft
            </Link>
          </>
        )}
        .
      </p>
    </Notice>
  );
}
