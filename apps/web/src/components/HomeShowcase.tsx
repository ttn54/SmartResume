"use client";

import Link from "next/link";
import { useEffect, useMemo, useRef, useState } from "react";
import {
  ArrowRight,
  Briefcase,
  Check,
  CheckCircle2,
  FileText,
  Kanban,
  Mic,
  Plus,
  ShieldCheck,
  Sparkles,
  Wand2,
  X,
} from "lucide-react";
import { useIsSignedIn } from "@/lib/session";

/* -------------------------------------------------------------------------- */
/* Crisp 5x7 Dot-Matrix Display (Zero External Font Dependencies)             */
/* -------------------------------------------------------------------------- */

const DOT_GLYPHS: Record<string, string[]> = {
  "0": ["01110", "10001", "10011", "10101", "11001", "10001", "01110"],
  "1": ["00100", "01100", "00100", "00100", "00100", "00100", "01110"],
  "2": ["01110", "10001", "00001", "00110", "01000", "10000", "11111"],
  "3": ["01110", "10001", "00001", "00110", "00001", "10001", "01110"],
  "4": ["00010", "00110", "01010", "10010", "11111", "00010", "00010"],
  "5": ["11111", "10000", "11110", "00001", "00001", "10001", "01110"],
  "6": ["01110", "10000", "11110", "10001", "10001", "10001", "01110"],
  "7": ["11111", "00001", "00010", "00100", "01000", "01000", "01000"],
  "8": ["01110", "10001", "10001", "01110", "10001", "10001", "01110"],
  "9": ["01110", "10001", "10001", "01111", "00001", "00010", "01100"],
  S: ["01111", "10000", "10000", "01110", "00001", "00001", "11110"],
  P: ["11110", "10001", "10001", "11110", "10000", "10000", "10000"],
  X: ["10001", "10001", "01010", "00100", "01010", "10001", "10001"],
  "+": ["00000", "00100", "00100", "11111", "00100", "00100", "00000"],
  "%": ["11001", "11010", "00100", "00100", "01011", "10011", "00000"],
  "-": ["00000", "00000", "00000", "11111", "00000", "00000", "00000"],
  " ": ["000", "000", "000", "000", "000", "000", "000"],
};

export function DotMatrixWord({
  text,
  dotSize = 4,
  gap = 2.2,
  className = "text-[#ebe8df]",
}: {
  text: string;
  dotSize?: number;
  gap?: number;
  className?: string;
}) {
  const chars = text.toUpperCase().split("");
  const step = dotSize + gap;
  const charGap = step * 1.4;

  let cursorX = 0;
  const circles: Array<{ cx: number; cy: number; key: string }> = [];

  chars.forEach((ch, ci) => {
    const glyph = DOT_GLYPHS[ch] || DOT_GLYPHS[" "];
    const cols = glyph[0].length;
    glyph.forEach((row, ri) => {
      for (let col = 0; col < cols; col++) {
        if (row[col] === "1") {
          circles.push({
            cx: cursorX + col * step + dotSize / 2,
            cy: ri * step + dotSize / 2,
            key: `${ci}-${ri}-${col}`,
          });
        }
      }
    });
    cursorX += cols * step + (ci < chars.length - 1 ? charGap : 0);
  });

  const width = Math.max(1, cursorX);
  const height = 7 * step - gap;

  return (
    <svg
      width={width}
      height={height}
      viewBox={`0 0 ${width} ${height}`}
      className={`inline-block shrink-0 ${className}`}
      role="img"
      aria-label={text}
    >
      {circles.map((c) => (
        <circle key={c.key} cx={c.cx} cy={c.cy} r={dotSize / 2} fill="currentColor" />
      ))}
    </svg>
  );
}

/* -------------------------------------------------------------------------- */
/* Dotted Meter Bar (Used in Bento Audit Card & Interview Rubric)             */
/* -------------------------------------------------------------------------- */

function DottedScoreBar({
  label,
  score,
  total = 10,
  activeColor = "bg-emerald-400",
}: {
  label: string;
  score: number;
  total?: number;
  activeColor?: string;
}) {
  return (
    <div className="flex items-center justify-between gap-3 text-[11px]">
      <span className="w-20 shrink-0 font-medium text-zinc-300">{label}</span>
      <div className="flex flex-1 items-center gap-1">
        {Array.from({ length: total }).map((_, idx) => (
          <span
            key={idx}
            className={`h-1.5 w-1.5 rounded-full ${idx < score ? activeColor : "bg-white/15"}`}
          />
        ))}
      </div>
      <span className="font-mono-code text-[11px] font-semibold tabular-nums text-zinc-200">
        {score}/{total}
      </span>
    </div>
  );
}

/* -------------------------------------------------------------------------- */
/* Hero CTAs (Session-Aware)                                                  */
/* -------------------------------------------------------------------------- */

export function HeroActions() {
  const signedIn = useIsSignedIn();

  return (
    <div className="mt-8 flex flex-wrap items-center justify-center gap-3">
      <Link
        href={signedIn ? "/app" : "/start"}
        className="inline-flex items-center gap-2 rounded-xl border border-white/15 bg-[#f4f2ec] px-5 py-2.5 text-sm font-semibold text-[#111214] shadow-[0_10px_30px_rgba(0,0,0,0.35)] transition hover:-translate-y-0.5 hover:bg-white"
      >
        <span>{signedIn ? "Open Workspace" : "Try free in 60s"}</span>
        <span className="inline-flex h-5 w-5 items-center justify-center rounded-md bg-[#111214]/10">
          <ArrowRight className="h-3.5 w-3.5" />
        </span>
      </Link>
      <a
        href="#see-it-working"
        className="inline-flex items-center gap-2 rounded-xl border border-white/12 bg-white/[0.04] px-5 py-2.5 text-sm font-medium text-[#ebe8df] backdrop-blur-sm transition hover:border-white/25 hover:bg-white/[0.08]"
      >
        See it working
      </a>
    </div>
  );
}

/* -------------------------------------------------------------------------- */
/* Interactive 4-Step Workflow Stage (#how-it-works)                          */
/* -------------------------------------------------------------------------- */

interface EngineStep {
  num: string;
  verb: string;
  caption: string;
  statusTag: string;
  detailTitle: string;
  detailSub: string;
}

const ENGINE_STEPS: EngineStep[] = [
  {
    num: "01",
    verb: "Ingests",
    caption: "Upload PDF, DOCX, or a resume photo once. Your verified ExperienceGraph stays ready forever.",
    statusTag: "Parsed",
    detailTitle: "Master Profile Verified",
    detailSub: "8 skills · 3 roles · 2 projects · 0 invented facts",
  },
  {
    num: "02",
    verb: "Matches",
    caption: "Pulls live ATS openings and scores fit transparently against your verified background.",
    statusTag: "Matched",
    detailTitle: "Backend Engineer · Databricks",
    detailSub: "92% verified fit · 1 honest gap flagged",
  },
  {
    num: "03",
    verb: "Tailors",
    caption: "Rewrites bullets strictly from your real metrics and fits cleanly onto 1 US Letter page.",
    statusTag: "Grounded",
    detailTitle: "1-Page Adaptive PDF Ready",
    detailSub: "ATS 58 -> 92 · LaTeX SWE + Formal Cover Letter",
  },
  {
    num: "04",
    verb: "Preps",
    caption: "Practice role-specific STAR interviews with rubric scores and model upgrades before the call.",
    statusTag: "Ready",
    detailTitle: "Interview Coach Locked In",
    detailSub: "Clarity 9/10 · Structure 9/10 · Impact 8/10",
  },
];

