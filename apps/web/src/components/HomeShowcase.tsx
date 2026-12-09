"use client";

import Link from "next/link";
import { useState } from "react";
import {
  ArrowRight,
  BookOpenCheck,
  Briefcase,
  Check,
  CheckCircle2,
  FileText,
  Globe,
  Inbox,
  Kanban,
  MessageSquareCode,
  Mic,
  Sparkles,
  Wand2,
  X,
} from "lucide-react";
import { useIsSignedIn } from "@/lib/session";

type DemoTemplate = "latex_swe" | "harvard" | "modern" | "classic";
type DemoRole = "swe" | "retail";

const TEMPLATE_OPTIONS: Array<{ id: DemoTemplate; label: string; dot: string }> = [
  { id: "latex_swe", label: "LaTeX SWE", dot: "bg-slate-900 dark:bg-zinc-200" },
  { id: "harvard", label: "Harvard", dot: "bg-neutral-800 dark:bg-zinc-400" },
  { id: "modern", label: "Modern", dot: "bg-indigo-600" },
  { id: "classic", label: "Classic", dot: "bg-slate-600" },
];

const HERO_EXAMPLES: Record<
  DemoRole,
  {
    tabLabel: string;
    name: string;
    contact: string;
    targetRole: string;
    company: string;
    atsBefore: number;
    atsAfter: number;
    skillsLabel: string;
    skillsValue: string;
    expTitle: string;
    expCompany: string;
    expDate: string;
    originalBullet: string;
    tailoredParts: Array<{ text: string; bold?: boolean }>;
    secondBullet: string;
    education: string;
    certification: string;
    matchedKeywords: string[];
    honestGap: string;
  }
> = {
  swe: {
    tabLabel: "Software Engineer",
    name: "Minh Nguyen",
    contact: "Vancouver, BC | (604) 555-0192 | minh@example.com | github.com/minhdev",
    targetRole: "Backend Engineer",
    company: "Northstar Cloud",
    atsBefore: 58,
    atsAfter: 92,
    skillsLabel: "Languages & Cloud",
    skillsValue: "Python, TypeScript, FastAPI, PostgreSQL, Redis, Docker",
    expTitle: "Software Engineer",
    expCompany: "CloudFlow Inc.",
    expDate: "May 2024 - Present",
    originalBullet:
      "Built Python and FastAPI backend services using PostgreSQL and Redis that cut API latency by 42% for 25k users.",
    tailoredParts: [
      { text: "Engineered async " },
      { text: "Python", bold: true },
      { text: " and " },
      { text: "FastAPI", bold: true },
      { text: " microservices backed by " },
      { text: "PostgreSQL", bold: true },
      { text: " and Redis, reducing API latency by " },
      { text: "42%", bold: true },
      { text: " across 25k active users." },
    ],
    secondBullet: "Automated Docker CI/CD test pipelines across 4 staging environments.",
    education: "B.Sc. Computer Science, Simon Fraser University (GPA 3.8)",
    certification: "AWS Certified Developer - Associate",
    matchedKeywords: ["Python", "FastAPI", "PostgreSQL", "Redis", "Docker"],
    honestGap: "Kubernetes (flagged as gap, never added)",
  },
  retail: {
    tabLabel: "Retail & Operations",
    name: "Jordan Lee",
    contact: "Burnaby, BC | (604) 555-0148 | jordan.lee@example.com",
    targetRole: "Operations Specialist",
    company: "WestCoast Athletics",
    atsBefore: 54,
    atsAfter: 90,
    skillsLabel: "Operations & Floor",
    skillsValue: "Inventory Management, Replenishment, Order Fulfillment, POS Systems",
    expTitle: "Sales & Operations Associate",
    expCompany: "Pacific Sporting Goods",
    expDate: "Jan 2024 - Present",
    originalBullet:
      "Restocked shelves, ran inventory counts at 99% accuracy across 3 departments, and helped 60+ daily customers on the floor.",
    tailoredParts: [
      { text: "Executed daily " },
      { text: "replenishment", bold: true },
      { text: " and " },
      { text: "inventory accuracy", bold: true },
      { text: " counts at " },
      { text: "99%", bold: true },
      { text: " across 3 departments while assisting 60+ customers per shift." },
    ],
    secondBullet: "Processed POS checkouts and seasonal floor-set resets ahead of weekend promotions.",
    education: "Diploma in Business Operations, Langara College",
    certification: "Occupational First Aid Level 1",
    matchedKeywords: ["Replenishment", "Inventory Accuracy", "POS Systems", "Customer Experience"],
    honestGap: "Forklift Certification (flagged as gap, never added)",
  },
};

