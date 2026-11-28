"use client";

import { useState } from "react";
import { PublicNavbar } from "@/components/Navbar";
import { apiFetch } from "@/lib/api";

interface ATSScanResult {
  score: number;
  matched_keywords: string[];
  missing_keywords: string[];
  word_count: number;
  issues: string[];
  recommendations: string[];
}

export default function FreeToolsPage() {
  const [tab, setTab] = useState<"ats" | "cover" | "bullet">("ats");
  const [resumeText, setResumeText] = useState(
    "Backend Software Engineer skilled in Python, FastAPI, PostgreSQL, Redis, Docker. Reduced latency by 42%."
  );
  const [jdText, setJdText] = useState(
    "Hiring a Backend Engineer with Python, FastAPI, PostgreSQL, Redis, Kubernetes, and AWS experience."
  );
  const [bullet, setBullet] = useState("Built backend endpoints for user job tracking");
  const [result, setResult] = useState<string>("");
  const [ats, setAts] = useState<ATSScanResult | null>(null);
  const [busy, setBusy] = useState(false);

  const runTool = async () => {
    setBusy(true);
    setResult("");
    setAts(null);
    try {
      if (tab === "ats") {
        const res = await apiFetch<ATSScanResult>("/api/v1/tools/ats-scan", {
          method: "POST",
          body: JSON.stringify({ resume_text: resumeText, job_description: jdText }),
        });
        setAts(res);
      } else if (tab === "cover") {
        const res = await apiFetch<{ body: string }>("/api/v1/tools/cover-letter", {
          method: "POST",
          body: JSON.stringify({
            candidate_name: "Candidate",
            role: "Backend Engineer",
            company: "Stripe",
            job_description: jdText,
            experience_summary: resumeText,
            tone: "confident",
          }),
        });
        setResult(res.body);
      } else {
        const res = await apiFetch<{ xyz_rewrites: string[] }>("/api/v1/tools/bullet-rewriter", {
          method: "POST",
          body: JSON.stringify({ bullet, target_role: "Software Engineer" }),
        });
        setResult(res.xyz_rewrites.map((r, i) => `${i + 1}. ${r}`).join("\n\n"));
      }
    } catch (e) {
      setResult(e instanceof Error ? e.message : "Error running tool");
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="min-h-screen">
      <PublicNavbar />
      <main className="mx-auto max-w-5xl px-4 py-12">
        <h1 className="text-3xl font-bold">100% Free Career Tools (Zero Signup)</h1>
        <p className="mt-1 text-sm text-slate-600 dark:text-slate-300">
          Powered by SmartResume&apos;s deterministic ATS scanner and fact-grounded writing engine.
        </p>

        <div className="mt-6 flex gap-2">
          {[
            { id: "ats", label: "ATS Resume Scanner" },
            { id: "cover", label: "Cover Letter Generator" },
            { id: "bullet", label: "XYZ Bullet Rewriter" },
          ].map((t) => (
            <button
              key={t.id}
              onClick={() => setTab(t.id as "ats" | "cover" | "bullet")}
              className={`rounded-full px-4 py-2 text-sm font-semibold transition ${
                tab === t.id
                  ? "bg-indigo-600 text-white"
                  : "border border-slate-200 bg-white text-slate-700 dark:border-slate-700 dark:bg-slate-900 dark:text-slate-200"
              }`}
            >
              {t.label}
            </button>
          ))}
        </div>

        <div className="mt-6 rounded-3xl border border-slate-200 bg-white p-6 dark:border-slate-800 dark:bg-slate-900">
          {tab === "bullet" ? (
            <div>
              <label className="text-xs font-semibold uppercase text-slate-500">Original Resume Bullet</label>
              <input
                value={bullet}
                onChange={(e) => setBullet(e.target.value)}
                className="mt-1 w-full rounded-xl border border-slate-300 bg-transparent px-3.5 py-2.5 text-sm dark:border-slate-700"
              />
            </div>
          ) : (
            <div className="grid gap-4 md:grid-cols-2">
              <div>
                <label className="text-xs font-semibold uppercase text-slate-500">Your Resume / Experience</label>
                <textarea
                  rows={6}
                  value={resumeText}
                  onChange={(e) => setResumeText(e.target.value)}
                  className="mt-1 w-full rounded-xl border border-slate-300 bg-transparent p-3 text-sm dark:border-slate-700"
                />
              </div>
              <div>
                <label className="text-xs font-semibold uppercase text-slate-500">Target Job Description</label>
                <textarea
                  rows={6}
                  value={jdText}
                  onChange={(e) => setJdText(e.target.value)}
                  className="mt-1 w-full rounded-xl border border-slate-300 bg-transparent p-3 text-sm dark:border-slate-700"
                />
              </div>
            </div>
          )}

          <button
            onClick={runTool}
            disabled={busy}
            className="btn-brand mt-4 rounded-full px-6 py-2.5 text-sm font-semibold text-white"
          >
            {busy ? "Running..." : "Run Tool →"}
          </button>

          {ats && (
            <div className="mt-6 grid gap-4 rounded-2xl bg-slate-50 p-5 dark:bg-slate-950/60 md:grid-cols-3">
              <div>
                <div className="text-xs text-slate-500">ATS Compatibility Score</div>
                <div className="mt-1 text-4xl font-extrabold text-indigo-600">{ats.score}/100</div>
                <div className="mt-1 text-xs text-slate-500">{ats.word_count} words</div>
              </div>
              <div>
                <div className="text-xs font-semibold text-emerald-700">Matched Keywords</div>
                <div className="mt-2 flex flex-wrap gap-1.5">
                  {ats.matched_keywords.map((k) => (
                    <span key={k} className="rounded-full bg-emerald-100 px-2.5 py-0.5 text-xs text-emerald-800">
                      ✓ {k}
                    </span>
                  ))}
                </div>
              </div>
              <div>
                <div className="text-xs font-semibold text-rose-700">Missing Keywords (Gaps)</div>
                <div className="mt-2 flex flex-wrap gap-1.5">
                  {ats.missing_keywords.map((k) => (
                    <span key={k} className="rounded-full bg-rose-100 px-2.5 py-0.5 text-xs text-rose-800">
                      ✗ {k}
                    </span>
                  ))}
                </div>
              </div>
            </div>
          )}

          {result && (
            <pre className="mt-6 whitespace-pre-wrap rounded-2xl bg-slate-50 p-5 text-sm dark:bg-slate-950/60">
              {result}
            </pre>
          )}
        </div>
      </main>
    </div>
  );
}
