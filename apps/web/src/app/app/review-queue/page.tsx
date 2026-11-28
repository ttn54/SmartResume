"use client";

import Link from "next/link";
import { useEffect, useState } from "react";
import {
  AlertTriangle,
  CheckCircle2,
  ChevronDown,
  ChevronUp,
  Download,
  ExternalLink,
  FileDiff,
  ShieldCheck,
  SkipForward,
  Sparkles,
  TrendingUp,
} from "lucide-react";
import { apiFetch, apiFetchBlob } from "@/lib/api";

interface DiffItem {
  section: string;
  citation_label: string;
  original_text: string;
  tailored_text: string;
  added_keywords?: string[];
  verified: boolean;
  change_type?: "rewritten" | "keywords_bolded" | "unchanged";
}

interface ReviewItem {
  match_id: string;
  job_id: string;
  kit_id: string | null;
  company: string;
  role: string;
  location: string;
  ats_provider: string;
  apply_url: string;
  status: string;
  overall_score: number;
  hard_filter_passed: boolean;
  ats_score_before: number;
  ats_score_after: number;
  ats_delta: number;
  matched_skills: string[];
  missing_skills: string[];
  passed_checks: string[];
  failed_reasons: string[];
  tailored_summary: string;
  projects_ordered: Array<{ name: string; tech_stack: string[] }>;
  why_better: string[];
  has_cover_letter: boolean;
  diff: DiffItem[];
  prefilled_answers: Record<string, { answer: string; source: string; confidence: number }>;
}

/** Render **bold** markers as real highlighted bold spans instead of literal asterisks. */
function RenderHighlightedText({ text }: { text: string }) {
  const parts = text.split(/(\*\*.*?\*\*)/g);
  return (
    <>
      {parts.map((part, i) =>
        part.startsWith("**") && part.endsWith("**") ? (
          <strong
            key={i}
            className="rounded bg-indigo-100/80 px-1 py-0.5 font-semibold text-indigo-800 dark:bg-indigo-950 dark:text-indigo-300"
          >
            {part.slice(2, -2)}
          </strong>
        ) : (
          <span key={i}>{part}</span>
        )
      )}
    </>
  );
}