export function HeroActions() {
  const signedIn = useIsSignedIn();

  return (
    <div className="mt-7 flex flex-wrap items-center gap-3">
      <Link
        href="/start"
        className="btn-brand inline-flex items-center gap-2 rounded-lg px-5 py-2.5 text-sm font-medium"
      >
        Try Free in 60 Seconds
        <ArrowRight className="h-4 w-4" />
      </Link>
      {signedIn ? (
        <Link
          href="/app"
          className="inline-flex items-center gap-2 rounded-lg border border-zinc-300 bg-white px-5 py-2.5 text-sm font-medium text-zinc-800 transition hover:bg-zinc-50 dark:border-zinc-700 dark:bg-zinc-900 dark:text-zinc-200 dark:hover:bg-zinc-800"
        >
          Open Workspace
        </Link>
      ) : (
        <Link
          href="/signup"
          className="inline-flex items-center gap-2 rounded-lg border border-zinc-300 bg-white px-5 py-2.5 text-sm font-medium text-zinc-800 transition hover:bg-zinc-50 dark:border-zinc-700 dark:bg-zinc-900 dark:text-zinc-200 dark:hover:bg-zinc-800"
        >
          Create Free Account
        </Link>
      )}
      <Link
        href="/tools"
        className="px-2 py-1.5 text-xs font-medium text-zinc-500 underline-offset-4 transition hover:text-zinc-900 hover:underline dark:text-zinc-400 dark:hover:text-zinc-100"
      >
        or run Free ATS Scanner
      </Link>
    </div>
  );
}