export function InteractiveWorkflowStage() {
  const [activeIdx, setActiveIdx] = useState(2);
  const [paused, setPaused] = useState(false);

  useEffect(() => {
    if (paused) return;
    const timer = window.setInterval(() => {
      setActiveIdx((prev) => (prev + 1) % ENGINE_STEPS.length);
    }, 4500);
    return () => window.clearInterval(timer);
  }, [paused]);

  const step = ENGINE_STEPS[activeIdx];

  return (
    <div className="mx-auto max-w-6xl px-4 sm:px-6">
      <div className="grid items-center gap-10 lg:grid-cols-12">
        {/* Left: Giant Stacked Step Verbs */}
        <div className="space-y-2 lg:col-span-4">
          {ENGINE_STEPS.map((item, idx) => {
            const active = idx === activeIdx;
            return (
              <button
                key={item.num}
                type="button"
                onClick={() => {
                  setActiveIdx(idx);
                  setPaused(true);
                }}
                className="group block w-full text-left focus:outline-none"
              >
                <div className="flex items-baseline gap-3">
                  <span
                    className={`font-mono-code text-[11px] font-semibold transition ${
                      active ? "text-emerald-400" : "text-zinc-600 group-hover:text-zinc-400"
                    }`}
                  >
                    {item.num}
                  </span>
                  <span
                    className={`font-display text-4xl font-bold tracking-[-0.04em] transition sm:text-5xl ${
                      active ? "text-[#f4f2ec]" : "text-zinc-700 group-hover:text-zinc-400"
                    }`}
                  >
                    {item.verb}
                  </span>
                </div>
                {active && (
                  <p className="mt-2 max-w-xs pl-7 text-xs leading-relaxed text-zinc-400">
                    {item.caption}
                  </p>
                )}
              </button>
            );
          })}
        </div>

        {/* Center: Sleek Hardware-Styled Career Engine Card */}
        <div className="flex justify-center lg:col-span-5">
          <div className="w-full max-w-[360px] overflow-hidden rounded-[26px] border border-white/10 bg-[#1a1c20] p-2.5 shadow-[0_30px_80px_rgba(0,0,0,0.55)]">
            <div className="flex items-center justify-between px-3 py-2">
              <span className="font-mono-code text-[10px] font-medium uppercase tracking-widest text-zinc-400">
                SmartResume Engine
              </span>
              <span className="inline-flex items-center gap-1.5 rounded-full bg-emerald-500/20 px-2.5 py-0.5 font-mono-code text-[10px] font-semibold text-emerald-300">
                <span className="h-1.5 w-1.5 rounded-full bg-emerald-400" />
                {step.statusTag}
              </span>
            </div>

            <div className="relative flex min-h-[300px] flex-col justify-between overflow-hidden rounded-[20px] border border-white/8 bg-[#242830] p-5">
              {/* Subtle radial highlight */}
              <div className="pointer-events-none absolute -top-20 right-0 h-48 w-48 rounded-full bg-emerald-500/12 blur-3xl" />

              {/* Visual Per Active Step */}
              <div className="relative my-auto space-y-3 py-3">
                {activeIdx === 0 && (
                  <div className="space-y-2.5">
                    <div className="flex items-center justify-between rounded-xl border border-white/10 bg-[#181b20] px-3.5 py-2.5 text-xs">
                      <span className="font-medium text-zinc-200">resume_2026.pdf</span>
                      <span className="rounded bg-emerald-500/20 px-2 py-0.5 font-mono-code text-[10px] text-emerald-300">
                        Verified
                      </span>
                    </div>
                    <div className="grid grid-cols-2 gap-2 text-[11px]">
                      {["Python & FastAPI", "PostgreSQL", "Docker & CI/CD", "Redis + ARQ"].map((sk) => (
                        <div
                          key={sk}
                          className="flex items-center gap-1.5 rounded-lg border border-white/8 bg-[#181b20]/90 px-2.5 py-2 text-zinc-300"
                        >
                          <Check className="h-3 w-3 text-emerald-400" />
                          <span>{sk}</span>
                        </div>
                      ))}
                    </div>
                  </div>
                )}

                {activeIdx === 1 && (
                  <div className="space-y-2">
                    {[
                      { co: "Databricks", role: "Backend SWE Intern", pct: "92%", tone: "text-emerald-300 bg-emerald-500/20" },
                      { co: "Anthropic", role: "Infra Operations", pct: "86%", tone: "text-emerald-300 bg-emerald-500/15" },
                      { co: "Stripe", role: "Full-Stack Intern", pct: "84%", tone: "text-zinc-200 bg-white/10" },
                    ].map((row) => (
                      <div
                        key={row.co}
                        className="flex items-center justify-between rounded-xl border border-white/8 bg-[#181b20] px-3.5 py-2.5"
                      >
                        <div>
                          <div className="text-xs font-semibold text-zinc-100">{row.role}</div>
                          <div className="text-[10px] text-zinc-400">{row.co} · Direct ATS Feed</div>
                        </div>
                        <span className={`rounded-md px-2 py-0.5 font-mono-code text-[10px] font-semibold ${row.tone}`}>
                          {row.pct}
                        </span>
                      </div>
                    ))}
                  </div>
                )}

                {activeIdx === 2 && (
                  <div className="space-y-2.5">
                    <div className="rounded-xl border border-white/8 bg-[#181b20] p-3 text-[11px] text-zinc-400">
                      <div className="font-mono-code text-[9px] uppercase tracking-wider text-zinc-500">Original</div>
                      <p className="mt-1 line-through">Built FastAPI backend services that made queries faster.</p>
                    </div>
                    <div className="rounded-xl border border-emerald-400/30 bg-emerald-950/35 p-3 text-[11px] text-zinc-100">
                      <div className="flex items-center justify-between">
                        <span className="font-mono-code text-[9px] uppercase tracking-wider text-emerald-300">
                          Grounded Rewrite
                        </span>
                        <span className="font-mono-code text-[10px] font-semibold text-emerald-300">ATS 58 -&gt; 92</span>
                      </div>
                      <p className="mt-1 leading-relaxed">
                        Engineered async <strong>Python</strong> and <strong>FastAPI</strong> microservices on{" "}
                        <strong>PostgreSQL</strong>, cutting p95 latency by <strong>42%</strong>.
                      </p>
                    </div>
                  </div>
                )}

                {activeIdx === 3 && (
                  <div className="space-y-3 rounded-xl border border-white/10 bg-[#181b20] p-4">
                    <div className="font-mono-code text-[10px] uppercase tracking-wider text-emerald-300">
                      STAR Evaluation
                    </div>
                    <DottedScoreBar label="Clarity" score={9} />
                    <DottedScoreBar label="Structure" score={9} />
                    <DottedScoreBar label="Impact" score={8} activeColor="bg-amber-400" />
                  </div>
                )}
              </div>

              {/* Bottom Stage Caption Box */}
              <div className="relative mt-2 rounded-xl border border-white/8 bg-[#151619]/90 px-4 py-3 text-center">
                <div className="text-sm font-semibold text-[#f4f2ec]">{step.detailTitle}</div>
                <div className="mt-0.5 font-mono-code text-[11px] text-zinc-400">{step.detailSub}</div>
              </div>
            </div>
          </div>
        </div>

        {/* Right: Oversized Dot-Matrix Step Number */}
        <div className="hidden flex-col items-end justify-center lg:col-span-3 lg:flex">
          <DotMatrixWord text={step.num} dotSize={7} gap={3.2} className="text-[#ebe8df]" />
          <div className="mt-4 flex items-center gap-1.5">
            {ENGINE_STEPS.map((item, idx) => (
              <button
                key={item.num}
                type="button"
                aria-label={`Jump to step ${item.num}`}
                onClick={() => {
                  setActiveIdx(idx);
                  setPaused(true);
                }}
                className={`h-1.5 rounded-full transition-all ${
                  idx === activeIdx ? "w-6 bg-emerald-400" : "w-1.5 bg-zinc-700 hover:bg-zinc-500"
                }`}
              />
            ))}
          </div>
        </div>
      </div>

      {/* Bottom 3-Column Honest Guarantees Strip (Dot-Matrix Counters) */}
      <div className="mt-14 grid divide-y divide-white/8 rounded-2xl border border-white/10 bg-[#191714] md:grid-cols-3 md:divide-x md:divide-y-0">
        <div className="flex flex-col items-center justify-center px-6 py-7 text-center">
          <DotMatrixWord text="0" dotSize={4.5} gap={2.2} className="text-[#f4f2ec]" />
          <div className="mt-3 text-xs text-zinc-400">Fabricated skills in Grounded Mode</div>
        </div>
        <div className="flex flex-col items-center justify-center px-6 py-7 text-center">
          <DotMatrixWord text="60S" dotSize={4.5} gap={2.2} className="text-[#f4f2ec]" />
          <div className="mt-3 text-xs text-zinc-400">From CV upload to tailored 1-page PDF</div>
        </div>
        <div className="flex flex-col items-center justify-center px-6 py-7 text-center">
          <DotMatrixWord text="4+" dotSize={4.5} gap={2.2} className="text-[#f4f2ec]" />
          <div className="mt-3 inline-flex items-center gap-1.5 text-xs text-zinc-400">
            <span className="h-1.5 w-1.5 rounded-full bg-emerald-400" />
            ATS templates + DOCX &amp; hosted links
          </div>
        </div>
      </div>
    </div>
  );
}