export default function ReviewQueuePage() {
  const [items, setItems] = useState<ReviewItem[]>([]);
  const [answersMap, setAnswersMap] = useState<Record<string, Record<string, string>>>({});
  const [expandedDiff, setExpandedDiff] = useState<Record<string, boolean>>({});
  const [onlyRewritten, setOnlyRewritten] = useState<Record<string, boolean>>({});
  const [feedback, setFeedback] = useState("");
  const [busyId, setBusyId] = useState<string | null>(null);

  const load = async () => {
    const data = await apiFetch<ReviewItem[]>("/api/v1/review-queue");
    setItems(data);
    const initial: Record<string, Record<string, string>> = {};
    for (const item of data) {
      initial[item.match_id] = {};
      for (const [q, val] of Object.entries(item.prefilled_answers || {})) {
        initial[item.match_id][q] = val.answer || "";
      }
    }
    setAnswersMap(initial);
  };

  useEffect(() => {
    load().catch(() => undefined);
  }, []);

  const approve = async (matchId: string) => {
    setBusyId(matchId);
    setFeedback("");
    try {
      const res = await apiFetch<{ message: string; credit_balance: number }>(
        `/api/v1/review-queue/${matchId}/approve`,
        {
          method: "POST",
          body: JSON.stringify({
            custom_answers: answersMap[matchId] || {},
            simulate_failure: false,
          }),
        }
      );
      setFeedback(`${res.message} (Credits remaining: ${res.credit_balance})`);
      await load();
    } catch (e) {
      setFeedback(e instanceof Error ? e.message : "Approval failed");
    } finally {
      setBusyId(null);
    }
  };

  const markApplied = async (matchId: string, company: string) => {
    setBusyId(matchId);
    setFeedback("");
    try {
      await apiFetch(`/api/v1/review-queue/${matchId}/mark-applied`, {
        method: "POST",
        body: JSON.stringify({ notes: "" }),
      });
      setFeedback(`Marked ${company} as Applied via Guided Apply — moved to your Applications Kanban board!`);
      await load();
    } catch (e) {
      setFeedback(e instanceof Error ? e.message : "Update failed");
    } finally {
      setBusyId(null);
    }
  };

  const downloadPacketZip = async (kitId: string, company: string) => {
    const blob = await apiFetchBlob(`/api/v1/kits/${kitId}/packet.zip`);
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = `application_packet_${company.toLowerCase().replace(/[^a-z0-9]+/g, "_")}.zip`;
    a.click();
    URL.revokeObjectURL(url);
  };

  const skip = async (matchId: string) => {
    await apiFetch(`/api/v1/review-queue/${matchId}/skip`, { method: "POST" });
    await load();
  };

  const downloadFile = async (path: string, filename: string) => {
    const blob = await apiFetchBlob(path);
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = filename;
    a.click();
    URL.revokeObjectURL(url);
  };

  return (
    <div className="mx-auto max-w-6xl space-y-6">
      <div>
        <h1 className="text-2xl font-bold">Application Review &amp; Readiness Queue</h1>
        <p className="text-sm text-slate-500">
          See exactly what you match, what you&apos;re missing, and why your tailored resume is stronger before you apply.
        </p>
      </div>

      {feedback && (
        <div className="rounded-xl border border-indigo-200 bg-indigo-50 px-4 py-3 text-sm font-medium text-indigo-800 dark:border-indigo-900 dark:bg-indigo-950/40 dark:text-indigo-200">
          {feedback}
        </div>
      )}

      {items.length === 0 && (
        <div className="rounded-2xl border border-dashed border-slate-300 p-10 text-center text-sm text-slate-500 dark:border-slate-700">
          Queue is empty — go to{" "}
          <Link href="/app/jobs" className="font-semibold text-indigo-600 underline">
            Job Search
          </Link>{" "}
          and click <strong>Review Queue</strong> on any role you want to audit before applying.
        </div>
      )}

      {items.map((item) => {
        const isManualPortal =
          item.status === "NEEDS_USER_ACTION" ||
          item.ats_provider === "workday" ||
          item.ats_provider === "linkedin_easy";
        const showDiff = Boolean(expandedDiff[item.match_id]);
        const filterRewritten = Boolean(onlyRewritten[item.match_id]);
        const rewrittenCount = item.diff.filter((d) => d.change_type === "rewritten").length;
        const visibleDiffs = filterRewritten
          ? item.diff.filter((d) => d.change_type === "rewritten")
          : item.diff;
        const slug = `${item.company}_${item.role}`.toLowerCase().replace(/[^a-z0-9]+/g, "_").slice(0, 36);

        return (
          <div
            key={item.match_id}
            className="space-y-5 rounded-3xl border border-slate-200 bg-white p-6 shadow-sm dark:border-slate-800 dark:bg-slate-900"
          >
            {/* Header & Context-Aware Action Bar */}
            <div className="flex flex-wrap items-start justify-between gap-4 border-b border-slate-100 pb-4 dark:border-slate-800">
              <div>
                <div className="flex flex-wrap items-center gap-2">
                  <h2 className="text-lg font-bold">
                    {item.role} — {item.company}
                  </h2>
                  {item.ats_score_after > 0 && (
                    <span className="inline-flex items-center gap-1 rounded-full bg-emerald-100 px-2.5 py-0.5 text-xs font-bold text-emerald-800 dark:bg-emerald-950 dark:text-emerald-300">
                      <TrendingUp className="h-3.5 w-3.5" />
                      ATS {item.ats_score_before} → {item.ats_score_after}
                      {item.ats_delta > 0 ? ` (+${item.ats_delta})` : ""}
                    </span>
                  )}
                  <span className="rounded-full bg-slate-100 px-2.5 py-0.5 text-[11px] font-semibold uppercase text-slate-600 dark:bg-slate-800 dark:text-slate-300">
                    {item.ats_provider}
                  </span>
                </div>
                <p className="mt-1 text-xs text-slate-500">
                  {item.location} · Overall Fit: <strong>{item.overall_score}/100</strong>
                  {isManualPortal && (
                    <span className="ml-2 text-amber-600 dark:text-amber-400">
                      · {item.ats_provider.toUpperCase()} requires login — apply directly with your tailored PDF below (0 credits spent)
                    </span>
                  )}
                </p>
              </div>

              <div className="flex flex-wrap items-center gap-2">
                {item.kit_id && (
                  <button
                    type="button"
                    onClick={() =>
                      downloadFile(`/api/v1/kits/${item.kit_id}/download?format=pdf`, `smartresume_${slug}.pdf`)
                    }
                    className="inline-flex items-center gap-1.5 rounded-full border border-indigo-300 bg-indigo-50 px-3.5 py-2 text-xs font-semibold text-indigo-700 hover:bg-indigo-100 dark:border-indigo-800 dark:bg-indigo-950/60 dark:text-indigo-300"
                  >
                    <Download className="h-3.5 w-3.5" /> Resume PDF
                  </button>
                )}
                {item.kit_id && item.has_cover_letter && (
                  <button
                    type="button"
                    onClick={() =>
                      downloadFile(
                        `/api/v1/kits/${item.kit_id}/cover-letter/download?format=pdf`,
                        `cover_letter_${slug}.pdf`
                      )
                    }
                    className="inline-flex items-center gap-1.5 rounded-full border border-slate-300 px-3.5 py-2 text-xs font-semibold hover:bg-slate-50 dark:border-slate-700 dark:hover:bg-slate-800"
                  >
                    <Download className="h-3.5 w-3.5" /> Cover Letter PDF
                  </button>
                )}
                {item.kit_id && (
                  <button
                    type="button"
                    onClick={() => downloadPacketZip(item.kit_id!, item.company)}
                    className="inline-flex items-center gap-1.5 rounded-full bg-slate-900 px-3.5 py-2 text-xs font-semibold text-white hover:bg-slate-800 dark:bg-emerald-600"
                  >
                    <Download className="h-3.5 w-3.5" /> Packet .zip
                  </button>
                )}
                {item.apply_url && (
                  <a
                    href={item.apply_url}
                    target="_blank"
                    rel="noreferrer"
                    className="inline-flex items-center gap-1 rounded-full border border-slate-300 px-3.5 py-2 text-xs font-semibold hover:bg-slate-50 dark:border-slate-700 dark:hover:bg-slate-800"
                  >
                    Open Portal <ExternalLink className="h-3.5 w-3.5" />
                  </a>
                )}
                <button
                  onClick={() => markApplied(item.match_id, item.company)}
                  disabled={busyId === item.match_id}
                  className="btn-brand inline-flex items-center gap-1.5 rounded-full px-4 py-2 text-xs font-semibold text-white"
                >
                  <CheckCircle2 className="h-4 w-4" /> Mark as Applied
                </button>
                {!isManualPortal && (
                  <button
                    onClick={() => approve(item.match_id)}
                    disabled={busyId === item.match_id}
                    className="inline-flex items-center gap-1 rounded-full border border-indigo-300 px-3 py-2 text-xs font-semibold text-indigo-700 hover:bg-indigo-50 dark:border-indigo-800 dark:text-indigo-300"
                  >
                    Guided Handoff
                  </button>
                )}
                <button
                  onClick={() => skip(item.match_id)}
                  className="inline-flex items-center gap-1 rounded-full border border-slate-300 px-3 py-2 text-xs font-medium text-slate-500 hover:text-rose-600 dark:border-slate-700"
                >
                  <SkipForward className="h-3.5 w-3.5" /> Skip
                </button>
              </div>
            </div>

            {/* 3-Column Coaching Scorecard: Strengths | Gaps | Why Tailored Is Better */}
            <div className="grid gap-4 lg:grid-cols-3">
              {/* Column 1: What You Did Well */}
              <div className="rounded-2xl border border-emerald-200/80 bg-emerald-50/40 p-4 dark:border-emerald-900/60 dark:bg-emerald-950/20">
                <div className="flex items-center gap-1.5 text-xs font-bold uppercase tracking-wide text-emerald-700 dark:text-emerald-400">
                  <CheckCircle2 className="h-4 w-4" /> What You Did Well
                </div>
                {item.matched_skills.length > 0 ? (
                  <div className="mt-2.5 flex flex-wrap gap-1.5">
                    {item.matched_skills.map((sk) => (
                      <span
                        key={sk}
                        className="rounded-full bg-emerald-100 px-2.5 py-0.5 text-[11px] font-semibold text-emerald-800 dark:bg-emerald-900/60 dark:text-emerald-200"
                      >
                        ✓ {sk}
                      </span>
                    ))}
                  </div>
                ) : (
                  <p className="mt-2 text-xs text-slate-500">Strong foundational CS/project match.</p>
                )}
                {item.passed_checks.length > 0 && (
                  <ul className="mt-3 space-y-1 text-[11px] text-emerald-800/90 dark:text-emerald-300/90">
                    {item.passed_checks.slice(0, 3).map((c) => (
                      <li key={c}>• {c}</li>
                    ))}
                  </ul>
                )}
              </div>

              {/* Column 2: What You're Missing (Honest Gaps) */}
              <div className="rounded-2xl border border-amber-200/80 bg-amber-50/40 p-4 dark:border-amber-900/60 dark:bg-amber-950/20">
                <div className="flex items-center gap-1.5 text-xs font-bold uppercase tracking-wide text-amber-700 dark:text-amber-400">
                  <AlertTriangle className="h-4 w-4" /> What You&apos;re Missing
                </div>
                {item.missing_skills.length > 0 ? (
                  <>
                    <div className="mt-2.5 flex flex-wrap gap-1.5">
                      {item.missing_skills.map((sk) => (
                        <span
                          key={sk}
                          className="rounded-full bg-rose-100 px-2.5 py-0.5 text-[11px] font-semibold text-rose-800 dark:bg-rose-950 dark:text-rose-300"
                        >
                          ✗ {sk}
                        </span>
                      ))}
                    </div>
                    <p className="mt-2.5 text-[11px] text-slate-600 dark:text-slate-400">
                      Kept off your resume to stay 100% honest — prep a quick transferable example if asked in an interview.
                    </p>
                  </>
                ) : (
                  <p className="mt-2.5 text-xs font-medium text-emerald-700 dark:text-emerald-400">
                    No major skill gaps detected against this job description!
                  </p>
                )}
                {item.failed_reasons.length > 0 && (
                  <ul className="mt-2.5 space-y-1 text-[11px] font-medium text-rose-600 dark:text-rose-400">
                    {item.failed_reasons.map((r) => (
                      <li key={r}>⚠ {r}</li>
                    ))}
                  </ul>
                )}
              </div>

              {/* Column 3: Why This Tailored Resume Is Better */}
              <div className="rounded-2xl border border-indigo-200/80 bg-indigo-50/40 p-4 dark:border-indigo-900/60 dark:bg-indigo-950/20">
                <div className="flex items-center gap-1.5 text-xs font-bold uppercase tracking-wide text-indigo-700 dark:text-indigo-400">
                  <Sparkles className="h-4 w-4" /> Why Tailored Version Is Better
                </div>
                <ul className="mt-2.5 space-y-1.5 text-xs text-slate-700 dark:text-slate-300">
                  {item.why_better.map((reason, idx) => (
                    <li key={idx} className="flex items-start gap-1.5">
                      <span className="mt-0.5 text-indigo-600 dark:text-indigo-400">→</span>
                      <span>{reason}</span>
                    </li>
                  ))}
                </ul>
                {item.projects_ordered.length > 0 && (
                  <div className="mt-3 border-t border-indigo-200/60 pt-2 text-[11px] text-slate-500 dark:border-indigo-900">
                    <strong>Project order:</strong>{" "}
                    {item.projects_ordered.map((p, i) => `#${i + 1} ${p.name}`).join(" · ")}
                  </div>
                )}
              </div>
            </div>

            {/* Collapsible Clean Bullet-by-Bullet Verification (Real Bold, No Raw **) */}
            <div className="rounded-2xl border border-slate-200 bg-slate-50/70 p-4 dark:border-slate-800 dark:bg-slate-950/40">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <button
                  type="button"
                  onClick={() =>
                    setExpandedDiff((prev) => ({ ...prev, [item.match_id]: !prev[item.match_id] }))
                  }
                  className="inline-flex items-center gap-1.5 text-xs font-bold uppercase tracking-wide text-slate-700 hover:text-indigo-600 dark:text-slate-200"
                >
                  <FileDiff className="h-4 w-4 text-indigo-600" />
                  Bullet-by-Bullet Verification ({item.diff.length} citations · {rewrittenCount} rewritten)
                  {showDiff ? <ChevronUp className="h-4 w-4" /> : <ChevronDown className="h-4 w-4" />}
                </button>

                {showDiff && rewrittenCount > 0 && (
                  <button
                    type="button"
                    onClick={() =>
                      setOnlyRewritten((prev) => ({ ...prev, [item.match_id]: !prev[item.match_id] }))
                    }
                    className={`rounded-full px-3 py-1 text-[11px] font-semibold ${
                      filterRewritten
                        ? "bg-indigo-600 text-white"
                        : "border border-slate-300 text-slate-600 dark:border-slate-700 dark:text-slate-300"
                    }`}
                  >
                    {filterRewritten ? "Showing Rewritten Only" : "Filter: Rewritten Only"}
                  </button>
                )}
              </div>

              {showDiff && (
                <div className="mt-3 space-y-2.5">
                  {visibleDiffs.map((d, idx) => (
                    <div
                      key={idx}
                      className="rounded-xl border border-slate-200 bg-white p-3.5 text-xs dark:border-slate-800 dark:bg-slate-900"
                    >
                      <div className="mb-2 flex flex-wrap items-center justify-between gap-2">
                        <span className="inline-flex items-center gap-1 font-semibold text-slate-600 dark:text-slate-300">
                          <ShieldCheck className="h-3.5 w-3.5 text-emerald-500" />
                          {d.citation_label}
                        </span>
                        <span
                          className={`rounded-full px-2 py-0.5 text-[10px] font-semibold ${
                            d.change_type === "rewritten"
                              ? "bg-indigo-100 text-indigo-700 dark:bg-indigo-950 dark:text-indigo-300"
                              : "bg-emerald-100 text-emerald-700 dark:bg-emerald-950 dark:text-emerald-300"
                          }`}
                        >
                          {d.change_type === "rewritten"
                            ? "Rewritten for Impact"
                            : d.change_type === "keywords_bolded"
                            ? "JD Keywords Highlighted"
                            : "Verified Original"}
                        </span>
                      </div>

                      {d.change_type === "rewritten" ? (
                        <div className="grid gap-3 md:grid-cols-2">
                          <div>
                            <div className="mb-1 text-[10px] font-bold uppercase text-slate-400">Original</div>
                            <p className="text-slate-500 line-through">{d.original_text}</p>
                          </div>
                          <div className="border-l border-indigo-200 pl-3 dark:border-indigo-900">
                            <div className="mb-1 text-[10px] font-bold uppercase text-indigo-600">Tailored</div>
                            <p className="leading-relaxed text-slate-800 dark:text-slate-100">
                              <RenderHighlightedText text={d.tailored_text} />
                            </p>
                          </div>
                        </div>
                      ) : (
                        <p className="leading-relaxed text-slate-800 dark:text-slate-100">
                          <RenderHighlightedText text={d.tailored_text} />
                        </p>
                      )}
                    </div>
                  ))}
                </div>
              )}
            </div>

            {/* Pre-Filled ATS Questions */}
            {Object.keys(item.prefilled_answers || {}).length > 0 && (
              <div className="space-y-2.5">
                <div className="text-xs font-bold uppercase tracking-wide text-slate-500">
                  ATS Screening Questions (Auto-Saved to Answer Library)
                </div>
                {Object.entries(item.prefilled_answers).map(([q, info]) => (
                  <div key={q} className="space-y-1">
                    <label className="text-xs font-medium">
                      {q}{" "}
                      <span className="text-emerald-600">
                        ({info.source.startsWith("answer_library") ? `Matched ${Math.round(info.confidence * 100)}%` : "Needs input"})
                      </span>
                    </label>
                    <input
                      value={answersMap[item.match_id]?.[q] || ""}
                      onChange={(e) =>
                        setAnswersMap((prev) => ({
                          ...prev,
                          [item.match_id]: { ...(prev[item.match_id] || {}), [q]: e.target.value },
                        }))
                      }
                      placeholder="Type answer — automatically saved for future applications"
                      className="w-full rounded-xl border border-slate-300 bg-transparent px-3 py-1.5 text-xs dark:border-slate-700"
                    />
                  </div>
                ))}
              </div>
            )}
          </div>
        );
      })}
    </div>
  );
}