export function HeroResumeDemo() {
  const [roleKey, setRoleKey] = useState<DemoRole>("swe");
  const [template, setTemplate] = useState<DemoTemplate>("latex_swe");
  const [view, setView] = useState<"resume" | "diff">("resume");

  const ex = HERO_EXAMPLES[roleKey];
  const isSerif = template === "latex_swe" || template === "harvard";

  const headerClass =
    template === "modern"
      ? "rounded-md border-l-4 border-indigo-600 bg-indigo-50/90 px-3 py-2 text-left"
      : template === "classic"
        ? "border-t-4 border-slate-700 pt-2 pb-1.5 text-left border-b border-slate-300"
        : template === "harvard"
          ? "border-b-4 border-double border-neutral-900 pb-2 text-center"
          : "pb-1.5 text-center";

  const headingClass =
    template === "modern"
      ? "bg-slate-50 px-1.5 py-0.5 text-[9px] font-bold uppercase tracking-wider text-indigo-700 border-b border-indigo-600"
      : template === "harvard"
        ? "text-[9px] font-bold uppercase tracking-widest text-neutral-900 border-b-2 border-double border-neutral-900 pb-0.5"
        : template === "classic"
          ? "text-[9px] font-bold uppercase tracking-wider text-slate-700 border-b border-slate-300 pb-0.5"
          : "text-[9px] font-bold uppercase tracking-wider text-slate-900 border-b border-slate-900 pb-0.5";

  const nameColor =
    template === "modern"
      ? "text-indigo-700"
      : template === "classic"
        ? "text-slate-800"
        : "text-slate-950";

  return (
    <div className="overflow-hidden rounded-2xl border border-zinc-200 bg-white shadow-md dark:border-zinc-800 dark:bg-[#111114]">
      {/* Top Interactive Controls */}
      <div className="flex flex-wrap items-center justify-between gap-2 border-b border-zinc-200 bg-zinc-50/90 px-3.5 py-2.5 dark:border-zinc-800 dark:bg-zinc-900/70">
        <div className="flex items-center gap-1 rounded-lg border border-zinc-200 bg-white p-0.5 text-[11px] dark:border-zinc-700 dark:bg-zinc-950">
          {(["swe", "retail"] as DemoRole[]).map((key) => (
            <button
              key={key}
              type="button"
              onClick={() => setRoleKey(key)}
              className={`rounded-md px-2 py-1 font-medium transition ${
                roleKey === key
                  ? "bg-zinc-950 text-white dark:bg-white dark:text-zinc-950"
                  : "text-zinc-600 hover:text-zinc-950 dark:text-zinc-400 dark:hover:text-white"
              }`}
            >
              {HERO_EXAMPLES[key].tabLabel}
            </button>
          ))}
        </div>

        <div className="flex items-center gap-2 font-mono-code text-[11px] tabular-nums">
          <span className="text-zinc-500">ATS</span>
          <span className="text-zinc-400">{ex.atsBefore}</span>
          <span className="text-zinc-400">→</span>
          <span className="rounded bg-emerald-500/15 px-1.5 py-0.5 font-semibold text-emerald-700 dark:text-emerald-400">
            {ex.atsAfter} (+{ex.atsAfter - ex.atsBefore})
          </span>
        </div>
      </div>

      {/* Template Switcher + View Toggle */}
      <div className="flex flex-wrap items-center justify-between gap-2 border-b border-zinc-200/80 px-3.5 py-2 dark:border-zinc-800/80">
        <div className="flex flex-wrap items-center gap-1">
          {TEMPLATE_OPTIONS.map((tpl) => (
            <button
              key={tpl.id}
              type="button"
              onClick={() => {
                setTemplate(tpl.id);
                setView("resume");
              }}
              className={`inline-flex items-center gap-1 rounded-md px-2 py-1 text-[11px] font-medium transition ${
                template === tpl.id && view === "resume"
                  ? "bg-zinc-900 text-white dark:bg-zinc-100 dark:text-zinc-950"
                  : "border border-zinc-200 bg-white text-zinc-600 hover:bg-zinc-50 dark:border-zinc-800 dark:bg-zinc-900 dark:text-zinc-300"
              }`}
            >
              <span className={`h-1.5 w-1.5 rounded-full ${tpl.dot}`} />
              {tpl.label}
            </button>
          ))}
        </div>

        <div className="flex items-center gap-1 text-[11px]">
          <button
            type="button"
            onClick={() => setView("resume")}
            className={`rounded-md px-2 py-1 font-medium transition ${
              view === "resume"
                ? "bg-indigo-50 text-indigo-700 dark:bg-indigo-950/60 dark:text-indigo-300"
                : "text-zinc-500 hover:text-zinc-900 dark:hover:text-zinc-200"
            }`}
          >
            1-Page Preview
          </button>
          <button
            type="button"
            onClick={() => setView("diff")}
            className={`rounded-md px-2 py-1 font-medium transition ${
              view === "diff"
                ? "bg-emerald-50 text-emerald-700 dark:bg-emerald-950/60 dark:text-emerald-300"
                : "text-zinc-500 hover:text-zinc-900 dark:hover:text-zinc-200"
            }`}
          >
            Fact-Check Diff
          </button>
        </div>
      </div>

      {/* Main Preview Body */}
      <div className="bg-zinc-100/70 p-3.5 dark:bg-zinc-950/60">
        {view === "resume" ? (
          <div
            className={`rounded-lg border border-zinc-200 bg-white p-4 text-zinc-900 shadow-xs ${
              isSerif ? "font-serif" : "font-sans"
            }`}
          >
            <div className={headerClass}>
              <div className={`text-[15px] font-bold tracking-tight ${nameColor}`}>{ex.name}</div>
              <div className="mt-0.5 text-[9.5px] text-slate-600">{ex.contact}</div>
            </div>

            <div className="mt-2.5 space-y-2.5 text-[10.5px] leading-snug">
              <div>
                <div className={headingClass}>Skills</div>
                <p className="mt-1 text-slate-800">
                  <strong className="font-semibold">{ex.skillsLabel}:</strong> {ex.skillsValue}
                </p>
              </div>

              <div>
                <div className={headingClass}>Experience</div>
                <div className="mt-1 flex items-baseline justify-between gap-2 font-semibold text-slate-900">
                  <span>
                    {ex.expTitle} - <span className="font-normal italic text-slate-600">{ex.expCompany}</span>
                  </span>
                  <span className="shrink-0 text-[9.5px] font-normal italic text-slate-500">{ex.expDate}</span>
                </div>
                <ul className="mt-1 list-disc space-y-1 pl-3.5 text-slate-800">
                  <li>
                    {ex.tailoredParts.map((part, idx) =>
                      part.bold ? (
                        <strong key={idx} className="font-semibold text-slate-950">
                          {part.text}
                        </strong>
                      ) : (
                        <span key={idx}>{part.text}</span>
                      )
                    )}
                  </li>
                  <li>{ex.secondBullet}</li>
                </ul>
              </div>

              <div className="grid gap-2 sm:grid-cols-2">
                <div>
                  <div className={headingClass}>Education</div>
                  <p className="mt-1 text-slate-800">{ex.education}</p>
                </div>
                <div>
                  <div className={headingClass}>Certifications</div>
                  <p className="mt-1 text-slate-800">{ex.certification}</p>
                </div>
              </div>
            </div>
          </div>
        ) : (
          <div className="space-y-2.5 rounded-lg border border-zinc-200 bg-white p-3.5 text-xs dark:border-zinc-800 dark:bg-[#111114]">
            <div>
              <div className="flex items-center justify-between text-[11px] text-zinc-500">
                <span className="font-semibold uppercase tracking-wide">Original CV Bullet</span>
                <span>100% Real Source</span>
              </div>
              <p className="mt-1.5 rounded-md border border-zinc-200 bg-zinc-50 px-3 py-2 text-zinc-500 line-through dark:border-zinc-800 dark:bg-zinc-950 dark:text-zinc-400">
                {ex.originalBullet}
              </p>
            </div>

            <div>
              <div className="flex items-center justify-between text-[11px]">
                <span className="font-semibold uppercase tracking-wide text-emerald-700 dark:text-emerald-400">
                  Tailored for {ex.targetRole} @ {ex.company}
                </span>
                <span className="rounded bg-emerald-50 px-1.5 py-0.5 text-[10px] font-semibold text-emerald-700 dark:bg-emerald-950/60 dark:text-emerald-300">
                  Zero Added Claims
                </span>
              </div>
              <p className="mt-1.5 rounded-md border border-emerald-200 bg-emerald-50/50 px-3 py-2 leading-relaxed text-zinc-900 dark:border-emerald-900/60 dark:bg-emerald-950/20 dark:text-zinc-100">
                {ex.tailoredParts.map((part, idx) =>
                  part.bold ? (
                    <strong key={idx} className="font-semibold">
                      {part.text}
                    </strong>
                  ) : (
                    <span key={idx}>{part.text}</span>
                  )
                )}
              </p>
            </div>

            <div className="flex flex-wrap gap-1.5 pt-0.5">
              {ex.matchedKeywords.map((kw) => (
                <span
                  key={kw}
                  className="inline-flex items-center gap-1 rounded-full bg-emerald-50 px-2 py-0.5 text-[11px] font-medium text-emerald-800 dark:bg-emerald-950/60 dark:text-emerald-300"
                >
                  <Check className="h-3 w-3" /> {kw}
                </span>
              ))}
            </div>
          </div>
        )}
      </div>

      {/* Honest Gap Footer */}
      <div className="flex flex-wrap items-center justify-between gap-2 border-t border-zinc-200/80 bg-zinc-50/80 px-3.5 py-2.5 text-[11px] dark:border-zinc-800/80 dark:bg-zinc-900/50">
        <span className="font-medium text-zinc-600 dark:text-zinc-400">Missing job requirement:</span>
        <span className="inline-flex items-center gap-1 rounded-md border border-amber-200 bg-amber-50 px-2 py-0.5 font-medium text-amber-800 dark:border-amber-900/70 dark:bg-amber-950/40 dark:text-amber-300">
          <X className="h-3 w-3" /> {ex.honestGap}
        </span>
      </div>
    </div>
  );
}

