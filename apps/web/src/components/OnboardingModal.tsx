"use client";

import { useEffect, useRef, useState } from "react";
import {
  Check,
  CheckCircle2,
  FileText,
  Github,
  Loader2,
  ShieldCheck,
  Upload,
  X,
} from "lucide-react";
import { apiFetch } from "@/lib/api";

interface ParsedGraph {
  contact?: {
    full_name?: string;
    email?: string;
    phone?: string;
    location?: string;
    github_url?: string;
    linkedin_url?: string;
    portfolio_url?: string;
  };
  summary?: string;
  skills?: Array<{ name: string }>;
  work_experiences?: Array<{ title?: string; company?: string }>;
  projects?: Array<{ name?: string }>;
  educations?: Array<{ school?: string }>;
}

const QUICK_TARGET_ROLES = [
  "Software Engineer",
  "Backend Software Engineer",
  "Full-Stack Developer",
  "AI / ML Engineer",
  "Data Analyst",
  "Software Engineer Intern",
];

type Stage = "import" | "analyzing" | "review";
type ImportMode = "upload" | "github";

interface OnboardingModalProps {
  open: boolean;
  userEmail: string;
  initialFullName: string;
  initialGraph?: ParsedGraph | null;
  startAtReview?: boolean;
  onDismiss: () => void;
  onCompleted: () => void;
}

