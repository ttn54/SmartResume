"use client";

import Link from "next/link";
import { useState } from "react";
import { ArrowRight, Download, FileUp, Loader2 } from "lucide-react";
import { PublicNavbar } from "@/components/Navbar";
import { API_BASE, apiFetch } from "@/lib/api";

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
    "Operations & Customer Experience Specialist skilled in Inventory Management, Order Fulfillment, POS Systems, and Team Onboarding."
  );
  const [atsFile, setAtsFile] = useState<File | null>(null);
  const [jdText, setJdText] = useState(
    "Hiring a Store Operations Specialist skilled in Inventory Management, Order Fulfillment, Replenishment, Merchandising, and Loss Prevention."
  );

  // Cover Letter fields
  const [candidateName, setCandidateName] = useState("Jordan Lee");
  const [targetRole, setTargetRole] = useState("Operations Specialist");
  const [targetCompany, setTargetCompany] = useState("Northstar Retail");
  const [tone, setTone] = useState<"confident" | "professional" | "friendly">("confident");

  // Bullet Rewriter fields
  const [bullet, setBullet] = useState("Helped restock shelves and assisted customers on the floor");
  const [bulletRole, setBulletRole] = useState("Retail Operations Specialist");

  const [result, setResult] = useState<string>("");
  const [ats, setAts] = useState<ATSScanResult | null>(null);
  const [busy, setBusy] = useState(false);
  const [downloadingPdf, setDownloadingPdf] = useState(false);

  const runTool = async () => {
    setBusy(true);
    setResult("");
    setAts(null);
    try {
      if (tab === "ats") {
        if (atsFile) {
          const fd = new FormData();
          fd.append("file", atsFile);
          fd.append("job_description", jdText);
          const res = await apiFetch<ATSScanResult>("/api/v1/tools/ats-scan-file", {
            method: "POST",
            body: fd,
          });
          setAts(res);
        } else {
          const res = await apiFetch<ATSScanResult>("/api/v1/tools/ats-scan", {
            method: "POST",
            body: JSON.stringify({ resume_text: resumeText, job_description: jdText }),
          });
          setAts(res);
        }
      } else if (tab === "cover") {
        const res = await apiFetch<{ body: string }>("/api/v1/tools/cover-letter", {
          method: "POST",
          body: JSON.stringify({
            candidate_name: candidateName || "Candidate",
            role: targetRole || "Target Role",
            company: targetCompany || "Target Company",
            job_description: jdText,
            experience_summary: resumeText,
            tone,
          }),
        });
        setResult(res.body);
      } else {
        const res = await apiFetch<{ xyz_rewrites: string[] }>("/api/v1/tools/bullet-rewriter", {
          method: "POST",
          body: JSON.stringify({ bullet, target_role: bulletRole }),
        });
        setResult(res.xyz_rewrites.map((r, i) => `${i + 1}. ${r.replace(/\*\*/g, "")}`).join("\n\n"));
      }
    } catch (e) {
      setResult(e instanceof Error ? e.message : "Error running tool");
    } finally {
      setBusy(false);
    }
  };

  const downloadCoverPdf = async () => {
    if (!result.trim()) return;
    setDownloadingPdf(true);
    try {
      const resp = await fetch(`${API_BASE}/api/v1/tools/cover-letter/pdf`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ body: result }),
      });
      if (!resp.ok) return;
      const blob = await resp.blob();
      const url = URL.createObjectURL(blob);
      const a = document.createElement("a");
      a.href = url;
      a.download = `cover_letter_${targetCompany.toLowerCase().replace(/[^a-z0-9]+/g, "_")}.pdf`;
      a.click();
      URL.revokeObjectURL(url);
    } finally {
      setDownloadingPdf(false);
    }
  };

  return (
    <div className="min-h-screen">
      <PublicNavbar />
      <main className="mx-auto max-w-5xl px-4 py-12">
        <div className="flex flex-wrap items-end justify-between gap-4">
          <div>
            <h1 className="text-3xl font-bold">Free Multi-Industry Career Tools</h1>
            <p className="mt-1 text-sm text-slate-600 dark:text-slate-300">
              Zero signup required — built on SmartResume&apos;s deterministic ATS scanner, formal 1-page cover letter
              renderer, and fact-grounded AI writer.
            </p>
          </div>
          <Link
            href="/start"
            className="btn-brand inline-flex items-center gap-1.5 rounded-full px-5 py-2 text-xs font-semibold text-white"
          >
            Tailor Full Resume in 60s <ArrowRight className="h-3.5 w-3.5" />
          </Link>
        </div>

        <div className="mt-6 flex flex-wrap gap-2">
          {[
            { id: "ats", label: "ATS Keyword & PDF Scanner" },
            { id: "cover", label: "Formal Cover Letter + PDF" },
            { id: "bullet", label: "AI Bullet Rewriter" },
          ].map((t) => (
            <button
              key={t.id}
              type="button"
              onClick={() => {
                setTab(t.id as "ats" | "cover" | "bullet");
                setResult("");
                setAts(null);
              }}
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

        <div className="mt-6 space-y-4 rounded-3xl border border-slate-200 bg-white p-6 dark:border-slate-800 dark:bg-slate-900">
          {tab === "bullet" ? (
            <div className="grid gap-4 md:grid-cols-3">
              <div>
                <label className="text-xs font-semibold uppercase text-slate-500">Target Role / Industry</label>
                <input
                  value={bulletRole}
                  onChange={(e) => setBulletRole(e.target.value)}
                  className="mt-1 w-full rounded-xl border border-slate-300 bg-transparent px-3.5 py-2.5 text-sm dark:border-slate-700"
                />
              </div>
              <div className="md:col-span-2">
                <label className="text-xs font-semibold uppercase text-slate-500">Original Resume Bullet</label>
                <input
                  value={bullet}
                  onChange={(e) => setBullet(e.target.value)}
                  className="mt-1 w-full rounded-xl border border-slate-300 bg-transparent px-3.5 py-2.5 text-sm dark:border-slate-700"
                />
              </div>
            </div>
          ) : (
            <>
              {tab === "cover" && (
                <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
                  <input
                    value={candidateName}
                    onChange={(e) => setCandidateName(e.target.value)}
                    placeholder="Your Full Name"
                    className="rounded-xl border border-slate-300 bg-transparent px-3 py-2 text-sm dark:border-slate-700"
                  />
                  <input
                    value={targetRole}
                    onChange={(e) => setTargetRole(e.target.value)}
                    placeholder="Target Role"
                    className="rounded-xl border border-slate-300 bg-transparent px-3 py-2 text-sm dark:border-slate-700"
                  />
                  <input
                    value={targetCompany}
                    onChange={(e) => setTargetCompany(e.target.value)}
                    placeholder="Target Company"
                    className="rounded-xl border border-slate-300 bg-transparent px-3 py-2 text-sm dark:border-slate-700"
                  />
                  <select
                    value={tone}
                    onChange={(e) => setTone(e.target.value as "confident" | "professional" | "friendly")}
                    className="rounded-xl border border-slate-300 bg-white px-3 py-2 text-sm dark:border-slate-700 dark:bg-slate-900"
                  >
                    <option value="confident">Tone: Confident</option>
                    <option value="professional">Tone: Professional</option>
                    <option value="friendly">Tone: Friendly</option>
                  </select>
                </div>
              )}

              {tab === "ats" && (
                <label className="flex cursor-pointer items-center justify-center gap-2 rounded-2xl border border-dashed border-indigo-400 bg-indigo-50/40 px-4 py-3 text-xs font-semibold text-indigo-700 hover:bg-indigo-50 dark:border-indigo-900 dark:bg-indigo-950/30 dark:text-indigo-300">
                  <FileUp className="h-4 w-4" />
                  {atsFile ? `Uploaded: ${atsFile.name} (click to replace)` : "Upload Resume PDF / DOCX / TXT (optional — or paste text below)"}
                  <input
                    type="file"
                    accept=".pdf,.docx,.txt,.md,.jpg,.jpeg,.png,.webp"
                    className="hidden"
                    onChange={(e) => setAtsFile(e.target.files?.[0] || null)}
                  />
                </label>
              )}

              <div className="grid gap-4 md:grid-cols-2">
                <div>
                  <label className="text-xs font-semibold uppercase text-slate-500">Your Resume / Experience</label>
                  <textarea
                    rows={6}
                    value={resumeText}
                    onChange={(e) => setResumeText(e.target.value)}
                    disabled={tab === "ats" && Boolean(atsFile)}
                    className="mt-1 w-full rounded-xl border border-slate-300 bg-transparent p-3 text-sm disabled:opacity-50 dark:border-slate-700"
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
            </>
          )}

          <div className="flex flex-wrap items-center gap-3">
            <button
              type="button"
              onClick={runTool}
              disabled={busy}
              className="btn-brand inline-flex items-center gap-2 rounded-full px-6 py-2.5 text-sm font-semibold text-white"
            >
              {busy && <Loader2 className="h-4 w-4 animate-spin" />}
              {busy ? "Running..." : "Run Tool →"}
            </button>
            {tab === "cover" && result && (
              <button
                type="button"
                onClick={downloadCoverPdf}
                disabled={downloadingPdf}
                className="inline-flex items-center gap-1.5 rounded-full bg-slate-900 px-5 py-2.5 text-sm font-semibold text-white hover:bg-slate-800 dark:bg-emerald-600"
              >
                <Download className="h-4 w-4" />
                {downloadingPdf ? "Rendering PDF..." : "Download 1-Page Formal PDF"}
              </button>
            )}
          </div>

          {ats && (
            <div className="mt-4 grid gap-4 rounded-2xl bg-slate-50 p-5 dark:bg-slate-950/60 md:grid-cols-3">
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
            <div className="space-y-3">
              <pre className="whitespace-pre-wrap rounded-2xl bg-slate-50 p-5 font-serif text-sm leading-relaxed dark:bg-slate-950/60">
                {result}
              </pre>
              <div className="flex flex-wrap items-center justify-between gap-2 rounded-2xl border border-indigo-200 bg-indigo-50/70 px-4 py-3 text-xs dark:border-indigo-900 dark:bg-indigo-950/40">
                <span>Want to save your Master Profile and tailor for 10+ jobs in minutes?</span>
                <Link href="/signup" className="font-bold text-indigo-600 underline dark:text-indigo-300">
                  Create Free Account →
                </Link>
              </div>
            </div>
          )}
        </div>
      </main>
    </div>
  );
}
