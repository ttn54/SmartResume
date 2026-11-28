"use client";

import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import { useEffect, useState } from "react";
import {
  BookOpenCheck,
  Briefcase,
  CreditCard,
  FileCheck2,
  FileText,
  Inbox,
  Kanban,
  LayoutDashboard,
  LogOut,
  MessageSquareCode,
  Settings,
  SlidersHorizontal,
  Sparkles,
  Wand2,
} from "lucide-react";
import { ThemeToggle } from "@/components/Navbar";
import { apiFetch, setStoredToken } from "@/lib/api";

const NAV_ITEMS = [
  { href: "/app", label: "Dashboard", icon: LayoutDashboard },
  { href: "/app/jobs", label: "Job Search", icon: Briefcase },
  { href: "/app/review-queue", label: "Review Queue", icon: FileCheck2 },
  { href: "/app/applications", label: "Applications", icon: Kanban },
  { href: "/app/inbox", label: "Smart Inbox", icon: Inbox },
  { href: "/app/resumes", label: "Resume Studio", icon: FileText },
  { href: "/app/cover-letters", label: "Cover Letters", icon: Wand2 },
  { href: "/app/answer-library", label: "Answer Library", icon: BookOpenCheck },
  { href: "/app/interview", label: "Interview Coach", icon: MessageSquareCode },
  { href: "/app/preferences", label: "Preferences", icon: SlidersHorizontal },
  { href: "/app/billing", label: "Billing & Credits", icon: CreditCard },
  { href: "/app/settings", label: "Account Settings", icon: Settings },
];

export default function AppWorkspaceLayout({ children }: { children: React.ReactNode }) {
  const pathname = usePathname();
  const router = useRouter();
  const [userEmail, setUserEmail] = useState<string>("");
  const [credits, setCredits] = useState<number | null>(null);
  const [checked, setChecked] = useState(false);

  useEffect(() => {
    apiFetch<{ email: string }>("/api/v1/auth/me")
      .then((u) => {
        setUserEmail(u.email);
        return apiFetch<{ credit_balance: number }>("/api/v1/profile");
      })
      .then((p) => {
        setCredits(p.credit_balance);
        setChecked(true);
      })
      .catch(() => {
        setChecked(true);
        router.replace("/login");
      });
  }, [router]);

  const logout = async () => {
    await apiFetch("/api/v1/auth/logout", { method: "POST" }).catch(() => undefined);
    setStoredToken(null);
    router.push("/login");
  };

  if (!checked) {
    return (
      <div className="flex min-h-screen items-center justify-center text-sm text-slate-500">
        Loading SmartResume workspace...
      </div>
    );
  }

  return (
    <div className="flex min-h-screen">
      {/* Persistent 11-Module Left Sidebar */}
      <aside className="sticky top-0 flex h-screen w-64 shrink-0 flex-col border-r border-slate-200 bg-white p-4 dark:border-slate-800 dark:bg-slate-950">
        <div className="flex items-center justify-between px-2 pb-4">
          <Link href="/" className="flex items-center gap-2 text-lg font-bold">
            <span className="inline-flex h-8 w-8 items-center justify-center rounded-full bg-indigo-600 text-white">
              <Sparkles className="h-4 w-4" />
            </span>
            <span>
              Smart<span className="text-indigo-600 dark:text-indigo-400">Resume</span>
            </span>
          </Link>
          <ThemeToggle />
        </div>

        <nav className="flex-1 space-y-1 overflow-y-auto">
          {NAV_ITEMS.map(({ href, label, icon: Icon }) => {
            const active = pathname === href;
            return (
              <Link
                key={href}
                href={href}
                className={`flex items-center gap-2.5 rounded-xl px-3 py-2 text-sm font-medium transition ${
                  active
                    ? "bg-indigo-600 text-white shadow-sm"
                    : "text-slate-600 hover:bg-slate-100 dark:text-slate-300 dark:hover:bg-slate-900"
                }`}
              >
                <Icon className="h-4 w-4 shrink-0" />
                <span>{label}</span>
              </Link>
            );
          })}
        </nav>

        <div className="mt-4 rounded-2xl border border-slate-200 bg-slate-50 p-3 dark:border-slate-800 dark:bg-slate-900">
          <div className="flex items-center justify-between text-xs">
            <span className="text-slate-500">Credits</span>
            <span className="rounded-full bg-emerald-100 px-2 py-0.5 font-bold text-emerald-700 dark:bg-emerald-950 dark:text-emerald-300">
              {credits ?? 0} left
            </span>
          </div>
          <div className="mt-1 truncate text-xs text-slate-500">{userEmail}</div>
          <button
            onClick={logout}
            className="mt-2.5 flex w-full items-center justify-center gap-1.5 rounded-lg border border-slate-200 py-1.5 text-xs font-medium text-slate-600 hover:bg-white dark:border-slate-700 dark:text-slate-300 dark:hover:bg-slate-800"
          >
            <LogOut className="h-3.5 w-3.5" /> Log out
          </button>
        </div>
      </aside>

      {/* Main Content */}
      <main className="flex-1 overflow-y-auto p-6 lg:p-8">{children}</main>
    </div>
  );
}