export function OnboardingModal({
  open,
  userEmail,
  initialFullName,
  initialGraph,
  startAtReview = false,
  onDismiss,
  onCompleted,
}: OnboardingModalProps) {
  const fileInputRef = useRef<HTMLInputElement | null>(null);

  const [stage, setStage] = useState<Stage>(startAtReview ? "review" : "import");
  const [importMode, setImportMode] = useState<ImportMode>("upload");
  const [dragging, setDragging] = useState(false);
  const [githubUser, setGithubUser] = useState("");
  const [pastedCv, setPastedCv] = useState("");
  const [error, setError] = useState("");

  // Analyzing progress animation
  const [analyzePct, setAnalyzePct] = useState(20);
  const [analyzeStatus, setAnalyzeStatus] = useState("Reading your document structure...");

  // Autofilled user profile fields for Step 2 (Review & Confirm)
  const [parsedGraph, setParsedGraph] = useState<ParsedGraph | null>(initialGraph || null);
  const [parsedFilename, setParsedFilename] = useState<string>("");
  const [fullName, setFullName] = useState(initialFullName);
  const [headline, setHeadline] = useState("");
  const [phone, setPhone] = useState("");
  const [location, setLocation] = useState("");
  const [githubUrl, setGithubUrl] = useState("");
  const [linkedinUrl, setLinkedinUrl] = useState("");
  const [saving, setSaving] = useState(false);

  const hydrateFromGraph = (graph: ParsedGraph) => {
    setParsedGraph(graph);
    const c = graph.contact;
    if (c?.full_name?.trim()) setFullName(c.full_name.trim());
    if (c?.phone?.trim()) setPhone(c.phone.trim());
    if (c?.location?.trim()) setLocation(c.location.trim());
    if (c?.github_url?.trim()) setGithubUrl(c.github_url.trim());
    if (c?.linkedin_url?.trim()) setLinkedinUrl(c.linkedin_url.trim());
    const latestRole = graph.work_experiences?.[0]?.title?.trim();
    if (latestRole) setHeadline(latestRole);
  };

  useEffect(() => {
    if (initialFullName && !fullName) {
      setFullName(initialFullName);
    }
  }, [initialFullName, fullName]);

  useEffect(() => {
    if (initialGraph && startAtReview) {
      hydrateFromGraph(initialGraph);
      setStage("review");
    }
  }, [initialGraph, startAtReview]);

  if (!open) return null;

  const skillsCount = parsedGraph?.skills?.length ?? 0;
  const rolesCount = parsedGraph?.work_experiences?.length ?? 0;
  const projectsCount = parsedGraph?.projects?.length ?? 0;
  const displayName = fullName.trim() || initialFullName || userEmail.split("@")[0];

  const runCvUpload = async (file: File, optionalGithub?: string) => {
    setError("");
    setStage("analyzing");
    setAnalyzePct(24);
    setAnalyzeStatus("Extracting text, roles, and verified skills...");

    const tick1 = window.setTimeout(() => {
      setAnalyzePct(60);
      setAnalyzeStatus("Building your structured ExperienceGraph...");
    }, 850);
    const tick2 = window.setTimeout(() => {
      setAnalyzePct(86);
      setAnalyzeStatus("Autofilling your contact info and target role...");
    }, 1850);

    try {
      const fd = new FormData();
      fd.append("file", file);
      let graph = await apiFetch<ParsedGraph>("/api/v1/experience-graph/upload-cv", {
        method: "POST",
        body: fd,
      });
      setParsedFilename(file.name);

      if (optionalGithub && optionalGithub.trim()) {
        setAnalyzeStatus("Syncing public GitHub projects...");
        try {
          graph = await apiFetch<ParsedGraph>("/api/v1/experience-graph/enrich-github", {
            method: "POST",
            body: JSON.stringify({ github_username: optionalGithub.trim() }),
          });
        } catch {
          // Keep uploaded CV graph even if GitHub handle lookup fails
        }
      }

      window.clearTimeout(tick1);
      window.clearTimeout(tick2);
      setAnalyzePct(100);
      hydrateFromGraph(graph);
      if (optionalGithub && optionalGithub.trim() && !graph.contact?.github_url) {
        setGithubUrl(`https://github.com/${optionalGithub.trim()}`);
      }

      window.setTimeout(() => setStage("review"), 300);
    } catch (err) {
      window.clearTimeout(tick1);
      window.clearTimeout(tick2);
      setStage("import");
      setError(err instanceof Error ? err.message : "Could not parse resume file. Try PDF, DOCX, TXT, or an image.");
    }
  };

  const onFileSelected = (file: File | undefined) => {
    if (!file) return;
    runCvUpload(file, githubUser);
  };

  const onImportFromTextOrGithub = async (e: React.FormEvent) => {
    e.preventDefault();
    setError("");
    if (pastedCv.trim().length >= 30) {
      const blob = new Blob([pastedCv.trim()], { type: "text/plain" });
      const file = new File([blob], "pasted_resume.txt", { type: "text/plain" });
      await runCvUpload(file, githubUser);
      return;
    }
    if (githubUser.trim().length >= 1) {
      setStage("analyzing");
      setAnalyzePct(35);
      setAnalyzeStatus(`Importing public repositories for @${githubUser.trim()}...`);
      try {
        const graph = await apiFetch<ParsedGraph>("/api/v1/experience-graph/enrich-github", {
          method: "POST",
          body: JSON.stringify({ github_username: githubUser.trim() }),
        });
        setAnalyzePct(100);
        hydrateFromGraph(graph);
        setGithubUrl(`https://github.com/${githubUser.trim()}`);
        setParsedFilename(`github.com/${githubUser.trim()}`);
        window.setTimeout(() => setStage("review"), 300);
      } catch (err) {
        setStage("import");
        setError(err instanceof Error ? err.message : "Could not sync GitHub profile.");
      }
      return;
    }
    setError("Paste your resume text or enter a GitHub username to continue.");
  };

  const saveAndEnterWorkspace = async (e: React.FormEvent) => {
    e.preventDefault();
    setSaving(true);
    setError("");
    try {
      await apiFetch("/api/v1/profile", {
        method: "PATCH",
        body: JSON.stringify({
          full_name: fullName.trim() || undefined,
          headline: headline.trim() || undefined,
          phone: phone.trim() || undefined,
          location: location.trim() || undefined,
          github_url: githubUrl.trim() || undefined,
          linkedin_url: linkedinUrl.trim() || undefined,
        }),
      });

      if (headline.trim()) {
        const prefs = await apiFetch<Record<string, unknown>>("/api/v1/preferences").catch(() => null);
        if (prefs) {
          const existingRoles = Array.isArray(prefs.target_roles) ? (prefs.target_roles as string[]) : [];
          const nextRoles = Array.from(new Set([headline.trim(), ...existingRoles])).slice(0, 8);
          await apiFetch("/api/v1/preferences", {
            method: "PUT",
            body: JSON.stringify({ ...prefs, target_roles: nextRoles }),
          }).catch(() => undefined);
        }
      }

      onCompleted();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not save profile changes.");
    } finally {
      setSaving(false);
    }
  };

  const step1Active = stage === "import" || stage === "analyzing";
  const step2Active = stage === "review";

  return (
    <div
      role="dialog"
      aria-modal="true"
      aria-label="SmartResume Profile Autofill Setup"
      className="fixed inset-0 z-50 flex items-center justify-center overflow-y-auto bg-[#0c0d10]/92 p-4 backdrop-blur-md"
    >
      <div className="pointer-events-none fixed inset-0 bg-[radial-gradient(ellipse_55%_40%_at_50%_20%,rgba(16,185,129,0.12),transparent_70%)]" />

      {stage !== "analyzing" && (
        <button
          type="button"
          onClick={onDismiss}
          className="fixed right-5 top-5 z-20 inline-flex items-center gap-1.5 rounded-full border border-white/10 bg-white/5 px-3.5 py-1.5 text-xs font-medium text-zinc-400 transition hover:border-white/20 hover:bg-white/10 hover:text-white"
        >
          Skip for now <X className="h-3.5 w-3.5" />
        </button>
      )}

      <div className="relative z-10 my-auto w-full max-w-xl py-8">
        {/* Top 2-Step Pill Stepper */}
        <div className="mb-7 flex items-center justify-center gap-3">
          <div
            className={`inline-flex items-center gap-2 rounded-full border px-3.5 py-1.5 text-xs font-semibold transition ${
              step1Active
                ? "border-emerald-400/40 bg-emerald-500/15 text-[#f4f2ec]"
                : "border-white/10 bg-white/[0.04] text-emerald-300"
            }`}
          >
            {step2Active ? (
              <Check className="h-3.5 w-3.5 text-emerald-400" />
            ) : (
              <span className="font-mono-code text-[11px] text-emerald-400">1</span>
            )}
            <span>Import CV</span>
          </div>

          <span className={`h-px w-8 ${step2Active ? "bg-emerald-400/60" : "bg-white/15"}`} />

          <div
            className={`inline-flex items-center gap-2 rounded-full border px-3.5 py-1.5 text-xs font-semibold transition ${
              step2Active
                ? "border-emerald-400/40 bg-emerald-500/15 text-[#f4f2ec]"
                : "border-white/10 bg-white/[0.03] text-zinc-500"
            }`}
          >
            <span className={`font-mono-code text-[11px] ${step2Active ? "text-emerald-400" : "text-zinc-500"}`}>
              2
            </span>
            <span>Confirm Profile</span>
          </div>
        </div>

        {/* ================================================================ */}
        {/* STAGE 1: IMPORT YOUR DATA                                        */}
        {/* ================================================================ */}
        {stage === "import" && (
          <div className="text-center">
            <h1 className="font-display text-3xl font-bold tracking-[-0.03em] text-[#f4f2ec] sm:text-4xl">
              Import Your Data
            </h1>
            <p className="mt-2 text-sm text-zinc-400">
              Upload your latest resume once to autofill your contact details, target role, skills, and projects.
            </p>

            <div className="mt-6 inline-flex items-center rounded-full border border-white/10 bg-[#17191d] p-1 text-xs">
              <button
                type="button"
                onClick={() => {
                  setImportMode("upload");
                  setError("");
                }}
                className={`rounded-full px-4 py-1.5 font-semibold transition ${
                  importMode === "upload" ? "bg-[#f4f2ec] text-[#111214]" : "text-zinc-400 hover:text-zinc-200"
                }`}
              >
                Upload Resume
              </button>
              <button
                type="button"
                onClick={() => {
                  setImportMode("github");
                  setError("");
                }}
                className={`rounded-full px-4 py-1.5 font-semibold transition ${
                  importMode === "github" ? "bg-[#f4f2ec] text-[#111214]" : "text-zinc-400 hover:text-zinc-200"
                }`}
              >
                Paste CV / GitHub
              </button>
            </div>

            {importMode === "upload" ? (
              <div className="mt-6 space-y-4">
                <input
                  ref={fileInputRef}
                  type="file"
                  accept=".pdf,.docx,.txt,.png,.jpg,.jpeg,.webp"
                  onChange={(e) => onFileSelected(e.target.files?.[0])}
                  className="hidden"
                />

                <div
                  role="button"
                  tabIndex={0}
                  onClick={() => fileInputRef.current?.click()}
                  onKeyDown={(e) => {
                    if (e.key === "Enter" || e.key === " ") fileInputRef.current?.click();
                  }}
                  onDragOver={(e) => {
                    e.preventDefault();
                    setDragging(true);
                  }}
                  onDragLeave={() => setDragging(false)}
                  onDrop={(e) => {
                    e.preventDefault();
                    setDragging(false);
                    onFileSelected(e.dataTransfer.files?.[0]);
                  }}
                  className={`group flex min-h-[240px] cursor-pointer flex-col items-center justify-center rounded-2xl border-2 border-dashed p-8 transition ${
                    dragging
                      ? "border-emerald-400 bg-emerald-950/35"
                      : "border-emerald-400/25 bg-gradient-to-b from-[#171e1b] to-[#131618] hover:border-emerald-400/55 hover:from-[#1a2420]"
                  }`}
                >
                  <div className="inline-flex h-12 w-12 items-center justify-center rounded-full border border-emerald-400/30 bg-emerald-500/15 text-emerald-300 transition group-hover:scale-105">
                    <Upload className="h-5 w-5" />
                  </div>
                  <div className="mt-5 font-display text-lg font-bold text-[#f4f2ec]">
                    Click to upload, or drag and drop
                  </div>
                  <div className="mt-1.5 font-mono-code text-xs text-zinc-400">PDF, DOCX, TXT, or Photo (max 10MB)</div>
                </div>

                <div className="flex items-center gap-2 rounded-xl border border-white/10 bg-[#17191d] px-3.5 py-2.5 text-left">
                  <Github className="h-4 w-4 shrink-0 text-zinc-400" />
                  <input
                    value={githubUser}
                    onChange={(e) => setGithubUser(e.target.value)}
                    placeholder="Optional: GitHub username to also verify top projects"
                    className="w-full bg-transparent text-xs text-zinc-100 placeholder:text-zinc-500 focus:outline-none"
                  />
                </div>
              </div>
            ) : (
              <form
                onSubmit={onImportFromTextOrGithub}
                className="mt-6 space-y-3 rounded-2xl border border-white/10 bg-[#17191d] p-5 text-left"
              >
                <div>
                  <label className="text-xs font-semibold text-zinc-200">Paste Resume Text (Optional)</label>
                  <textarea
                    rows={5}
                    value={pastedCv}
                    onChange={(e) => setPastedCv(e.target.value)}
                    placeholder="Paste your experience, projects, education, and skills here..."
                    className="mt-1.5 w-full rounded-xl border border-white/10 bg-[#111215] p-3 text-xs text-zinc-100 placeholder:text-zinc-500 focus:border-emerald-400/50 focus:outline-none"
                  />
                </div>
                <div>
                  <label className="text-xs font-semibold text-zinc-200">GitHub Username (Optional)</label>
                  <input
                    value={githubUser}
                    onChange={(e) => setGithubUser(e.target.value)}
                    placeholder="e.g. octocat"
                    className="mt-1.5 w-full rounded-xl border border-white/10 bg-[#111215] px-3 py-2 text-xs text-zinc-100 placeholder:text-zinc-500 focus:border-emerald-400/50 focus:outline-none"
                  />
                </div>
                <button
                  type="submit"
                  className="w-full rounded-xl bg-[#f4f2ec] py-2.5 text-xs font-semibold text-[#111214] transition hover:bg-white"
                >
                  Import &amp; Autofill Profile
                </button>
              </form>
            )}

            {error && (
              <div className="mt-4 rounded-xl border border-rose-500/30 bg-rose-950/50 px-4 py-2.5 text-xs text-rose-200">
                {error}
              </div>
            )}
          </div>
        )}

        {/* ================================================================ */}
        {/* STAGE 1.5: ANALYZING RESUME                                      */}
        {/* ================================================================ */}
        {stage === "analyzing" && (
          <div className="text-center">
            <h2 className="font-display text-3xl font-bold tracking-[-0.03em] text-[#f4f2ec] sm:text-4xl">
              Analyzing Resume
            </h2>
            <p className="mx-auto mt-2.5 max-w-md text-sm text-zinc-400">
              We are parsing your resume and autofilling your Master Profile so you never have to re-type your history.
            </p>

            <div className="mx-auto mt-7 max-w-md">
              <div className="h-2.5 overflow-hidden rounded-full border border-white/10 bg-[#17191d]">
                <div
                  className="h-full rounded-full bg-gradient-to-r from-emerald-500 to-teal-300 transition-all duration-500"
                  style={{ width: `${analyzePct}%` }}
                />
              </div>
              <div className="mt-2.5 flex items-center justify-center gap-2 font-mono-code text-xs text-emerald-300">
                <Loader2 className="h-3.5 w-3.5 animate-spin" />
                <span>{analyzeStatus}</span>
              </div>
            </div>

            <div className="mx-auto mt-10 max-w-md rounded-2xl border border-white/10 bg-[#17191d]/90 p-6">
              <div className="inline-flex h-10 w-10 items-center justify-center rounded-xl bg-emerald-500/15 text-emerald-300 ring-1 ring-emerald-400/30">
                <ShieldCheck className="h-5 w-5" />
              </div>
              <p className="mt-4 text-sm leading-relaxed text-zinc-200">
                Every tailored bullet, skill, and metric traces directly back to your parsed CV. Missing requirements
                are flagged honestly instead of invented on your resume.
              </p>
              <div className="mt-4 flex flex-wrap items-center justify-center gap-2 font-mono-code text-[10px] text-zinc-400">
                <span className="rounded-full border border-white/10 px-2.5 py-1">Zero fabricated skills</span>
                <span className="rounded-full border border-white/10 px-2.5 py-1">1-Page Unicode PDF</span>
                <span className="rounded-full border border-white/10 px-2.5 py-1">Permanent export access</span>
              </div>
            </div>
          </div>
        )}

        {/* ================================================================ */}
        {/* STAGE 2: REVIEW & CONFIRM AUTOFILLED PROFILE                     */}
        {/* ================================================================ */}
        {stage === "review" && (
          <form onSubmit={saveAndEnterWorkspace}>
            <div className="text-center">
              <h2 className="font-display text-3xl font-bold tracking-[-0.03em] text-[#f4f2ec] sm:text-4xl">
                Confirm your autofilled profile
              </h2>
              <p className="mt-2 text-sm text-zinc-400">
                We filled these details from your CV. Tweak anything below and jump straight into your workspace.
              </p>
            </div>

            <div className="mt-6 rounded-2xl border border-emerald-400/20 bg-gradient-to-b from-[#17211d] via-[#15181b] to-[#131518] p-5 shadow-2xl sm:p-6">
              {/* Parsed CV Summary Strip */}
              <div className="relative rounded-xl border border-white/12 bg-[#111316]/90 p-4">
                <span className="absolute right-3 top-3 inline-flex h-5 w-5 items-center justify-center rounded-full bg-emerald-500/20 text-emerald-300">
                  <CheckCircle2 className="h-4 w-4" />
                </span>
                <div className="flex flex-wrap items-center justify-between gap-2 pr-7">
                  <div>
                    <div className="text-sm font-bold text-[#f4f2ec]">{displayName}</div>
                    <div className="text-xs text-zinc-400">{headline.trim() || "Master Profile Imported"}</div>
                  </div>
                  <button
                    type="button"
                    onClick={() => setStage("import")}
                    className="font-mono-code text-[10px] font-medium text-emerald-300 hover:underline"
                  >
                    Re-upload CV
                  </button>
                </div>
                <div className="mt-3 flex flex-wrap items-center gap-2 border-t border-white/8 pt-2.5 font-mono-code text-[10px] text-emerald-300">
                  <span className="inline-flex items-center gap-1 rounded-md bg-emerald-500/15 px-2 py-0.5">
                    <FileText className="h-3 w-3" /> {parsedFilename || "Master CV Parsed"}
                  </span>
                  <span className="text-zinc-400">
                    {skillsCount} skills · {rolesCount} roles · {projectsCount} projects
                  </span>
                </div>
              </div>

              {/* Autofilled Editable Profile Fields */}
              <div className="mt-5 grid gap-3.5 sm:grid-cols-2">
                <div>
                  <label className="text-xs font-semibold text-[#f4f2ec]">Full Name</label>
                  <input
                    value={fullName}
                    onChange={(e) => setFullName(e.target.value)}
                    placeholder="Alex Rivera"
                    className="mt-1.5 w-full rounded-xl border border-white/12 bg-[#111316] px-3.5 py-2 text-sm text-[#f4f2ec] placeholder:text-zinc-500 focus:border-emerald-400/60 focus:outline-none"
                  />
                </div>
                <div>
                  <label className="text-xs font-semibold text-[#f4f2ec]">Target Role / Headline</label>
                  <input
                    value={headline}
                    onChange={(e) => setHeadline(e.target.value)}
                    placeholder="e.g. Backend Software Engineer"
                    className="mt-1.5 w-full rounded-xl border border-white/12 bg-[#111316] px-3.5 py-2 text-sm text-[#f4f2ec] placeholder:text-zinc-500 focus:border-emerald-400/60 focus:outline-none"
                  />
                </div>
                <div>
                  <label className="text-xs font-semibold text-[#f4f2ec]">Phone</label>
                  <input
                    value={phone}
                    onChange={(e) => setPhone(e.target.value)}
                    placeholder="(604) 555-0192"
                    className="mt-1.5 w-full rounded-xl border border-white/12 bg-[#111316] px-3.5 py-2 text-sm text-[#f4f2ec] placeholder:text-zinc-500 focus:border-emerald-400/60 focus:outline-none"
                  />
                </div>
                <div>
                  <label className="text-xs font-semibold text-[#f4f2ec]">Location</label>
                  <input
                    value={location}
                    onChange={(e) => setLocation(e.target.value)}
                    placeholder="Vancouver, BC"
                    className="mt-1.5 w-full rounded-xl border border-white/12 bg-[#111316] px-3.5 py-2 text-sm text-[#f4f2ec] placeholder:text-zinc-500 focus:border-emerald-400/60 focus:outline-none"
                  />
                </div>
                <div>
                  <label className="text-xs font-semibold text-[#f4f2ec]">GitHub URL</label>
                  <input
                    value={githubUrl}
                    onChange={(e) => setGithubUrl(e.target.value)}
                    placeholder="https://github.com/username"
                    className="mt-1.5 w-full rounded-xl border border-white/12 bg-[#111316] px-3.5 py-2 text-xs text-[#f4f2ec] placeholder:text-zinc-500 focus:border-emerald-400/60 focus:outline-none"
                  />
                </div>
                <div>
                  <label className="text-xs font-semibold text-[#f4f2ec]">LinkedIn URL</label>
                  <input
                    value={linkedinUrl}
                    onChange={(e) => setLinkedinUrl(e.target.value)}
                    placeholder="https://linkedin.com/in/username"
                    className="mt-1.5 w-full rounded-xl border border-white/12 bg-[#111316] px-3.5 py-2 text-xs text-[#f4f2ec] placeholder:text-zinc-500 focus:border-emerald-400/60 focus:outline-none"
                  />
                </div>
              </div>

              {/* Quick Target Role Chips */}
              <div className="mt-4">
                <div className="text-[11px] font-medium text-zinc-400">Quick target role presets:</div>
                <div className="mt-1.5 flex flex-wrap gap-1.5">
                  {QUICK_TARGET_ROLES.map((role) => (
                    <button
                      key={role}
                      type="button"
                      onClick={() => setHeadline(role)}
                      className={`rounded-full border px-2.5 py-1 text-[11px] font-medium transition ${
                        headline === role
                          ? "border-emerald-400/50 bg-emerald-500/20 text-emerald-200"
                          : "border-white/10 bg-white/[0.04] text-zinc-300 hover:border-white/20 hover:text-white"
                      }`}
                    >
                      {role}
                    </button>
                  ))}
                </div>
              </div>

              {error && (
                <div className="mt-4 rounded-xl border border-rose-500/30 bg-rose-950/50 px-3.5 py-2 text-xs text-rose-200">
                  {error}
                </div>
              )}
            </div>

            <div className="mt-5 flex justify-center">
              <button
                type="submit"
                disabled={saving}
                className="inline-flex w-full items-center justify-center gap-2 rounded-xl bg-[#f4f2ec] px-8 py-3 text-sm font-semibold text-[#111214] shadow-lg transition hover:bg-white disabled:opacity-50 sm:w-auto"
              >
                {saving ? (
                  <>
                    <Loader2 className="h-4 w-4 animate-spin" /> Saving profile...
                  </>
                ) : (
                  "Save & Enter Workspace"
                )}
              </button>
            </div>
          </form>
        )}
      </div>
    </div>
  );
}
