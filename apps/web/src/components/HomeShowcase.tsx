"use client";

import Link from "next/link";
import { useEffect, useMemo, useRef, useState } from "react";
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

interface HeroResumeExample {
  tabLabel: string;
  name: string;
  contact: string[];
  targetRole: string;
  company: string;
  atsBefore: number;
  atsAfter: number;
  summary: string;
  skills: Array<{ cat: string; items: string }>;
  experiences: Array<{
    title: string;
    company: string;
    location: string;
    dates: string;
    bullets: string[];
  }>;
  projectSectionTitle: string;
  project: {
    name: string;
    meta: string;
    date: string;
    bullets: string[];
  };
  education: {
    school: string;
    degree: string;
    location: string;
    dates: string;
    coursework: string;
  };
  certifications: string[];
  originalBullet: string;
  tailoredBulletHtml: string;
  matchedKeywords: string[];
  honestGap: string;
}

const HERO_EXAMPLES: Record<DemoRole, HeroResumeExample> = {
  swe: {
    tabLabel: "Software Engineer",
    name: "Minh Nguyen",
    contact: ["Vancouver, BC", "(604) 555-0192", "minh.nguyen@example.com", "github.com/minhdev", "linkedin.com/in/minhdev"],
    targetRole: "Backend Engineer",
    company: "Northstar Cloud",
    atsBefore: 58,
    atsAfter: 92,
    summary:
      "Backend software engineer specializing in <strong>Python</strong>, <strong>FastAPI</strong>, and <strong>PostgreSQL</strong> systems with production experience reducing API latency and automating Docker CI/CD pipelines.",
    skills: [
      { cat: "Languages & Backend", items: "Python, TypeScript, SQL, FastAPI, Node.js, REST APIs" },
      { cat: "Data & Infrastructure", items: "PostgreSQL, Redis, Docker, GitHub Actions, Linux, Pytest" },
    ],
    experiences: [
      {
        title: "Software Engineer",
        company: "CloudFlow Inc.",
        location: "Vancouver, BC",
        dates: "May 2024 - Present",
        bullets: [
          "Engineered async <strong>Python</strong> and <strong>FastAPI</strong> microservices backed by <strong>PostgreSQL</strong> and <strong>Redis</strong>, reducing p95 API latency by <strong>42%</strong> across 25k active users.",
          "Automated <strong>Docker</strong> and GitHub Actions CI/CD test suites across 4 staging environments, cutting release verification time from 45 minutes to 8 minutes.",
          "Designed idempotent webhook ingestion workers with structured logging and retry backoff to process 120k daily events reliably.",
        ],
      },
      {
        title: "Software Developer Intern",
        company: "Pacific Labs",
        location: "Burnaby, BC",
        dates: "Sep 2023 - Apr 2024",
        bullets: [
          "Built internal analytics endpoints in <strong>Python</strong> and <strong>PostgreSQL</strong>, indexing reporting queries to cut dashboard load times by <strong>60%</strong>.",
          "Collaborated with 5 engineers on API schema contracts, automated unit tests, and production incident triage.",
        ],
      },
    ],
    projectSectionTitle: "Technical Projects",
    project: {
      name: "QueuePulse",
      meta: "Python, FastAPI, Redis, PostgreSQL, Docker",
      date: "2025",
      bullets: [
        "Built a distributed background task scheduler with dead-letter queues and Prometheus metrics handling 5,000 jobs/sec in load tests.",
      ],
    },
    education: {
      school: "Simon Fraser University",
      degree: "B.Sc. in Computer Science - GPA: 3.84/4.0",
      location: "Burnaby, BC",
      dates: "Sep 2020 - Apr 2025",
      coursework: "Distributed Systems, Database Systems, Operating Systems, Algorithms",
    },
    certifications: ["AWS Certified Developer - Associate", "Docker Certified Associate"],
    originalBullet:
      "Built Python and FastAPI backend services using PostgreSQL and Redis that cut p95 API latency by 42% for 25k users.",
    tailoredBulletHtml:
      "Engineered async <strong>Python</strong> and <strong>FastAPI</strong> microservices backed by <strong>PostgreSQL</strong> and <strong>Redis</strong>, reducing p95 API latency by <strong>42%</strong> across 25k active users.",
    matchedKeywords: ["Python", "FastAPI", "PostgreSQL", "Redis", "Docker", "CI/CD"],
    honestGap: "Kubernetes (kept off resume)",
  },
  retail: {
    tabLabel: "Retail & Operations",
    name: "Jordan Lee",
    contact: ["Burnaby, BC", "(604) 555-0148", "jordan.lee@example.com", "linkedin.com/in/jordanlee"],
    targetRole: "Operations Specialist",
    company: "WestCoast Athletics",
    atsBefore: 54,
    atsAfter: 90,
    summary:
      "Detail-oriented operations associate with proven strengths in <strong>inventory accuracy</strong>, high-volume <strong>replenishment</strong>, POS operations, and customer-first floor execution.",
    skills: [
      { cat: "Operations & Inventory", items: "Inventory Accuracy, Cycle Counts, Replenishment, Order Fulfillment, Shipping & Receiving" },
      { cat: "Floor & Customer Experience", items: "POS Systems, Merchandising Floor Sets, Team Onboarding, Customer Service" },
    ],
    experiences: [
      {
        title: "Sales & Operations Associate",
        company: "Pacific Sporting Goods",
        location: "Burnaby, BC",
        dates: "Jan 2024 - Present",
        bullets: [
          "Executed daily <strong>replenishment</strong> and <strong>inventory accuracy</strong> counts at <strong>99%</strong> across 3 departments while assisting 60+ customers per shift.",
          "Coordinated seasonal <strong>merchandising</strong> floor sets and backroom organization ahead of peak weekend promotions, reducing stockroom retrieval time by <strong>30%</strong>.",
          "Processed high-volume <strong>POS</strong> checkouts, returns, and online-to-store <strong>order fulfillment</strong> with zero cash drawer discrepancies.",
        ],
      },
      {
        title: "Stock & Customer Support Associate",
        company: "Harbour Market",
        location: "Vancouver, BC",
        dates: "May 2022 - Dec 2023",
        bullets: [
          "Received and logged 400+ weekly inbound SKU cartons while maintaining safe backroom staging standards.",
          "Trained 6 new seasonal associates on scanner workflows, shelf tagging, and store opening procedures.",
        ],
      },
    ],
    projectSectionTitle: "Leadership & Community",
    project: {
      name: "Campus Orientation Logistics Lead",
      meta: "Event Operations & Volunteer Coordination",
      date: "2024",
      bullets: [
        "Managed supply check-in and schedule coordination for 18 volunteers supporting 450+ incoming students.",
      ],
    },
    education: {
      school: "Langara College",
      degree: "Diploma in Business Operations - GPA: 3.7/4.0",
      location: "Vancouver, BC",
      dates: "Sep 2022 - Apr 2024",
      coursework: "Supply Chain Fundamentals, Retail Merchandising, Business Analytics",
    },
    certifications: ["Occupational First Aid Level 1", "WHMIS Workplace Safety"],
    originalBullet:
      "Restocked shelves, ran inventory counts at 99% accuracy across 3 departments, and helped 60+ daily customers on the floor.",
    tailoredBulletHtml:
      "Executed daily <strong>replenishment</strong> and <strong>inventory accuracy</strong> counts at <strong>99%</strong> across 3 departments while assisting 60+ customers per shift.",
    matchedKeywords: ["Replenishment", "Inventory Accuracy", "Merchandising", "POS Systems", "Order Fulfillment"],
    honestGap: "Forklift Certification (kept off resume)",
  },
};

