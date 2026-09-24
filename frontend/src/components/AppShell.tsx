"use client";

import { useEffect, useState } from "react";
import { usePathname, useRouter } from "next/navigation";
import { getSession, type Session } from "@/lib/api";
import { Sidebar } from "@/components/Sidebar";

/** Shows the app to signed-in people and sends everyone else to the login page. */
export function AppShell({ children }: { children: React.ReactNode }) {
  const pathname = usePathname();
  const router = useRouter();
  const [session, setSession] = useState<Session | null>(null);
  const isLogin = pathname === "/login";

  useEffect(() => {
    const current = getSession();
    setSession(current);
    if (!current && !isLogin) router.replace(`/login?next=${encodeURIComponent(pathname)}`);
  }, [pathname, isLogin, router]);

  if (isLogin) return <>{children}</>;
  if (!session) return null;

  return (
    <>
      <Sidebar session={session} />
      <main className="flex-1 min-w-0 ml-60 px-10 py-8 min-h-screen">{children}</main>
    </>
  );
}