/* -------------------------------------------------------------------------- */
/* 5-Card Color-Blocked Bento Feature Deck (+ OUR TOOLS)                      */
/* -------------------------------------------------------------------------- */

export function BentoToolsDeck() {
  const [tone, setTone] = useState<"Formal" | "Confident" | "Friendly">("Formal");

  const coverSnippet: Record<"Formal" | "Confident" | "Friendly", string> = {
    Formal: "Dear Hiring Team, I am writing to apply with verified PostgreSQL and FastAPI impact...",
    Confident: "Dear Hiring Team, I cut p95 API latency by 42% on production Python services...",
    Friendly: "Hi Hiring Team, I would love to bring my hands-on backend experience to your team...",
  };

  return (
    <div className="mt-10 grid gap-4 sm:grid-cols-2 lg:grid-cols-5">
      {/* Card 1: Deep Slate - Live Job Matching */}
      <div className="group relative flex min-h-[360px] flex-col justify-between overflow-hidden rounded-2xl border border-white/8 bg-[#242931] p-5 transition duration-300 hover:-translate-y-1 hover:border-white/20">
        <h3 className="font-display text-xl font-bold leading-tight tracking-[-0.03em] text-[#f4f2ec]">
          Live jobs, scored honestly
        </h3>
        <div className="my-6 space-y-2">
          {[
            { co: "Databricks", role: "Backend Intern", badge: "92% match", tone: "bg-emerald-500/20 text-emerald-300" },
            { co: "Anthropic", role: "AI Infra Ops", badge: "86% match", tone: "bg-emerald-500/15 text-emerald-300" },
            { co: "Shopify", role: "Full-Stack", badge: "1 gap", tone: "bg-amber-500/20 text-amber-300" },
            { co: "Stripe", role: "SWE Intern", badge: "Tailor", tone: "bg-white/10 text-zinc-200" },
          ].map((item) => (
            <div
              key={item.co}
              className="flex items-center justify-between gap-2 rounded-lg border border-white/8 bg-[#171a20] px-2.5 py-2 text-[10px]"
            >
              <div className="min-w-0">
                <div className="truncate font-semibold text-zinc-100">{item.role}</div>
                <div className="truncate text-[9px] text-zinc-400">{item.co}</div>
              </div>
              <span className={`shrink-0 rounded px-1.5 py-0.5 font-mono-code text-[9px] font-semibold ${item.tone}`}>
                {item.badge}
              </span>
            </div>
          ))}
        </div>
        <div className="flex items-center justify-between">
          <span className="font-mono-code text-[10px] text-zinc-400">Greenhouse · Lever · Ashby</span>
          <Link
            href="/app/jobs"
            aria-label="Open Job Search"
            className="inline-flex h-8 w-8 items-center justify-center rounded-full bg-black/35 text-zinc-200 transition group-hover:bg-white group-hover:text-zinc-950"
          >
            <Plus className="h-4 w-4" />
          </Link>
        </div>
      </div>

      {/* Card 2: Warm Charcoal - A CV for Every Role */}
      <div className="group relative flex min-h-[360px] flex-col justify-between overflow-hidden rounded-2xl border border-white/8 bg-[#23201c] p-5 transition duration-300 hover:-translate-y-1 hover:border-white/20">
        <h3 className="font-display text-xl font-bold leading-tight tracking-[-0.03em] text-[#f4f2ec]">
          A 1-page CV for every role
        </h3>
        <div className="relative my-6 flex items-center justify-center">
          <div className="w-full -rotate-2 rounded-xl border border-white/10 bg-[#171512] p-3.5 shadow-xl transition duration-300 group-hover:rotate-0">
            <div className="text-xs font-semibold text-[#f4f2ec]">Minh Nguyen</div>
            <div className="text-[9px] text-zinc-400">Backend Engineer · Vancouver, BC</div>
            <div className="mt-3 space-y-1.5">
              <div className="h-1.5 w-full rounded bg-white/15" />
              <div className="h-1.5 w-5/6 rounded bg-white/10" />
              <div className="h-1.5 w-4/6 rounded bg-emerald-400/35" />
              <div className="h-1.5 w-full rounded bg-white/10" />
            </div>
            <span className="mt-3 inline-block rotate-2 rounded-full bg-emerald-500 px-2.5 py-0.5 text-[10px] font-semibold text-zinc-950 shadow">
              Zero invented skills
            </span>
          </div>
        </div>
        <div className="flex items-center justify-between">
          <span className="font-mono-code text-[10px] text-zinc-400">PDF · DOCX · 4 Layouts</span>
          <Link
            href="/start"
            aria-label="Try Resume Studio"
            className="inline-flex h-8 w-8 items-center justify-center rounded-full bg-black/35 text-zinc-200 transition group-hover:bg-white group-hover:text-zinc-950"
          >
            <Plus className="h-4 w-4" />
          </Link>
        </div>
      </div>

      {/* Card 3: Signature Deep Emerald - Cover Letters, Never Generic */}
      <div className="group relative flex min-h-[360px] flex-col justify-between overflow-hidden rounded-2xl border border-emerald-400/25 bg-gradient-to-b from-[#057a55] to-[#045d42] p-5 transition duration-300 hover:-translate-y-1 hover:border-emerald-300/50">
        <h3 className="font-display text-xl font-bold leading-tight tracking-[-0.03em] text-white">
          Cover letters, never generic
        </h3>
        <div className="my-6 space-y-2.5">
          <div className="flex flex-wrap gap-1">
            {(["Formal", "Confident", "Friendly"] as const).map((t) => (
              <button
                key={t}
                type="button"
                onClick={() => setTone(t)}
                className={`rounded-full px-2.5 py-0.5 text-[10px] font-semibold transition ${
                  tone === t ? "bg-[#111214] text-white" : "bg-black/20 text-emerald-100 hover:bg-black/35"
                }`}
              >
                {t}
              </button>
            ))}
          </div>
          <div className="rotate-1 rounded-xl border border-white/15 bg-[#121614]/90 p-3.5 text-[10px] leading-relaxed text-zinc-200 shadow-lg transition duration-300 group-hover:rotate-0">
            <div className="font-semibold text-white">{coverSnippet[tone]}</div>
            <div className="mt-2.5 space-y-1.5">
              <div className="h-1.5 w-full rounded bg-white/15" />
              <div className="h-1.5 w-4/5 rounded bg-white/10" />
            </div>
          </div>
        </div>
        <div className="flex items-center justify-between">
          <span className="font-mono-code text-[10px] text-emerald-100/80">1-Page Formal PDF</span>
          <Link
            href="/tools"
            aria-label="Open Cover Letter Generator"
            className="inline-flex h-8 w-8 items-center justify-center rounded-full bg-black/30 text-white transition group-hover:bg-white group-hover:text-zinc-950"
          >
            <Plus className="h-4 w-4" />
          </Link>
        </div>
      </div>

      {/* Card 4: Deep Obsidian - STAR Answers Grounded in Proof */}
      <div className="group relative flex min-h-[360px] flex-col justify-between overflow-hidden rounded-2xl border border-white/8 bg-[#1b1816] p-5 transition duration-300 hover:-translate-y-1 hover:border-white/20">
        <h3 className="font-display text-xl font-bold leading-tight tracking-[-0.03em] text-[#f4f2ec]">
          An answer, grounded in proof
        </h3>
        <div className="my-6 space-y-2">
          <div className="rounded-xl border border-white/8 bg-[#25211e] p-3 text-[10px] text-zinc-300">
            <div className="font-mono-code text-[9px] uppercase tracking-wider text-zinc-500">Interviewer</div>
            <p className="mt-1">Tell me about a latency bottleneck you solved in production.</p>
          </div>
          <div className="rounded-xl border border-emerald-400/20 bg-[#232930] p-3 text-[10px] text-zinc-200">
            <div className="font-mono-code text-[9px] uppercase tracking-wider text-emerald-300">STAR Answer</div>
            <p className="mt-1">
              Indexed PostgreSQL queries and added Redis caching, cutting p95 latency 42% for 25k users.
            </p>
          </div>
        </div>
        <div className="flex items-center justify-between">
          <span className="font-mono-code text-[10px] text-zinc-400">Answer Library + Coach</span>
          <Link
            href="/app/interview"
            aria-label="Open Interview Coach"
            className="inline-flex h-8 w-8 items-center justify-center rounded-full bg-black/35 text-zinc-200 transition group-hover:bg-white group-hover:text-zinc-950"
          >
            <Plus className="h-4 w-4" />
          </Link>
        </div>
      </div>

      {/* Card 5: Muted Olive-Stone - Practice & Honest ATS Audit */}
      <div className="group relative flex min-h-[360px] flex-col justify-between overflow-hidden rounded-2xl border border-white/8 bg-[#2e2c23] p-5 transition duration-300 hover:-translate-y-1 hover:border-white/20">
        <h3 className="font-display text-xl font-bold leading-tight tracking-[-0.03em] text-[#f4f2ec]">
          Audit before you apply
        </h3>
        <div className="my-6 space-y-3 rounded-xl border border-white/8 bg-[#1e1d17]/80 p-3.5">
          <DottedScoreBar label="Keywords" score={9} activeColor="bg-emerald-400" />
          <DottedScoreBar label="Impact" score={8} activeColor="bg-amber-400" />
          <DottedScoreBar label="1-Page Fit" score={10} activeColor="bg-emerald-400" />
        </div>
        <div className="flex items-center justify-between">
          <span className="font-mono-code text-[10px] text-zinc-400">Free ATS Scanner</span>
          <Link
            href="/tools"
            aria-label="Open Free ATS Scanner"
            className="inline-flex h-8 w-8 items-center justify-center rounded-full bg-black/35 text-zinc-200 transition group-hover:bg-white group-hover:text-zinc-950"
          >
            <Plus className="h-4 w-4" />
          </Link>
        </div>
      </div>
    </div>
  );
}

