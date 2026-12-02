"use client";

import Link from "next/link";
import { useEffect, useState } from "react";
import { ArrowRight, Calendar, CheckCircle2, Circle, FileText, Mail, Search } from "lucide-react";
import { apiFetch } from "@/lib/api";

interface AppSummary {
  match_id: string;
  company: string;
  role: string;
  status: string;
  next_followup_at?: string | null;
}

interface KitLite {
  id: string;
  cover_letter_text?: string | null;
}

export default function DashboardPage() {
  const [user, setUser] = useState<{ full_name: string } | null>(null);
  const [profile, setProfile] = useState<{ plan_code: string } | null>(null);
  const [hasCv, setHasCv] = useState(false);
  const [kits, setKits] = useState<KitLite[]>([]);
  const [apps, setApps] = useState<AppSummary[]>([]);

  useEffect(() => {
    Promise.all([
      apiFetch<{ full_name: string }>("/api/v1/auth/me"),
      apiFetch<{ plan_code: string }>("/api/v1/profile"),
      apiFetch<{ has_cv: boolean }>("/api/v1/experience-graph/meta").catch(() => ({ has_cv: false })),
      apiFetch<KitLite[]>("/api/v1/kits").catch(() => []),
      apiFetch<AppSummary[]>("/api/v1/applications").catch(() => []),
    ])
      .then(([u, p, meta, kitList, appList]) => {
        setUser(u);
        setProfile(p);
        setHasCv(Boolean(meta.has_cv));
        setKits(kitList);
        setApps(appList);
      })
      .catch(() => undefined);
  }, []);

  const appliedCount = apps.filter((a) =>
    ["SUBMITTED", "ASSESSMENT", "INTERVIEW", "OFFER"].includes(a.status)
  ).length;
  const interviewCount = apps.filter((a) => ["ASSESSMENT", "INTERVIEW", "OFFER"].includes(a.status)).length;
  const offerCount = apps.filter((a) => a.status === "OFFER").length;
  const coverLetterCount = kits.filter((k) => Boolean(k.cover_letter_text)).length;
  const followups = apps.filter((a) => Boolean(a.next_followup_at)).slice(0, 4);

  const funnelSteps = [
    { label: "Tailored Resumes", count: kits.length },
    { label: "Applications Submitted", count: appliedCount },
    { label: "Interviews / Assessments", count: interviewCount },
    { label: "Offers Received", count: offerCount },
  ];
  const maxFunnel = Math.max(1, ...funnelSteps.map((s) => s.count));

  const checklist = [
    {
      done: hasCv,
      title: "Upload Master Profile",
      desc: "Extract verified skills, experience, and projects into your graph.",
      href: "/app/resumes",
    },
    {
      done: kits.length > 0,
      title: "Tailor First 1-Page Resume",
      desc: "Paste any job URL or search live openings across industries.",
      href: "/app/jobs",
    },
    {
      done: coverLetterCount > 0,
      title: "Generate Cover Letter",
      desc: "Create a formal 1-page PDF & DOCX grounded in the job description.",
      href: "/app/cover-letters",
    },
    {
      done: appliedCount > 0,
      title: "Track First Application",
      desc: "Export your 5-file Application Packet .zip and update Kanban.",
      href: "/app/applications",
    },
  ];
  const completedSteps = checklist.filter((c) => c.done).length;
  const rawPlan = profile?.plan_code || "free";
  const isPro = rawPlan.startsWith("pro") || rawPlan.startsWith("power");
  const planDisplay = isPro ? "PRO" : "FREE";

  return (
    <div className="mx-auto max-w-6xl space-y-6">
      {/* Header Row */}
      <div className="flex flex-wrap items-end justify-between gap-4 border-b border-zinc-200 pb-5 dark:border-zinc-800">
        <div>
          <h1 className="text-2xl font-semibold tracking-tight text-zinc-950 dark:text-white">
            Welcome back, {user?.full_name || "there"}
          </h1>
          <p className="mt-1 text-xs text-zinc-500 dark:text-zinc-400">
            Monitor tailored kits, application funnel metrics, and upcoming follow-ups.
          </p>
        </div>
        <div className="flex flex-wrap gap-2">
          <Link
            href="/app/jobs"
            className="btn-brand inline-flex items-center gap-1.5 rounded-lg px-4 py-2 text-xs font-medium"
          >
            <Search className="h-3.5 w-3.5" /> Search Jobs
          </Link>
          <Link
            href="/app/resumes"
            className="inline-flex items-center gap-1.5 rounded-lg border border-zinc-300 bg-white px-4 py-2 text-xs font-medium text-zinc-800 transition hover:bg-zinc-50 dark:border-zinc-700 dark:bg-zinc-900 dark:text-zinc-200 dark:hover:bg-zinc-800"
          >
            <FileText className="h-3.5 w-3.5" /> Resume Studio
          </Link>
        </div>
      </div>

      {/* Architectural KPI Strip */}
      <div className="grid grid-cols-2 divide-y divide-zinc-200 overflow-hidden rounded-xl border border-zinc-200 bg-white dark:divide-zinc-800 dark:border-zinc-800 dark:bg-[#111114] lg:grid-cols-4 lg:divide-x lg:divide-y-0">
        <div className="p-5">
          <div className="text-xs font-medium text-zinc-500">Tailored Resumes</div>
          <div className="mt-2 font-mono-code text-2xl font-semibold tabular-nums text-zinc-950 dark:text-white">
            {kits.length}
          </div>
        </div>
        <div className="p-5">
          <div className="text-xs font-medium text-zinc-500">Cover Letters</div>
          <div className="mt-2 font-mono-code text-2xl font-semibold tabular-nums text-zinc-950 dark:text-white">
            {coverLetterCount}
          </div>
        </div>
        <div className="p-5">
          <div className="text-xs font-medium text-zinc-500">Applied / Interviews</div>
          <div className="mt-2 font-mono-code text-2xl font-semibold tabular-nums text-zinc-950 dark:text-white">
            {appliedCount} <span className="text-zinc-300 dark:text-zinc-700">/</span> {interviewCount}
          </div>
        </div>
        <Link href="/app/billing" className="block p-5 transition hover:bg-zinc-50/70 dark:hover:bg-zinc-900/40">
          <div className="flex items-center justify-between text-xs font-medium text-zinc-500">
            <span>Active Plan</span>
            <span className="rounded border border-zinc-200 bg-zinc-50 px-1.5 py-0.5 font-mono-code text-[10px] font-semibold text-zinc-700 dark:border-zinc-700 dark:bg-zinc-800 dark:text-zinc-300">
              {planDisplay}
            </span>
          </div>
          <div className="mt-2 text-lg font-semibold tracking-tight text-zinc-950 dark:text-white">
            {isPro ? "Unlimited" : "Free Beta"}
          </div>
        </Link>
      </div>

      {/* Conversion Funnel + Upcoming Follow-Ups */}
      <div className="grid gap-5 lg:grid-cols-12">
        <div className="space-y-4 rounded-xl border border-zinc-200 bg-white p-5 dark:border-zinc-800 dark:bg-[#111114] lg:col-span-7">
          <div className="flex items-center justify-between">
            <h2 className="text-sm font-semibold text-zinc-950 dark:text-white">Conversion Funnel</h2>
            <span className="font-mono-code text-xs tabular-nums text-zinc-500">
              Interview rate: {appliedCount > 0 ? Math.round((interviewCount / appliedCount) * 100) : 0}%
            </span>
          </div>
          <div className="space-y-3.5">
            {funnelSteps.map((s) => (
              <div key={s.label} className="space-y-1.5">
                <div className="flex items-center justify-between text-xs">
                  <span className="font-medium text-zinc-600 dark:text-zinc-400">{s.label}</span>
                  <span className="font-mono-code font-semibold tabular-nums text-zinc-950 dark:text-white">
                    {s.count}
                  </span>
                </div>
                <div className="h-2 overflow-hidden rounded-sm bg-zinc-100 dark:bg-zinc-800">
                  <div
                    className="h-full rounded-sm bg-zinc-900 dark:bg-zinc-200"
                    style={{ width: `${s.count === 0 ? 2 : Math.max(4, Math.round((s.count / maxFunnel) * 100))}%` }}
                  />
                </div>
              </div>
            ))}
          </div>
        </div>

        <div className="space-y-3 rounded-xl border border-zinc-200 bg-white p-5 dark:border-zinc-800 dark:bg-[#111114] lg:col-span-5">
          <div className="flex items-center justify-between">
            <h2 className="text-sm font-semibold text-zinc-950 dark:text-white">Upcoming Follow-Ups</h2>
            <Link
              href="/app/applications"
              className="text-xs font-medium text-blue-600 hover:underline dark:text-blue-400"
            >
              View Pipeline
            </Link>
          </div>
          {followups.length === 0 ? (
            <div className="rounded-lg border border-dashed border-zinc-200 p-6 text-center text-xs text-zinc-500 dark:border-zinc-800">
              No follow-up dates scheduled. Add reminders on any application card in{" "}
              <Link href="/app/applications" className="font-medium text-zinc-900 underline dark:text-zinc-200">
                Applications
              </Link>
              .
            </div>
          ) : (
            <div className="divide-y divide-zinc-100 rounded-lg border border-zinc-200/80 dark:divide-zinc-800 dark:border-zinc-800">
              {followups.map((f) => (
                <div key={f.match_id} className="flex items-center justify-between px-3 py-2.5 text-xs">
                  <div className="min-w-0">
                    <div className="truncate font-semibold text-zinc-900 dark:text-zinc-100">{f.company}</div>
                    <div className="truncate text-zinc-500">{f.role}</div>
                  </div>
                  <span className="inline-flex shrink-0 items-center gap-1 rounded-md border border-amber-200 bg-amber-50 px-2 py-0.5 font-mono-code text-[11px] font-medium text-amber-800 dark:border-amber-900/60 dark:bg-amber-950/40 dark:text-amber-300">
                    <Calendar className="h-3 w-3" />
                    {f.next_followup_at ? new Date(f.next_followup_at).toLocaleDateString() : ""}
                  </span>
                </div>
              ))}
            </div>
          )}
        </div>
      </div>

      {/* Onboarding Checklist */}
      <div className="space-y-3 rounded-xl border border-zinc-200 bg-white p-5 dark:border-zinc-800 dark:bg-[#111114]">
        <div className="flex items-center justify-between">
          <h2 className="text-sm font-semibold text-zinc-950 dark:text-white">Workspace Readiness</h2>
          <span className="font-mono-code text-xs tabular-nums text-zinc-500">
            {completedSteps} / {checklist.length} completed
          </span>
        </div>
        <div className="grid gap-3 md:grid-cols-2 lg:grid-cols-4">
          {checklist.map((item) => (
            <Link
              key={item.title}
              href={item.href}
              className={`rounded-lg border p-4 transition hover:border-zinc-400 dark:hover:border-zinc-600 ${
                item.done
                  ? "border-emerald-200/80 bg-emerald-50/30 dark:border-emerald-900/50 dark:bg-emerald-950/15"
                  : "border-zinc-200 bg-zinc-50/40 dark:border-zinc-800 dark:bg-zinc-950/30"
              }`}
            >
              {item.done ? (
                <CheckCircle2 className="h-4 w-4 text-emerald-600 dark:text-emerald-400" />
              ) : (
                <Circle className="h-4 w-4 text-zinc-300 dark:text-zinc-700" />
              )}
              <h3 className="mt-2.5 text-[13px] font-semibold text-zinc-950 dark:text-white">{item.title}</h3>
              <p className="mt-1 text-xs leading-relaxed text-zinc-500 dark:text-zinc-400">{item.desc}</p>
            </Link>
          ))}
        </div>
      </div>

      {/* AI Reply Assistant Strip */}
      <div className="flex flex-wrap items-center justify-between gap-4 rounded-xl border border-zinc-200 bg-white px-5 py-4 dark:border-zinc-800 dark:bg-[#111114]">
        <div className="flex items-center gap-3">
          <span className="inline-flex h-8 w-8 items-center justify-center rounded-lg border border-zinc-200 bg-zinc-50 text-zinc-700 dark:border-zinc-800 dark:bg-zinc-900 dark:text-zinc-300">
            <Mail className="h-4 w-4" />
          </span>
          <div>
            <div className="text-[11px] font-medium uppercase tracking-wider text-zinc-500">AI Reply Assistant</div>
            <div className="text-xs font-medium text-zinc-900 dark:text-zinc-100">
              Paste any recruiter email to auto-update Applications Kanban and draft a tailored reply.
            </div>
          </div>
        </div>
        <Link
          href="/app/inbox"
          className="inline-flex items-center gap-1.5 rounded-lg border border-zinc-300 bg-white px-3.5 py-1.5 text-xs font-medium text-zinc-800 transition hover:bg-zinc-50 dark:border-zinc-700 dark:bg-zinc-900 dark:text-zinc-200 dark:hover:bg-zinc-800"
        >
          Open Reply Assistant <ArrowRight className="h-3.5 w-3.5" />
        </Link>
      </div>
    </div>
  );
}