type TourTabId = "studio" | "cover_letters" | "jobs" | "kanban" | "inbox_answers" | "interview_links";

const TOUR_TABS: Array<{
  id: TourTabId;
  label: string;
  icon: typeof FileText;
  planBadge: string;
  headline: string;
  summary: string;
  bullets: string[];
}> = [
  {
    id: "studio",
    label: "Resume Studio",
    icon: FileText,
    planBadge: "Free + Pro",
    headline: "One Master CV. Tailored 1-page PDFs & DOCX for every application.",
    summary:
      "Upload PDF, DOCX, TXT, or even a resume photo once (plus optional GitHub project sync). Tailor in Grounded Mode or opt-in Stretch + Study Guide mode, edit inline, and export strict 1-page PDFs with full Unicode support.",
    bullets: [
      "Free: 10 tailored resumes/month, 4 layouts, manual inline editor, Certifications, PDF/DOCX/TXT exports",
      "Pro ($10/mo): Unlimited tailoring, Direct Job URL Extractor, AI Bullet Rewriter & 5-file Packet .zip",
      "Full international font support (Vietnamese, European accents, symbols) without garbled text",
    ],
  },
  {
    id: "cover_letters",
    label: "Cover Letters",
    icon: Wand2,
    planBadge: "Free + Pro",
    headline: "Formal 1-page cover letters grounded in your real projects.",
    summary:
      "Generate crisp business-letter cover letters tailored to the exact role and company with zero fluff. Pick Professional, Confident, or Friendly tone, edit inline, and download print-ready 1-page PDF or DOCX.",
    bullets: [
      "Free: 5 tailored cover letters/month with inline editing and PDF/DOCX download",
      "Pro ($10/mo): Unlimited cover letters auto-bundled inside every 5-file Application Packet .zip",
      "Cites real roles, metrics, and projects from your Master CV with zero generic templates",
    ],
  },
  {
    id: "jobs",
    label: "Job Search",
    icon: Briefcase,
    planBadge: "Free Unlimited",
    headline: "Live job search with transparent Match Scores before you apply.",
    summary:
      "Search live postings across Indeed, LinkedIn, Greenhouse, Lever, and Ashby. Every job card explains why you match, which skills are missing, and flags work-authorization, salary, or seniority mismatches upfront.",
    bullets: [
      "Unlimited live searches, bookmarks, and saved searches with daily email digests",
      "Hard filters for US/Canada work authorization, remote/hybrid/onsite, salary floor & blocked companies",
      "One-click Tailor Resume or Mark as Applied directly from any job card",
    ],
  },
  {
    id: "kanban",
    label: "Applications Board",
    icon: Kanban,
    planBadge: "Free Unlimited",
    headline: "Track every application from Saved to Offer without spreadsheets.",
    summary:
      "Keep every tailored resume, cover letter, notes, and follow-up date tied to one Kanban card. Add external applications manually or in one click from Resume Studio and Job Search.",
    bullets: [
      "Visual stages: Saved & Matched, Applied, Assessment & Interview, Offer, and Closed",
      "Set follow-up dates to receive automatic email reminders when it is time to nudge a recruiter",
      "Export your full application history to CSV anytime",
    ],
  },
  {
    id: "inbox_answers",
    label: "Replies & Answers",
    icon: Inbox,
    planBadge: "Free Unlimited",
    headline: "Reply to recruiters faster and stop re-typing ATS form questions.",
    summary:
      "Paste any recruiter email into Reply Assistant to classify it (Interview, Assessment, Offer, Rejection), auto-update your Kanban board, and draft a tone-matched reply. Reuse grounded answers for Workday/Greenhouse screening forms.",
    bullets: [
      "Zero DNS or forwarding setup: paste a recruiter email and open a ready-to-send mailto draft",
      "AI Answer Library drafts truthful responses to 'Why this role?' and logistics questions from your CV",
      "Saved answers are automatically included inside every 5-file Application Packet .zip",
    ],
  },
  {
    id: "interview_links",
    label: "Interview & Links",
    icon: MessageSquareCode,
    planBadge: "Free + Pro",
    headline: "Practice STAR interviews by voice or text, and share tracked resume links.",
    summary:
      "Run realistic mock interviews tailored to your exact role and CV across tech, healthcare, finance, retail, and operations. On Pro, publish clean recruiter-facing /r/{slug} links with view and PDF download analytics.",
    bullets: [
      "Free: 2 STAR mock interviews/month with voice dictation, STAR rubric scoring & thank-you emails",
      "Pro ($10/mo): Unlimited mock interviews + clean hosted /r/{slug} links with recruiter traffic analytics",
      "Hosted pages show a clean candidate header with zero marketing clutter or public view counts",
    ],
  },
];

