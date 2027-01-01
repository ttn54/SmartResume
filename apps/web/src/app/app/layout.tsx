"use client";

import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import { useEffect, useState } from "react";
import {
  BookOpenCheck,
  Briefcase,
  CreditCard,
  FileText,
  Inbox,
  Kanban,
  LayoutDashboard,
  LogOut,
  Menu,
  MessageSquareCode,
  Plus,
  Settings,
  SlidersHorizontal,
  Wand2,
  X,
} from "lucide-react";
import { BrandMark } from "@/components/BrandMark";
import { ThemeToggle } from "@/components/Navbar";
import { OnboardingModal } from "@/components/OnboardingModal";
import { UpgradeModal } from "@/components/UpgradeModal";
import { apiFetch, setStoredToken } from "@/lib/api";
import { resetSessionCache } from "@/lib/session";

const NAV_GROUPS = [
  {
    title: "Overview",
    items: [{ href: "/app", label: "Dashboard", icon: LayoutDashboard }],
  },
  {
    title: "Career Studio",
    items: [
      { href: "/app/resumes", label: "Resume Studio", icon: FileText },
      { href: "/app/cover-letters", label: "Cover Letters", icon: Wand2 },
      { href: "/app/interview", label: "Interview Coach", icon: MessageSquareCode },
      { href: "/app/answer-library", label: "Answer Library", icon: BookOpenCheck },
    ],
  },
  {
    title: "Pipeline",
    items: [
      { href: "/app/jobs", label: "Job Search", icon: Briefcase },
      { href: "/app/applications", label: "Applications", icon: Kanban },
      { href: "/app/inbox", label: "Reply Assistant", icon: Inbox },
    ],
  },
  {
    title: "Account",
    items: [
      { href: "/app/preferences", label: "Preferences", icon: SlidersHorizontal },
      { href: "/app/billing", label: "Billing", icon: CreditCard },
      { href: "/app/settings", label: "Settings", icon: Settings },
    ],
  },
];

const ALL_NAV_ITEMS = NAV_GROUPS.flatMap((g) => g.items);

