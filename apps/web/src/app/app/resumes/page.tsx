"use client";

import Link from "next/link";
import { useEffect, useState } from "react";
import {
  CheckCircle2,
  ChevronDown,
  ChevronUp,
  FileCheck2,
  FileText,
  Github,
  Loader2,
  Plus,
  Sparkles,
  Trash2,
  Upload,
} from "lucide-react";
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
  graph: {
    summary: string;
    skills: Array<{ name: string; category: string; source: string }>;
    work_experiences: Array<{ title: string; company: string; start_date: string; end_date: string; bullets: string[] }>;
    projects: Array<{ name: string; date: string; tech_stack: string[]; github_verified_tech: string[]; bullets: string[] }>;
    educations: Array<{ institution: string; degree: string; start_date: string; end_date: string }>;
  };
}

export default function ResumesStudioPage() {
  const [graphMeta, setGraphMeta] = useState<ExperienceGraphMeta | null>(null);
  const [showGraph, setShowGraph] = useState(false);
  const [showCustomForm, setShowCustomForm] = useState(false);
  const [kits, setKits] = useState<KitSummary[]>([]);
  const [selectedKitId, setSelectedKitId] = useState<string | null>(null);

  const [githubUser, setGithubUser] = useState("");
  const [role, setRole] = useState("");
  const [company, setCompany] = useState("");
  const [template, setTemplate] = useState<TemplateId>("latex_swe");
  const [jd, setJd] = useState("");
  const [statusMsg, setStatusMsg] = useState("");
  const [isError, setIsError] = useState(false);
  const [busy, setBusy] = useState(false);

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
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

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
      setStatusMsg(`Saved ${file.name} into your verified ExperienceGraph (${g.skills.length} skills).`);
      await loadAll();
    } catch (err) {
      setIsError(true);
      setStatusMsg(err instanceof Error ? err.message : "Upload failed");
    } finally {
      setBusy(false);
      e.target.value = "";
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
        body: JSON.stringify({ role, company, job_description: jd, template_name: template }),
      });
      setStatusMsg(`Tailored 1-page resume for ${role} @ ${company}.`);
      setShowCustomForm(false);
      await loadAll(created.id);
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
              <input type="file" accept=".pdf,.docx,.txt,.md" onChange={uploadCv} className="hidden" />
            </label>
            {graphMeta?.has_cv && (
              <button
                type="button"
                onClick={() => setShowGraph((v) => !v)}
                className="inline-flex items-center gap-1 rounded-full border border-slate-200 px-3 py-1.5 text-xs font-semibold text-slate-600 hover:bg-slate-50 dark:border-slate-700 dark:text-slate-300 dark:hover:bg-slate-800"
              >
                {showGraph ? "Hide Data" : "Inspect Data"}
                {showGraph ? <ChevronUp className="h-3.5 w-3.5" /> : <ChevronDown className="h-3.5 w-3.5" />}
              </button>
            )}
          </div>
        </div>

        {showGraph && g && (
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
              Found a role on LinkedIn or a company careers page outside Job Search? Paste the job description below.
            </p>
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
                      <div className="font-bold">Zen Nguyen</div>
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
            <div className="max-h-[820px] space-y-2 overflow-y-auto pr-1">
              {kits.map((k) => {
                const active = selectedKit?.id === k.id;
                return (
                  <div
                    key={k.id}
                    onClick={() => setSelectedKitId(k.id)}
                    role="button"
                    tabIndex={0}
                    onKeyDown={(e) => {
                      if (e.key === "Enter" || e.key === " ") setSelectedKitId(k.id);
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
                      <span className="text-slate-400">{k.template_name}</span>
                    </div>
                  </div>
                );
              })}
            </div>
          </div>

          {/* Right Pane: Live 1-Page Preview & Template Switcher */}
          <div className="rounded-2xl border border-slate-200 bg-white p-4 dark:border-slate-800 dark:bg-slate-900 lg:col-span-8">
            {selectedKit && (
              <ResumePreviewPane
                kit={selectedKit}
                onTemplateChanged={(kitId, nextTpl) =>
                  setKits((prev) => prev.map((k) => (k.id === kitId ? { ...k, template_name: nextTpl } : k)))
                }
                onDeleted={removeKitFromState}
              />
            )}
          </div>
        </div>
      )}
    </div>
  );
}
