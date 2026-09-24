"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import { usePathname } from "next/navigation";
import {
  LayoutDashboard,
  Kanban,
  CheckCircle2,
  Building2,
  Users,
  Send,
  Calendar,
  FileSpreadsheet,
  BarChart3,
  Bot,
  ShieldCheck,
  Award,
  Activity,
  Layers,
  LogOut,
} from "lucide-react";
import { DATA_CHANGED, fetchApi, signOut, type Session } from "@/lib/api";
import { brand } from "@/lib/brand";
import { BrandMark } from "@/components/BrandMark";

const navGroups = [
  {
    label: "Pursue",
    items: [
      { name: "Dashboard", href: "/", icon: LayoutDashboard },
      { name: "Pipeline", href: "/pipeline", icon: Kanban },
      { name: "Accounts", href: "/accounts", icon: Building2 },
      { name: "Contacts", href: "/contacts", icon: Users },
    ],
  },
  {
    label: "Engage",
    items: [
      { name: "Approvals", href: "/approvals", icon: CheckCircle2 },
      { name: "Outreach", href: "/outreach", icon: Send },
      { name: "Cadences", href: "/workflows", icon: Layers },
      { name: "Meetings", href: "/meetings", icon: Calendar },
    ],
  },
  {
    label: "Agents",
    items: [
      { name: "Live stream", href: "/stream", icon: Activity },
      { name: "Agent registry", href: "/agents", icon: Bot },
      { name: "Evaluation", href: "/evaluation", icon: Award },
    ],
  },
  {
    label: "Data",
    items: [
      { name: "Excel import", href: "/excel", icon: FileSpreadsheet },
      { name: "Analytics", href: "/analytics", icon: BarChart3 },
      { name: "Audit trail", href: "/audit", icon: ShieldCheck },
    ],
  },
];

const roleNames: Record<string, string> = {
  ADMIN: "Workspace admin",
  SALES_MANAGER: "Sales manager",
  REVIEWER: "Reviewer",
  SALES_REP: "Sales rep",
};

interface AiMode {
  mode: "live" | "offline";
  provider: string;
  model: string | null;
}

export function Sidebar({ session }: { session: Session }) {
  const pathname = usePathname();
  const [pendingApprovals, setPendingApprovals] = useState(0);
  const [aiMode, setAiMode] = useState<AiMode | null>(null);

  useEffect(() => {
    fetchApi("/agents/mode").then(setAiMode).catch(() => setAiMode(null));
  }, []);

  useEffect(() => {
    const refresh = () =>
      fetchApi("/approvals?status=PENDING")
        .then((items) => setPendingApprovals(items.length))
        .catch(() => setPendingApprovals(0));
    refresh();
    window.addEventListener(DATA_CHANGED, refresh);
    return () => window.removeEventListener(DATA_CHANGED, refresh);
  }, [pathname]);

  return (
    <aside className="w-60 h-screen bg-rail text-rail-text flex flex-col fixed left-0 top-0 z-40">
      <div className="px-5 pt-6 pb-5 flex items-center gap-3">
        <BrandMark className="w-8 h-8 shrink-0" posts="fill-on-accent" />
        <div>
          <p className="font-display font-semibold text-xl text-on-accent leading-none">{brand.name}</p>
          <p className="text-xs mt-1">{brand.product}</p>
        </div>
      </div>

      <nav className="flex-1 px-3 pb-4 overflow-y-auto space-y-4">
        {navGroups.map((group) => (
          <div key={group.label}>
            <p className="px-3 mb-1 text-xs text-rail-text/80">{group.label}</p>
            {group.items.map((item) => {
              const isActive = item.href === "/" ? pathname === "/" : pathname.startsWith(item.href);
              const Icon = item.icon;
              const showCount = item.href === "/approvals" && pendingApprovals > 0;
              return (
                <Link
                  key={item.href}
                  href={item.href}
                  aria-current={isActive ? "page" : undefined}
                  className={`flex items-center gap-3 px-3 py-2 rounded-md text-sm transition-colors focus-visible:outline-human ${
                    isActive
                      ? "bg-rail-raised text-on-accent font-semibold"
                      : "hover:bg-rail-raised/50 hover:text-on-accent"
                  }`}
                >
                  <Icon className="w-4 h-4 shrink-0" />
                  <span className="flex-1">{item.name}</span>
                  {showCount && (
                    <span
                      className="min-w-5 px-1.5 text-center text-xs font-semibold leading-5 rounded bg-human text-ink"
                      title={`${pendingApprovals} drafts waiting for approval`}
                    >
                      {pendingApprovals}
                    </span>
                  )}
                </Link>
              );
            })}
          </div>
        ))}
      </nav>

      {aiMode && (
        <div className="px-5 py-3 border-t border-rail-raised text-xs">
          {aiMode.mode === "live" ? (
            <p>
              AI model: <span className="text-on-accent break-words">{aiMode.model}</span>
            </p>
          ) : (
            <p>
              <span className="text-on-accent font-semibold">No AI model connected.</span> Text is built from your
              imported data and templates.
            </p>
          )}
        </div>
      )}

      <div className="px-5 py-4 border-t border-rail-raised flex items-center gap-3">
        <div className="w-8 h-8 rounded-full bg-rail-raised flex items-center justify-center text-sm font-semibold text-on-accent">
          {session.name.charAt(0)}
        </div>
        <div className="flex-1 min-w-0">
          <p className="text-sm font-semibold text-on-accent leading-tight truncate">{session.name.replace(/\s*\(.*\)$/, "")}</p>
          <p className="text-xs mt-0.5">{roleNames[session.role] || session.role}</p>
        </div>
        <button
          onClick={() => signOut()}
          title="Sign out"
          aria-label="Sign out"
          className="p-1.5 rounded-md hover:bg-rail-raised hover:text-on-accent transition-colors focus-visible:outline-human"
        >
          <LogOut className="w-4 h-4" />
        </button>
      </div>
    </aside>
  );
}
