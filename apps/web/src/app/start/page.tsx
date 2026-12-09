"use client";

import Link from "next/link";
import { useRef, useState } from "react";
import { ArrowRight, CheckCircle2, Eye, FileUp, GitCompare, Loader2, Sparkles, XCircle } from "lucide-react";
import { PublicNavbar } from "@/components/Navbar";
import { RESUME_TEMPLATES, ScaledLetterPreview, TemplateId } from "@/components/ResumePreviewPane";
import { apiFetch } from "@/lib/api";

interface PreviewResponse {
  extracted_resume_text: string;
  verified_skills_found: string[];
  matched_skills: string[];
  missing_skills: string[];
  ats_score_before: number;
  ats_score_after: number;
  html_preview: string;
  tailored_diff_preview: Array<{
    section: string;
    citation_label: string;
    original_text: string;
    tailored_text: string;
    added_keywords?: string[];
  }>;
}

const PRESETS = [
  {
    id: "swe",
    label: "Software Engineer",
    role: "Backend Software Engineer",
    company: "Northstar Cloud",
    jd: "Seeking a Backend Software Engineer skilled in Python, FastAPI, PostgreSQL, Redis, Docker, and distributed APIs. Experience with automated testing and CI/CD is a strong plus.",
    cv: `Alex Rivera
alex.rivera@example.com | (555) 234-5678 | Toronto, ON | github.com/alexrivera
TECHNICAL SKILLS
Python, TypeScript, FastAPI, React, PostgreSQL, Redis, Docker, GitHub Actions
EXPERIENCE
Software Engineer - CloudFlow Inc. | May 2024 - Present
- Built async Python and FastAPI microservices backed by PostgreSQL, reducing p95 API latency by 42%.
- Automated integration testing and Docker deployments across 4 staging environments.`,
  },
  {
    id: "retail",
    label: "Retail & Operations",
    role: "Specialist – Off Field Operations",
    company: "Sporting Goods Co.",
    jd: "Drive inventory accuracy, order fulfillment, replenishment, floor set execution, merchandising presentation, POS operations, and an outstanding customer experience.",
    cv: `Jordan Lee
jordan.lee@example.com | (555) 890-1234 | Burnaby, BC
SKILLS
Inventory Management, Order Fulfillment, Replenishment, Merchandising, POS Systems, Customer Service, Team Onboarding
EXPERIENCE
Sales & Operations Associate - WestCoast Athletics | Jan 2024 - Present
- Assisted 65+ customers daily with product recommendations while maintaining 99% inventory accuracy across 3 departments.
- Led overnight replenishment and seasonal floor set execution ahead of peak weekend promotions.`,
  },
  {
    id: "healthcare",
    label: "Healthcare / Nursing",
    role: "Registered Nurse – Outpatient Clinic",
    company: "Pacific Health Center",
    jd: "Provide compassionate patient care, EHR clinical documentation, triage assessment, medication administration, and interdisciplinary care coordination.",
    cv: `Samira Patel
samira.patel@example.com | (555) 321-7788 | Seattle, WA
SKILLS
Patient Care, Clinical Documentation, EHR Charting, Triage, Medication Administration, Care Coordination, HIPAA Compliance
EXPERIENCE
Clinical Nurse - Metro Community Clinic | Mar 2023 - Present
- Managed daily triage and EHR charting for 28+ outpatient visits per shift with 100% documentation accuracy.
- Coordinated follow-up care plans across physicians, pharmacists, and patients to reduce readmissions.`,
  },
  {
    id: "marketing",
    label: "Sales & Marketing",
    role: "Growth Marketing Specialist",
    company: "BrightPath Digital",
    jd: "Own paid & organic acquisition campaigns, CRM lifecycle funnels, conversion analytics, A/B testing, and stakeholder reporting to drive pipeline growth.",
    cv: `Maya Lin
maya.lin@example.com | (555) 654-0987 | Austin, TX
SKILLS
Campaign Strategy, CRM Management, SEO, Google Analytics, Paid Search, Copywriting, A/B Testing
EXPERIENCE
Marketing Coordinator - Horizon Brands | Jun 2023 - Present
- Managed multi-channel paid search and email lifecycle campaigns, lifting qualified lead conversion by 29%.
- Built weekly attribution dashboards tracking CAC and ROI across 5 regional product launches.`,
  },
];

