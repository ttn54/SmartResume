"use client";

import { useRouter } from "next/navigation";
import { useEffect, useRef, useState } from "react";
import {
  Check,
  CheckCircle2,
  FileText,
  Github,
  Loader2,
  ShieldCheck,
  Sparkles,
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
  };
  summary?: string;
  skills?: Array<{ name: string }>;
  work_experiences?: Array<{ title?: string; company?: string }>;
  projects?: Array<{ name?: string }>;
  educations?: Array<{ school?: string }>;
}

interface ExampleJobPreset {
  label: string;
  role: string;
  company: string;
  jd: string;
}

const EXAMPLE_JOBS: ExampleJobPreset[] = [
  {
    label: "Backend Software Engineer",
    role: "Backend Software Engineer",
    company: "Northstar Cloud",
    jd: "We are hiring a Backend Software Engineer to build reliable Python/FastAPI or Node.js microservices backed by PostgreSQL and Redis. You will design clean REST APIs, optimize database queries, maintain Docker and CI/CD pipelines, write automated tests, and collaborate across engineering teams.",
  },
  {
    label: "Full-Stack Developer",
    role: "Full-Stack Software Engineer",
    company: "Horizon Labs",
    jd: "Looking for a Full-Stack Developer experienced in TypeScript, React / Next.js, and Python or Node.js backend APIs. Responsibilities include building responsive web interfaces, designing relational database schemas, improving performance, and shipping tested features quickly.",
  },
  {
    label: "AI / ML Engineer",
    role: "AI Software Engineer",
    company: "Vertex AI Systems",
    jd: "Join our applied AI engineering team building production LLM workflows, semantic vector search, structured data extraction pipelines, and automated evaluation suites in Python. Strong software engineering fundamentals, API design, and PostgreSQL experience required.",
  },
  {
    label: "Data Scientist / Analyst",
    role: "Data Analyst",
    company: "Signal Metrics",
    jd: "Seeking a Data Analyst to turn product and operational data into clear decisions using SQL, Python, dashboards, and statistical analysis. You will build reliable reporting pipelines, track conversion funnels, and partner directly with product and leadership teams.",
  },
  {
    label: "Software Engineer Intern",
    role: "Software Engineer Intern",
    company: "CloudScale Co.",
    jd: "We are looking for a Computer Science student or Software Engineer Intern passionate about backend or full-stack development. Work with Python, TypeScript, SQL, Git, and automated testing alongside senior mentors to ship production features.",
  },
];

const TONE_STOPS: Array<{ label: string; apiTone: "friendly" | "professional" | "confident" }> = [
  { label: "Casual", apiTone: "friendly" },
  { label: "Friendly", apiTone: "friendly" },
  { label: "Balanced", apiTone: "professional" },
  { label: "Formal", apiTone: "professional" },
  { label: "Confident", apiTone: "confident" },
];

type Stage = "import" | "analyzing" | "kit" | "generating";
type ImportMode = "upload" | "github";

interface OnboardingModalProps {
  open: boolean;
  userEmail: string;
  initialFullName: string;
  initialGraph?: ParsedGraph | null;
  startAtKit?: boolean;
  onDismiss: () => void;
  onCompleted: (kitCreated: boolean) => void;
}