/* -------------------------------------------------------------------------- */
/* Real 4-Template 1-Page US Letter Resume Preview (Preserved & Refined)      */
/* -------------------------------------------------------------------------- */

type DemoTemplate = "latex_swe" | "harvard" | "modern" | "classic";
type DemoRole = "swe" | "retail";

const TEMPLATE_OPTIONS: Array<{ id: DemoTemplate; label: string; dot: string }> = [
  { id: "latex_swe", label: "LaTeX SWE", dot: "bg-zinc-200" },
  { id: "harvard", label: "Harvard", dot: "bg-zinc-400" },
  { id: "modern", label: "Modern", dot: "bg-indigo-400" },
  { id: "classic", label: "Classic", dot: "bg-slate-400" },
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
  projects: Array<{
    name: string;
    meta: string;
    date: string;
    bullets: string[];
  }>;
  education: {
    school: string;
    degree: string;
    location: string;
    dates: string;
    coursework: string;
    honors: string;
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
    contact: [
      "Vancouver, BC",
      "(604) 555-0192",
      "minh.nguyen@example.com",
      "github.com/minhdev",
      "linkedin.com/in/minhdev",
    ],
    targetRole: "Backend Engineer",
    company: "Northstar Cloud",
    atsBefore: 58,
    atsAfter: 92,
    summary:
      "Backend software engineer specializing in high-throughput <strong>Python</strong>, <strong>FastAPI</strong>, and <strong>PostgreSQL</strong> systems, with production experience cutting p95 API latency, hardening idempotent webhook pipelines, and automating Docker CI/CD.",
    skills: [
      { cat: "Languages & Frameworks", items: "Python, TypeScript, SQL, FastAPI, Node.js, SQLAlchemy, Pydantic, REST APIs" },
      { cat: "Data & Distributed Systems", items: "PostgreSQL, pgvector, Redis, ARQ Workers, S3 / Cloudflare R2, Alembic" },
      { cat: "Infrastructure & Quality", items: "Docker, GitHub Actions CI/CD, Linux, Nginx, Pytest, OpenTelemetry, Prometheus" },
    ],
    experiences: [
      {
        title: "Software Engineer, Backend Platform",
        company: "CloudFlow Inc.",
        location: "Vancouver, BC",
        dates: "May 2024 - Present",
        bullets: [
          "Engineered async <strong>Python</strong> and <strong>FastAPI</strong> microservices backed by <strong>PostgreSQL</strong> and <strong>Redis</strong>, cutting p95 API latency from 310ms to 178ms (<strong>-42%</strong>) across 25k monthly active users.",
          "Designed idempotent Stripe and partner webhook ingestion workers with HMAC signature verification and exponential retry backoff, processing <strong>120k daily events</strong> with zero duplicate writes.",
          "Automated <strong>Docker</strong> and GitHub Actions CI/CD test suites across 4 staging environments, shortening release verification cycles from 45 minutes to <strong>8 minutes</strong>.",
          "Built structured JSON observability with request-ID tracing and slow-query alerts, reducing mean time to diagnose production API incidents by <strong>55%</strong>.",
        ],
      },
      {
        title: "Software Developer Intern",
        company: "Pacific Labs",
        location: "Burnaby, BC",
        dates: "Sep 2023 - Apr 2024",
        bullets: [
          "Built internal analytics endpoints in <strong>Python</strong> and <strong>PostgreSQL</strong>, adding composite B-tree indexes that cut executive dashboard query times by <strong>60%</strong> across 4M+ event rows.",
          "Refactored legacy synchronous CSV import jobs into batched async background workers, increasing ingestion throughput <strong>3.4x</strong> while capping container RAM usage under 512MB.",
          "Authored 48 automated <strong>Pytest</strong> integration tests and OpenAPI schema contracts across 5 engineers, catching 14 breaking payload regressions prior to production deploys.",
        ],
      },
    ],
    projectSectionTitle: "Technical Projects",
    projects: [
      {
        name: "QueuePulse",
        meta: "Python, FastAPI, Redis Streams, PostgreSQL, Docker",
        date: "2025",
        bullets: [
          "Architected a distributed background task scheduler with dead-letter queues, priority lanes, and Prometheus metrics sustaining <strong>5,000 jobs/sec</strong> in k6 load benchmarks.",
          "Implemented lease-based worker heartbeats and automatic stale-job recovery so abrupt container restarts lose zero queued tasks.",
        ],
      },
      {
        name: "VectorDoc Search",
        meta: "FastAPI, PostgreSQL pgvector, TypeScript, Next.js",
        date: "2024",
        bullets: [
          "Built a hybrid BM25 + HNSW vector search engine over 180k technical documentation chunks delivering <strong>sub-14ms p95 retrieval</strong> with citation highlighting.",
          "Added incremental document re-indexing and content-hash deduplication to cut embedding API spend by <strong>68%</strong> on repeat syncs.",
        ],
      },
    ],
    education: {
      school: "Simon Fraser University",
      degree: "B.Sc. in Computer Science (Honours) - GPA: 3.84 / 4.00",
      location: "Burnaby, BC",
      dates: "Sep 2020 - Apr 2025",
      coursework: "Distributed Systems, Database Systems, Operating Systems, Computer Networks, Algorithms",
      honors: "Dean's Honour Roll (6 terms) · Undergraduate Teaching Assistant (CMPT 354 Database Systems)",
    },
    certifications: ["AWS Certified Developer - Associate", "Docker Certified Associate"],
    originalBullet:
      "Built Python and FastAPI backend services using PostgreSQL and Redis that cut p95 API latency by 42% for 25k users.",
    tailoredBulletHtml:
      "Engineered async <strong>Python</strong> and <strong>FastAPI</strong> microservices backed by <strong>PostgreSQL</strong> and <strong>Redis</strong>, cutting p95 API latency from 310ms to 178ms (<strong>-42%</strong>) across 25k monthly active users.",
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
      "Detail-oriented retail operations specialist with 3+ years of high-volume store execution, proven strengths in <strong>99.3% inventory accuracy</strong>, automated <strong>replenishment</strong>, omnichannel fulfillment, and associate onboarding.",
    skills: [
      {
        cat: "Inventory & Supply Operations",
        items: "Cycle Counts, Inventory Accuracy, RFID Scanning, Replenishment, Shipping & Receiving, Loss Prevention",
      },
      {
        cat: "Store & Omnichannel Execution",
        items: "POS Systems, BOPIS Order Fulfillment, Merchandising Floor Sets, Shrink Reduction, Vendor Audits",
      },
      {
        cat: "Leadership & Tools",
        items: "Shift Coordination, New-Hire Training, Excel / Google Sheets Reporting, WHMIS Safety Compliance",
      },
    ],
    experiences: [
      {
        title: "Senior Sales & Operations Associate",
        company: "Pacific Sporting Goods",
        location: "Burnaby, BC",
        dates: "Jan 2024 - Present",
        bullets: [
          "Executed daily <strong>replenishment</strong> and RFID cycle counts at <strong>99.3% inventory accuracy</strong> across 3 flagship departments ($2.4M annual volume) while assisting 60+ guests per shift.",
          "Coordinated seasonal <strong>merchandising</strong> floor sets and backroom zone reorganization ahead of peak holiday promotions, reducing stockroom retrieval times by <strong>30%</strong>.",
          "Processed high-volume <strong>POS</strong> checkouts, returns, and same-day online-to-store <strong>order fulfillment</strong> (120+ weekly BOPIS orders) with zero cash drawer discrepancies.",
          "Partnered with store leadership to audit high-shrink SKU aisles weekly, helping cut annual inventory shrink by <strong>18%</strong> year-over-year.",
        ],
      },
      {
        title: "Stock & Customer Support Associate",
        company: "Harbour Market",
        location: "Vancouver, BC",
        dates: "May 2022 - Dec 2023",
        bullets: [
          "Received, verified, and logged <strong>400+ weekly inbound SKU cartons</strong> against vendor manifests while maintaining zero-incident backroom safety standards.",
          "Trained 6 seasonal associates on handheld scanner workflows, price-change audits, and rapid store opening procedures, cutting onboarding ramp time in half.",
          "Resolved 25+ daily order inquiries and exchange requests on the sales floor, maintaining a <strong>96% post-visit satisfaction</strong> rating across quarterly surveys.",
        ],
      },
    ],
    projectSectionTitle: "Leadership & Operations Initiatives",
    projects: [
      {
        name: "Backroom Bin-Labeling & Restock Playbook",
        meta: "Pacific Sporting Goods · Process Improvement",
        date: "2024",
        bullets: [
          "Redesigned 14 footwear and apparel stock bays with barcode zone maps and top-mover restock lists, shaving 40 minutes off daily closing recovery shifts.",
        ],
      },
      {
        name: "Campus Orientation Logistics Lead",
        meta: "Langara College · Event Operations & Volunteer Coordination",
        date: "2024",
        bullets: [
          "Managed supply staging, check-in queues, and shift schedules for 18 student volunteers supporting <strong>450+ incoming students</strong> across 2 campus buildings.",
        ],
      },
    ],
    education: {
      school: "Langara College",
      degree: "Diploma in Business Operations - GPA: 3.72 / 4.00",
      location: "Vancouver, BC",
      dates: "Sep 2022 - Apr 2024",
      coursework: "Supply Chain Fundamentals, Retail Merchandising, Business Analytics, Operations Management",
      honors: "Dean's List (3 semesters) · Student Business Operations Association",
    },
    certifications: ["Occupational First Aid Level 1", "WHMIS Workplace Safety"],
    originalBullet:
      "Restocked shelves, ran inventory counts at 99% accuracy across 3 departments, and helped 60+ daily customers on the floor.",
    tailoredBulletHtml:
      "Executed daily <strong>replenishment</strong> and RFID cycle counts at <strong>99.3% inventory accuracy</strong> across 3 flagship departments ($2.4M annual volume) while assisting 60+ guests per shift.",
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
      font: "'Cambria', 'Times New Roman', Georgia, serif",
      accent: "#0f172a",
      headerAlign: "center",
      border: "1px solid #0f172a",
      headerBg: "transparent",
      headerPad: "0 0 2px 0",
      headerBorder: "none",
      headerRadius: "0",
      h2Variant: "small-caps",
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
      headerPad: "0 0 6px 0",
      headerBorder: "border-bottom: 3px double #111111;",
      headerRadius: "0",
      h2Variant: "small-caps",
      h2Bg: "transparent",
      h2Pad: "0 0 2px 0",
      topBar: "none",
    },
    modern: {
      font: "'Inter', -apple-system, BlinkMacSystemFont, sans-serif",
      accent: "#4338ca",
      headerAlign: "left",
      border: "1.5px solid #4338ca",
      headerBg: "#EEF2FF",
      headerPad: "10px 14px",
      headerBorder: "border-left: 4px solid #4338ca;",
      headerRadius: "6px",
      h2Variant: "normal",
      h2Bg: "#F8FAFC",
      h2Pad: "2px 7px",
      topBar: "none",
    },
    classic: {
      font: "'Helvetica Neue', Arial, sans-serif",
      accent: "#1e293b",
      headerAlign: "left",
      border: "1px solid #cbd5e1",
      headerBg: "transparent",
      headerPad: "0 0 6px 0",
      headerBorder: "border-bottom: 2px solid #1e293b;",
      headerRadius: "0",
      h2Variant: "normal",
      h2Bg: "transparent",
      h2Pad: "0 0 2px 0",
      topBar: "4px solid #1e293b",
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
  const projHtml = ex.projects
    .map(
      (p) => `
      <div class="entry">
        <div class="entry-head">
          <span>${p.name} <span class="sep">|</span> <span class="meta">${p.meta}</span></span>
          <span class="date">${p.date}</span>
        </div>
        <ul>${p.bullets.map((b) => `<li>${b}</li>`).join("")}</ul>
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
    font-size: 9.1pt;
    line-height: 1.33;
    width: 816px;
    height: 1030px;
    padding: 26px 38px;
    border-top: ${s.topBar};
  }
  header {
    text-align: ${s.headerAlign};
    margin-bottom: 8px;
    background: ${s.headerBg};
    padding: ${s.headerPad};
    border-radius: ${s.headerRadius};
    ${s.headerBorder}
  }
  h1 { font-size: 20pt; color: ${s.accent}; letter-spacing: -0.015em; font-weight: 700; line-height: 1.1; }
  .contact { font-size: 8.5pt; color: #475569; margin-top: 3px; }
  section { margin-top: 8.5px; }
  h2 {
    font-size: 9.6pt;
    text-transform: uppercase;
    font-variant: ${s.h2Variant};
    letter-spacing: 0.06em;
    color: ${s.accent};
    border-bottom: ${s.border};
    background: ${s.h2Bg};
    padding: ${s.h2Pad};
    margin-bottom: 4.5px;
    font-weight: 700;
  }
  .entry { margin-bottom: 6px; }
  .entry:last-child { margin-bottom: 0; }
  .entry-head { display: flex; justify-content: space-between; gap: 12px; font-weight: 700; font-size: 9.3pt; }
  .entry-head .date { font-weight: 500; font-style: italic; color: #334155; white-space: nowrap; }
  .entry-head .sep { font-weight: 400; color: #94a3b8; margin: 0 2px; }
  .entry-head .meta { font-weight: 400; font-style: italic; color: #475569; font-size: 8.8pt; }
  .entry-sub { display: flex; justify-content: space-between; font-size: 8.8pt; color: #475569; font-style: italic; margin-top: 0.5px; }
  ul { margin-left: 15px; margin-top: 2px; }
  li { margin-bottom: 2px; }
  li:last-child { margin-bottom: 0; }
  .skills-row { margin-bottom: 2px; }
  .skills-row:last-child { margin-bottom: 0; }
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
    <h2>Technical Skills</h2>
    ${skillsHtml}
  </section>
  <section>
    <h2>Experience</h2>
    ${expHtml}
  </section>
  <section>
    <h2>${ex.projectSectionTitle}</h2>
    ${projHtml}
  </section>
  <section>
    <h2>Education</h2>
    <div class="entry">
      <div class="entry-head"><span>${ex.education.school}</span><span class="date">${ex.education.dates}</span></div>
      <div class="entry-sub"><span>${ex.education.degree}</span><span>${ex.education.location}</span></div>
      <ul>
        <li><strong>Honors &amp; Teaching:</strong> ${ex.education.honors}</li>
        <li><strong>Relevant Coursework:</strong> ${ex.education.coursework}</li>
      </ul>
    </div>
  </section>
  <section>
    <h2>Certifications</h2>
    <div class="skills-row">${ex.certifications.join(" &nbsp;&middot;&nbsp; ")}</div>
  </section>
</body>
</html>`;
}

const SHEET_W = 816;
const SHEET_H = 1030;

export function HeroResumeDemo() {
  const [roleKey, setRoleKey] = useState<DemoRole>("swe");
  const [template, setTemplate] = useState<DemoTemplate>("latex_swe");
  const [view, setView] = useState<"resume" | "diff">("resume");
  const paperHostRef = useRef<HTMLDivElement | null>(null);
  const [hostWidth, setHostWidth] = useState<number>(560);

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
    <div className="grid items-start gap-6 lg:grid-cols-12">
      {/* Left: Studio Controls & Fact-Check Summary */}
      <div className="space-y-4 lg:col-span-5">
        <div className="rounded-xl border border-white/10 bg-[#171614] p-4">
          <div className="font-mono-code text-[10px] uppercase tracking-wider text-zinc-500">1. Choose Sample Role</div>
          <div className="mt-2.5 flex flex-wrap gap-1.5">
            {(["swe", "retail"] as DemoRole[]).map((key) => (
              <button
                key={key}
                type="button"
                onClick={() => setRoleKey(key)}
                className={`rounded-lg px-3 py-1.5 text-xs font-semibold transition ${
                  roleKey === key
                    ? "bg-[#f4f2ec] text-[#111214]"
                    : "border border-white/10 bg-white/[0.04] text-zinc-300 hover:bg-white/10"
                }`}
              >
                {HERO_EXAMPLES[key].tabLabel}
              </button>
            ))}
          </div>

          <div className="mt-4 font-mono-code text-[10px] uppercase tracking-wider text-zinc-500">
            2. Switch Live Template
          </div>
          <div className="mt-2 flex flex-wrap gap-1.5">
            {TEMPLATE_OPTIONS.map((tpl) => (
              <button
                key={tpl.id}
                type="button"
                onClick={() => {
                  setTemplate(tpl.id);
                  setView("resume");
                }}
                className={`inline-flex items-center gap-1.5 rounded-lg px-2.5 py-1.5 text-xs font-medium transition ${
                  template === tpl.id && view === "resume"
                    ? "bg-emerald-500/20 text-emerald-300 ring-1 ring-emerald-400/40"
                    : "border border-white/10 bg-white/[0.03] text-zinc-400 hover:text-zinc-100"
                }`}
              >
                <span className={`h-1.5 w-1.5 rounded-full ${tpl.dot}`} />
                {tpl.label}
              </button>
            ))}
          </div>

          <div className="mt-4 flex items-center justify-between border-t border-white/8 pt-4">
            <div>
              <div className="font-mono-code text-[10px] uppercase tracking-wider text-zinc-500">ATS Match Lift</div>
              <div className="mt-0.5 font-mono-code text-lg font-bold tabular-nums text-emerald-400">
                {ex.atsBefore} -&gt; {ex.atsAfter}
              </div>
            </div>
            <button
              type="button"
              onClick={() => setView((v) => (v === "resume" ? "diff" : "resume"))}
              className={`rounded-lg border px-3 py-1.5 text-xs font-semibold transition ${
                view === "diff"
                  ? "border-emerald-400 bg-emerald-500 text-zinc-950"
                  : "border-white/15 bg-white/5 text-zinc-200 hover:bg-white/10"
              }`}
            >
              {view === "diff" ? "Back to 1-Page Sheet" : "Inspect Fact-Check"}
            </button>
          </div>
        </div>

        <div className="rounded-xl border border-white/10 bg-[#171614] p-4">
          <div className="font-mono-code text-[10px] uppercase tracking-wider text-zinc-500">
            Verified Keywords Matched
          </div>
          <div className="mt-2.5 flex flex-wrap gap-1.5">
            {ex.matchedKeywords.map((kw) => (
              <span
                key={kw}
                className="inline-flex items-center gap-1 rounded-full bg-emerald-500/15 px-2.5 py-0.5 text-[11px] font-medium text-emerald-300"
              >
                <Check className="h-3 w-3" /> {kw}
              </span>
            ))}
          </div>
          <div className="mt-3 flex items-center gap-1.5 rounded-lg border border-amber-400/25 bg-amber-500/10 px-3 py-2 text-[11px] text-amber-200">
            <X className="h-3.5 w-3.5 shrink-0 text-amber-400" />
            <span>
              <strong>Honest gap:</strong> {ex.honestGap}
            </span>
          </div>
        </div>
      </div>

      {/* Right: Crisp Scaled White 1-Page Sheet or Fact-Check Diff */}
      <div className="lg:col-span-7">
        {view === "resume" ? (
          <div
            ref={paperHostRef}
            style={{ height: `${scaledHeight}px` }}
            className="relative mx-auto w-full overflow-hidden rounded-lg bg-white shadow-[0_20px_50px_rgba(0,0,0,0.45)] ring-1 ring-white/15"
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
          <div className="space-y-4 rounded-xl border border-white/10 bg-[#171614] p-5 text-xs">
            <div>
              <div className="flex items-center justify-between text-[11px] text-zinc-400">
                <span className="font-mono-code uppercase tracking-wider">Original Master CV Bullet</span>
                <span>Source Record</span>
              </div>
              <p className="mt-2 rounded-lg border border-white/8 bg-[#111214] px-3.5 py-3 text-zinc-400 line-through">
                {ex.originalBullet}
              </p>
            </div>
            <div>
              <div className="flex items-center justify-between text-[11px]">
                <span className="font-mono-code uppercase tracking-wider text-emerald-300">
                  Tailored for {ex.targetRole} @ {ex.company}
                </span>
                <span className="rounded bg-emerald-500/20 px-2 py-0.5 font-mono-code text-[10px] font-semibold text-emerald-300">
                  100% Grounded
                </span>
              </div>
              <p
                className="mt-2 rounded-lg border border-emerald-400/25 bg-emerald-950/35 px-3.5 py-3 leading-relaxed text-zinc-100"
                dangerouslySetInnerHTML={{ __html: ex.tailoredBulletHtml }}
              />
            </div>
          </div>
        )}
      </div>
    </div>
  );
}

/* -------------------------------------------------------------------------- */
/* Tabbed macOS Product Browser (#see-it-working)                             */
/* -------------------------------------------------------------------------- */

type ShowcaseTab = "studio" | "jobs" | "cover" | "interview" | "tracker";

const SHOWCASE_TABS: Array<{ id: ShowcaseTab; label: string; path: string; icon: typeof FileText }> = [
  { id: "studio", label: "Resume Studio", path: "smartresume.dev/app/resumes", icon: FileText },
  { id: "jobs", label: "Job Match", path: "smartresume.dev/app/jobs", icon: Briefcase },
  { id: "cover", label: "Cover Letters", path: "smartresume.dev/app/cover-letters", icon: Wand2 },
  { id: "interview", label: "Interview Coach", path: "smartresume.dev/app/interview", icon: Mic },
  { id: "tracker", label: "Applications", path: "smartresume.dev/app/applications", icon: Kanban },
];

const DEMO_MATCHED_JOBS = [
  {
    id: "databricks",
    company: "Databricks",
    initials: "DB",
    badgeColor: "bg-orange-500/20 text-orange-300",
    role: "Backend Software Engineer Intern",
    meta: "Vancouver / Remote · Full-time",
    score: "92% match",
    status: "Tailored",
    statusTone: "bg-emerald-500/20 text-emerald-300",
    reasons: [
      { ok: true, text: "Matches verified Python, FastAPI, PostgreSQL & Docker experience" },
      { ok: true, text: "Remote-friendly and aligns with your target role & location" },
      { ok: false, text: "Lists Kubernetes as preferred, flagged honestly off your resume" },
    ],
  },
  {
    id: "anthropic",
    company: "Anthropic",
    initials: "AN",
    badgeColor: "bg-amber-500/20 text-amber-200",
    role: "Infrastructure Software Engineer",
    meta: "San Francisco, CA · Hybrid",
    score: "86% match",
    status: "Ready",
    statusTone: "bg-white/10 text-zinc-200",
    reasons: [
      { ok: true, text: "Strong overlap on async Python workers, Redis queues & observability" },
      { ok: true, text: "Proven p95 latency reduction metric cited directly from Master Profile" },
      { ok: false, text: "Asks for Terraform experience, shown as a transparent study gap" },
    ],
  },
  {
    id: "shopify",
    company: "Shopify",
    initials: "SH",
    badgeColor: "bg-emerald-500/20 text-emerald-300",
    role: "Full-Stack Developer Intern",
    meta: "Remote, Canada · Co-op",
    score: "89% match",
    status: "Applied",
    statusTone: "bg-emerald-500/20 text-emerald-300",
    reasons: [
      { ok: true, text: "Matches TypeScript, React, REST APIs, and automated testing" },
      { ok: true, text: "Canadian remote role with verified work authorization match" },
      { ok: false, text: "Mentions Ruby on Rails as nice-to-have (not fabricated)" },
    ],
  },
  {
    id: "stripe",
    company: "Stripe",
    initials: "ST",
    badgeColor: "bg-indigo-500/20 text-indigo-300",
    role: "Backend Engineer, Payments",
    meta: "Toronto, ON · Hybrid",
    score: "88% match",
    status: "Queued",
    statusTone: "bg-white/10 text-zinc-300",
    reasons: [
      { ok: true, text: "Direct experience with idempotent webhook processing & retry backoff" },
      { ok: true, text: "PostgreSQL schema design and unit-tested billing flows verified" },
      { ok: false, text: "Mentions Go in bonus qualifications, listed cleanly in gaps" },
    ],
  },
];

export function EditorialProductShowcase() {
  const [tab, setTab] = useState<ShowcaseTab>("studio");
  const [selectedJobId, setSelectedJobId] = useState<string>(DEMO_MATCHED_JOBS[0].id);
  const [letterTone, setLetterTone] = useState<"Professional" | "Confident" | "Friendly">("Professional");

  const activeTabMeta = SHOWCASE_TABS.find((t) => t.id === tab) || SHOWCASE_TABS[0];
  const selectedJob = DEMO_MATCHED_JOBS.find((j) => j.id === selectedJobId) || DEMO_MATCHED_JOBS[0];

  return (
    <div className="mx-auto max-w-6xl px-4 sm:px-6">
      {/* Header Row: Editorial Display Title + Pill Tabs */}
      <div className="flex flex-col justify-between gap-6 lg:flex-row lg:items-end">
        <div>
          <div className="font-mono-code text-[11px] uppercase tracking-widest text-zinc-500">+ The Product</div>
          <h2 className="mt-3 font-display text-4xl font-bold leading-[1.02] tracking-[-0.04em] text-[#f4f2ec] sm:text-6xl">
            See it
            <br />
            <span className="mt-1 inline-block rounded-sm bg-[#272a30] px-3 py-0.5 text-[#f4f2ec]">working.</span>
          </h2>
        </div>

        <div className="flex flex-wrap gap-2">
          {SHOWCASE_TABS.map((t) => {
            const Icon = t.icon;
            const active = t.id === tab;
            return (
              <button
                key={t.id}
                type="button"
                onClick={() => setTab(t.id)}
                className={`inline-flex items-center gap-1.5 rounded-full px-3.5 py-2 text-xs font-medium transition ${
                  active
                    ? "bg-[#2a2d34] text-[#f4f2ec] ring-1 ring-white/20"
                    : "border border-white/10 bg-[#191816] text-zinc-400 hover:border-white/20 hover:text-zinc-200"
                }`}
              >
                <Icon className="h-3.5 w-3.5" />
                {t.label}
              </button>
            );
          })}
        </div>
      </div>

      {/* macOS-Style Dark Browser Showcase Frame */}
      <div className="mt-8 overflow-hidden rounded-2xl border border-white/12 bg-[#1c1f24] shadow-[0_32px_90px_rgba(0,0,0,0.6)]">
        {/* Browser Chrome */}
        <div className="flex items-center justify-between border-b border-white/10 bg-[#181614] px-4 py-3">
          <div className="flex items-center gap-1.5">
            <span className="h-2.5 w-2.5 rounded-full bg-rose-500/75" />
            <span className="h-2.5 w-2.5 rounded-full bg-amber-400/75" />
            <span className="h-2.5 w-2.5 rounded-full bg-emerald-400/75" />
          </div>
          <div className="font-mono-code text-[11px] uppercase tracking-wider text-zinc-500">
            {activeTabMeta.path}
          </div>
          <Link
            href="/start"
            className="hidden items-center gap-1 font-mono-code text-[10px] font-semibold text-emerald-300 hover:underline sm:inline-flex"
          >
            Try live <ArrowRight className="h-3 w-3" />
          </Link>
        </div>

        {/* Browser Body */}
        <div className="p-4 sm:p-7">
          {tab === "studio" && <HeroResumeDemo />}

          {tab === "jobs" && (
            <div className="grid gap-5 lg:grid-cols-12">
              <div className="rounded-xl border border-white/10 bg-[#161513] p-4 lg:col-span-7">
                <div className="mb-3 flex items-center justify-between font-mono-code text-[10px] uppercase tracking-wider text-zinc-500">
                  <span>Live ATS Matches · Click a role</span>
                  <span>Greenhouse · Lever · Ashby</span>
                </div>
                <div className="space-y-2">
                  {DEMO_MATCHED_JOBS.map((job) => {
                    const active = job.id === selectedJob.id;
                    return (
                      <button
                        key={job.id}
                        type="button"
                        onClick={() => setSelectedJobId(job.id)}
                        className={`flex w-full items-center justify-between gap-3 rounded-xl border px-3.5 py-3 text-left transition ${
                          active
                            ? "border-emerald-400/40 bg-white/[0.06]"
                            : "border-white/8 bg-white/[0.02] hover:border-white/15 hover:bg-white/[0.04]"
                        }`}
                      >
                        <div className="flex min-w-0 items-center gap-3">
                          <span
                            className={`inline-flex h-8 w-8 shrink-0 items-center justify-center rounded-lg font-mono-code text-[11px] font-bold ${job.badgeColor}`}
                          >
                            {job.initials}
                          </span>
                          <div className="min-w-0">
                            <div className="truncate text-xs font-semibold text-[#f4f2ec]">{job.role}</div>
                            <div className="truncate text-[11px] text-zinc-400">
                              {job.company} · {job.meta}
                            </div>
                          </div>
                        </div>
                        <span className={`shrink-0 rounded-full px-2.5 py-1 font-mono-code text-[10px] font-semibold ${job.statusTone}`}>
                          {job.score}
                        </span>
                      </button>
                    );
                  })}
                </div>
              </div>

              <div className="flex flex-col justify-between rounded-xl border border-white/10 bg-[#161513] p-5 lg:col-span-5">
                <div>
                  <div className="font-mono-code text-[10px] uppercase tracking-wider text-zinc-500">
                    Why This Is A Match
                  </div>
                  <h3 className="mt-2 font-display text-xl font-bold text-[#f4f2ec]">
                    {selectedJob.role} at {selectedJob.company}
                  </h3>
                  <ul className="mt-4 space-y-3 text-xs text-zinc-300">
                    {selectedJob.reasons.map((r) => (
                      <li key={r.text} className="flex items-start gap-2.5">
                        {r.ok ? (
                          <CheckCircle2 className="mt-0.5 h-4 w-4 shrink-0 text-emerald-400" />
                        ) : (
                          <X className="mt-0.5 h-4 w-4 shrink-0 text-amber-400" />
                        )}
                        <span className="leading-relaxed">{r.text}</span>
                      </li>
                    ))}
                  </ul>
                </div>
                <div className="mt-6 flex items-center justify-between border-t border-white/10 pt-4">
                  <span className="rounded-md bg-emerald-500/15 px-2.5 py-1 font-mono-code text-[11px] font-semibold text-emerald-300">
                    {selectedJob.status} · Grounded CV
                  </span>
                  <Link
                    href="/start"
                    className="inline-flex items-center gap-1.5 rounded-lg bg-[#f4f2ec] px-3.5 py-1.5 text-xs font-semibold text-[#111214] transition hover:bg-white"
                  >
                    Tailor for role <ArrowRight className="h-3.5 w-3.5" />
                  </Link>
                </div>
              </div>
            </div>
          )}

          {tab === "cover" && (
            <div className="grid gap-6 lg:grid-cols-12">
              <div className="space-y-4 rounded-xl border border-white/10 bg-[#161513] p-5 lg:col-span-5">
                <div className="font-mono-code text-[10px] uppercase tracking-wider text-zinc-500">
                  Formal 1-Page Cover Letters
                </div>
                <h3 className="font-display text-xl font-bold text-[#f4f2ec]">
                  Cited directly from your real projects.
                </h3>
                <p className="text-xs leading-relaxed text-zinc-400">
                  Switch tone in one click, edit inline, and export print-ready 1-page PDF or DOCX alongside your
                  tailored resume.
                </p>
                <div className="flex flex-wrap gap-2 pt-1">
                  {(["Professional", "Confident", "Friendly"] as const).map((t) => (
                    <button
                      key={t}
                      type="button"
                      onClick={() => setLetterTone(t)}
                      className={`rounded-full px-3 py-1.5 text-xs font-semibold transition ${
                        letterTone === t
                          ? "bg-emerald-500 text-zinc-950"
                          : "border border-white/10 bg-white/5 text-zinc-300 hover:bg-white/10"
                      }`}
                    >
                      {t}
                    </button>
                  ))}
                </div>
                <Link
                  href="/tools"
                  className="inline-flex items-center gap-1.5 rounded-lg bg-[#f4f2ec] px-4 py-2 text-xs font-semibold text-[#111214] transition hover:bg-white"
                >
                  Open Free Cover Letter Tool <ArrowRight className="h-3.5 w-3.5" />
                </Link>
              </div>
              <div className="rounded-xl bg-white p-6 text-zinc-900 shadow-2xl lg:col-span-7">
                <div className="border-b border-zinc-200 pb-3">
                  <div className="text-base font-bold">Minh Nguyen</div>
                  <div className="text-[11px] text-zinc-500">
                    Vancouver, BC · minh.nguyen@example.com · github.com/minhdev
                  </div>
                </div>
                <div className="mt-4 space-y-3 font-serif text-xs leading-relaxed text-zinc-800">
                  <p className="font-semibold">Dear Northstar Cloud Engineering Team,</p>
                  <p>
                    {letterTone === "Professional" &&
                      "I am excited to apply for the Backend Engineer role at Northstar Cloud. At CloudFlow Inc., I engineered async Python and FastAPI microservices backed by PostgreSQL and Redis that reduced p95 API latency by 42% across 25k active users."}
                    {letterTone === "Confident" &&
                      "Northstar Cloud needs backend engineers who ship reliable, low-latency infrastructure. At CloudFlow Inc., I cut p95 API latency by 42% across 25k users using async Python, FastAPI, PostgreSQL, and Redis, and reduced staging verification time from 45 minutes to 8."}
                    {letterTone === "Friendly" &&
                      "I have followed Northstar Cloud's engineering work closely and would love to contribute to your backend team. Over the past year at CloudFlow Inc., I helped bring p95 API latency down by 42% using Python, FastAPI, PostgreSQL, and Redis."}
                  </p>
                  <p>
                    Every project and metric above maps directly to my verified resume profile, and I would welcome the
                    chance to walk through my distributed QueuePulse architecture in an interview.
                  </p>
                  <p className="pt-1 font-semibold">Sincerely, Minh Nguyen</p>
                </div>
              </div>
            </div>
          )}

          {tab === "interview" && (
            <div className="grid gap-5 lg:grid-cols-12">
              <div className="space-y-3 rounded-xl border border-white/10 bg-[#161513] p-5 lg:col-span-7">
                <div className="font-mono-code text-[10px] uppercase tracking-wider text-zinc-500">
                  Role-Specific STAR Mock Interview
                </div>
                <div className="rounded-xl border border-white/10 bg-[#1f2126] p-4 text-xs text-zinc-200">
                  <span className="font-mono-code text-[10px] uppercase text-zinc-400">Interviewer</span>
                  <p className="mt-1.5 leading-relaxed">
                    Walk me through how you prevented duplicate webhook processing in your CloudFlow ingestion worker.
                  </p>
                </div>
                <div className="rounded-xl border border-emerald-400/25 bg-emerald-950/30 p-4 text-xs text-zinc-100">
                  <span className="font-mono-code text-[10px] uppercase text-emerald-300">Model STAR Upgrade</span>
                  <p className="mt-1.5 leading-relaxed">
                    <strong>Situation/Task:</strong> Retries risked double-processing 120k daily webhook events.{" "}
                    <strong>Action:</strong> Stored unique event IDs with database constraints and exponential retry
                    backoff. <strong>Result:</strong> Achieved zero duplicate writes across production spikes.
                  </p>
                </div>
              </div>
              <div className="flex flex-col justify-between rounded-xl border border-white/10 bg-[#161513] p-5 lg:col-span-5">
                <div className="space-y-3.5">
                  <div className="font-mono-code text-[10px] uppercase tracking-wider text-zinc-500">
                    Live Rubric Breakdown
                  </div>
                  <DottedScoreBar label="Clarity" score={9} />
                  <DottedScoreBar label="Structure" score={9} />
                  <DottedScoreBar label="Impact" score={8} activeColor="bg-amber-400" />
                  <DottedScoreBar label="Grounding" score={10} />
                </div>
                <div className="mt-6 flex items-center justify-between border-t border-white/10 pt-4 text-xs">
                  <span className="text-zinc-400">Voice or text · Thank-you email export</span>
                  <Link href="/app/interview" className="font-semibold text-emerald-300 hover:underline">
                    Start Session -&gt;
                  </Link>
                </div>
              </div>
            </div>
          )}

          {tab === "tracker" && (
            <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
              {[
                {
                  stage: "Saved",
                  dot: "bg-zinc-400",
                  items: [
                    { co: "Stripe", role: "Backend Intern", note: "Tailor kit ready" },
                    { co: "Vercel", role: "DX Engineer", note: "88% match" },
                  ],
                },
                {
                  stage: "Applied",
                  dot: "bg-sky-400",
                  items: [
                    { co: "Databricks", role: "SWE Intern", note: "PDF + Cover Letter sent" },
                    { co: "Shopify", role: "Full-Stack Co-op", note: "Follow up Fri" },
                  ],
                },
                {
                  stage: "Interview",
                  dot: "bg-emerald-400",
                  items: [{ co: "Northstar Cloud", role: "Backend Engineer", note: "STAR prep 9/10" }],
                },
                {
                  stage: "Offer",
                  dot: "bg-amber-400",
                  items: [{ co: "Pacific Labs", role: "SWE Return Offer", note: "Reviewing comp" }],
                },
              ].map((col) => (
                <div key={col.stage} className="rounded-xl border border-white/10 bg-[#161513] p-3.5">
                  <div className="mb-3 flex items-center justify-between text-xs font-semibold text-[#f4f2ec]">
                    <span className="inline-flex items-center gap-1.5">
                      <span className={`h-2 w-2 rounded-full ${col.dot}`} />
                      {col.stage}
                    </span>
                    <span className="font-mono-code text-[10px] text-zinc-500">{col.items.length}</span>
                  </div>
                  <div className="space-y-2">
                    {col.items.map((card) => (
                      <div key={card.co} className="rounded-lg border border-white/8 bg-[#1f2126] p-3">
                        <div className="text-xs font-semibold text-zinc-100">{card.role}</div>
                        <div className="text-[11px] text-zinc-400">{card.co}</div>
                        <div className="mt-2 font-mono-code text-[10px] text-emerald-300">{card.note}</div>
                      </div>
                    ))}
                  </div>
                </div>
              ))}
            </div>
          )}
        </div>
      </div>
    </div>
  );
}

/* -------------------------------------------------------------------------- */
/* Verification Badge Motif (Editorial Manifesto Centerpiece)                 */
/* -------------------------------------------------------------------------- */

export function GroundedShieldMotif() {
  return (
    <div className="my-8 inline-flex items-center gap-3 rounded-2xl border border-white/10 bg-white/[0.04] px-5 py-3 shadow-lg">
      <span className="inline-flex h-10 w-10 items-center justify-center rounded-xl bg-emerald-500/15 text-emerald-300 ring-1 ring-emerald-400/30">
        <ShieldCheck className="h-5 w-5" />
      </span>
      <div className="text-left">
        <div className="font-mono-code text-[10px] uppercase tracking-widest text-emerald-300">
          Verified ExperienceGraph
        </div>
        <div className="text-xs font-medium text-zinc-300">Every bullet traces back to real proof</div>
      </div>
      <Sparkles className="ml-1 h-4 w-4 text-zinc-500" />
    </div>
  );
}