export function WorkspaceTour() {
  const [active, setActive] = useState<TourTabId>("studio");
  const current = TOUR_TABS.find((t) => t.id === active) || TOUR_TABS[0];

  return (
    <div className="mt-8">
      {/* Tab Pills */}
      <div className="flex flex-wrap gap-2">
        {TOUR_TABS.map((tab) => {
          const Icon = tab.icon;
          const selected = tab.id === active;
          return (
            <button
              key={tab.id}
              type="button"
              onClick={() => setActive(tab.id)}
              className={`inline-flex items-center gap-2 rounded-lg border px-3.5 py-2 text-xs font-medium transition ${
                selected
                  ? "border-zinc-950 bg-zinc-950 text-white dark:border-white dark:bg-white dark:text-zinc-950"
                  : "border-zinc-200 bg-white text-zinc-700 hover:border-zinc-300 hover:bg-zinc-50 dark:border-zinc-800 dark:bg-[#111114] dark:text-zinc-300 dark:hover:bg-zinc-900"
              }`}
            >
              <Icon className="h-3.5 w-3.5" />
              <span>{tab.label}</span>
            </button>
          );
        })}
      </div>

      {/* Active Feature Panel */}
      <div className="mt-4 grid gap-6 rounded-2xl border border-zinc-200 bg-white p-6 shadow-xs dark:border-zinc-800 dark:bg-[#111114] lg:grid-cols-12 lg:p-8">
        <div className="flex flex-col justify-between lg:col-span-6">
          <div>
            <span className="inline-flex items-center rounded-md border border-zinc-200 bg-zinc-50 px-2.5 py-0.5 text-[11px] font-semibold text-zinc-700 dark:border-zinc-700 dark:bg-zinc-900 dark:text-zinc-300">
              {current.planBadge}
            </span>
            <h3 className="mt-3 text-xl font-semibold tracking-tight text-zinc-950 dark:text-white">
              {current.headline}
            </h3>
            <p className="mt-2.5 text-sm leading-relaxed text-zinc-600 dark:text-zinc-400">{current.summary}</p>
            <ul className="mt-5 space-y-2.5 text-xs text-zinc-700 dark:text-zinc-300">
              {current.bullets.map((b) => (
                <li key={b} className="flex items-start gap-2">
                  <CheckCircle2 className="mt-0.5 h-4 w-4 shrink-0 text-emerald-600 dark:text-emerald-400" />
                  <span>{b}</span>
                </li>
              ))}
            </ul>
          </div>

          <div className="mt-6 pt-4 border-t border-zinc-100 dark:border-zinc-800">
            <Link
              href="/start"
              className="inline-flex items-center gap-1.5 text-xs font-semibold text-zinc-950 hover:underline dark:text-white"
            >
              Try tailoring a resume right now <ArrowRight className="h-3.5 w-3.5" />
            </Link>
          </div>
        </div>

        {/* Realistic Mini UI Preview per Module */}
        <div className="flex items-center lg:col-span-6">
          <div className="w-full rounded-xl border border-zinc-200 bg-zinc-50 p-4 dark:border-zinc-800 dark:bg-zinc-950/70">
            {active === "studio" && (
              <div className="space-y-3 text-xs">
                <div className="flex items-center justify-between">
                  <span className="font-semibold text-zinc-900 dark:text-white">Resume Studio · Mode</span>
                  <div className="flex gap-1.5">
                    <span className="rounded-md bg-emerald-600 px-2 py-0.5 text-[11px] font-medium text-white">
                      Grounded
                    </span>
                    <span className="rounded-md border border-zinc-300 px-2 py-0.5 text-[11px] text-zinc-600 dark:border-zinc-700 dark:text-zinc-400">
                      Stretch + Study
                    </span>
                  </div>
                </div>
                <div className="rounded-lg border border-zinc-200 bg-white p-3 dark:border-zinc-800 dark:bg-[#111114]">
                  <div className="flex items-center justify-between text-[11px] text-zinc-500">
                    <span>Live ATS Keyword Audit</span>
                    <span className="font-semibold text-emerald-600 dark:text-emerald-400">92 / 100</span>
                  </div>
                  <div className="mt-2 h-1.5 overflow-hidden rounded-full bg-zinc-100 dark:bg-zinc-800">
                    <div className="h-full w-[92%] rounded-full bg-emerald-500" />
                  </div>
                  <div className="mt-3 flex flex-wrap gap-1.5">
                    {["PDF (1 Page)", "DOCX", "TXT", "5-File Packet .zip (Pro)", "AI Rewrite (Pro)"].map((chip) => (
                      <span
                        key={chip}
                        className="rounded-md border border-zinc-200 bg-zinc-50 px-2 py-1 text-[11px] font-medium text-zinc-700 dark:border-zinc-800 dark:bg-zinc-900 dark:text-zinc-300"
                      >
                        {chip}
                      </span>
                    ))}
                  </div>
                </div>
              </div>
            )}

            {active === "cover_letters" && (
              <div className="space-y-3 text-xs">
                <div className="flex items-center justify-between">
                  <span className="font-semibold text-zinc-900 dark:text-white">Cover Letter · Confident Tone</span>
                  <span className="rounded-md bg-zinc-900 px-2 py-0.5 text-[11px] text-white dark:bg-white dark:text-zinc-950">
                    1-Page PDF & DOCX
                  </span>
                </div>
                <div className="space-y-2 rounded-lg border border-zinc-200 bg-white p-4 font-serif text-[11.5px] leading-relaxed text-zinc-800 dark:border-zinc-800 dark:bg-[#111114] dark:text-zinc-200">
                  <p className="font-semibold">Re: Backend Software Engineer - Northstar Cloud</p>
                  <p>Dear Hiring Team,</p>
                  <p>
                    At CloudFlow Inc., I engineered async Python and FastAPI microservices backed by PostgreSQL and
                    Redis, reducing API latency by 42% for 25k users. I would love to bring that same reliability focus
                    to Northstar Cloud&apos;s platform team.
                  </p>
                </div>
              </div>
            )}

            {active === "jobs" && (
              <div className="space-y-2.5 text-xs">
                {[
                  {
                    role: "Backend Software Engineer",
                    co: "Stripe · Remote (US / CA)",
                    score: "91% Match",
                    ok: true,
                    tags: ["Python", "FastAPI", "PostgreSQL"],
                  },
                  {
                    role: "Senior Embedded Engineer",
                    co: "DefenseCorp · US Clearance Required",
                    score: "Filtered Out",
                    ok: false,
                    tags: ["Work-auth mismatch flagged"],
                  },
                ].map((job) => (
                  <div
                    key={job.role}
                    className="rounded-lg border border-zinc-200 bg-white p-3 dark:border-zinc-800 dark:bg-[#111114]"
                  >
                    <div className="flex items-center justify-between gap-2">
                      <div>
                        <div className="font-semibold text-zinc-900 dark:text-white">{job.role}</div>
                        <div className="text-[11px] text-zinc-500">{job.co}</div>
                      </div>
                      <span
                        className={`shrink-0 rounded-full px-2.5 py-0.5 text-[11px] font-semibold ${
                          job.ok
                            ? "bg-emerald-50 text-emerald-700 dark:bg-emerald-950/60 dark:text-emerald-300"
                            : "bg-rose-50 text-rose-700 dark:bg-rose-950/50 dark:text-rose-300"
                        }`}
                      >
                        {job.score}
                      </span>
                    </div>
                    <div className="mt-2 flex flex-wrap gap-1">
                      {job.tags.map((t) => (
                        <span
                          key={t}
                          className="rounded bg-zinc-100 px-1.5 py-0.5 text-[10px] text-zinc-600 dark:bg-zinc-900 dark:text-zinc-400"
                        >
                          {t}
                        </span>
                      ))}
                    </div>
                  </div>
                ))}
              </div>
            )}

            {active === "kanban" && (
              <div className="grid grid-cols-3 gap-2 text-[11px]">
                {[
                  { col: "Applied (4)", item: "Stripe", role: "Backend SWE", note: "Follow-up in 4d" },
                  { col: "Interview (2)", item: "Linear", role: "Full-Stack", note: "Tech screen Thu" },
                  { col: "Offer (1)", item: "Northstar", role: "Platform Eng", note: "Reviewing terms" },
                ].map((c) => (
                  <div
                    key={c.col}
                    className="rounded-lg border border-zinc-200 bg-white p-2.5 dark:border-zinc-800 dark:bg-[#111114]"
                  >
                    <div className="font-semibold text-zinc-500">{c.col}</div>
                    <div className="mt-2 rounded-md border border-zinc-200/80 bg-zinc-50 p-2 dark:border-zinc-800 dark:bg-zinc-900">
                      <div className="font-semibold text-zinc-900 dark:text-white">{c.item}</div>
                      <div className="text-[10px] text-zinc-500">{c.role}</div>
                      <div className="mt-1.5 text-[10px] font-medium text-indigo-600 dark:text-indigo-400">
                        {c.note}
                      </div>
                    </div>
                  </div>
                ))}
              </div>
            )}

            {active === "inbox_answers" && (
              <div className="space-y-2.5 text-xs">
                <div className="rounded-lg border border-zinc-200 bg-white p-3 dark:border-zinc-800 dark:bg-[#111114]">
                  <div className="flex items-center justify-between">
                    <span className="font-semibold text-zinc-900 dark:text-white">Reply Assistant</span>
                    <span className="rounded-full bg-emerald-50 px-2 py-0.5 text-[10px] font-semibold text-emerald-700 dark:bg-emerald-950/60 dark:text-emerald-300">
                      INTERVIEW · Kanban Synced
                    </span>
                  </div>
                  <p className="mt-1.5 text-[11px] text-zinc-600 dark:text-zinc-400">
                    &ldquo;Thanks for reaching out! I am available Tuesday or Thursday afternoon PST for the 45-minute
                    technical interview...&rdquo;
                  </p>
                </div>
                <div className="rounded-lg border border-zinc-200 bg-white p-3 dark:border-zinc-800 dark:bg-[#111114]">
                  <div className="flex items-center gap-1.5 font-semibold text-zinc-900 dark:text-white">
                    <BookOpenCheck className="h-3.5 w-3.5 text-indigo-600" />
                    ATS Answer Library
                  </div>
                  <p className="mt-1 text-[11px] text-zinc-500">
                    Saved answers for work authorization, start date, salary range &amp; &ldquo;Why this role?&rdquo;
                  </p>
                </div>
              </div>
            )}

            {active === "interview_links" && (
              <div className="space-y-2.5 text-xs">
                <div className="rounded-lg border border-zinc-200 bg-white p-3 dark:border-zinc-800 dark:bg-[#111114]">
                  <div className="flex items-center justify-between">
                    <span className="inline-flex items-center gap-1.5 font-semibold text-zinc-900 dark:text-white">
                      <Mic className="h-3.5 w-3.5 text-indigo-600" /> STAR Mock Interview
                    </span>
                    <span className="rounded-full bg-emerald-50 px-2 py-0.5 text-[10px] font-semibold text-emerald-700 dark:bg-emerald-950/60 dark:text-emerald-300">
                      Score: 88 / 100
                    </span>
                  </div>
                  <div className="mt-2 grid grid-cols-4 gap-1.5 text-center text-[10px]">
                    {[
                      ["Situation", "86"],
                      ["Task", "84"],
                      ["Action", "91"],
                      ["Result", "92"],
                    ].map(([k, v]) => (
                      <div key={k} className="rounded bg-zinc-50 py-1 dark:bg-zinc-900">
                        <div className="text-zinc-500">{k}</div>
                        <div className="font-semibold text-zinc-900 dark:text-white">{v}</div>
                      </div>
                    ))}
                  </div>
                </div>
                <div className="flex items-center justify-between rounded-lg border border-zinc-200 bg-white p-3 dark:border-zinc-800 dark:bg-[#111114]">
                  <div className="flex items-center gap-2">
                    <Globe className="h-3.5 w-3.5 text-emerald-600" />
                    <div>
                      <div className="font-semibold text-zinc-900 dark:text-white">smartresume.dev/r/minh-swe</div>
                      <div className="text-[10px] text-zinc-500">Pro · Recruiter views &amp; PDF downloads tracked privately</div>
                    </div>
                  </div>
                  <Sparkles className="h-4 w-4 text-indigo-500" />
                </div>
              </div>
            )}
          </div>
        </div>
      </div>
    </div>
  );
}