export function OnboardingModal({
  open,
  userEmail,
  initialFullName,
  initialGraph,
  startAtKit = false,
  onDismiss,
  onCompleted,
}: OnboardingModalProps) {
  const router = useRouter();
  const fileInputRef = useRef<HTMLInputElement | null>(null);

  const [stage, setStage] = useState<Stage>(startAtKit ? "kit" : "import");
  const [importMode, setImportMode] = useState<ImportMode>("upload");
  const [dragging, setDragging] = useState(false);
  const [githubUser, setGithubUser] = useState("");
  const [pastedCv, setPastedCv] = useState("");
  const [error, setError] = useState("");

  // Analyzing progress animation
  const [analyzePct, setAnalyzePct] = useState(18);
  const [analyzeStatus, setAnalyzeStatus] = useState("Reading your document structure...");

  // Parsed autofilled user details for Step 2
  const [parsedGraph, setParsedGraph] = useState<ParsedGraph | null>(initialGraph || null);
  const [parsedFilename, setParsedFilename] = useState<string>("");
  const [targetRole, setTargetRole] = useState("");
  const [targetCompany, setTargetCompany] = useState("");
  const [jobDescription, setJobDescription] = useState("");
  const [toneIndex, setToneIndex] = useState(3); // Formal default
  const [templateName, setTemplateName] = useState<"latex_swe" | "harvard" | "modern" | "classic">("latex_swe");

  // Stage 3 live 4-step generation progress
  const [genStep, setGenStep] = useState(1);
  const [doneSteps, setDoneSteps] = useState<number[]>([]);
  const [savingProfileOnly, setSavingProfileOnly] = useState(false);

  // Sync autofilled role when parsedGraph updates
  useEffect(() => {
    if (!parsedGraph) return;
    const latestRole = parsedGraph.work_experiences?.[0]?.title?.trim();
    if (latestRole && !targetRole) {
      setTargetRole(latestRole);
    }
  }, [parsedGraph, targetRole]);

  useEffect(() => {
    if (initialGraph && startAtKit) {
      setParsedGraph(initialGraph);
      setStage("kit");
    }
  }, [initialGraph, startAtKit]);

  if (!open) return null;

  const displayName = parsedGraph?.contact?.full_name?.trim() || initialFullName || userEmail.split("@")[0];
  const displayHeadline =
    targetRole.trim() || parsedGraph?.work_experiences?.[0]?.title?.trim() || "Verified Master Profile";
  const displayContact = [
    parsedGraph?.contact?.phone?.trim(),
    parsedGraph?.contact?.location?.trim(),
  ]
    .filter(Boolean)
    .join(" · ");

  const skillsCount = parsedGraph?.skills?.length ?? 0;
  const rolesCount = parsedGraph?.work_experiences?.length ?? 0;
  const projectsCount = parsedGraph?.projects?.length ?? 0;

  const runCvUpload = async (file: File, optionalGithub?: string) => {
    setError("");
    setStage("analyzing");
    setAnalyzePct(22);
    setAnalyzeStatus("Extracting text, roles, and verified skills...");

    const tick1 = window.setTimeout(() => {
      setAnalyzePct(58);
      setAnalyzeStatus("Building your structured ExperienceGraph...");
    }, 900);
    const tick2 = window.setTimeout(() => {
      setAnalyzePct(84);
      setAnalyzeStatus("Autofilling contact details and profile headline...");
    }, 2000);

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
      setParsedGraph(graph);

      const inferredRole = graph.work_experiences?.[0]?.title?.trim();
      if (inferredRole) setTargetRole(inferredRole);

      window.setTimeout(() => setStage("kit"), 350);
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
        setParsedGraph(graph);
        setParsedFilename(`github.com/${githubUser.trim()}`);
        window.setTimeout(() => setStage("kit"), 300);
      } catch (err) {
        setStage("import");
        setError(err instanceof Error ? err.message : "Could not sync GitHub profile.");
      }
      return;
    }
    setError("Paste your resume text or enter a GitHub username to continue.");
  };

  const applyPreset = (preset: ExampleJobPreset) => {
    setTargetRole(preset.role);
    setTargetCompany(preset.company);
    setJobDescription(preset.jd);
    setError("");
  };

  const saveProfileAndFinish = async () => {
    setSavingProfileOnly(true);
    try {
      if (targetRole.trim()) {
        await apiFetch("/api/v1/profile", {
          method: "PATCH",
          body: JSON.stringify({ headline: targetRole.trim() }),
        }).catch(() => undefined);
      }
      onCompleted(false);
    } finally {
      setSavingProfileOnly(false);
    }
  };

  const generateApplicationKit = async () => {
    const cleanRole = targetRole.trim();
    const cleanJd = jobDescription.trim();
    if (cleanRole.length < 2) {
      setError("Enter a target job title (or click one of the example roles below).");
      return;
    }
    if (cleanJd.length < 20) {
      setError("Paste a job description (at least 20 characters) or click an example role below.");
      return;
    }

    setError("");
    setStage("generating");
    setGenStep(1);
    setDoneSteps([]);

    const selectedTone = TONE_STOPS[toneIndex]?.apiTone || "professional";
    const company = targetCompany.trim() || "Target Company";

    // Step 1: Autofill profile headline & search preferences
    try {
      await apiFetch("/api/v1/profile", {
        method: "PATCH",
        body: JSON.stringify({ headline: cleanRole }),
      }).catch(() => undefined);
      const prefs = await apiFetch<Record<string, unknown>>("/api/v1/preferences").catch(() => null);
      if (prefs) {
        const existingRoles = Array.isArray(prefs.target_roles) ? (prefs.target_roles as string[]) : [];
        const nextRoles = Array.from(new Set([cleanRole, ...existingRoles])).slice(0, 8);
        await apiFetch("/api/v1/preferences", {
          method: "PUT",
          body: JSON.stringify({ ...prefs, target_roles: nextRoles }),
        }).catch(() => undefined);
      }
    } finally {
      setDoneSteps([1]);
      setGenStep(2);
    }

    // Step 2: Generate tailored 1-page resume kit
    let createdKitId: string | null = null;
    try {
      const kit = await apiFetch<{ id: string }>("/api/v1/kits/tailor", {
        method: "POST",
        body: JSON.stringify({
          role: cleanRole,
          company,
          job_description: cleanJd,
          template_name: templateName,
          tailor_mode: "grounded",
        }),
      });
      createdKitId = kit.id;
      setDoneSteps([1, 2]);
      setGenStep(3);
    } catch (err) {
      setStage("kit");
      setError(err instanceof Error ? err.message : "Could not generate tailored resume.");
      return;
    }

    // Step 3: Generate matching cover letter
    if (createdKitId) {
      try {
        await apiFetch(`/api/v1/kits/${createdKitId}/cover-letter`, {
          method: "POST",
          body: JSON.stringify({
            job_description: cleanJd,
            tone: selectedTone,
          }),
        });
      } catch {
        // Non-fatal: resume kit is already created
      }
    }
    setDoneSteps([1, 2, 3]);
    setGenStep(4);

    // Step 4: Pre-load matching jobs for the workspace
    try {
      await apiFetch(`/api/v1/jobs?q=${encodeURIComponent(cleanRole)}&limit=20`);
    } catch {
      // Non-fatal
    }
    setDoneSteps([1, 2, 3, 4]);

    window.setTimeout(() => {
      onCompleted(true);
      router.push("/app/resumes");
    }, 550);
  };

  const step1Active = stage === "import" || stage === "analyzing";
  const step2Active = stage === "kit" || stage === "generating";
  const genProgressPct = Math.round((doneSteps.length / 4) * 100);

  return (
    <div
      role="dialog"
      aria-modal="true"
      aria-label="SmartResume Quick Setup"
      className="fixed inset-0 z-50 flex items-center justify-center overflow-y-auto bg-[#0c0d10]/92 p-4 backdrop-blur-md"
    >
      {/* Subtle emerald atmospheric glow */}
      <div className="pointer-events-none fixed inset-0 bg-[radial-gradient(ellipse_55%_40%_at_50%_20%,rgba(16,185,129,0.12),transparent_70%)]" />

      {/* Top-right Skip button */}
      {stage !== "analyzing" && stage !== "generating" && (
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
        {stage !== "generating" && (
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
              <span>Import</span>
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
              <span>Application Kit</span>
            </div>
          </div>
        )}

        {/* ================================================================ */}
        {/* STAGE 1: IMPORT YOUR DATA                                        */}
        {/* ================================================================ */}
        {stage === "import" && (
          <div className="text-center">
            <h1 className="font-display text-3xl font-bold tracking-[-0.03em] text-[#f4f2ec] sm:text-4xl">
              Import Your Data
            </h1>
            <p className="mt-2 text-sm text-zinc-400">
              Upload your latest resume once to autofill your profile, skills, and project history.
            </p>

            {/* Mode Switcher */}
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
                  className={`group flex min-h-[250px] cursor-pointer flex-col items-center justify-center rounded-2xl border-2 border-dashed p-8 transition ${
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

                {/* Optional GitHub Enrichment Input */}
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
              We are parsing your resume into a verified Master Profile so every future application stays accurate and
              fits cleanly on 1 page.
            </p>

            {/* Smooth Progress Bar */}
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

            {/* Honest Grounding Promise Card */}
            <div className="mx-auto mt-10 max-w-md rounded-2xl border border-white/10 bg-[#17191d]/90 p-6">
              <div className="inline-flex h-10 w-10 items-center justify-center rounded-xl bg-emerald-500/15 text-emerald-300 ring-1 ring-emerald-400/30">
                <ShieldCheck className="h-5 w-5" />
              </div>
              <p className="mt-4 text-sm leading-relaxed text-zinc-200">
                Every tailored bullet, skill, and metric traces directly back to your parsed CV. Missing requirements
                are flagged in an honest gap list instead of invented on your resume.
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
        {/* STAGE 2: WHAT ROLE ARE YOU APPLYING FOR? (AUTOFILLED KIT SETUP)  */}
        {/* ================================================================ */}
        {stage === "kit" && (
          <div>
            <div className="text-center">
              <h2 className="font-display text-3xl font-bold tracking-[-0.03em] text-[#f4f2ec] sm:text-4xl">
                What role are you applying for?
              </h2>
              <p className="mt-2 text-sm text-zinc-400">
                Review your autofilled profile, enter your target role, and paste a job description to build your first
                Application Kit.
              </p>
            </div>

            <div className="mt-6 rounded-2xl border border-emerald-400/20 bg-gradient-to-b from-[#17211d] via-[#15181b] to-[#131518] p-5 shadow-2xl sm:p-6">
              {/* Autofilled Resume Preview Card */}
              <div className="flex items-center justify-between text-xs font-semibold text-[#f4f2ec]">
                <span>Your Autofilled Resume</span>
                <button
                  type="button"
                  onClick={() => setStage("import")}
                  className="font-mono-code text-[10px] font-medium text-emerald-300 hover:underline"
                >
                  Re-upload CV
                </button>
              </div>

              <div className="relative mt-2.5 rounded-xl border border-white/12 bg-[#111316]/90 p-4">
                <span className="absolute right-3 top-3 inline-flex h-5 w-5 items-center justify-center rounded-full bg-emerald-500/20 text-emerald-300">
                  <CheckCircle2 className="h-4 w-4" />
                </span>
                <div className="flex flex-wrap items-start justify-between gap-2 pr-7">
                  <div>
                    <div className="text-sm font-bold text-[#f4f2ec]">{displayName}</div>
                    <div className="text-xs text-zinc-400">{displayHeadline}</div>
                  </div>
                  {displayContact && <div className="font-mono-code text-[11px] text-zinc-400">{displayContact}</div>}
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

              {/* Target Role & Optional Company */}
              <div className="mt-5 grid gap-3 sm:grid-cols-2">
                <div>
                  <label className="text-xs font-semibold text-[#f4f2ec]">Job Title</label>
                  <input
                    value={targetRole}
                    onChange={(e) => setTargetRole(e.target.value)}
                    placeholder="e.g. Backend Software Engineer"
                    className="mt-1.5 w-full rounded-xl border border-white/12 bg-[#111316] px-3.5 py-2.5 text-sm text-[#f4f2ec] placeholder:text-zinc-500 focus:border-emerald-400/60 focus:outline-none"
                  />
                </div>
                <div>
                  <label className="text-xs font-semibold text-[#f4f2ec]">Company (Optional)</label>
                  <input
                    value={targetCompany}
                    onChange={(e) => setTargetCompany(e.target.value)}
                    placeholder="e.g. Stripe, Databricks"
                    className="mt-1.5 w-full rounded-xl border border-white/12 bg-[#111316] px-3.5 py-2.5 text-sm text-[#f4f2ec] placeholder:text-zinc-500 focus:border-emerald-400/60 focus:outline-none"
                  />
                </div>
              </div>

              {/* Job Description */}
              <div className="mt-4">
                <label className="text-xs font-semibold text-[#f4f2ec]">Job Description for Application Kit</label>
                <textarea
                  rows={4}
                  value={jobDescription}
                  onChange={(e) => setJobDescription(e.target.value)}
                  placeholder="Paste the job description here (or click one of the example roles below)..."
                  className="mt-1.5 w-full rounded-xl border border-white/12 bg-[#111316] p-3.5 text-xs leading-relaxed text-[#f4f2ec] placeholder:text-zinc-500 focus:border-emerald-400/60 focus:outline-none"
                />
              </div>

              {/* Quick Example Jobs */}
              <div className="mt-3">
                <div className="text-[11px] font-medium text-zinc-400">Or click an example role to autofill:</div>
                <div className="mt-2 flex flex-wrap gap-1.5">
                  {EXAMPLE_JOBS.map((preset) => (
                    <button
                      key={preset.label}
                      type="button"
                      onClick={() => applyPreset(preset)}
                      className="rounded-full border border-white/10 bg-white/[0.05] px-3 py-1 text-[11px] font-medium text-zinc-200 transition hover:border-emerald-400/40 hover:bg-emerald-500/15 hover:text-white"
                    >
                      {preset.label}
                    </button>
                  ))}
                </div>
              </div>

              {/* Cover Letter Tone Slider + Template Quick Select */}
              <div className="mt-5 border-t border-white/8 pt-4">
                <div className="flex items-center justify-between text-[11px]">
                  <span className="font-semibold text-zinc-200">Cover Letter Tone</span>
                  <span className="font-mono-code text-emerald-300">{TONE_STOPS[toneIndex].label}</span>
                </div>
                <input
                  type="range"
                  min={0}
                  max={TONE_STOPS.length - 1}
                  step={1}
                  value={toneIndex}
                  onChange={(e) => setToneIndex(Number(e.target.value))}
                  aria-label="Cover letter tone"
                  className="mt-2.5 h-1.5 w-full cursor-pointer appearance-none rounded-lg bg-white/15 accent-emerald-400"
                />
                <div className="mt-1.5 flex justify-between text-[10px] font-medium text-zinc-400">
                  {TONE_STOPS.map((s, idx) => (
                    <button
                      key={s.label}
                      type="button"
                      onClick={() => setToneIndex(idx)}
                      className={idx === toneIndex ? "text-emerald-300" : "hover:text-zinc-200"}
                    >
                      {s.label}
                    </button>
                  ))}
                </div>

                <div className="mt-4 flex flex-wrap items-center justify-between gap-2">
                  <span className="text-[11px] font-semibold text-zinc-300">1-Page Template</span>
                  <div className="flex flex-wrap gap-1">
                    {(
                      [
                        ["latex_swe", "LaTeX SWE"],
                        ["harvard", "Harvard"],
                        ["modern", "Modern"],
                        ["classic", "Classic"],
                      ] as const
                    ).map(([id, label]) => (
                      <button
                        key={id}
                        type="button"
                        onClick={() => setTemplateName(id)}
                        className={`rounded-md px-2.5 py-1 text-[10px] font-semibold transition ${
                          templateName === id
                            ? "bg-emerald-500/20 text-emerald-300 ring-1 ring-emerald-400/40"
                            : "bg-white/5 text-zinc-400 hover:text-zinc-200"
                        }`}
                      >
                        {label}
                      </button>
                    ))}
                  </div>
                </div>
              </div>

              {error && (
                <div className="mt-4 rounded-xl border border-rose-500/30 bg-rose-950/50 px-3.5 py-2 text-xs text-rose-200">
                  {error}
                </div>
              )}
            </div>

            {/* Bottom Actions */}
            <div className="mt-5 flex flex-col items-center gap-2.5 sm:flex-row sm:justify-center">
              <button
                type="button"
                onClick={generateApplicationKit}
                className="inline-flex w-full items-center justify-center gap-2 rounded-xl bg-[#f4f2ec] px-8 py-3 text-sm font-semibold text-[#111214] shadow-lg transition hover:bg-white sm:w-auto"
              >
                <Sparkles className="h-4 w-4" />
                Generate Application Kit
              </button>
              <button
                type="button"
                disabled={savingProfileOnly}
                onClick={saveProfileAndFinish}
                className="inline-flex w-full items-center justify-center rounded-xl border border-white/12 bg-white/[0.04] px-5 py-3 text-xs font-medium text-zinc-300 transition hover:bg-white/10 hover:text-white disabled:opacity-50 sm:w-auto"
              >
                {savingProfileOnly ? "Saving..." : "Save Profile Only & Go to Dashboard"}
              </button>
            </div>
          </div>
        )}

        {/* ================================================================ */}
        {/* STAGE 3: GENERATING YOUR APPLICATION KIT (4 LIVE STEPS)          */}
        {/* ================================================================ */}
        {stage === "generating" && (
          <div className="text-center">
            <div className="inline-flex items-center gap-1.5 rounded-full border border-emerald-400/30 bg-emerald-500/15 px-3.5 py-1 text-xs font-semibold text-emerald-300">
              <Sparkles className="h-3.5 w-3.5" />
              SmartResume is crafting your kit
            </div>
            <h2 className="mt-4 font-display text-3xl font-bold tracking-[-0.03em] text-[#f4f2ec] sm:text-4xl">
              Generating your application kit
            </h2>
            <p className="mt-2 text-sm text-zinc-400">This usually takes about 15 to 25 seconds</p>

            <div className="mt-7 rounded-2xl border border-emerald-400/20 bg-gradient-to-b from-[#17211d] to-[#131518] p-7 shadow-2xl">
              <div className="mx-auto inline-flex h-12 w-12 items-center justify-center rounded-full bg-emerald-500/15 text-emerald-300">
                <Loader2 className="h-6 w-6 animate-spin" />
              </div>

              <div className="mt-4 text-sm font-semibold text-[#f4f2ec]">
                {genStep === 1 && "Saving your target role & preferences"}
                {genStep === 2 && "Tailoring your grounded 1-page resume"}
                {genStep === 3 && "Drafting your formal cover letter"}
                {genStep === 4 && "Finding matching live jobs"}
              </div>

              <div className="mt-5 h-2 overflow-hidden rounded-full bg-white/10">
                <div
                  className="h-full rounded-full bg-gradient-to-r from-indigo-500 via-emerald-400 to-teal-300 transition-all duration-500"
                  style={{ width: `${Math.max(18, genProgressPct)}%` }}
                />
              </div>
              <div className="mt-2 text-left font-mono-code text-[11px] text-zinc-400">
                Step {Math.min(4, genStep)} of 4
              </div>

              <div className="mt-5 grid gap-2.5 text-left text-xs sm:grid-cols-2">
                {[
                  { id: 1, label: "Autofilling profile & preferences" },
                  { id: 2, label: "Generating 1-page tailored resume" },
                  { id: 3, label: "Generating formal cover letter" },
                  { id: 4, label: "Finding matching live jobs" },
                ].map((item) => {
                  const done = doneSteps.includes(item.id);
                  const current = genStep === item.id && !done;
                  return (
                    <div
                      key={item.id}
                      className={`flex items-center gap-2 ${
                        done ? "text-emerald-300" : current ? "font-semibold text-[#f4f2ec]" : "text-zinc-500"
                      }`}
                    >
                      {done ? (
                        <CheckCircle2 className="h-4 w-4 shrink-0 text-emerald-400" />
                      ) : current ? (
                        <Loader2 className="h-4 w-4 shrink-0 animate-spin text-emerald-300" />
                      ) : (
                        <span className="inline-block h-4 w-4 shrink-0 rounded-full border border-white/20" />
                      )}
                      <span>{item.label}</span>
                    </div>
                  );
                })}
              </div>

              <div className="mt-6 flex items-center justify-center gap-1.5 border-t border-white/8 pt-4 text-[11px] text-zinc-400">
                <ShieldCheck className="h-3.5 w-3.5 text-emerald-400" />
                <span>Your data is processed securely and grounded in your real CV.</span>
              </div>
            </div>
          </div>
        )}
      </div>
    </div>
  );
}