export default function InstantStartPage() {
  const [activePreset, setActivePreset] = useState(PRESETS[0].id);
  const [resumeText, setResumeText] = useState(PRESETS[0].cv);
  const [targetRole, setTargetRole] = useState(PRESETS[0].role);
  const [company, setCompany] = useState(PRESETS[0].company);
  const [jobDescription, setJobDescription] = useState(PRESETS[0].jd);
  const [template, setTemplate] = useState<TemplateId>("latex_swe");
  const [uploadedFile, setUploadedFile] = useState<File | null>(null);
  const [tab, setTab] = useState<"preview" | "diff">("preview");
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");
  const [preview, setPreview] = useState<PreviewResponse | null>(null);
  const previewRef = useRef<HTMLDivElement | null>(null);

  const selectPreset = (preset: (typeof PRESETS)[number]) => {
    setActivePreset(preset.id);
    setUploadedFile(null);
    setResumeText(preset.cv);
    setTargetRole(preset.role);
    setCompany(preset.company);
    setJobDescription(preset.jd);
    setPreview(null);
  };

  const runPreview = async (overrideTemplate?: TemplateId) => {
    const activeTpl = overrideTemplate || template;
    setLoading(true);
    setError("");
    try {
      let data: PreviewResponse;
      if (uploadedFile) {
        const fd = new FormData();
        fd.append("file", uploadedFile);
        fd.append("target_role", targetRole);
        fd.append("company", company);
        fd.append("job_description", jobDescription);
        fd.append("template_name", activeTpl);
        data = await apiFetch<PreviewResponse>("/api/v1/tools/instant-preview-file", {
          method: "POST",
          body: fd,
        });
      } else {
        data = await apiFetch<PreviewResponse>("/api/v1/tools/instant-preview", {
          method: "POST",
          body: JSON.stringify({
            resume_text: resumeText,
            target_role: targetRole,
            company,
            job_description: jobDescription,
            template_name: activeTpl,
          }),
        });
      }
      setPreview(data);
      if (typeof window !== "undefined" && data.extracted_resume_text) {
        window.sessionStorage.setItem("sr_demo_resume_text", data.extracted_resume_text);
      }
      if (!overrideTemplate) {
        setTimeout(() => {
          previewRef.current?.scrollIntoView({ behavior: "smooth", block: "start" });
        }, 60);
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to run live preview");
    } finally {
      setLoading(false);
    }
  };

  const selectTemplate = (nextTpl: TemplateId) => {
    setTemplate(nextTpl);
    if (preview && !loading) {
      void runPreview(nextTpl);
    }
  };

  return (
    <div className="min-h-screen">
      <PublicNavbar />
      <main className="mx-auto max-w-6xl px-4 py-10">
        <div className="text-center">
          <span className="inline-flex items-center gap-1.5 rounded-full bg-indigo-100 px-3 py-1 text-xs font-semibold text-indigo-700 dark:bg-indigo-950 dark:text-indigo-300">
            <Sparkles className="h-3.5 w-3.5" />
            Zero Signup Required · Works for Any Industry
          </span>
          <h1 className="mt-3 text-3xl font-bold sm:text-4xl">60-Second Live Tailored Resume Preview</h1>
          <p className="mx-auto mt-2 max-w-2xl text-sm text-zinc-600 dark:text-zinc-300">
            Upload your real PDF, DOCX, or TXT resume - or test one of our multi-industry samples - to see a live
            1-page tailored resume, side-by-side bullet diffs, and honest ATS keyword analysis before creating an account.
          </p>
        </div>

        {/* Multi-Industry Sample Switcher */}
        <div className="mt-6 flex flex-wrap items-center justify-center gap-2">
          {PRESETS.map((p) => (
            <button
              key={p.id}
              type="button"
              onClick={() => selectPreset(p)}
              className={`rounded-full px-4 py-1.5 text-xs font-semibold transition ${
                activePreset === p.id && !uploadedFile
                  ? "bg-zinc-950 text-white dark:bg-white dark:text-zinc-950"
                  : "border border-zinc-200 bg-white text-zinc-600 hover:bg-zinc-50 dark:border-zinc-700 dark:bg-[#111114] dark:text-zinc-300"
              }`}
            >
              {p.label}
            </button>
          ))}
        </div>

        {/* Input Card */}
        <div className="mt-6 space-y-4 rounded-xl border border-zinc-200 bg-white p-6 shadow-sm dark:border-zinc-800 dark:bg-[#111114]">
          <div className="grid gap-3 md:grid-cols-3">
            <div>
              <label className="text-xs font-semibold uppercase tracking-wide text-zinc-500">Target Role</label>
              <input
                value={targetRole}
                onChange={(e) => setTargetRole(e.target.value)}
                className="mt-1 w-full rounded-xl border border-zinc-300 bg-transparent px-3.5 py-2 text-sm dark:border-zinc-700"
              />
            </div>
            <div>
              <label className="text-xs font-semibold uppercase tracking-wide text-zinc-500">Target Company</label>
              <input
                value={company}
                onChange={(e) => setCompany(e.target.value)}
                className="mt-1 w-full rounded-xl border border-zinc-300 bg-transparent px-3.5 py-2 text-sm dark:border-zinc-700"
              />
            </div>
            <div>
              <label className="text-xs font-semibold uppercase tracking-wide text-zinc-500">
                Upload Your Real CV (PDF/DOCX/TXT)
              </label>
              <label className="mt-1 flex cursor-pointer items-center justify-center gap-2 rounded-xl border border-dashed border-indigo-400 bg-indigo-50/50 px-3 py-2 text-xs font-semibold text-indigo-700 hover:bg-indigo-50 dark:border-indigo-800 dark:bg-indigo-950/30 dark:text-indigo-300">
                <FileUp className="h-4 w-4" />
                <span className="truncate">{uploadedFile ? uploadedFile.name : "Choose PDF, DOCX, or TXT"}</span>
                <input
                  type="file"
                  accept=".pdf,.docx,.txt,.md,.jpg,.jpeg,.png,.webp"
                  className="hidden"
                  onChange={(e) => {
                    const f = e.target.files?.[0] || null;
                    setUploadedFile(f);
                  }}
                />
              </label>
            </div>
          </div>

          <div className="grid gap-4 md:grid-cols-2">
            <div>
              <label className="text-xs font-semibold uppercase tracking-wide text-zinc-500">
                {uploadedFile ? `Using uploaded file: ${uploadedFile.name} (clear to paste text)` : "Resume Text"}
              </label>
              <textarea
                rows={6}
                disabled={Boolean(uploadedFile)}
                value={resumeText}
                onChange={(e) => setResumeText(e.target.value)}
                className="mt-1 w-full rounded-xl border border-zinc-300 bg-transparent p-3 text-xs disabled:opacity-50 dark:border-zinc-700"
              />
            </div>
            <div>
              <label className="text-xs font-semibold uppercase tracking-wide text-zinc-500">
                Target Job Description
              </label>
              <textarea
                rows={6}
                value={jobDescription}
                onChange={(e) => setJobDescription(e.target.value)}
                className="mt-1 w-full rounded-xl border border-zinc-300 bg-transparent p-3 text-xs dark:border-zinc-700"
              />
            </div>
          </div>

          {error && <p className="text-sm font-medium text-rose-600">{error}</p>}

          <div className="flex flex-wrap items-center justify-between gap-3">
            <div className="flex flex-wrap items-center gap-1.5">
              <span className="text-[11px] font-semibold uppercase tracking-wide text-zinc-500">Layout:</span>
              {RESUME_TEMPLATES.map((tpl) => (
                <button
                  key={tpl.id}
                  type="button"
                  onClick={() => selectTemplate(tpl.id)}
                  className={`inline-flex items-center gap-1.5 rounded-md px-2.5 py-1 text-xs font-medium transition ${
                    template === tpl.id
                      ? "bg-zinc-950 text-white dark:bg-white dark:text-zinc-950"
                      : "border border-zinc-200 bg-white text-zinc-600 hover:bg-zinc-50 dark:border-zinc-700 dark:bg-zinc-900 dark:text-zinc-300 dark:hover:bg-zinc-800"
                  }`}
                >
                  <span className={`h-1.5 w-1.5 rounded-full ${tpl.accent}`} />
                  {tpl.name}
                </button>
              ))}
            </div>
            <button
              type="button"
              onClick={() => runPreview()}
              disabled={loading}
              className="btn-brand inline-flex items-center gap-2 rounded-lg px-6 py-2.5 text-sm font-semibold text-white disabled:opacity-60"
            >
              {loading ? <Loader2 className="h-4 w-4 animate-spin" /> : <Sparkles className="h-4 w-4" />}
              {loading ? "Tailoring Live 1-Page Resume..." : "Generate Live Preview →"}
            </button>
          </div>
        </div>

        {/* Live Result: Honest ATS Scorecard + Real 1-Page Preview & Bullet Diffs */}
        {preview && (
          <div ref={previewRef} className="mt-8 scroll-mt-20 space-y-6">
            <div className="grid gap-4 sm:grid-cols-3">
              <div className="rounded-xl border border-zinc-200 bg-white p-5 dark:border-zinc-800 dark:bg-[#111114]">
                <div className="text-xs text-zinc-500">ATS Score (Before → Tailored)</div>
                <div className="mt-1 text-3xl font-extrabold text-emerald-600">
                  {preview.ats_score_before} → {preview.ats_score_after}
                </div>
                <div className="mt-1 text-xs text-zinc-500">
                  {preview.verified_skills_found.length} verified skills extracted
                </div>
              </div>

              <div className="rounded-xl border border-zinc-200 bg-white p-5 dark:border-zinc-800 dark:bg-[#111114]">
                <div className="text-xs font-semibold text-emerald-700 dark:text-emerald-400">
                  Matched JD Skills ({preview.matched_skills.length})
                </div>
                <div className="mt-2 flex flex-wrap gap-1.5">
                  {preview.matched_skills.slice(0, 8).map((s) => (
                    <span
                      key={s}
                      className="inline-flex items-center gap-1 rounded-full bg-emerald-50 px-2 py-0.5 text-[11px] font-medium text-emerald-700 dark:bg-emerald-950/60 dark:text-emerald-300"
                    >
                      <CheckCircle2 className="h-3 w-3" /> {s}
                    </span>
                  ))}
                </div>
                {preview.missing_skills.length > 0 && (
                  <div className="mt-2.5 flex flex-wrap gap-1.5">
                    {preview.missing_skills.slice(0, 4).map((s) => (
                      <span
                        key={s}
                        className="inline-flex items-center gap-1 rounded-full bg-amber-50 px-2 py-0.5 text-[11px] font-medium text-amber-800 dark:bg-amber-950/50 dark:text-amber-300"
                      >
                        <XCircle className="h-3 w-3" /> {s} (kept honest)
                      </span>
                    ))}
                  </div>
                )}
              </div>

              <div className="flex flex-col justify-between rounded-xl border border-indigo-200 bg-indigo-50 p-5 dark:border-indigo-900 dark:bg-indigo-950/40">
                <div>
                  <div className="text-sm font-bold">Like this tailored resume?</div>
                  <p className="mt-1 text-xs text-zinc-600 dark:text-zinc-300">
                    Create a free account to carry your CV straight into Resume Studio, edit inline, and download PDF,
                    DOCX &amp; Cover Letters.
                  </p>
                </div>
                <Link
                  href="/signup"
                  onClick={() => {
                    if (typeof window !== "undefined" && preview.extracted_resume_text) {
                      window.sessionStorage.setItem("sr_demo_resume_text", preview.extracted_resume_text);
                    }
                  }}
                  className="btn-brand mt-3 inline-flex items-center justify-center gap-2 rounded-lg px-5 py-2.5 text-sm font-semibold text-white"
                >
                  Save &amp; Unlock Workspace <ArrowRight className="h-4 w-4" />
                </Link>
              </div>
            </div>

            {/* Live 1-Page HTML Preview vs Side-by-Side Bullet Diffs */}
            <div className="rounded-xl border border-zinc-200 bg-white p-5 dark:border-zinc-800 dark:bg-[#111114]">
              <div className="mb-4 flex flex-wrap items-center justify-between gap-2">
                <div className="flex items-center gap-2">
                  <button
                    type="button"
                    onClick={() => setTab("preview")}
                    className={`inline-flex items-center gap-1.5 rounded-full px-4 py-1.5 text-xs font-semibold ${
                      tab === "preview"
                        ? "bg-zinc-950 text-white dark:bg-white dark:text-zinc-950"
                        : "border border-zinc-200 text-zinc-600 dark:border-zinc-700 dark:text-zinc-300"
                    }`}
                  >
                    <Eye className="h-3.5 w-3.5" /> Live 1-Page Tailored Resume
                  </button>
                  <button
                    type="button"
                    onClick={() => setTab("diff")}
                    className={`inline-flex items-center gap-1.5 rounded-full px-4 py-1.5 text-xs font-semibold ${
                      tab === "diff"
                        ? "bg-zinc-950 text-white dark:bg-white dark:text-zinc-950"
                        : "border border-zinc-200 text-zinc-600 dark:border-zinc-700 dark:text-zinc-300"
                    }`}
                  >
                    <GitCompare className="h-3.5 w-3.5" /> Grounded Bullet Diff ({preview.tailored_diff_preview.length})
                  </button>
                </div>
                <div className="flex flex-wrap items-center gap-1">
                  {RESUME_TEMPLATES.map((tpl) => (
                    <button
                      key={tpl.id}
                      type="button"
                      disabled={loading}
                      onClick={() => selectTemplate(tpl.id)}
                      className={`inline-flex items-center gap-1 rounded-md px-2 py-1 text-[11px] font-medium transition ${
                        template === tpl.id
                          ? "bg-zinc-950 text-white dark:bg-white dark:text-zinc-950"
                          : "border border-zinc-200 bg-white text-zinc-600 hover:bg-zinc-50 dark:border-zinc-700 dark:bg-zinc-900 dark:text-zinc-300"
                      }`}
                    >
                      <span className={`h-1.5 w-1.5 rounded-full ${tpl.accent}`} />
                      {tpl.name}
                    </button>
                  ))}
                </div>
              </div>

              {tab === "preview" ? (
                <ScaledLetterPreview
                  title="Live 1-Page Tailored Resume Preview"
                  htmlDoc={preview.html_preview}
                  compact={false}
                  loading={loading}
                  templateName={RESUME_TEMPLATES.find((t) => t.id === template)?.name || "LaTeX SWE"}
                />
              ) : (
                <div className="space-y-2.5">
                  {preview.tailored_diff_preview.map((d, i) => (
                    <div
                      key={i}
                      className="rounded-xl border border-zinc-200 bg-zinc-50 p-3.5 text-xs dark:border-zinc-800 dark:bg-[#09090b]/70"
                    >
                      <div className="font-semibold text-indigo-600 dark:text-indigo-400">{d.citation_label}</div>
                      {d.original_text && <p className="mt-1 text-zinc-400 line-through">{d.original_text}</p>}
                      <p className="mt-1 font-medium text-zinc-900 dark:text-zinc-100">
                        {d.tailored_text.replace(/\*\*/g, "")}
                      </p>
                    </div>
                  ))}
                </div>
              )}
            </div>
          </div>
        )}
      </main>
    </div>
  );
}
