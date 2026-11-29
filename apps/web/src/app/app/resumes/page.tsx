"use client";

import Link from "next/link";
import { useEffect, useState } from "react";
import {
  ArrowLeft,
  CheckCircle2,
  ChevronDown,
  ChevronUp,
  Eye,
  FileCheck2,
  FileText,
  Github,
  Loader2,
  Pencil,
  Plus,
  RotateCcw,
  Sparkles,
  Trash2,
  Upload,
  X,
} from "lucide-react";
import {
  ExperienceGraphEditor,
  ExperienceGraphPayload,
} from "@/components/ExperienceGraphEditor";
import {
  KitSummary,
  RESUME_TEMPLATES,
  ResumePreviewPane,
  TemplateId,
} from "@/components/ResumePreviewPane";
import { apiFetch } from "@/lib/api";

interface ExperienceGraphMeta {
  has_cv: boolean;
  cv_filename: string | null;
  has_embedding: boolean;
  updated_at: string | null;
  graph: ExperienceGraphPayload;
}

export default function ResumesStudioPage() {
  const [graphMeta, setGraphMeta] = useState<ExperienceGraphMeta | null>(null);
  const [showGraph, setShowGraph] = useState(false);
  const [editGraph, setEditGraph] = useState(false);
  const [showCustomForm, setShowCustomForm] = useState(false);
  const [kits, setKits] = useState<KitSummary[]>([]);
  const [selectedKitId, setSelectedKitId] = useState<string | null>(null);
  const [mobilePreviewOpen, setMobilePreviewOpen] = useState(false);

  const [githubUser, setGithubUser] = useState("");
  const [jobUrl, setJobUrl] = useState("");
  const [extractingUrl, setExtractingUrl] = useState(false);
  const [role, setRole] = useState("");
  const [company, setCompany] = useState("");
  const [template, setTemplate] = useState<TemplateId>("latex_swe");
  const [tailorMode, setTailorMode] = useState<"grounded" | "stretch">("grounded");
  const [jd, setJd] = useState("");
  const [statusMsg, setStatusMsg] = useState("");
  const [isError, setIsError] = useState(false);
  const [busy, setBusy] = useState(false);

  const extractJobUrl = async (overrideUrl?: string) => {
    const targetUrl = (overrideUrl ?? jobUrl).trim();
    if (!targetUrl) return;
    setExtractingUrl(true);
    setIsError(false);
    setStatusMsg("");
    try {
      const res = await apiFetch<{
        title: string;
        company: string;
        location: string;
        job_description: string;
        source?: string;
      }>("/api/v1/jobs/extract-url", {
        method: "POST",
        body: JSON.stringify({ url: targetUrl }),
      });
      setRole(res.title || role);
      setCompany(res.company || company);
      setJd(res.job_description || jd);
      setStatusMsg(
        `Imported "${res.title}" at ${res.company}${res.location ? ` (${res.location})` : ""} from URL. Click Tailor & Preview Resume!`
      );
    } catch (err) {
      setIsError(true);
      setStatusMsg(err instanceof Error ? err.message : "Could not extract job details from URL");
    } finally {
      setExtractingUrl(false);
    }
  };

  const loadAll = async (selectId?: string) => {
    const [meta, kitList, profile] = await Promise.all([
      apiFetch<ExperienceGraphMeta>("/api/v1/experience-graph/meta"),
      apiFetch<KitSummary[]>("/api/v1/kits"),
      apiFetch<{ github_url: string }>("/api/v1/profile").catch(() => ({ github_url: "" })),
    ]);
    setGraphMeta(meta);
    setKits(kitList);
    if (selectId) {
      setSelectedKitId(selectId);
    } else if (kitList.length > 0 && !selectedKitId) {
      setSelectedKitId(kitList[0].id);
    }
    if (profile.github_url && !githubUser) {
      setGithubUser(profile.github_url.replace(/^https?:\/\/github\.com\//i, "").replace(/\/$/, ""));
    }
  };

  useEffect(() => {
    loadAll().catch(() => undefined);
    if (typeof window !== "undefined") {
      const importUrl = new URLSearchParams(window.location.search).get("import_url");
      if (importUrl) {
        setJobUrl(importUrl);
        setShowCustomForm(true);
        void extractJobUrl(importUrl);
      }
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  // Lock background scroll & support Escape when the mobile full-screen preview sheet is open (< lg)
  useEffect(() => {
    if (!mobilePreviewOpen || typeof window === "undefined") return;
    const onKeyDown = (e: KeyboardEvent) => {
      if (e.key === "Escape") setMobilePreviewOpen(false);
    };
    window.addEventListener("keydown", onKeyDown);
    const mq = window.matchMedia("(max-width: 1023px)");
    const prevOverflow = document.body.style.overflow;
    if (mq.matches) {
      document.body.style.overflow = "hidden";
    }
    return () => {
      window.removeEventListener("keydown", onKeyDown);
      document.body.style.overflow = prevOverflow;
    };
  }, [mobilePreviewOpen]);

  const uploadCv = async (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (!file) return;
    setBusy(true);
    setIsError(false);
    const fd = new FormData();
    fd.append("file", file);
    try {
      const g = await apiFetch<{ skills: unknown[] }>("/api/v1/experience-graph/upload-cv", {
        method: "POST",
        body: fd,
      });
      setStatusMsg(`Replaced Master CV with ${file.name} (${g.skills.length} skills extracted cleanly).`);
      setEditGraph(false);
      await loadAll();
    } catch (err) {
      setIsError(true);
      setStatusMsg(err instanceof Error ? err.message : "Upload failed");
    } finally {
      setBusy(false);
      e.target.value = "";
    }
  };

  const resetCv = async () => {
    if (!window.confirm("Reset your Master CV and clear your saved ExperienceGraph? Your existing tailored kits stay intact.")) return;
    setBusy(true);
    setIsError(false);
    try {
      await apiFetch("/api/v1/experience-graph", { method: "DELETE" });
      setEditGraph(false);
      setShowGraph(false);
      setStatusMsg("Master CV reset. Upload a fresh resume or build your Master Profile manually.");
      await loadAll();
    } catch (err) {
      setIsError(true);
      setStatusMsg(err instanceof Error ? err.message : "Reset failed");
    } finally {
      setBusy(false);
    }
  };

  const syncGithub = async () => {
    if (!githubUser.trim()) return;
    setBusy(true);
    setIsError(false);
    try {
      const g = await apiFetch<{ projects: unknown[] }>("/api/v1/experience-graph/enrich-github", {
        method: "POST",
        body: JSON.stringify({ github_username: githubUser }),
      });
      setStatusMsg(`Verified GitHub repos synced (${g.projects.length} projects in graph).`);
      await loadAll();
    } catch (err) {
      setIsError(true);
      setStatusMsg(err instanceof Error ? err.message : "GitHub sync failed");
    } finally {
      setBusy(false);
    }
  };

  const generateKit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!role.trim() || !company.trim() || jd.trim().length < 20) {
      setIsError(true);
      setStatusMsg("Enter a target role, company, and paste at least a short job description.");
      return;
    }
    setBusy(true);
    setStatusMsg("");
    setIsError(false);
    try {
      const created = await apiFetch<KitSummary>("/api/v1/kits/tailor", {
        method: "POST",
        body: JSON.stringify({ role, company, job_description: jd, template_name: template, tailor_mode: tailorMode }),
      });
      setStatusMsg(`Tailored 1-page resume for ${role} @ ${company}.`);
      setShowCustomForm(false);
      await loadAll(created.id);
      setMobilePreviewOpen(true);
    } catch (err) {
      setIsError(true);
      setStatusMsg(err instanceof Error ? err.message : "Tailoring failed");
    } finally {
      setBusy(false);
    }
  };

  const removeKitFromState = (kitId: string) => {
    setKits((prev) => {
      const remaining = prev.filter((k) => k.id !== kitId);
      if (selectedKitId === kitId) {
        setSelectedKitId(remaining[0]?.id || null);
      }
      if (remaining.length === 0) {
        setMobilePreviewOpen(false);
      }
      return remaining;
    });
    setStatusMsg("Deleted tailored resume.");
    setIsError(false);
  };

  const deleteKitQuick = async (e: React.MouseEvent, kit: KitSummary) => {
    e.stopPropagation();
    if (!window.confirm(`Delete tailored resume for ${kit.role} at ${kit.company}?`)) return;
    try {
      await apiFetch(`/api/v1/kits/${kit.id}`, { method: "DELETE" });
      removeKitFromState(kit.id);
    } catch (err) {
      setIsError(true);
      setStatusMsg(err instanceof Error ? err.message : "Failed to delete resume");
    }
  };

  const g = graphMeta?.graph;
  const selectedKit = kits.find((k) => k.id === selectedKitId) || kits[0] || null;

  return (
    <div className="mx-auto max-w-6xl space-y-5">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div>
          <h1 className="text-2xl font-bold">Resume Studio</h1>
          <p className="text-sm text-slate-500">
            Preview tailored 1-page resumes, switch templates live, inspect grounded diffs, or paste any external job description.
          </p>
        </div>
        <div className="flex flex-wrap items-center gap-2">
          <Link
            href="/app/jobs"
            className="inline-flex items-center gap-1.5 rounded-full border border-slate-200 bg-white px-4 py-2 text-xs font-semibold text-slate-700 hover:bg-slate-50 dark:border-slate-700 dark:bg-slate-900 dark:text-slate-200 dark:hover:bg-slate-800"
          >
            Browse Jobs to Tailor →
          </Link>
          <button
            type="button"
            onClick={() => setShowCustomForm((v) => !v)}
            className="btn-brand inline-flex items-center gap-1.5 rounded-full px-4 py-2 text-xs font-semibold text-white"
          >
            <Plus className="h-3.5 w-3.5" />
            {showCustomForm ? "Close External JD Form" : "Tailor for External JD"}
          </button>
        </div>
      </div>

      {statusMsg && (
        <div
          className={`rounded-xl px-4 py-2.5 text-sm font-medium ${
            isError
              ? "bg-rose-50 text-rose-700 dark:bg-rose-950/50 dark:text-rose-300"
              : "bg-emerald-50 text-emerald-800 dark:bg-emerald-950/40 dark:text-emerald-300"
          }`}
        >
          {statusMsg}
        </div>
      )}

      {/* Compact Master CV + GitHub Verifier Card */}
      <div className="rounded-2xl border border-slate-200 bg-white p-4 dark:border-slate-800 dark:bg-slate-900">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div className="flex items-center gap-3">
            <div
              className={`flex h-9 w-9 items-center justify-center rounded-xl ${
                graphMeta?.has_cv
                  ? "bg-emerald-100 text-emerald-700 dark:bg-emerald-950 dark:text-emerald-300"
                  : "bg-amber-100 text-amber-700 dark:bg-amber-950 dark:text-amber-300"
              }`}
            >
              <FileCheck2 className="h-4 w-4" />
            </div>
            <div>
              <div className="flex flex-wrap items-center gap-2 text-sm">
                <span className="font-bold">
                  {graphMeta?.cv_filename
                    ? `Master CV: ${graphMeta.cv_filename}`
                    : graphMeta?.has_cv
                    ? "Verified ExperienceGraph Saved"
                    : "Upload Your Master Resume"}
                </span>
                {graphMeta?.has_embedding && (
                  <span className="inline-flex items-center gap-1 rounded-full bg-indigo-100 px-2 py-0.5 text-[10px] font-semibold text-indigo-700 dark:bg-indigo-950 dark:text-indigo-300">
                    <CheckCircle2 className="h-3 w-3" /> pgvector indexed
                  </span>
                )}
              </div>
              <div className="text-xs text-slate-500">
                {g
                  ? `${g.skills.length} skills · ${g.projects.length} projects · ${g.work_experiences.length} work roles · ${g.educations.length} education`
                  : "Upload a PDF, DOCX, or TXT resume once."}
              </div>
              {g && graphMeta?.has_cv && !g.contact?.location && (
                <button
                  type="button"
                  onClick={() => {
                    setEditGraph(true);
                    setShowGraph(false);
                  }}
                  className="mt-1 inline-flex items-center gap-1 rounded-full bg-amber-100 px-2.5 py-0.5 text-[11px] font-semibold text-amber-800 hover:bg-amber-200 dark:bg-amber-950/60 dark:text-amber-300"
                >
                  ⚠ Missing city/location in resume header — click to add (e.g. Vancouver, BC)
                </button>
              )}
            </div>
          </div>

          <div className="flex flex-wrap items-center gap-2">
            <div className="flex items-center gap-1.5 rounded-full border border-slate-200 px-2.5 py-1 dark:border-slate-700">
              <Github className="h-3.5 w-3.5 text-slate-500" />
              <input
                value={githubUser}
                onChange={(e) => setGithubUser(e.target.value)}
                placeholder="github username"
                className="w-28 bg-transparent text-xs outline-none"
              />
              <button
                type="button"
                onClick={syncGithub}
                disabled={busy}
                className="rounded-full bg-slate-900 px-2.5 py-0.5 text-[11px] font-semibold text-white dark:bg-indigo-600"
              >
                Verify
              </button>
            </div>
            <label className="inline-flex cursor-pointer items-center gap-1.5 rounded-full bg-indigo-600 px-3.5 py-1.5 text-xs font-semibold text-white transition hover:bg-indigo-500">
              <Upload className="h-3.5 w-3.5" />
              {busy ? "Uploading..." : graphMeta?.has_cv ? "Replace CV" : "Upload CV"}
              <input type="file" accept=".pdf,.docx,.txt,.md,.jpg,.jpeg,.png,.webp" onChange={uploadCv} className="hidden" />
            </label>
            <button
              type="button"
              onClick={() => {
                setEditGraph((v) => !v);
                setShowGraph(false);
              }}
              className="inline-flex items-center gap-1 rounded-full border border-indigo-200 bg-indigo-50/70 px-3 py-1.5 text-xs font-semibold text-indigo-700 hover:bg-indigo-100 dark:border-indigo-900 dark:bg-indigo-950/50 dark:text-indigo-300"
            >
              <Pencil className="h-3 w-3" />
              {editGraph ? "Close Editor" : "Edit Master Profile"}
            </button>
            {graphMeta?.has_cv && (
              <>
                <button
                  type="button"
                  onClick={() => {
                    setShowGraph((v) => !v);
                    setEditGraph(false);
                  }}
                  className="inline-flex items-center gap-1 rounded-full border border-slate-200 px-3 py-1.5 text-xs font-semibold text-slate-600 hover:bg-slate-50 dark:border-slate-700 dark:text-slate-300 dark:hover:bg-slate-800"
                >
                  {showGraph ? "Hide Data" : "Inspect Data"}
                  {showGraph ? <ChevronUp className="h-3.5 w-3.5" /> : <ChevronDown className="h-3.5 w-3.5" />}
                </button>
                <button
                  type="button"
                  onClick={resetCv}
                  disabled={busy}
                  title="Reset Master CV"
                  className="inline-flex items-center gap-1 rounded-full border border-rose-200 px-3 py-1.5 text-xs font-semibold text-rose-600 hover:bg-rose-50 dark:border-rose-900/60 dark:text-rose-400 dark:hover:bg-rose-950/40"
                >
                  <RotateCcw className="h-3 w-3" />
                  Reset CV
                </button>
              </>
            )}
          </div>
        </div>

        {editGraph && g && (
          <ExperienceGraphEditor
            initialGraph={g}
            onSaved={async () => {
              setEditGraph(false);
              setIsError(false);
              setStatusMsg("Master Profile saved! Future tailored resumes will use your updated graph.");
              await loadAll();
            }}
            onClose={() => setEditGraph(false)}
          />
        )}

        {showGraph && !editGraph && g && (
          <div className="mt-4 grid gap-4 border-t border-slate-100 pt-4 text-xs dark:border-slate-800 md:grid-cols-2">
            <div>
              <div className="font-bold uppercase tracking-wide text-slate-500">
                Verified Skills ({g.skills.length})
              </div>
              <div className="mt-2 flex flex-wrap gap-1.5">
                {g.skills.map((s) => (
                  <span key={s.name} className="rounded-full bg-slate-100 px-2.5 py-0.5 font-medium dark:bg-slate-800">
                    {s.name}
                  </span>
                ))}
              </div>
              <div className="mt-4 font-bold uppercase tracking-wide text-slate-500">
                Education ({g.educations.length})
              </div>
              <div className="mt-1.5 space-y-1">
                {g.educations.map((e, i) => (
                  <div key={i}>
                    <strong>{e.institution}</strong> — {e.degree} ({e.start_date} – {e.end_date})
                  </div>
                ))}
              </div>
            </div>
            <div>
              <div className="font-bold uppercase tracking-wide text-slate-500">
                Projects ({g.projects.length}) &amp; Experience ({g.work_experiences.length})
              </div>
              <div className="mt-2 space-y-2">
                {g.projects.map((p, i) => (
                  <div key={i} className="rounded-xl bg-slate-50 p-2.5 dark:bg-slate-950/60">
                    <div className="flex items-center justify-between gap-2">
                      <span className="font-bold">{p.name}</span>
                      {p.github_verified_tech.length > 0 && (
                        <span className="rounded-full bg-emerald-100 px-2 py-0.5 text-[10px] font-semibold text-emerald-700 dark:bg-emerald-950 dark:text-emerald-300">
                          ✓ GitHub Verified
                        </span>
                      )}
                    </div>
                    <div className="text-[11px] text-slate-500">{p.tech_stack.join(", ")}</div>
                  </div>
                ))}
                {g.work_experiences.map((e, i) => (
                  <div key={i} className="rounded-xl bg-slate-50 p-2.5 dark:bg-slate-950/60">
                    <div className="font-bold">
                      {e.title} — {e.company}
                    </div>
                    <div className="text-[11px] text-slate-500">
                      {e.start_date} – {e.end_date} · {e.bullets.length} bullets
                    </div>
                  </div>
                ))}
              </div>
            </div>
          </div>
        )}
      </div>

      {/* Collapsible External Job Description Form with Visual Template Cards */}
      {showCustomForm && (
        <form
          onSubmit={generateKit}
          className="space-y-4 rounded-2xl border border-indigo-200 bg-white p-5 shadow-sm dark:border-indigo-900/60 dark:bg-slate-900"
        >
          <div>
            <h2 className="font-bold">Tailor for Any External Job Posting</h2>
            <p className="text-xs text-slate-500">
              Paste any LinkedIn, Greenhouse, Lever, Indeed, or company career URL to auto-fill, or paste the JD manually.
            </p>
          </div>

          {/* Paste Any Job URL Auto-Extractor */}
          <div className="flex flex-wrap items-center gap-2 rounded-xl border border-slate-200 bg-slate-50 p-2.5 dark:border-slate-800 dark:bg-slate-950/60">
            <input
              value={jobUrl}
              onChange={(e) => setJobUrl(e.target.value)}
              placeholder="https://boards.greenhouse.io/company/jobs/123456"
              className="min-w-[240px] flex-1 rounded-lg border border-slate-300 bg-white px-3 py-1.5 text-xs dark:border-slate-700 dark:bg-slate-900"
            />
            <button
              type="button"
              onClick={() => void extractJobUrl()}
              disabled={extractingUrl || !jobUrl.trim()}
              className="inline-flex items-center gap-1.5 rounded-full bg-slate-900 px-4 py-1.5 text-xs font-semibold text-white hover:bg-slate-800 disabled:opacity-50 dark:bg-indigo-600"
            >
              {extractingUrl ? <Loader2 className="h-3.5 w-3.5 animate-spin" /> : <Sparkles className="h-3.5 w-3.5" />}
              {extractingUrl ? "Importing..." : "Auto-Fill from URL"}
            </button>
          </div>

          <div className="grid gap-3 md:grid-cols-2">
            <input
              value={role}
              onChange={(e) => setRole(e.target.value)}
              placeholder="Target Role (e.g. Backend Software Engineer Intern)"
              className="rounded-xl border border-slate-300 bg-transparent px-3 py-2 text-sm dark:border-slate-700"
            />
            <input
              value={company}
              onChange={(e) => setCompany(e.target.value)}
              placeholder="Company (e.g. Stripe, Shopify)"
              className="rounded-xl border border-slate-300 bg-transparent px-3 py-2 text-sm dark:border-slate-700"
            />
          </div>

          {/* 4 Visual Template Picker Cards */}
          <div>
            <div className="mb-2 text-xs font-semibold uppercase text-slate-500">Choose Visual Template</div>
            <div className="grid gap-2.5 sm:grid-cols-2 lg:grid-cols-4">
              {RESUME_TEMPLATES.map((tpl) => {
                const active = template === tpl.id;
                return (
                  <button
                    key={tpl.id}
                    type="button"
                    onClick={() => setTemplate(tpl.id)}
                    className={`rounded-xl border p-3 text-left transition ${
                      active
                        ? "border-indigo-600 ring-2 ring-indigo-600/20"
                        : "border-slate-200 hover:border-slate-300 dark:border-slate-800"
                    }`}
                  >
                    <div
                      className={`mb-2 rounded-md bg-white p-2 text-[9px] text-slate-700 shadow-2xs ${tpl.previewStyle}`}
                    >
                      <div className="font-bold">John Doe</div>
                      <div className="mt-1 h-1 w-2/3 rounded bg-slate-200" />
                      <div className="mt-1 h-1 w-full rounded bg-slate-100" />
                    </div>
                    <div className="text-xs font-bold">{tpl.name}</div>
                    <div className="text-[11px] text-slate-500">{tpl.tagline}</div>
                  </button>
                );
              })}
            </div>
          </div>

          <textarea
            rows={4}
            value={jd}
            onChange={(e) => setJd(e.target.value)}
            placeholder="Paste the full job description here..."
            className="w-full rounded-xl border border-slate-300 bg-transparent p-3 text-sm dark:border-slate-700"
          />

          {/* Tailoring Strategy Mode */}
          <div className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-slate-200 bg-slate-50 p-3 dark:border-slate-800 dark:bg-slate-950/60">
            <div className="text-xs">
              <div className="font-bold text-slate-800 dark:text-slate-100">Tailoring Mode</div>
              <div className="text-[11px] text-slate-500">
                {tailorMode === "stretch"
                  ? "Adds max 1–2 short-hop adjacent skills cleanly into your normal skill categories + gives you a Study Checklist with opt-in toggles."
                  : "100% verified ExperienceGraph skills only — zero unverified skills added (recommended when employers offer mentorship)."}
              </div>
            </div>
            <div className="flex items-center gap-1 rounded-full bg-white p-1 shadow-2xs dark:bg-slate-900">
              <button
                type="button"
                onClick={() => setTailorMode("grounded")}
                className={`rounded-full px-3 py-1 text-xs font-semibold transition ${
                  tailorMode === "grounded"
                    ? "bg-slate-900 text-white dark:bg-indigo-600"
                    : "text-slate-600 hover:text-slate-900 dark:text-slate-300"
                }`}
              >
                100% Grounded
              </button>
              <button
                type="button"
                onClick={() => setTailorMode("stretch")}
                className={`rounded-full px-3 py-1 text-xs font-semibold transition ${
                  tailorMode === "stretch"
                    ? "bg-amber-500 text-white"
                    : "text-slate-600 hover:text-slate-900 dark:text-slate-300"
                }`}
              >
                Stretch + Study List
              </button>
            </div>
          </div>

          <button
            type="submit"
            disabled={busy}
            className="btn-brand inline-flex items-center gap-1.5 rounded-full px-6 py-2 text-sm font-semibold text-white"
          >
            {busy ? <Loader2 className="h-4 w-4 animate-spin" /> : <Sparkles className="h-4 w-4" />}
            {busy ? "Tailoring 1-Page Resume..." : "Tailor & Preview Resume"}
          </button>
        </form>
      )}

      {/* Split Studio: Left = Saved Resumes List, Right = Live Interactive 1-Page Preview */}
      {kits.length === 0 ? (
        <div className="rounded-2xl border border-dashed border-slate-300 p-12 text-center dark:border-slate-700">
          <FileText className="mx-auto h-8 w-8 text-indigo-600" />
          <div className="mt-2 text-sm font-bold">No tailored resumes yet</div>
          <p className="mt-1 text-xs text-slate-500">
            Go to{" "}
            <Link href="/app/jobs" className="font-semibold text-indigo-600 underline">
              Job Search
            </Link>{" "}
            and click <strong>Tailor Resume</strong> on any job, or click <strong>Tailor for External JD</strong> above.
          </p>
        </div>
      ) : (
        <div className="grid gap-5 lg:grid-cols-12">
          {/* Left Rail: Saved Resumes */}
          <div className="space-y-2 lg:col-span-4">
            <div className="text-xs font-bold uppercase tracking-wider text-slate-500">
              Tailored Resumes ({kits.length})
            </div>
            <div className="space-y-2 lg:max-h-[820px] lg:overflow-y-auto lg:pr-1">
              {kits.map((k) => {
                const active = selectedKit?.id === k.id;
                return (
                  <div
                    key={k.id}
                    onClick={() => {
                      setSelectedKitId(k.id);
                      setMobilePreviewOpen(true);
                    }}
                    role="button"
                    tabIndex={0}
                    onKeyDown={(e) => {
                      if (e.key === "Enter" || e.key === " ") {
                        setSelectedKitId(k.id);
                        setMobilePreviewOpen(true);
                      }
                    }}
                    className={`group w-full cursor-pointer rounded-2xl border p-3.5 text-left transition ${
                      active
                        ? "border-indigo-600 bg-indigo-50/50 shadow-xs dark:border-indigo-500 dark:bg-indigo-950/30"
                        : "border-slate-200 bg-white hover:border-slate-300 dark:border-slate-800 dark:bg-slate-900"
                    }`}
                  >
                    <div className="flex items-start justify-between gap-2">
                      <div className="min-w-0">
                        <div className="truncate text-sm font-bold">{k.role}</div>
                        <div className="truncate text-xs text-slate-500">{k.company}</div>
                      </div>
                      <button
                        type="button"
                        onClick={(e) => deleteKitQuick(e, k)}
                        title="Delete resume"
                        className="shrink-0 rounded-lg p-1 text-slate-400 opacity-70 transition hover:bg-rose-50 hover:text-rose-600 group-hover:opacity-100 dark:hover:bg-rose-950/50 dark:hover:text-rose-400"
                      >
                        <Trash2 className="h-3.5 w-3.5" />
                      </button>
                    </div>
                    <div className="mt-2 flex flex-wrap items-center justify-between gap-1 text-[11px]">
                      <span className="rounded-full bg-emerald-100 px-2 py-0.5 font-semibold text-emerald-800 dark:bg-emerald-950 dark:text-emerald-300">
                        ATS {k.payload?.ats_score_before ?? 0} → {k.payload?.ats_score_after ?? 0}
                      </span>
                      <span className="hidden text-slate-400 lg:inline">{k.template_name}</span>
                      <span className="inline-flex items-center gap-1 rounded-full bg-indigo-600 px-2.5 py-0.5 font-semibold text-white lg:hidden">
                        <Eye className="h-3 w-3" /> View PDF
                      </span>
                    </div>
                  </div>
                );
              })}
            </div>
          </div>

          {/* Right Pane: Full-screen slide-over sheet on mobile (< lg), sticky side-by-side pane on desktop (lg+) */}
          <div
            className={`${
              mobilePreviewOpen
                ? "fixed inset-0 z-50 flex flex-col bg-white dark:bg-slate-950"
                : "hidden"
            } lg:static lg:z-auto lg:col-span-8 lg:block lg:rounded-2xl lg:border lg:border-slate-200 lg:bg-white lg:p-4 lg:dark:border-slate-800 lg:dark:bg-slate-900`}
          >
            {/* Mobile Sticky Back Bar */}
            <div className="sticky top-0 z-20 flex items-center justify-between gap-2 border-b border-slate-200 bg-white/95 px-4 py-3 backdrop-blur dark:border-slate-800 dark:bg-slate-950/95 lg:hidden">
              <button
                type="button"
                onClick={() => setMobilePreviewOpen(false)}
                className="inline-flex items-center gap-1.5 rounded-full bg-slate-100 px-3 py-1.5 text-xs font-semibold text-slate-800 dark:bg-slate-800 dark:text-slate-100"
              >
                <ArrowLeft className="h-3.5 w-3.5" />
                All Resumes ({kits.length})
              </button>
              <span className="truncate text-xs font-semibold text-slate-500">
                {selectedKit?.company || "Resume Preview"}
              </span>
              <button
                type="button"
                onClick={() => setMobilePreviewOpen(false)}
                aria-label="Close preview"
                className="rounded-full p-1.5 text-slate-500 hover:bg-slate-100 dark:hover:bg-slate-800"
              >
                <X className="h-5 w-5" />
              </button>
            </div>

            <div className="flex-1 overflow-y-auto p-4 pb-10 lg:overflow-visible lg:p-0">
              {selectedKit && (
                <ResumePreviewPane
                  kit={selectedKit}
                  onTemplateChanged={(kitId, nextTpl) =>
                    setKits((prev) => prev.map((k) => (k.id === kitId ? { ...k, template_name: nextTpl } : k)))
                  }
                  onKitUpdated={(updated) =>
                    setKits((prev) => prev.map((k) => (k.id === updated.id ? updated : k)))
                  }
                  onDeleted={removeKitFromState}
                />
              )}
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
