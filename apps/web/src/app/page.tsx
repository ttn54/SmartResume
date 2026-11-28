import Link from "next/link";
import {
  ArrowRight,
  CheckCircle2,
  Cpu,
  FileDiff,
  Inbox,
  ShieldCheck,
  Sparkles,
  XCircle,
} from "lucide-react";
import { PublicNavbar } from "@/components/Navbar";

export default function HomePage() {
  return (
    <div className="min-h-screen">
      {/* Transparent Guarantee Strip (unlike countdown dark patterns) */}
      <div className="bg-slate-950 px-4 py-2 text-center text-xs font-medium text-slate-200">
        <span className="bg-gradient-to-r from-indigo-400 via-fuchsia-400 to-rose-400 bg-clip-text font-bold text-transparent">
          100% TRANSPARENT
        </span>{" "}
        · Public pricing · Zero hallucinated skills · Automatic +1 credit refund on failed or closed jobs ·{" "}
        <Link href="/pricing" className="underline hover:text-white">
          See Pricing
        </Link>
      </div>

      <PublicNavbar />

      {/* Hero Section */}
      <section className="relative overflow-hidden px-4 pb-20 pt-14">
        <div className="pointer-events-none absolute inset-x-0 top-0 -z-10 h-[520px] rounded-b-[120px] bg-gradient-to-b from-indigo-500/12 via-fuchsia-500/8 to-transparent dark:from-indigo-500/20" />
        <div className="mx-auto max-w-6xl text-center">
          <div className="mx-auto mb-5 inline-flex items-center gap-2 rounded-full border border-indigo-200 bg-white/90 px-4 py-1.5 text-xs font-semibold text-indigo-700 shadow-sm dark:border-indigo-900 dark:bg-slate-900 dark:text-indigo-300">
            <ShieldCheck className="h-3.5 w-3.5 text-emerald-500" />
            Zero-Hallucination ExperienceGraph · Public MCP Server (`/mcp`)
          </div>

          <h1 className="mx-auto max-w-4xl text-4xl font-bold tracking-tight sm:text-6xl">
            Stop Spray-and-Pray Bots.
            <br />
            <span className="bg-gradient-to-r from-indigo-600 via-fuchsia-500 to-rose-500 bg-clip-text text-transparent">
              Ship Verified, Interview-Ready Applications.
            </span>
          </h1>

          <p className="mx-auto mt-5 max-w-2xl text-base text-slate-600 dark:text-slate-300 sm:text-lg">
            SmartResume runs deterministic hard-filters (salary, visa, blocklist), tailors resumes strictly from your
            verified GitHub &amp; CV graph with side-by-side diffs, tracks replies in your dedicated inbox, and refunds
            credits automatically if any portal fails.
          </p>

          <div className="mt-8 flex flex-wrap items-center justify-center gap-3">
            <Link
              href="/start"
              className="btn-brand inline-flex items-center gap-2 rounded-full px-7 py-3.5 text-base font-semibold text-white transition"
            >
              Drop CV — Live Preview in 60s
              <ArrowRight className="h-4 w-4" />
            </Link>
            <Link
              href="/pricing"
              className="rounded-full border border-slate-300 bg-white px-6 py-3.5 text-base font-semibold text-slate-800 transition hover:bg-slate-50 dark:border-slate-700 dark:bg-slate-900 dark:text-slate-100 dark:hover:bg-slate-800"
            >
              View Transparent Pricing
            </Link>
          </div>

          {/* Live Split-Pane Match Evidence Preview Card */}
          <div className="mx-auto mt-14 grid max-w-5xl gap-5 rounded-3xl border border-slate-200/90 bg-white p-6 text-left shadow-xl dark:border-slate-800 dark:bg-slate-900 md:grid-cols-2">
            <div className="flex flex-col justify-between rounded-2xl bg-slate-50 p-5 dark:bg-slate-950/60">
              <div>
                <div className="flex items-center justify-between">
                  <span className="rounded-full bg-indigo-100 px-3 py-1 text-xs font-semibold text-indigo-700 dark:bg-indigo-950 dark:text-indigo-300">
                    Greenhouse · Tier 1 Direct ATS
                  </span>
                  <span className="rounded-full bg-emerald-100 px-3 py-1 text-xs font-bold text-emerald-700 dark:bg-emerald-950 dark:text-emerald-300">
                    94/100 Match
                  </span>
                </div>
                <h3 className="mt-3 text-xl font-bold">Backend Software Engineer — Billing</h3>
                <p className="text-sm font-medium text-slate-500">Stripe · Remote North America · $155k – $215k</p>
                <p className="mt-3 text-sm text-slate-600 dark:text-slate-300">
                  Build idempotent double-entry billing APIs in Python, FastAPI, PostgreSQL, Redis, and Docker.
                </p>
              </div>
              <div className="mt-4 flex flex-wrap gap-2">
                {["Python", "FastAPI", "PostgreSQL", "Redis", "Docker"].map((sk) => (
                  <span
                    key={sk}
                    className="rounded-full border border-emerald-200 bg-emerald-50 px-2.5 py-0.5 text-xs font-medium text-emerald-700 dark:border-emerald-900 dark:bg-emerald-950/50 dark:text-emerald-300"
                  >
                    ✓ {sk}
                  </span>
                ))}
                <span className="rounded-full border border-rose-200 bg-rose-50 px-2.5 py-0.5 text-xs font-medium text-rose-700 dark:border-rose-900 dark:bg-rose-950/50 dark:text-rose-300">
                  ✗ Kubernetes (flagged, never fabricated)
                </span>
              </div>
            </div>

            <div className="rounded-2xl border border-slate-200/80 p-5 dark:border-slate-800">
              <div className="flex items-center gap-2 text-xs font-bold uppercase tracking-wider text-indigo-600 dark:text-indigo-400">
                <Sparkles className="h-4 w-4" />
                Why SmartResume Matched This Role
              </div>
              <ul className="mt-4 space-y-2.5 text-sm">
                <li className="flex items-start gap-2.5">
                  <CheckCircle2 className="mt-0.5 h-4 w-4 shrink-0 text-emerald-500" />
                  <span>Deterministic Hard-Filter: Meets $120k salary floor &amp; Remote Canada visa rule.</span>
                </li>
                <li className="flex items-start gap-2.5">
                  <CheckCircle2 className="mt-0.5 h-4 w-4 shrink-0 text-emerald-500" />
                  <span>
                    Verified Citation: <code className="font-mono-code text-xs">Project: SmartResume Core (GitHub)</code>
                  </span>
                </li>
                <li className="flex items-start gap-2.5">
                  <CheckCircle2 className="mt-0.5 h-4 w-4 shrink-0 text-emerald-500" />
                  <span>Candidate Reply Alias active — verification codes forwarded immediately.</span>
                </li>
                <li className="flex items-start gap-2.5 text-slate-500">
                  <XCircle className="mt-0.5 h-4 w-4 shrink-0 text-rose-500" />
                  <span>DefenseCorp (Workday · Clearance Required) auto-blocked before spending credits.</span>
                </li>
              </ul>
            </div>
          </div>
        </div>
      </section>

      {/* 4 Core Differentiator Bento */}
      <section className="mx-auto max-w-6xl px-4 pb-20">
        <div className="grid gap-5 md:grid-cols-2">
          <div className="rounded-3xl border border-slate-200 bg-white p-7 dark:border-slate-800 dark:bg-slate-900">
            <FileDiff className="h-7 w-7 text-indigo-600" />
            <h2 className="mt-3 text-xl font-bold">Verified Side-by-Side Resume Diffs</h2>
            <p className="mt-2 text-sm text-slate-600 dark:text-slate-300">
              Never send generic AI slop. Every tailored bullet cites a real ExperienceGraph or GitHub node, with live
              PDF, DOCX, TXT, and hosted `/r/slug` exports.
            </p>
          </div>
          <div className="rounded-3xl border border-slate-200 bg-white p-7 dark:border-slate-800 dark:bg-slate-900">
            <ShieldCheck className="h-7 w-7 text-emerald-600" />
            <h2 className="mt-3 text-xl font-bold">3-Tier Hybrid Apply + Auto-Refund Ledger</h2>
            <p className="mt-2 text-sm text-slate-600 dark:text-slate-300">
              Direct Greenhouse/Lever APIs, auditable proof receipts, and clean Chrome Extension handoff for Workday &amp;
              CAPTCHAs — with automatic +1 credit refund on any handoff or failure.
            </p>
          </div>
          <div className="rounded-3xl border border-slate-200 bg-white p-7 dark:border-slate-800 dark:bg-slate-900">
            <Inbox className="h-7 w-7 text-fuchsia-600" />
            <h2 className="mt-3 text-xl font-bold">Dedicated Smart Reply Inbox</h2>
            <p className="mt-2 text-sm text-slate-600 dark:text-slate-300">
              Every email to your `@mail.smartresume.dev` alias forwards instantly to your real inbox while AI tags
              Interviews, Assessments, and Rejections to update your Kanban automatically.
            </p>
          </div>
          <div className="rounded-3xl border border-slate-200 bg-white p-7 dark:border-slate-800 dark:bg-slate-900">
            <Cpu className="h-7 w-7 text-amber-500" />
            <h2 className="mt-3 text-xl font-bold">Agent-Native MCP Server (`/mcp`)</h2>
            <p className="mt-2 text-sm text-slate-600 dark:text-slate-300">
              Drive your entire job hunt from ChatGPT, Claude, Cursor, or Antigravity via our built-in Streamable HTTP
              MCP server and `/llms.txt`.
            </p>
          </div>
        </div>
      </section>
    </div>
  );
}
