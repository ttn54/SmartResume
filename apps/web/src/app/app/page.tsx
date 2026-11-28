"use client";

import Link from "next/link";
import { useEffect, useState } from "react";
import { ArrowRight, CheckCircle2, Mail, Sparkles } from "lucide-react";
import { apiFetch } from "@/lib/api";

export default function DashboardPage() {
  const [user, setUser] = useState<{ full_name: string; inbox_alias: string } | null>(null);
  const [profile, setProfile] = useState<{ credit_balance: number; plan_code: string } | null>(null);
  const [apps, setApps] = useState<Array<{ status: string }>>([]);
  const [seeding, setSeeding] = useState(false);

  const load = async () => {
    const [u, p, a] = await Promise.all([
      apiFetch<{ full_name: string; inbox_alias: string }>("/api/v1/auth/me"),
      apiFetch<{ credit_balance: number; plan_code: string }>("/api/v1/profile"),
      apiFetch<Array<{ status: string }>>("/api/v1/applications"),
    ]);
    setUser(u);
    setProfile(p);
    setApps(a);
  };

  useEffect(() => {
    load().catch(() => undefined);
  }, []);

  const syncLive = async () => {
    setSeeding(true);
    await apiFetch("/api/v1/jobs/sync-live", {
      method: "POST",
      body: JSON.stringify({ per_board_limit: 8 }),
    });
    await apiFetch("/api/v1/jobs");
    await load();
    setSeeding(false);
  };

  const countStatus = (s: string) => apps.filter((a) => a.status === s).length;

  return (
    <div className="mx-auto max-w-6xl space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold">Welcome back, {user?.full_name || "Builder"}</h1>
          <p className="text-sm text-slate-500">
            Your fact-grounded career swarm is active. Credits never expire and auto-refund on failure.
          </p>
        </div>
        <button
          onClick={syncLive}
          disabled={seeding}
          className="btn-brand inline-flex items-center gap-2 rounded-full px-5 py-2 text-sm font-semibold text-white"
        >
          <Sparkles className="h-4 w-4" />
          {seeding ? "Syncing Live Boards..." : "Sync Live ATS Boards"}
        </button>
      </div>

      {/* KPI Row */}
      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
        <div className="rounded-2xl border border-slate-200 bg-white p-5 dark:border-slate-800 dark:bg-slate-900">
          <div className="text-xs text-slate-500">Total Matched Jobs</div>
          <div className="mt-1 text-3xl font-extrabold">{apps.length}</div>
        </div>
        <div className="rounded-2xl border border-slate-200 bg-white p-5 dark:border-slate-800 dark:bg-slate-900">
          <div className="text-xs text-slate-500">Pending Review</div>
          <div className="mt-1 text-3xl font-extrabold text-amber-500">{countStatus("PENDING_REVIEW")}</div>
        </div>
        <div className="rounded-2xl border border-slate-200 bg-white p-5 dark:border-slate-800 dark:bg-slate-900">
          <div className="text-xs text-slate-500">Submitted / Interviews</div>
          <div className="mt-1 text-3xl font-extrabold text-emerald-600">
            {countStatus("SUBMITTED")} / {countStatus("INTERVIEW")}
          </div>
        </div>
        <div className="rounded-2xl border border-slate-200 bg-white p-5 dark:border-slate-800 dark:bg-slate-900">
          <div className="text-xs text-slate-500">Non-Expiring Credits ({profile?.plan_code || "free"})</div>
          <div className="mt-1 text-3xl font-extrabold text-indigo-600">{profile?.credit_balance ?? 0}</div>
        </div>
      </div>

      {/* Smart Reply Inbox Card */}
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

      {/* Quick Start Checklist */}
      <div className="grid gap-4 md:grid-cols-3">
        {[
          {
            title: "1. Build Verified ExperienceGraph",
            desc: "Upload PDF/DOCX CV or sync your GitHub repos so zero skills are ever hallucinated.",
            href: "/app/resumes",
          },
          {
            title: "2. Configure Hard-Filters & Visa Matrix",
            desc: "Block unwanted companies, set salary floors, and protect your credits from bad matches.",
            href: "/app/preferences",
          },
          {
            title: "3. Inspect Diffs in Review Queue",
            desc: "Approve tailored resumes & Answer Library responses with 1 click + R2 proof receipts.",
            href: "/app/review-queue",
          },
        ].map((card) => (
          <Link
            key={card.title}
            href={card.href}
            className="rounded-2xl border border-slate-200 bg-white p-5 transition hover:border-indigo-400 dark:border-slate-800 dark:bg-slate-900"
          >
            <CheckCircle2 className="h-5 w-5 text-emerald-500" />
            <h3 className="mt-2 font-bold">{card.title}</h3>
            <p className="mt-1 text-xs text-slate-500">{card.desc}</p>
          </Link>
        ))}
      </div>
    </div>
  );
}