function buildHeroResumeHtml(ex: HeroResumeExample, template: DemoTemplate): string {
  const styles: Record<
    DemoTemplate,
    {
      font: string;
      accent: string;
      headerAlign: string;
      border: string;
      headerBg: string;
      headerPad: string;
      headerBorder: string;
      headerRadius: string;
      h2Variant: string;
      h2Bg: string;
      h2Pad: string;
      topBar: string;
    }
  > = {
    latex_swe: {
      font: "'Georgia', 'Times New Roman', serif",
      accent: "#0f172a",
      headerAlign: "center",
      border: "1.5px solid #0f172a",
      headerBg: "transparent",
      headerPad: "0",
      headerBorder: "none",
      headerRadius: "0",
      h2Variant: "normal",
      h2Bg: "transparent",
      h2Pad: "0 0 2px 0",
      topBar: "none",
    },
    harvard: {
      font: "'Times New Roman', Times, serif",
      accent: "#111111",
      headerAlign: "center",
      border: "2.5px double #111111",
      headerBg: "transparent",
      headerPad: "0 0 8px 0",
      headerBorder: "border-bottom: 3px double #111111;",
      headerRadius: "0",
      h2Variant: "small-caps",
      h2Bg: "transparent",
      h2Pad: "0 0 2px 0",
      topBar: "none",
    },
    modern: {
      font: "'Inter', -apple-system, BlinkMacSystemFont, sans-serif",
      accent: "#4F46E5",
      headerAlign: "left",
      border: "2px solid #4F46E5",
      headerBg: "#EEF2FF",
      headerPad: "12px 16px",
      headerBorder: "border-left: 5px solid #4F46E5;",
      headerRadius: "8px",
      h2Variant: "normal",
      h2Bg: "#F8FAFC",
      h2Pad: "3px 8px",
      topBar: "none",
    },
    classic: {
      font: "'Helvetica Neue', Arial, sans-serif",
      accent: "#334155",
      headerAlign: "left",
      border: "1px solid #CBD5E1",
      headerBg: "transparent",
      headerPad: "0 0 8px 0",
      headerBorder: "border-bottom: 2px solid #334155;",
      headerRadius: "0",
      h2Variant: "normal",
      h2Bg: "transparent",
      h2Pad: "0 0 2px 0",
      topBar: "5px solid #334155",
    },
  };

  const s = styles[template];
  const skillsHtml = ex.skills
    .map((sk) => `<div class="skills-row"><strong>${sk.cat}:</strong> ${sk.items}</div>`)
    .join("");
  const expHtml = ex.experiences
    .map(
      (e) => `
      <div class="entry">
        <div class="entry-head"><span>${e.title}</span><span class="date">${e.dates}</span></div>
        <div class="entry-sub"><span>${e.company}</span><span>${e.location}</span></div>
        <ul>${e.bullets.map((b) => `<li>${b}</li>`).join("")}</ul>
      </div>`
    )
    .join("");

  return `<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8" />
<meta name="color-scheme" content="only light" />
<style>
  * { box-sizing: border-box; margin: 0; padding: 0; }
  html, body { background: #ffffff !important; color: #111827 !important; overflow: hidden; }
  body {
    font-family: ${s.font};
    font-size: 9.8pt;
    line-height: 1.38;
    width: 816px;
    height: 980px;
    padding: 30px 42px;
    border-top: ${s.topBar};
  }
  header {
    text-align: ${s.headerAlign};
    margin-bottom: 11px;
    background: ${s.headerBg};
    padding: ${s.headerPad};
    border-radius: ${s.headerRadius};
    ${s.headerBorder}
  }
  h1 { font-size: 20pt; color: ${s.accent}; letter-spacing: -0.02em; font-weight: 700; }
  .contact { font-size: 8.8pt; color: #475569; margin-top: 3px; }
  section { margin-top: 10px; }
  h2 {
    font-size: 10pt;
    text-transform: uppercase;
    font-variant: ${s.h2Variant};
    letter-spacing: 0.06em;
    color: ${s.accent};
    border-bottom: ${s.border};
    background: ${s.h2Bg};
    padding: ${s.h2Pad};
    margin-bottom: 5px;
    font-weight: 700;
  }
  .entry { margin-bottom: 7px; }
  .entry-head { display: flex; justify-content: space-between; gap: 12px; font-weight: 700; font-size: 9.8pt; }
  .entry-head .date { font-weight: 500; font-style: italic; color: #334155; white-space: nowrap; }
  .entry-head .meta { font-weight: 400; font-style: italic; color: #475569; }
  .entry-sub { display: flex; justify-content: space-between; font-size: 9pt; color: #475569; font-style: italic; }
  ul { margin-left: 16px; margin-top: 2.5px; }
  li { margin-bottom: 2px; }
  .skills-row { margin-bottom: 2.5px; }
  strong { font-weight: 700; color: #0f172a; }
</style>
</head>
<body>
  <header>
    <h1>${ex.name}</h1>
    <div class="contact">${ex.contact.join(" &nbsp;|&nbsp; ")}</div>
  </header>
  <section>
    <h2>Summary</h2>
    <p>${ex.summary}</p>
  </section>
  <section>
    <h2>Skills</h2>
    ${skillsHtml}
  </section>
  <section>
    <h2>Experience</h2>
    ${expHtml}
  </section>
  <section>
    <h2>${ex.projectSectionTitle}</h2>
    <div class="entry">
      <div class="entry-head">
        <span>${ex.project.name} | <span class="meta">${ex.project.meta}</span></span>
        <span class="date">${ex.project.date}</span>
      </div>
      <ul>${ex.project.bullets.map((b) => `<li>${b}</li>`).join("")}</ul>
    </div>
  </section>
  <section>
    <h2>Education</h2>
    <div class="entry">
      <div class="entry-head"><span>${ex.education.school}</span><span class="date">${ex.education.dates}</span></div>
      <div class="entry-sub"><span>${ex.education.degree}</span><span>${ex.education.location}</span></div>
      <ul><li><strong>Relevant Coursework:</strong> ${ex.education.coursework}</li></ul>
    </div>
  </section>
  <section>
    <h2>Certifications</h2>
    <div class="skills-row">${ex.certifications.join(" &nbsp;&middot;&nbsp; ")}</div>
  </section>
</body>
</html>`;
}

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

