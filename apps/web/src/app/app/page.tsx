"use client";

import Link from "next/link";
import { useEffect, useState } from "react";
import { ArrowRight, Calendar, CheckCircle2, Circle, Mail, Search, Sparkles } from "lucide-react";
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
  const [user, setUser] = useState<{ full_name: string; inbox_alias: string } | null>(null);
  const [profile, setProfile] = useState<{ credit_balance: number; plan_code: string } | null>(null);
  const [hasCv, setHasCv] = useState(false);
  const [kits, setKits] = useState<KitLite[]>([]);
  const [apps, setApps] = useState<AppSummary[]>([]);

  useEffect(() => {
    Promise.all([
      apiFetch<{ full_name: string; inbox_alias: string }>("/api/v1/auth/me"),
      apiFetch<{ credit_balance: number; plan_code: string }>("/api/v1/profile"),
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
    { label: "Tailored Resumes", count: kits.length, color: "bg-indigo-600" },
    { label: "Applied", count: appliedCount, color: "bg-sky-500" },
    { label: "Interviews / Assessments", count: interviewCount, color: "bg-emerald-500" },
    { label: "Offers", count: offerCount, color: "bg-amber-500" },
  ];
  const maxFunnel = Math.max(1, ...funnelSteps.map((s) => s.count));

  const checklist = [
    {
      done: hasCv,
      title: "Upload or build your Master Profile",
      desc: "Extract verified skills, work history, and projects with zero hallucinations.",
      href: "/app/resumes",
    },
    {
      done: kits.length > 0,
      title: "Tailor your first 1-page resume",
      desc: "Paste any job URL or search live multi-industry openings.",
      href: "/app/jobs",
    },
    {
      done: coverLetterCount > 0,
      title: "Generate a formal 1-page Cover Letter",
      desc: "Grounded in both the full JD and your tailored resume.",
      href: "/app/cover-letters",
    },
    {
      done: appliedCount > 0,
      title: "Track your first application",
      desc: "Download your Application Packet .zip and mark applied on Kanban.",
      href: "/app/applications",
    },
  ];
  const completedSteps = checklist.filter((c) => c.done).length;

  return (
    <div className="mx-auto max-w-6xl space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold">Welcome back, {user?.full_name || "there"}</h1>
          <p className="text-sm text-slate-500">
            Track your multi-industry job search funnel, tailored resumes, cover letters, and recruiter replies.
          </p>
        </div>
        <div className="flex flex-wrap gap-2">
          <Link
            href="/app/jobs"
            className="btn-brand inline-flex items-center gap-1.5 rounded-full px-5 py-2 text-sm font-semibold text-white"
          >
            <Search className="h-4 w-4" /> Search Multi-Industry Jobs
          </Link>
          <Link
            href="/app/resumes"
            className="inline-flex items-center gap-1.5 rounded-full border border-slate-300 bg-white px-4 py-2 text-sm font-semibold hover:bg-slate-50 dark:border-slate-700 dark:bg-slate-900"
          >
            <Sparkles className="h-4 w-4 text-indigo-600" /> Open Resume Studio
          </Link>
        </div>
      </div>

      {/* KPI Row */}
      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
        <div className="rounded-2xl border border-slate-200 bg-white p-5 dark:border-slate-800 dark:bg-slate-900">
          <div className="text-xs text-slate-500">Tailored Resumes</div>
          <div className="mt-1 text-3xl font-extrabold">{kits.length}</div>
        </div>
        <div className="rounded-2xl border border-slate-200 bg-white p-5 dark:border-slate-800 dark:bg-slate-900">
          <div className="text-xs text-slate-500">Cover Letters Written</div>
          <div className="mt-1 text-3xl font-extrabold text-indigo-600">{coverLetterCount}</div>
        </div>
        <div className="rounded-2xl border border-slate-200 bg-white p-5 dark:border-slate-800 dark:bg-slate-900">
          <div className="text-xs text-slate-500">Applied / Interviews</div>
          <div className="mt-1 text-3xl font-extrabold text-emerald-600">
            {appliedCount} / {interviewCount}
          </div>
        </div>
        <div className="rounded-2xl border border-slate-200 bg-white p-5 dark:border-slate-800 dark:bg-slate-900">
          <div className="text-xs text-slate-500">
            Credits ({(profile?.plan_code || "free").replace("_", " ").toUpperCase()})
          </div>
          <div className="mt-1 text-3xl font-extrabold text-amber-500">{profile?.credit_balance ?? 0}</div>
        </div>
      </div>

      {/* Conversion Funnel + Upcoming Follow-Ups */}
      <div className="grid gap-4 lg:grid-cols-12">
        <div className="space-y-3 rounded-2xl border border-slate-200 bg-white p-5 dark:border-slate-800 dark:bg-slate-900 lg:col-span-7">
          <div className="flex items-center justify-between">
            <h2 className="text-sm font-bold">Job Search Conversion Funnel</h2>
            <span className="text-xs text-slate-500">
              Interview rate: {appliedCount > 0 ? Math.round((interviewCount / appliedCount) * 100) : 0}%
            </span>
          </div>
          <div className="space-y-3">
            {funnelSteps.map((s) => (
              <div key={s.label} className="space-y-1">
                <div className="flex items-center justify-between text-xs">
                  <span className="font-medium text-slate-600 dark:text-slate-300">{s.label}</span>
                  <span className="font-bold">{s.count}</span>
                </div>
                <div className="h-2.5 overflow-hidden rounded-full bg-slate-100 dark:bg-slate-800">
                  <div
                    className={`h-full rounded-full ${s.color}`}
                    style={{ width: `${Math.max(4, Math.round((s.count / maxFunnel) * 100))}%` }}
                  />
                </div>
              </div>
            ))}
          </div>
        </div>

        <div className="space-y-3 rounded-2xl border border-slate-200 bg-white p-5 dark:border-slate-800 dark:bg-slate-900 lg:col-span-5">
          <div className="flex items-center justify-between">
            <h2 className="text-sm font-bold">Upcoming Follow-Ups</h2>
            <Link href="/app/applications" className="text-xs font-semibold text-indigo-600 hover:underline">
              Manage →
            </Link>
          </div>
          {followups.length === 0 ? (
            <div className="rounded-xl border border-dashed border-slate-200 p-6 text-center text-xs text-slate-500 dark:border-slate-800">
              No follow-up dates set yet. Add a follow-up reminder on any card in{" "}
              <Link href="/app/applications" className="font-semibold text-indigo-600 underline">
                Applications
              </Link>
              .
            </div>
          ) : (
            <div className="space-y-2">
              {followups.map((f) => (
                <div
                  key={f.match_id}
                  className="flex items-center justify-between rounded-xl bg-slate-50 px-3 py-2 text-xs dark:bg-slate-950/60"
                >
                  <div>
                    <div className="font-bold">{f.company}</div>
                    <div className="text-slate-500">{f.role}</div>
                  </div>
                  <span className="inline-flex items-center gap-1 rounded-full bg-amber-100 px-2.5 py-0.5 font-semibold text-amber-800 dark:bg-amber-950 dark:text-amber-300">
                    <Calendar className="h-3 w-3" />
                    {f.next_followup_at ? new Date(f.next_followup_at).toLocaleDateString() : ""}
                  </span>
                </div>
              ))}
            </div>
          )}
        </div>
      </div>

      {/* Smart Reply Inbox Banner */}
      <div className="flex flex-wrap items-center justify-between gap-4 rounded-2xl border border-indigo-200 bg-indigo-50/70 p-5 dark:border-indigo-900 dark:bg-indigo-950/30">
        <div className="flex items-center gap-3">
          <Mail className="h-6 w-6 text-indigo-600" />
          <div>
            <div className="text-xs font-semibold uppercase text-indigo-700 dark:text-indigo-300">
              Dedicated Smart Reply Inbox
            </div>
            <div className="font-mono-code text-sm font-semibold">{user?.inbox_alias || "provisioning..."}</div>
          </div>
        </div>
        <Link
          href="/app/inbox"
          className="inline-flex items-center gap-1.5 rounded-full bg-white px-4 py-2 text-xs font-semibold text-indigo-700 shadow-sm dark:bg-slate-900 dark:text-indigo-300"
        >
          Open Inbox <ArrowRight className="h-3.5 w-3.5" />
        </Link>
      </div>

      {/* Real Progress Onboarding Checklist */}
      <div className="space-y-3 rounded-2xl border border-slate-200 bg-white p-5 dark:border-slate-800 dark:bg-slate-900">
        <div className="flex items-center justify-between">
          <h2 className="text-sm font-bold">Getting Started Checklist</h2>
          <span className="rounded-full bg-emerald-100 px-2.5 py-0.5 text-xs font-bold text-emerald-700 dark:bg-emerald-950 dark:text-emerald-300">
            {completedSteps} / {checklist.length} completed
          </span>
        </div>
        <div className="grid gap-3 md:grid-cols-2 lg:grid-cols-4">
          {checklist.map((item) => (
            <Link
              key={item.title}
              href={item.href}
              className={`rounded-2xl border p-4 transition hover:border-indigo-400 ${
                item.done
                  ? "border-emerald-200 bg-emerald-50/40 dark:border-emerald-900/60 dark:bg-emerald-950/20"
                  : "border-slate-200 dark:border-slate-800"
              }`}
            >
              {item.done ? (
                <CheckCircle2 className="h-5 w-5 text-emerald-500" />
              ) : (
                <Circle className="h-5 w-5 text-slate-300" />
              )}
              <h3 className="mt-2 text-sm font-bold">{item.title}</h3>
              <p className="mt-1 text-xs text-slate-500">{item.desc}</p>
            </Link>
          ))}
        </div>
      </div>
    </div>
  );
}