export default function AppWorkspaceLayout({ children }: { children: React.ReactNode }) {
  const pathname = usePathname();
  const router = useRouter();
  const [userEmail, setUserEmail] = useState<string>("");
  const [fullName, setFullName] = useState<string>("");
  const [planCode, setPlanCode] = useState<string>("free");
  const [checked, setChecked] = useState(false);
  const [mobileOpen, setMobileOpen] = useState(false);
  const [onboardingOpen, setOnboardingOpen] = useState(false);
  const [onboardingStartReview, setOnboardingStartReview] = useState(false);
  const [initialGraph, setInitialGraph] = useState<Record<string, unknown> | null>(null);
  const [onboardingChecked, setOnboardingChecked] = useState(false);

  const refreshProfile = () => {
    apiFetch<{ plan_code?: string; full_name?: string }>("/api/v1/profile")
      .then((p) => {
        if (p.plan_code) setPlanCode(p.plan_code);
        if (p.full_name) setFullName(p.full_name);
      })
      .catch(() => undefined);
  };

  useEffect(() => {
    let activeEmail = "";
    apiFetch<{ email: string; full_name?: string }>("/api/v1/auth/me")
      .then((u) => {
        activeEmail = u.email;
        setUserEmail(u.email);
        setFullName(u.full_name || "");
        return apiFetch<{ plan_code?: string; full_name?: string }>("/api/v1/profile");
      })
      .then((p) => {
        setPlanCode(p.plan_code || "free");
        if (p.full_name) setFullName(p.full_name);
        setChecked(true);

        if (onboardingChecked || typeof window === "undefined") return;
        setOnboardingChecked(true);

        const params = new URLSearchParams(window.location.search);
        const paramMode = params.get("onboarding");
        const dismissKey = `sr_onboarding_done_${activeEmail.toLowerCase()}`;
        const dismissed = window.localStorage.getItem(dismissKey) === "1";

        if (paramMode === "1" || paramMode === "review" || !dismissed) {
          apiFetch<{ has_cv?: boolean; graph?: Record<string, unknown> }>("/api/v1/experience-graph/meta")
            .then((meta) => {
              if (paramMode === "review" && meta.has_cv) {
                setInitialGraph(meta.graph || null);
                setOnboardingStartReview(true);
                setOnboardingOpen(true);
              } else if (paramMode === "1" || (!meta.has_cv && !dismissed)) {
                setInitialGraph(meta.graph || null);
                setOnboardingStartReview(Boolean(meta.has_cv));
                setOnboardingOpen(true);
              }
            })
            .catch(() => undefined);
        }
      })
      .catch(() => {
        setChecked(true);
        const current =
          typeof window !== "undefined"
            ? `${window.location.pathname}${window.location.search}`
            : pathname || "/app";
        const loginTarget =
          current && current !== "/app"
            ? `/login?next=${encodeURIComponent(current)}`
            : "/login";
        router.replace(loginTarget);
      });
  }, [pathname, router, onboardingChecked]);

  const finishOnboarding = (markDone: boolean) => {
    setOnboardingOpen(false);
    if (typeof window !== "undefined") {
      if (markDone && userEmail) {
        window.localStorage.setItem(`sr_onboarding_done_${userEmail.toLowerCase()}`, "1");
      }
      if (window.location.search.includes("onboarding=")) {
        window.history.replaceState({}, "", window.location.pathname);
      }
    }
    refreshProfile();
  };

  useEffect(() => {
    setMobileOpen(false);
  }, [pathname]);

  const logout = async () => {
    await apiFetch("/api/v1/auth/logout", { method: "POST" }).catch(() => undefined);
    setStoredToken(null);
    resetSessionCache();
    router.push("/login");
  };

  if (!checked) {
    return (
      <div className="flex min-h-screen items-center justify-center bg-[#fafafa] text-xs font-medium text-zinc-500 dark:bg-[#09090b] dark:text-zinc-400">
        Loading workspace...
      </div>
    );
  }

  const activeNav = ALL_NAV_ITEMS.find((i) => i.href === pathname) || { label: "Workspace" };
  const isPro = planCode.startsWith("pro") || planCode.startsWith("power");
  const planBadge = isPro ? "Pro" : "Free Beta";
  const initials = (fullName || userEmail || "U")
    .split(/[\s@]+/)
    .filter(Boolean)
    .slice(0, 2)
    .map((s) => s[0]?.toUpperCase() || "")
    .join("");

  const sidebarContent = (
    <div className="flex h-full flex-col">
      {/* Brand Row */}
      <div className="flex h-14 items-center justify-between border-b border-zinc-200/80 px-4 dark:border-zinc-800/80">
        <Link href="/" className="flex items-center gap-2 text-sm font-semibold tracking-tight text-zinc-950 dark:text-white">
          <BrandMark size={22} />
          <span>SmartResume</span>
          <span className="rounded-md border border-emerald-200 bg-emerald-50 px-1.5 py-0.5 text-[10px] font-semibold uppercase tracking-wider text-emerald-700 dark:border-emerald-900/70 dark:bg-emerald-950/50 dark:text-emerald-300">
            Beta
          </span>
        </Link>
        <button
          type="button"
          onClick={() => setMobileOpen(false)}
          className="rounded-md p-1 text-zinc-500 hover:bg-zinc-100 lg:hidden dark:hover:bg-zinc-800"
          aria-label="Close navigation"
        >
          <X className="h-4 w-4" />
        </button>
      </div>

      {/* Grouped Navigation */}
      <nav className="flex-1 space-y-5 overflow-y-auto px-3 py-4">
        {NAV_GROUPS.map((group) => (
          <div key={group.title}>
            <div className="px-2.5 pb-1.5 text-[10px] font-semibold uppercase tracking-wider text-zinc-400 dark:text-zinc-500">
              {group.title}
            </div>
            <div className="space-y-0.5">
              {group.items.map(({ href, label, icon: Icon }) => {
                const active = pathname === href;
                return (
                  <Link
                    key={href}
                    href={href}
                    className={`flex items-center gap-2.5 rounded-md px-2.5 py-1.5 text-[13px] transition ${
                      active
                        ? "bg-zinc-100 font-semibold text-zinc-950 dark:bg-zinc-800/90 dark:text-white"
                        : "font-medium text-zinc-600 hover:bg-zinc-100/70 hover:text-zinc-950 dark:text-zinc-400 dark:hover:bg-zinc-900 dark:hover:text-zinc-100"
                    }`}
                  >
                    <Icon
                      className={`h-4 w-4 shrink-0 ${
                        active ? "text-zinc-950 dark:text-white" : "text-zinc-400 dark:text-zinc-500"
                      }`}
                    />
                    <span>{label}</span>
                  </Link>
                );
              })}
            </div>
          </div>
        ))}
      </nav>

      {/* Account Footer */}
      <div className="border-t border-zinc-200/80 p-3 dark:border-zinc-800/80">
        <Link
          href="/app/billing"
          className="mb-2.5 flex items-center justify-between rounded-lg border border-zinc-200 bg-zinc-50/80 px-3 py-2 text-xs transition hover:border-zinc-300 dark:border-zinc-800 dark:bg-zinc-900/70 dark:hover:border-zinc-700"
        >
          <span className="font-medium text-zinc-600 dark:text-zinc-400">{planBadge} Plan</span>
          <span className="font-mono-code text-[11px] font-semibold text-emerald-700 dark:text-emerald-400">
            {isPro ? "Unlimited" : "Billing"}
          </span>
        </Link>
        <div className="flex items-center justify-between gap-2 px-1">
          <div className="flex min-w-0 items-center gap-2">
            <span className="inline-flex h-7 w-7 shrink-0 items-center justify-center rounded-md border border-zinc-200 bg-zinc-100 text-[11px] font-semibold text-zinc-700 dark:border-zinc-700 dark:bg-zinc-800 dark:text-zinc-200">
              {initials}
            </span>
            <div className="min-w-0">
              <div className="truncate text-xs font-medium text-zinc-900 dark:text-zinc-100">
                {fullName || "Account"}
              </div>
              <div className="truncate text-[11px] text-zinc-500">{userEmail}</div>
            </div>
          </div>
          <button
            onClick={logout}
            title="Sign out"
            className="inline-flex h-7 w-7 shrink-0 items-center justify-center rounded-md text-zinc-400 transition hover:bg-zinc-100 hover:text-zinc-900 dark:hover:bg-zinc-800 dark:hover:text-white"
          >
            <LogOut className="h-3.5 w-3.5" />
          </button>
        </div>
      </div>
    </div>
  );

  return (
    <div className="flex min-h-screen flex-col bg-[#fafafa] dark:bg-[#09090b] lg:flex-row">
      {/* Mobile Slide-Over Drawer */}
      {mobileOpen && (
        <div className="fixed inset-0 z-50 flex lg:hidden">
          <div
            className="fixed inset-0 bg-zinc-950/50 backdrop-blur-xs"
            onClick={() => setMobileOpen(false)}
          />
          <aside className="relative z-10 flex h-full w-64 max-w-[85vw] flex-col border-r border-zinc-200 bg-white shadow-xl dark:border-zinc-800 dark:bg-[#111114]">
            {sidebarContent}
          </aside>
        </div>
      )}

      {/* Persistent Desktop Left Sidebar */}
      <aside className="sticky top-0 hidden h-screen w-60 shrink-0 flex-col border-r border-zinc-200/80 bg-white lg:flex dark:border-zinc-800/80 dark:bg-[#111114]">
        {sidebarContent}
      </aside>

      {/* Main Column with Enterprise Top Header Bar */}
      <div className="flex min-w-0 flex-1 flex-col">
        <header className="sticky top-0 z-30 flex h-14 items-center justify-between border-b border-zinc-200/80 bg-white/90 px-4 backdrop-blur-md sm:px-6 dark:border-zinc-800/80 dark:bg-[#09090b]/90">
          <div className="flex items-center gap-3">
            <button
              type="button"
              onClick={() => setMobileOpen(true)}
              className="inline-flex h-8 w-8 items-center justify-center rounded-md border border-zinc-200 text-zinc-700 hover:bg-zinc-100 lg:hidden dark:border-zinc-800 dark:text-zinc-200 dark:hover:bg-zinc-800"
              aria-label="Open navigation menu"
            >
              <Menu className="h-4 w-4" />
            </button>
            <div className="flex items-center gap-2 text-xs text-zinc-400">
              <span className="hidden sm:inline">Workspace</span>
              <span className="hidden sm:inline">/</span>
              <span className="text-[13px] font-semibold text-zinc-950 dark:text-white">{activeNav.label}</span>
            </div>
          </div>

          <div className="flex items-center gap-2">
            <Link
              href="/app/billing"
              className="hidden items-center gap-1.5 rounded-md border border-zinc-200 bg-zinc-50 px-2.5 py-1 text-xs font-medium text-zinc-700 transition hover:border-zinc-300 sm:inline-flex dark:border-zinc-800 dark:bg-zinc-900 dark:text-zinc-300"
            >
              <span className="h-1.5 w-1.5 rounded-full bg-emerald-500" />
              <span>{planBadge} Plan</span>
            </Link>
            <Link
              href="/app/resumes"
              className="btn-brand inline-flex items-center gap-1.5 rounded-lg px-3 py-1.5 text-xs font-medium"
            >
              <Plus className="h-3.5 w-3.5" />
              <span className="hidden sm:inline">New Tailored Resume</span>
              <span className="sm:hidden">Tailor</span>
            </Link>
            <ThemeToggle />
          </div>
        </header>

        <main className="min-w-0 flex-1 overflow-y-auto p-4 sm:p-6 lg:p-8">{children}</main>
      </div>
      <UpgradeModal />
      <OnboardingModal
        open={onboardingOpen}
        userEmail={userEmail}
        initialFullName={fullName}
        initialGraph={initialGraph}
        startAtReview={onboardingStartReview}
        onDismiss={() => finishOnboarding(true)}
        onCompleted={() => finishOnboarding(true)}
      />
    </div>
  );
}
