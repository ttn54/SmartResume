import Link from "next/link";
import {
  Archive,
  ArrowRight,
  CheckCircle2,
  FileDiff,
  Inbox,
  Puzzle,
  ShieldCheck,
  Sparkles,
  XCircle,
} from "lucide-react";
import { PublicNavbar } from "@/components/Navbar";

export default function HomePage() {
  return (
    <div className="min-h-screen">
      {/* Transparent Guarantee Strip */}
      <div className="bg-slate-950 px-4 py-2 text-center text-xs font-medium text-slate-200">
        <span className="bg-gradient-to-r from-indigo-400 via-fuchsia-400 to-rose-400 bg-clip-text font-bold text-transparent">
          FACT-GROUNDED AI FOR EVERY INDUSTRY
        </span>{" "}
        · Zero hallucinated skills · Strict 1-page PDF auto-fit · Transparent pricing ·{" "}
        <Link href="/pricing" className="underline hover:text-white">
          See Pricing
        </Link>
      </div>

      <PublicNavbar />

      {/* Hero Section */}
      <section className="relative overflow-hidden px-4 pb-16 pt-14">
        <div className="pointer-events-none absolute inset-x-0 top-0 -z-10 h-[520px] rounded-b-[120px] bg-gradient-to-b from-indigo-500/12 via-fuchsia-500/8 to-transparent dark:from-indigo-500/20" />
        <div className="mx-auto max-w-6xl text-center">
          <div className="mx-auto mb-5 inline-flex items-center gap-2 rounded-full border border-indigo-200 bg-white/90 px-4 py-1.5 text-xs font-semibold text-indigo-700 shadow-sm dark:border-indigo-900 dark:bg-slate-900 dark:text-indigo-300">
            <ShieldCheck className="h-3.5 w-3.5 text-emerald-500" />
            Built for Tech, Retail &amp; Ops, Healthcare, Finance, Trades &amp; New Grads
          </div>

          <h1 className="mx-auto max-w-4xl text-4xl font-bold tracking-tight sm:text-6xl">
            One Verified Profile.
            <br />
            <span className="bg-gradient-to-r from-indigo-600 via-fuchsia-500 to-rose-500 bg-clip-text text-transparent">
              Tailored 1-Page Resumes &amp; Cover Letters in 60s.
            </span>
          </h1>

          <p className="mx-auto mt-5 max-w-2xl text-base text-slate-600 dark:text-slate-300 sm:text-lg">
            Paste any job URL or search live openings. SmartResume rewrites your real bullets to match the job
            description without ever inventing fake skills, auto-fits a crisp 1-page PDF + formal cover letter, and
            guides your applications with a 1-click Chrome Extension.
          </p>

          <div className="mt-8 flex flex-wrap items-center justify-center gap-3">
            <Link
              href="/start"
              className="btn-brand inline-flex items-center gap-2 rounded-full px-7 py-3.5 text-base font-semibold text-white transition"
            >
              Try Free Live Demo (60s)
              <ArrowRight className="h-4 w-4" />
            </Link>
            <Link
              href="/tools"
              className="rounded-full border border-slate-300 bg-white px-6 py-3.5 text-base font-semibold text-slate-800 transition hover:bg-slate-50 dark:border-slate-700 dark:bg-slate-900 dark:text-slate-100 dark:hover:bg-slate-800"
            >
              Free ATS &amp; Cover Letter Tools
            </Link>
          </div>

          {/* Before / After Multi-Industry Comparison Card */}
          <div className="mx-auto mt-14 grid max-w-5xl gap-5 rounded-3xl border border-slate-200/90 bg-white p-6 text-left shadow-xl dark:border-slate-800 dark:bg-slate-900 md:grid-cols-2">
            <div className="rounded-2xl bg-slate-50 p-5 dark:bg-slate-950/60">
              <div className="flex items-center justify-between">
                <span className="rounded-full bg-slate-200 px-3 py-1 text-xs font-semibold text-slate-700 dark:bg-slate-800 dark:text-slate-300">
                  Before — Generic Resume
                </span>
                <span className="rounded-full bg-amber-100 px-3 py-1 text-xs font-bold text-amber-800 dark:bg-amber-950 dark:text-amber-300">
                  ATS 54/100
                </span>
              </div>
              <p className="mt-4 text-xs font-semibold uppercase tracking-wide text-slate-400">
                Original Master CV Bullet
              </p>
              <p className="mt-1.5 rounded-xl border border-slate-200 bg-white p-3 text-sm text-slate-500 line-through dark:border-slate-800 dark:bg-slate-900">
                Helped restock store shelves, checked inventory counts, and assisted customers on the sales floor.
              </p>
              <p className="mt-4 text-xs font-semibold uppercase tracking-wide text-slate-400">
                Honest Gap Analysis (Never Fabricated)
              </p>
              <div className="mt-2 flex flex-wrap gap-1.5">
                <span className="inline-flex items-center gap-1 rounded-full border border-rose-200 bg-rose-50 px-2.5 py-0.5 text-xs font-medium text-rose-700 dark:border-rose-900 dark:bg-rose-950/50 dark:text-rose-300">
                  <XCircle className="h-3 w-3" /> Forklift Certification (flagged honestly)
                </span>
              </div>
            </div>

            <div className="rounded-2xl border border-indigo-200 bg-indigo-50/40 p-5 dark:border-indigo-900 dark:bg-indigo-950/20">
              <div className="flex items-center justify-between">
                <span className="inline-flex items-center gap-1 rounded-full bg-indigo-600 px-3 py-1 text-xs font-semibold text-white">
                  <Sparkles className="h-3 w-3" /> After — Tailored 1-Page Packet
                </span>
                <span className="rounded-full bg-emerald-100 px-3 py-1 text-xs font-bold text-emerald-700 dark:bg-emerald-950 dark:text-emerald-300">
                  ATS 91/100 (+37)
                </span>
              </div>
              <p className="mt-4 text-xs font-semibold uppercase tracking-wide text-indigo-600 dark:text-indigo-400">
                Fact-Grounded Rewrite (Cited to Your Experience)
              </p>
              <p className="mt-1.5 rounded-xl border border-indigo-200 bg-white p-3 text-sm font-medium text-slate-900 dark:border-indigo-900 dark:bg-slate-900 dark:text-slate-100">
                Executed overnight <strong>replenishment</strong> and cycle-count <strong>inventory accuracy</strong>{" "}
                checks while proactively guiding 60+ daily shoppers to boost floor-set readiness.
              </p>
              <div className="mt-4 flex flex-wrap gap-1.5">
                {["Inventory Accuracy", "Replenishment", "Order Fulfillment", "Customer Experience"].map((sk) => (
                  <span
                    key={sk}
                    className="inline-flex items-center gap-1 rounded-full border border-emerald-200 bg-emerald-50 px-2.5 py-0.5 text-xs font-medium text-emerald-700 dark:border-emerald-900 dark:bg-emerald-950/50 dark:text-emerald-300"
                  >
                    <CheckCircle2 className="h-3 w-3" /> {sk}
                  </span>
                ))}
              </div>
            </div>
          </div>
        </div>
      </section>

      {/* 4 Core Value Pillars */}
      <section className="mx-auto max-w-6xl px-4 pb-16">
        <div className="grid gap-5 md:grid-cols-2">
          <div className="rounded-3xl border border-slate-200 bg-white p-7 dark:border-slate-800 dark:bg-slate-900">
            <FileDiff className="h-7 w-7 text-indigo-600" />
            <h2 className="mt-3 text-xl font-bold">Inline Resume Editor &amp; Live ATS Checklist</h2>
            <p className="mt-2 text-sm text-slate-600 dark:text-slate-300">
              Switch between 4 distinct templates (LaTeX SWE, Harvard, Modern Indigo, Classic Slate), tweak any bullet
              inline with 3 AI rewrite options, and watch your ATS score update live on a guaranteed 1-page PDF.
            </p>
          </div>
          <div className="rounded-3xl border border-slate-200 bg-white p-7 dark:border-slate-800 dark:bg-slate-900">
            <Archive className="h-7 w-7 text-emerald-600" />
            <h2 className="mt-3 text-xl font-bold">Paste Any Job URL → Complete Application Packet</h2>
            <p className="mt-2 text-sm text-slate-600 dark:text-slate-300">
              Drop any LinkedIn, Greenhouse, Lever, or company career URL to auto-extract the JD and download a 1-click{" "}
              <code>.zip</code> packet containing your tailored Resume PDF, DOCX, formal 1-page Cover Letter PDF, and
              pre-filled Screening Answers.
            </p>
          </div>
          <div className="rounded-3xl border border-slate-200 bg-white p-7 dark:border-slate-800 dark:bg-slate-900">
            <Puzzle className="h-7 w-7 text-fuchsia-600" />
            <h2 className="mt-3 text-xl font-bold">Guided 1-Click Apply + Chrome Extension</h2>
            <p className="mt-2 text-sm text-slate-600 dark:text-slate-300">
              No risky spam bots that get your email blacklisted. Open the real job portal, autofill Workday,
              Greenhouse, Lever, and LinkedIn fields from your Answer Library, and track every application on your Kanban
              board.
            </p>
          </div>
          <div className="rounded-3xl border border-slate-200 bg-white p-7 dark:border-slate-800 dark:bg-slate-900">
            <Inbox className="h-7 w-7 text-amber-500" />
            <h2 className="mt-3 text-xl font-bold">Smart Reply Inbox &amp; Job-Linked Interview Coach</h2>
            <p className="mt-2 text-sm text-slate-600 dark:text-slate-300">
              Forward recruiter replies automatically while AI drafts responses and updates your Kanban stage, then
              practice spoken STAR mock interviews grounded in the exact job description and resume you submitted.
            </p>
          </div>
        </div>
      </section>

      {/* Footer with Required Legal & SEO Links */}
      <footer className="border-t border-slate-200 bg-white py-8 dark:border-slate-800 dark:bg-slate-950">
        <div className="mx-auto flex max-w-6xl flex-wrap items-center justify-between gap-4 px-4 text-xs text-slate-500">
          <div>© {new Date().getFullYear()} SmartResume · Fact-Grounded AI Career Platform</div>
          <div className="flex flex-wrap items-center gap-5">
            <Link href="/start" className="hover:text-indigo-600">
              60s Live Demo
            </Link>
            <Link href="/tools" className="hover:text-indigo-600">
              Free Tools
            </Link>
            <Link href="/pricing" className="hover:text-indigo-600">
              Pricing
            </Link>
            <Link href="/privacy" className="hover:text-indigo-600">
              Privacy Policy
            </Link>
            <Link href="/terms" className="hover:text-indigo-600">
              Terms of Service
            </Link>
          </div>
        </div>
      </footer>
    </div>
  );
}
