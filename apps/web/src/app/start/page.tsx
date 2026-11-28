"use client";

import Link from "next/link";
import { useState } from "react";
import { ArrowRight, CheckCircle2, Sparkles } from "lucide-react";
import { PublicNavbar } from "@/components/Navbar";
import { apiFetch } from "@/lib/api";

interface PreviewResponse {
  verified_skills_found: string[];
  ats_score_before: number;
  ats_score_after: number;
  sample_matches: Array<{
    company: string;
    role: string;
    salary: string;
    work_mode: string;
    score: number;
    matched_skills: string[];
    missing_skills: string[];
  }>;
  tailored_diff_preview: Array<{
    section: string;
    citation_label: string;
    original_text: string;
    tailored_text: string;
  }>;
}

const SAMPLE_CV = `Zen Nguyen — Backend & AI Engineer
Skills: Python, TypeScript, FastAPI, React, Next.js, PostgreSQL, Redis, Docker, Playwright.
Experience:
- Engineered async FastAPI services backed by PostgreSQL, cutting API p95 latency by 42%.
- Built multi-tenant job ingestion pipeline with Redis queues and automated pytest CI.`;

export default function InstantStartPage() {
  const [resumeText, setResumeText] = useState(SAMPLE_CV);
  const [targetRole, setTargetRole] = useState("Backend Software Engineer");
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");
  const [preview, setPreview] = useState<PreviewResponse | null>(null);

  const runPreview = async () => {
    setLoading(true);
    setError("");
    try {
      const data = await apiFetch<PreviewResponse>("/api/v1/tools/instant-preview", {
        method: "POST",
        body: JSON.stringify({ resume_text: resumeText, target_role: targetRole }),
      });
      setPreview(data);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to run preview");
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="min-h-screen">
      <PublicNavbar />
      <main className="mx-auto max-w-5xl px-4 py-12">
        <div className="text-center">
          <span className="inline-flex items-center gap-1.5 rounded-full bg-indigo-100 px-3 py-1 text-xs font-semibold text-indigo-700 dark:bg-indigo-950 dark:text-indigo-300">
            <Sparkles className="h-3.5 w-3.5" />
            Skip the 46-step quiz — See real value before signing up
          </span>
          <h1 className="mt-3 text-3xl font-bold sm:text-4xl">60-Second Instant Resume &amp; Match Preview</h1>
          <p className="mt-2 text-sm text-slate-600 dark:text-slate-300">
            Paste your resume below to inspect your verified skill graph, live Match Evidence cards, and side-by-side
            tailoring diff.
          </p>
        </div>

        <div className="mt-8 rounded-3xl border border-slate-200 bg-white p-6 shadow-sm dark:border-slate-800 dark:bg-slate-900">
          <div className="grid gap-4 md:grid-cols-3">
            <div className="md:col-span-2">
              <label className="text-xs font-semibold uppercase tracking-wide text-slate-500">Target Role</label>
              <input
                value={targetRole}
                onChange={(e) => setTargetRole(e.target.value)}
                className="mt-1 w-full rounded-xl border border-slate-300 bg-transparent px-3.5 py-2 text-sm dark:border-slate-700"
              />
            </div>
            <div className="flex items-end">
              <button
                onClick={runPreview}
                disabled={loading}
                className="btn-brand w-full rounded-full py-2.5 text-sm font-semibold text-white disabled:opacity-60"
              >
                {loading ? "Analyzing..." : "Generate Live Preview →"}
              </button>
            </div>
          </div>

          <label className="mt-4 block text-xs font-semibold uppercase tracking-wide text-slate-500">
            Resume Text
          </label>
          <textarea
            rows={6}
            value={resumeText}
            onChange={(e) => setResumeText(e.target.value)}
            className="mt-1 w-full rounded-xl border border-slate-300 bg-transparent p-3 text-sm dark:border-slate-700"
          />
          {error && <p className="mt-2 text-sm text-rose-600">{error}</p>}
        </div>

        {preview && (
          <div className="mt-8 space-y-6">
            <div className="grid gap-4 sm:grid-cols-3">
              <div className="rounded-2xl border border-slate-200 bg-white p-5 dark:border-slate-800 dark:bg-slate-900">
                <div className="text-xs text-slate-500">Verified Skills Detected</div>
                <div className="mt-1 text-2xl font-bold">{preview.verified_skills_found.length}</div>
              </div>
              <div className="rounded-2xl border border-slate-200 bg-white p-5 dark:border-slate-800 dark:bg-slate-900">
                <div className="text-xs text-slate-500">ATS Score (Baseline → Tailored)</div>
                <div className="mt-1 text-2xl font-bold text-emerald-600">
                  {preview.ats_score_before} → {preview.ats_score_after}
                </div>
              </div>
              <div className="flex items-center justify-center rounded-2xl border border-indigo-200 bg-indigo-50 p-5 dark:border-indigo-900 dark:bg-indigo-950/40">
                <Link
                  href="/signup"
                  className="btn-brand inline-flex items-center gap-2 rounded-full px-5 py-2.5 text-sm font-semibold text-white"
                >
                  Save &amp; Unlock Workspace <ArrowRight className="h-4 w-4" />
                </Link>
              </div>
            </div>

            <div className="grid gap-4 md:grid-cols-2">
              {preview.sample_matches.map((m) => (
                <div
                  key={m.company + m.role}
                  className="rounded-2xl border border-slate-200 bg-white p-5 dark:border-slate-800 dark:bg-slate-900"
                >
                  <div className="flex items-center justify-between">
                    <span className="font-bold">{m.company}</span>
                    <span className="rounded-full bg-emerald-100 px-2.5 py-0.5 text-xs font-bold text-emerald-700">
                      {m.score}/100 Match
                    </span>
                  </div>
                  <div className="mt-1 text-sm font-medium">{m.role}</div>
                  <div className="text-xs text-slate-500">
                    {m.work_mode} · {m.salary}
                  </div>
                  <div className="mt-3 flex flex-wrap gap-1.5">
                    {m.matched_skills.map((s) => (
                      <span
                        key={s}
                        className="inline-flex items-center gap-1 rounded-full bg-emerald-50 px-2 py-0.5 text-xs text-emerald-700"
                      >
                        <CheckCircle2 className="h-3 w-3" /> {s}
                      </span>
                    ))}
                  </div>
                </div>
              ))}
            </div>
          </div>
        )}
      </main>
    </div>
  );
}