const SHEET_W = 816;
const SHEET_H = 980;

export function HeroResumeDemo() {
  const [roleKey, setRoleKey] = useState<DemoRole>("swe");
  const [template, setTemplate] = useState<DemoTemplate>("latex_swe");
  const [view, setView] = useState<"resume" | "diff">("resume");
  const paperHostRef = useRef<HTMLDivElement | null>(null);
  const [hostWidth, setHostWidth] = useState<number>(500);

  useEffect(() => {
    const el = paperHostRef.current;
    if (!el || typeof ResizeObserver === "undefined") return;
    const update = () => {
      if (el.clientWidth > 0) setHostWidth(el.clientWidth);
    };
    update();
    const ro = new ResizeObserver(update);
    ro.observe(el);
    return () => ro.disconnect();
  }, [view]);

  const ex = HERO_EXAMPLES[roleKey];
  const htmlDoc = useMemo(() => buildHeroResumeHtml(ex, template), [ex, template]);
  const scale = Math.min(1, hostWidth / SHEET_W);
  const scaledHeight = Math.round(SHEET_H * scale);

  return (
    <div className="overflow-hidden rounded-2xl border border-zinc-200 bg-white shadow-lg dark:border-zinc-800 dark:bg-[#111114]">
      {/* Single Clean Studio Toolbar */}
      <div className="flex flex-wrap items-center justify-between gap-2 border-b border-zinc-200 bg-zinc-50/90 px-3.5 py-2.5 dark:border-zinc-800 dark:bg-zinc-900/70">
        <div className="flex flex-wrap items-center gap-1">
          {TEMPLATE_OPTIONS.map((tpl) => (
            <button
              key={tpl.id}
              type="button"
              onClick={() => {
                setTemplate(tpl.id);
                setView("resume");
              }}
              className={`inline-flex items-center gap-1.5 rounded-md px-2 py-1 text-[11px] font-medium transition ${
                template === tpl.id && view === "resume"
                  ? "bg-zinc-950 text-white shadow-2xs dark:bg-white dark:text-zinc-950"
                  : "text-zinc-600 hover:bg-zinc-200/70 hover:text-zinc-950 dark:text-zinc-400 dark:hover:bg-zinc-800 dark:hover:text-zinc-100"
              }`}
            >
              <span className={`h-1.5 w-1.5 rounded-full ${tpl.dot}`} />
              {tpl.label}
            </button>
          ))}
        </div>

        <div className="flex items-center gap-2">
          <button
            type="button"
            onClick={() => setView((v) => (v === "resume" ? "diff" : "resume"))}
            className={`rounded-md border px-2.5 py-1 text-[11px] font-medium transition ${
              view === "diff"
                ? "border-emerald-600 bg-emerald-600 text-white"
                : "border-zinc-200 bg-white text-zinc-700 hover:bg-zinc-100 dark:border-zinc-700 dark:bg-zinc-950 dark:text-zinc-300 dark:hover:bg-zinc-800"
            }`}
          >
            {view === "diff" ? "Back to 1-Page Sheet" : "Inspect Fact-Check"}
          </button>
          <span className="rounded-md bg-emerald-500/15 px-2 py-1 font-mono-code text-[11px] font-semibold tabular-nums text-emerald-700 dark:text-emerald-400">
            ATS {ex.atsBefore} → {ex.atsAfter}
          </span>
        </div>
      </div>

      {/* Main Sheet / Fact-Check Area */}
      <div className="bg-zinc-200/60 p-3 sm:p-4 dark:bg-zinc-950/80">
        {view === "resume" ? (
          <div
            ref={paperHostRef}
            style={{ height: `${scaledHeight}px` }}
            className="relative mx-auto w-full overflow-hidden rounded-md bg-white shadow-[0_12px_32px_rgba(0,0,0,0.16)] ring-1 ring-black/10"
          >
            <iframe
              title={`${ex.name} - ${template} 1-page resume`}
              srcDoc={htmlDoc}
              scrolling="no"
              tabIndex={-1}
              style={{
                width: `${SHEET_W}px`,
                height: `${SHEET_H}px`,
                transform: `scale(${scale})`,
                transformOrigin: "top left",
                colorScheme: "light",
                backgroundColor: "#ffffff",
              }}
              className="pointer-events-none block border-0 bg-white"
            />
          </div>
        ) : (
          <div className="space-y-3 rounded-xl border border-zinc-200 bg-white p-4 text-xs dark:border-zinc-800 dark:bg-[#111114]">
            <div>
              <div className="flex items-center justify-between text-[11px] text-zinc-500">
                <span className="font-semibold uppercase tracking-wide">Original CV Bullet</span>
                <span>Master Profile Source</span>
              </div>
              <p className="mt-1.5 rounded-lg border border-zinc-200 bg-zinc-50 px-3.5 py-2.5 text-zinc-500 line-through dark:border-zinc-800 dark:bg-zinc-950 dark:text-zinc-400">
                {ex.originalBullet}
              </p>
            </div>

            <div>
              <div className="flex items-center justify-between text-[11px]">
                <span className="font-semibold uppercase tracking-wide text-emerald-700 dark:text-emerald-400">
                  Tailored for {ex.targetRole} @ {ex.company}
                </span>
                <span className="rounded bg-emerald-50 px-2 py-0.5 text-[10px] font-semibold text-emerald-700 dark:bg-emerald-950/60 dark:text-emerald-300">
                  100% Grounded
                </span>
              </div>
              <p
                className="mt-1.5 rounded-lg border border-emerald-200 bg-emerald-50/50 px-3.5 py-2.5 leading-relaxed text-zinc-900 dark:border-emerald-900/60 dark:bg-emerald-950/20 dark:text-zinc-100"
                dangerouslySetInnerHTML={{ __html: ex.tailoredBulletHtml }}
              />
            </div>

            <div>
              <div className="text-[11px] font-semibold text-zinc-500">Verified JD Keywords Matched</div>
              <div className="mt-1.5 flex flex-wrap gap-1.5">
                {ex.matchedKeywords.map((kw) => (
                  <span
                    key={kw}
                    className="inline-flex items-center gap-1 rounded-full bg-emerald-50 px-2.5 py-0.5 text-[11px] font-medium text-emerald-800 dark:bg-emerald-950/60 dark:text-emerald-300"
                  >
                    <Check className="h-3 w-3" /> {kw}
                  </span>
                ))}
              </div>
            </div>
          </div>
        )}
      </div>

      {/* Compact Footer: Role Switcher + Honest Gap Badge */}
      <div className="flex flex-wrap items-center justify-between gap-2 border-t border-zinc-200/80 bg-zinc-50/90 px-3.5 py-2 text-[11px] dark:border-zinc-800/80 dark:bg-zinc-900/60">
        <div className="flex items-center gap-1">
          <span className="text-zinc-500">Sample:</span>
          {(["swe", "retail"] as DemoRole[]).map((key) => (
            <button
              key={key}
              type="button"
              onClick={() => setRoleKey(key)}
              className={`rounded px-2 py-0.5 font-medium transition ${
                roleKey === key
                  ? "bg-zinc-900 text-white dark:bg-zinc-100 dark:text-zinc-950"
                  : "text-zinc-600 hover:bg-zinc-200/70 dark:text-zinc-400 dark:hover:bg-zinc-800"
              }`}
            >
              {HERO_EXAMPLES[key].tabLabel}
            </button>
          ))}
        </div>
        <span className="inline-flex items-center gap-1 rounded-md border border-amber-200 bg-amber-50 px-2 py-0.5 font-medium text-amber-800 dark:border-amber-900/70 dark:bg-amber-950/40 dark:text-amber-300">
          <X className="h-3 w-3" /> Gap: {ex.honestGap}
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

          <div className="mt-6 border-t border-zinc-100 pt-4 dark:border-zinc-800">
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
                    1-Page PDF &amp; DOCX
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
                      <div className="text-[10px] text-zinc-500">
                        Pro · Recruiter views &amp; PDF downloads tracked privately
                      </div>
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
