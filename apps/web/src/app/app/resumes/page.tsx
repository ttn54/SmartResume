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
  const [kitFilter, setKitFilter] = useState("");
  const [profileLocation, setProfileLocation] = useState("");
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
  const [removingAll, setRemovingAll] = useState(false);
  const [trackingKitId, setTrackingKitId] = useState<string | null>(null);
  const [trackedKitIds, setTrackedKitIds] = useState<Record<string, boolean>>({});

  const markKitApplied = async (kit: KitSummary) => {
    setTrackingKitId(kit.id);
    setIsError(false);
    setStatusMsg("");
    try {
      await apiFetch("/api/v1/applications", {
        method: "POST",
        body: JSON.stringify({
          company: kit.company,
          role: kit.role,
          kit_id: kit.id,
          status: "SUBMITTED",
        }),
      });
      setTrackedKitIds((prev) => ({ ...prev, [kit.id]: true }));
      setStatusMsg(`Tracked "${kit.role} at ${kit.company}" as Applied in your Applications board.`);
    } catch (err) {
      setIsError(true);
      setStatusMsg(err instanceof Error ? err.message : "Could not track application");
    } finally {
      setTrackingKitId(null);
    }
  };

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
      apiFetch<{ github_url?: string; location?: string }>("/api/v1/profile").catch(() => ({
        github_url: "",
        location: "",
      })),
    ]);
    setGraphMeta(meta);
    setKits(kitList);
    setProfileLocation((profile.location || "").trim());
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
    loadAll().catch((err) => {
      setIsError(true);
      setStatusMsg(err instanceof Error ? err.message : "Could not load Resume Studio data. Refresh to retry.");
    });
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

  const deleteAllKits = async () => {
    if (kits.length === 0) return;
    if (
      !window.confirm(
        `Remove all ${kits.length} tailored resumes and their hosted links? Your Master CV will stay intact. This cannot be undone.`
      )
    ) {
      return;
    }
    setRemovingAll(true);
    setIsError(false);
    try {
      const res = await apiFetch<{ deleted: number }>("/api/v1/kits", { method: "DELETE" });
      setKits([]);
      setSelectedKitId(null);
      setKitFilter("");
      setMobilePreviewOpen(false);
      setStatusMsg(`Removed all ${res.deleted} tailored resumes.`);
    } catch (err) {
      setIsError(true);
      setStatusMsg(err instanceof Error ? err.message : "Failed to remove all resumes");
    } finally {
      setRemovingAll(false);
    }
  };

  const g = graphMeta?.graph;
  const filteredKits = kitFilter.trim()
    ? kits.filter(
        (k) =>
          k.role.toLowerCase().includes(kitFilter.trim().toLowerCase()) ||
          k.company.toLowerCase().includes(kitFilter.trim().toLowerCase())
      )
    : kits;
  const selectedKit = kits.find((k) => k.id === selectedKitId) || filteredKits[0] || kits[0] || null;
  const hasHeaderLocation = Boolean(g?.contact?.location || profileLocation);

  return (
    <div className="mx-auto max-w-7xl space-y-5">
      <div className="flex flex-wrap items-end justify-between gap-3 border-b border-zinc-200 pb-4 dark:border-zinc-800">
        <div>
          <h1 className="text-xl font-semibold tracking-tight text-zinc-950 dark:text-white">Resume Studio</h1>
          <p className="mt-0.5 text-xs text-zinc-500 dark:text-zinc-400">
            Preview tailored 1-page resumes, edit skills and bullets inline, switch layouts, or import any external job URL.
          </p>
        </div>
        <div className="flex flex-wrap items-center gap-2">
          <Link
            href="/app/jobs"
            className="inline-flex items-center gap-1.5 rounded-lg border border-zinc-300 bg-white px-3.5 py-2 text-xs font-medium text-zinc-700 transition hover:bg-zinc-50 dark:border-zinc-700 dark:bg-zinc-900 dark:text-zinc-200 dark:hover:bg-zinc-800"
          >
            Browse Jobs →
          </Link>
          <button
            type="button"
            onClick={() => setShowCustomForm((v) => !v)}
            className="btn-brand inline-flex items-center gap-1.5 rounded-lg px-3.5 py-2 text-xs font-medium"
          >
            <Plus className="h-3.5 w-3.5" />
            {showCustomForm ? "Close External JD" : "Tailor for External JD"}
          </button>
        </div>
      </div>

      {statusMsg && (
        <div
          className={`rounded-lg border px-4 py-2.5 text-xs font-medium ${
            isError
              ? "border-rose-200 bg-rose-50 text-rose-700 dark:border-rose-900 dark:bg-rose-950/50 dark:text-rose-300"
              : "border-emerald-200 bg-emerald-50 text-emerald-800 dark:border-emerald-900 dark:bg-emerald-950/40 dark:text-emerald-300"
          }`}
        >
          {statusMsg}
        </div>
      )}

      {/* Compact Master CV & Profile Toolbar */}
      <div className="rounded-xl border border-zinc-200 bg-white px-4 py-3 dark:border-zinc-800 dark:bg-[#111114]">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div className="flex items-center gap-3">
            <div
              className={`flex h-8 w-8 shrink-0 items-center justify-center rounded-lg border ${
                graphMeta?.has_cv
                  ? "border-emerald-500/30 bg-emerald-500/10 text-emerald-700 dark:text-emerald-400"
                  : "border-amber-500/30 bg-amber-500/10 text-amber-700 dark:text-amber-400"
              }`}
            >
              <FileCheck2 className="h-4 w-4" />
            </div>
            <div>
              <div className="flex flex-wrap items-center gap-2 text-[13px]">
                <span className="font-semibold text-zinc-950 dark:text-white">
                  {graphMeta?.cv_filename
                    ? graphMeta.cv_filename
                    : graphMeta?.has_cv
                      ? "Verified Master Profile"
                      : "Upload Master Resume"}
                </span>
                {graphMeta?.has_embedding && (
                  <span className="inline-flex items-center gap-1 rounded border border-zinc-200 bg-zinc-50 px-1.5 py-0.5 font-mono-code text-[10px] font-medium text-zinc-600 dark:border-zinc-700 dark:bg-zinc-900 dark:text-zinc-400">
                    <CheckCircle2 className="h-2.5 w-2.5 text-emerald-600 dark:text-emerald-400" /> Indexed
                  </span>
                )}
              </div>
              <div className="text-[11px] text-zinc-500 dark:text-zinc-400">
                {g
                  ? `${g.skills.length} skills · ${g.projects.length} projects · ${g.work_experiences.length} roles · ${g.educations.length} education`
                  : "Upload a PDF, DOCX, TXT, or resume image once."}
              </div>
              {g && graphMeta?.has_cv && !hasHeaderLocation && (
                <button
                  type="button"
                  onClick={() => {
                    setEditGraph(true);
                    setShowGraph(false);
                  }}
                  className="mt-1 inline-flex items-center gap-1 rounded border border-amber-500/30 bg-amber-500/10 px-2 py-0.5 text-[11px] font-medium text-amber-700 hover:bg-amber-500/20 dark:text-amber-300"
                >
                  Add city/location to resume header (e.g. Vancouver, BC)
                </button>
              )}
            </div>
          </div>

          <div className="flex flex-wrap items-center gap-1.5">
            <div className="flex items-center gap-1.5 rounded-lg border border-zinc-200 bg-zinc-50 px-2 py-1 dark:border-zinc-800 dark:bg-zinc-950">
              <Github className="h-3.5 w-3.5 text-zinc-400" />
              <input
                value={githubUser}
                onChange={(e) => setGithubUser(e.target.value)}
                placeholder="github user"
                className="w-24 bg-transparent text-xs text-zinc-900 outline-none dark:text-zinc-100"
              />
              <button
                type="button"
                onClick={syncGithub}
                disabled={busy}
                className="rounded-md bg-zinc-200 px-2 py-0.5 text-[11px] font-medium text-zinc-800 hover:bg-zinc-300 dark:bg-zinc-800 dark:text-zinc-200 dark:hover:bg-zinc-700"
              >
                Verify
              </button>
            </div>
            <label className="inline-flex cursor-pointer items-center gap-1.5 rounded-lg bg-zinc-950 px-3 py-1.5 text-xs font-medium text-white transition hover:bg-zinc-800 dark:bg-white dark:text-zinc-950 dark:hover:bg-zinc-200">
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
              className="inline-flex items-center gap-1 rounded-lg border border-zinc-300 bg-white px-2.5 py-1.5 text-xs font-medium text-zinc-700 hover:bg-zinc-50 dark:border-zinc-700 dark:bg-zinc-900 dark:text-zinc-200 dark:hover:bg-zinc-800"
            >
              <Pencil className="h-3 w-3" />
              {editGraph ? "Close Editor" : "Edit Profile"}
            </button>
            {graphMeta?.has_cv && (
              <>
                <button
                  type="button"
                  onClick={() => {
                    setShowGraph((v) => !v);
                    setEditGraph(false);
                  }}
                  className="inline-flex items-center gap-1 rounded-lg border border-zinc-200 bg-white px-2.5 py-1.5 text-xs font-medium text-zinc-600 hover:bg-zinc-50 dark:border-zinc-800 dark:bg-zinc-900 dark:text-zinc-300 dark:hover:bg-zinc-800"
                >
                  {showGraph ? "Hide Data" : "Data"}
                  {showGraph ? <ChevronUp className="h-3.5 w-3.5" /> : <ChevronDown className="h-3.5 w-3.5" />}
                </button>
                <button
                  type="button"
                  onClick={resetCv}
                  disabled={busy}
                  title="Reset Master CV"
                  className="inline-flex items-center gap-1 rounded-lg border border-zinc-200 bg-white px-2 py-1.5 text-xs font-medium text-zinc-500 hover:border-rose-300 hover:bg-rose-50 hover:text-rose-600 dark:border-zinc-800 dark:bg-zinc-900 dark:text-zinc-400 dark:hover:border-rose-900 dark:hover:bg-rose-950/40"
                >
                  <RotateCcw className="h-3 w-3" />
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
          <div className="mt-4 grid gap-4 border-t border-zinc-100 pt-4 text-xs dark:border-zinc-800 md:grid-cols-2">
            <div>
              <div className="font-bold uppercase tracking-wide text-zinc-500">
                Verified Skills ({g.skills.length})
              </div>
              <div className="mt-2 flex flex-wrap gap-1.5">
                {g.skills.map((s) => (
                  <span key={s.name} className="rounded-full bg-zinc-100 px-2.5 py-0.5 font-medium dark:bg-zinc-800">
                    {s.name}
                  </span>
                ))}
              </div>
              <div className="mt-4 font-bold uppercase tracking-wide text-zinc-500">
                Education ({g.educations.length})
              </div>
              <div className="mt-1.5 space-y-1">
                {g.educations.map((e, i) => (
                  <div key={i}>
                    <strong>{e.institution}</strong> - {e.degree} ({e.start_date} – {e.end_date})
                  </div>
                ))}
              </div>
            </div>
            <div>
              <div className="font-bold uppercase tracking-wide text-zinc-500">
                Projects ({g.projects.length}) &amp; Experience ({g.work_experiences.length})
              </div>
              <div className="mt-2 space-y-2">
                {g.projects.map((p, i) => (
                  <div key={i} className="rounded-xl bg-zinc-50 p-2.5 dark:bg-[#09090b]/70">
                    <div className="flex items-center justify-between gap-2">
                      <span className="font-bold">{p.name}</span>
                      {p.github_verified_tech.length > 0 && (
                        <span className="rounded-full bg-emerald-100 px-2 py-0.5 text-[10px] font-semibold text-emerald-700 dark:bg-emerald-950 dark:text-emerald-300">
                          ✓ GitHub Verified
                        </span>
                      )}
                    </div>
                    <div className="text-[11px] text-zinc-500">{p.tech_stack.join(", ")}</div>
                  </div>
                ))}
                {g.work_experiences.map((e, i) => (
                  <div key={i} className="rounded-xl bg-zinc-50 p-2.5 dark:bg-[#09090b]/70">
                    <div className="font-bold">
                      {e.title} - {e.company}
                    </div>
                    <div className="text-[11px] text-zinc-500">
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
          className="space-y-4 rounded-xl border border-indigo-200 bg-white p-5 shadow-sm dark:border-indigo-900/60 dark:bg-[#111114]"
        >
          <div>
            <h2 className="font-bold">Tailor for Any External Job Posting</h2>
            <p className="text-xs text-zinc-500">
              Paste any LinkedIn, Greenhouse, Lever, Indeed, or company career URL to auto-fill, or paste the JD manually.
            </p>
          </div>

          {/* Paste Any Job URL Auto-Extractor */}
          <div className="flex flex-wrap items-center gap-2 rounded-xl border border-zinc-200 bg-zinc-50 p-2.5 dark:border-zinc-800 dark:bg-[#09090b]/70">
            <input
              value={jobUrl}
              onChange={(e) => setJobUrl(e.target.value)}
              placeholder="https://boards.greenhouse.io/company/jobs/123456"
              className="min-w-[240px] flex-1 rounded-lg border border-zinc-300 bg-white px-3 py-1.5 text-xs dark:border-zinc-700 dark:bg-[#111114]"
            />
            <button
              type="button"
              onClick={() => void extractJobUrl()}
              disabled={extractingUrl || !jobUrl.trim()}
              className="inline-flex items-center gap-1.5 rounded-full bg-zinc-950 px-4 py-1.5 text-xs font-medium text-white hover:bg-zinc-800 disabled:opacity-50 dark:bg-white dark:text-zinc-950 dark:hover:bg-zinc-200"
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
              className="rounded-xl border border-zinc-300 bg-transparent px-3 py-2 text-sm dark:border-zinc-700"
            />
            <input
              value={company}
              onChange={(e) => setCompany(e.target.value)}
              placeholder="Company (e.g. Stripe, Shopify)"
              className="rounded-xl border border-zinc-300 bg-transparent px-3 py-2 text-sm dark:border-zinc-700"
            />
          </div>

          {/* 4 Visual Template Picker Cards */}
          <div>
            <div className="mb-2 text-xs font-semibold uppercase text-zinc-500">Choose Visual Template</div>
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
                        : "border-zinc-200 hover:border-zinc-300 dark:border-zinc-800"
                    }`}
                  >
                    <div
                      className={`mb-2 rounded-md bg-white p-2 text-[9px] text-zinc-700 shadow-2xs ${tpl.previewStyle}`}
                    >
                      <div className="font-bold">John Doe</div>
                      <div className="mt-1 h-1 w-2/3 rounded bg-slate-200" />
                      <div className="mt-1 h-1 w-full rounded bg-zinc-100" />
                    </div>
                    <div className="text-xs font-bold">{tpl.name}</div>
                    <div className="text-[11px] text-zinc-500">{tpl.tagline}</div>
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
            className="w-full rounded-xl border border-zinc-300 bg-transparent p-3 text-sm dark:border-zinc-700"
          />

          {/* Tailoring Strategy Mode */}
          <div className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-zinc-200 bg-zinc-50 p-3 dark:border-zinc-800 dark:bg-[#09090b]/70">
            <div className="text-xs">
              <div className="font-bold text-zinc-900 dark:text-zinc-100">Tailoring Mode</div>
              <div className="text-[11px] text-zinc-500">
                {tailorMode === "stretch"
                  ? "Adds max 1–2 short-hop adjacent skills cleanly into your normal skill categories + gives you a Study Checklist with opt-in toggles."
                  : "100% verified ExperienceGraph skills only - zero unverified skills added (recommended when employers offer mentorship)."}
              </div>
            </div>
            <div className="flex items-center gap-1 rounded-full bg-white p-1 shadow-2xs dark:bg-[#111114]">
              <button
                type="button"
                onClick={() => setTailorMode("grounded")}
                className={`rounded-full px-3 py-1 text-xs font-semibold transition ${
                  tailorMode === "grounded"
                    ? "bg-zinc-950 text-white dark:bg-white dark:text-zinc-950"
                    : "text-zinc-600 hover:text-zinc-950 dark:text-zinc-300"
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
                    : "text-zinc-600 hover:text-zinc-950 dark:text-zinc-300"
                }`}
              >
                Stretch + Study List
              </button>
            </div>
          </div>

          <button
            type="submit"
            disabled={busy}
            className="btn-brand inline-flex items-center gap-1.5 rounded-lg px-6 py-2 text-sm font-semibold text-white"
          >
            {busy ? <Loader2 className="h-4 w-4 animate-spin" /> : <Sparkles className="h-4 w-4" />}
            {busy ? "Tailoring 1-Page Resume..." : "Tailor & Preview Resume"}
          </button>
        </form>
      )}

      {/* Split Studio: Left = Saved Resumes List, Right = Live Interactive 1-Page Preview */}
      {kits.length === 0 ? (
        <div className="rounded-xl border border-dashed border-zinc-300 p-12 text-center dark:border-zinc-700">
          <FileText className="mx-auto h-8 w-8 text-indigo-600" />
          <div className="mt-2 text-sm font-bold">No tailored resumes yet</div>
          <p className="mt-1 text-xs text-zinc-500">
            Go to{" "}
            <Link href="/app/jobs" className="font-semibold text-indigo-600 underline">
              Job Search
            </Link>{" "}
            and click <strong>Tailor Resume</strong> on any job, or click <strong>Tailor for External JD</strong> above.
          </p>
        </div>
      ) : (
        <div className="grid gap-5 lg:grid-cols-12">
          {/* Left Rail: Linear-Style Unified Resumes List with Instant Filter */}
          <div className="lg:col-span-4">
            <div className="overflow-hidden rounded-xl border border-zinc-200 bg-white dark:border-zinc-800 dark:bg-[#111114]">
              <div className="border-b border-zinc-200/80 p-3 dark:border-zinc-800">
                <div className="flex items-center justify-between gap-2 text-[11px] font-semibold uppercase tracking-wider text-zinc-500">
                  <div className="flex items-center gap-1.5">
                    <span>Tailored Resumes</span>
                    <span className="font-mono-code tabular-nums text-zinc-400">({filteredKits.length})</span>
                  </div>
                  <button
                    type="button"
                    onClick={deleteAllKits}
                    disabled={removingAll || kits.length === 0}
                    className="inline-flex items-center gap-1 rounded-md border border-zinc-200 bg-white px-2 py-0.5 text-[10px] font-medium normal-case tracking-normal text-zinc-500 transition hover:border-rose-300 hover:bg-rose-50 hover:text-rose-600 disabled:opacity-50 dark:border-zinc-800 dark:bg-zinc-900 dark:text-zinc-400 dark:hover:border-rose-900 dark:hover:bg-rose-950/40 dark:hover:text-rose-400"
                  >
                    {removingAll ? <Loader2 className="h-3 w-3 animate-spin" /> : <Trash2 className="h-3 w-3" />}
                    {removingAll ? "Removing..." : "Remove All"}
                  </button>
                </div>
                {kits.length > 4 && (
                  <input
                    value={kitFilter}
                    onChange={(e) => setKitFilter(e.target.value)}
                    placeholder={`Filter ${kits.length} resumes by role or company...`}
                    className="mt-2 w-full rounded-lg border border-zinc-200 bg-zinc-50 px-2.5 py-1.5 text-xs text-zinc-900 outline-none transition focus:border-zinc-400 dark:border-zinc-800 dark:bg-zinc-950 dark:text-zinc-100 dark:focus:border-zinc-600"
                  />
                )}
              </div>
              <div className="divide-y divide-zinc-100 lg:max-h-[820px] lg:overflow-y-auto dark:divide-zinc-800/80">
                {filteredKits.map((k) => {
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
                      className={`group relative w-full cursor-pointer px-3.5 py-3 text-left transition ${
                        active
                          ? "bg-zinc-100/90 dark:bg-zinc-800/70"
                          : "hover:bg-zinc-50 dark:hover:bg-zinc-900/60"
                      }`}
                    >
                      {active && (
                        <span className="absolute inset-y-0 left-0 w-0.5 bg-zinc-950 dark:bg-white" />
                      )}
                      <div className="flex items-start justify-between gap-2">
                        <div className="min-w-0">
                          <div className="truncate text-[13px] font-semibold text-zinc-950 dark:text-white">
                            {k.role}
                          </div>
                          <div className="truncate text-xs text-zinc-500 dark:text-zinc-400">{k.company}</div>
                        </div>
                        <button
                          type="button"
                          onClick={(e) => deleteKitQuick(e, k)}
                          title="Delete resume"
                          className="shrink-0 rounded-md p-1 text-zinc-400 opacity-0 transition hover:bg-rose-50 hover:text-rose-600 group-hover:opacity-100 dark:hover:bg-rose-950/50 dark:hover:text-rose-400"
                        >
                          <Trash2 className="h-3.5 w-3.5" />
                        </button>
                      </div>
                      <div className="mt-1.5 flex items-center justify-between gap-2 text-[11px]">
                        <span className="font-mono-code font-medium tabular-nums text-emerald-700 dark:text-emerald-400">
                          ATS {k.payload?.ats_score_before ?? 0} → {k.payload?.ats_score_after ?? 0}
                        </span>
                        <span className="hidden font-mono-code text-[10px] text-zinc-400 lg:inline">
                          {k.template_name}
                        </span>
                        <span className="inline-flex items-center gap-1 rounded-md bg-zinc-950 px-2 py-0.5 text-[10px] font-medium text-white lg:hidden dark:bg-white dark:text-zinc-950">
                          <Eye className="h-3 w-3" /> Preview
                        </span>
                      </div>
                    </div>
                  );
                })}
                {filteredKits.length === 0 && (
                  <div className="p-6 text-center text-xs text-zinc-500">
                    No resumes match &ldquo;{kitFilter}&rdquo;.
                  </div>
                )}
              </div>
            </div>
          </div>

          {/* Right Pane: Full-screen slide-over sheet on mobile (< lg), crisp side-by-side studio on desktop (lg+) */}
          <div
            className={`${
              mobilePreviewOpen
                ? "fixed inset-0 z-50 flex flex-col bg-white dark:bg-[#09090b]"
                : "hidden"
            } lg:static lg:z-auto lg:col-span-8 lg:block lg:rounded-xl lg:border lg:border-zinc-200 lg:bg-white lg:p-5 lg:dark:border-zinc-800 lg:dark:bg-[#111114]`}
          >
            {/* Mobile Sticky Back Bar */}
            <div className="sticky top-0 z-20 flex items-center justify-between gap-2 border-b border-zinc-200 bg-white/95 px-4 py-3 backdrop-blur dark:border-zinc-800 dark:bg-[#09090b]/95 lg:hidden">
              <button
                type="button"
                onClick={() => setMobilePreviewOpen(false)}
                className="inline-flex items-center gap-1.5 rounded-lg border border-zinc-200 bg-zinc-50 px-3 py-1.5 text-xs font-medium text-zinc-800 dark:border-zinc-800 dark:bg-zinc-900 dark:text-zinc-100"
              >
                <ArrowLeft className="h-3.5 w-3.5" />
                All Resumes ({kits.length})
              </button>
              <span className="truncate text-xs font-medium text-zinc-500">
                {selectedKit?.company || "Resume Preview"}
              </span>
              <button
                type="button"
                onClick={() => setMobilePreviewOpen(false)}
                aria-label="Close preview"
                className="rounded-lg p-1.5 text-zinc-500 hover:bg-zinc-100 dark:hover:bg-zinc-800"
              >
                <X className="h-5 w-5" />
              </button>
            </div>

            <div className="flex-1 overflow-y-auto p-4 pb-10 lg:overflow-visible lg:p-0">
              {selectedKit && (
                <div className="space-y-3">
                  <div className="flex flex-wrap items-center justify-between gap-2 rounded-lg border border-zinc-200 bg-zinc-50/80 px-3.5 py-2 text-xs dark:border-zinc-800 dark:bg-zinc-900/50">
                    <span className="text-zinc-600 dark:text-zinc-300">
                      Applied for <strong className="text-zinc-950 dark:text-white">{selectedKit.role}</strong> at{" "}
                      <strong className="text-zinc-950 dark:text-white">{selectedKit.company}</strong>?
                    </span>
                    {trackedKitIds[selectedKit.id] ? (
                      <Link
                        href="/app/applications"
                        className="inline-flex items-center gap-1 rounded-md border border-emerald-500/30 bg-emerald-500/10 px-2.5 py-1 text-[11px] font-semibold text-emerald-700 hover:bg-emerald-500/20 dark:text-emerald-400"
                      >
                        <CheckCircle2 className="h-3.5 w-3.5" /> Tracked in Applications
                      </Link>
                    ) : (
                      <button
                        type="button"
                        onClick={() => markKitApplied(selectedKit)}
                        disabled={trackingKitId === selectedKit.id}
                        className="inline-flex items-center gap-1 rounded-md border border-zinc-300 bg-white px-2.5 py-1 text-[11px] font-semibold text-zinc-800 hover:bg-zinc-100 disabled:opacity-50 dark:border-zinc-700 dark:bg-zinc-900 dark:text-zinc-200 dark:hover:bg-zinc-800"
                      >
                        {trackingKitId === selectedKit.id ? (
                          <Loader2 className="h-3 w-3 animate-spin" />
                        ) : (
                          <CheckCircle2 className="h-3.5 w-3.5 text-emerald-600 dark:text-emerald-400" />
                        )}
                        {trackingKitId === selectedKit.id ? "Saving..." : "Mark as Applied"}
                      </button>
                    )}
                  </div>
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
                </div>
              )}
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
