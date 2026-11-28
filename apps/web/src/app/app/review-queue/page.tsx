"use client";

import { useEffect, useState } from "react";
import { CheckCircle2, FileDiff, ShieldCheck, SkipForward } from "lucide-react";
import { apiFetch } from "@/lib/api";

interface ReviewItem {
  match_id: string;
  job_id: string;
  kit_id: string | null;
  company: string;
  role: string;
  location: string;
  ats_provider: string;
  status: string;
  overall_score: number;
  diff: Array<{
    section: string;
    citation_label: string;
    original_text: string;
    tailored_text: string;
    verified: boolean;
  }>;
  prefilled_answers: Record<string, { answer: string; source: string; confidence: number }>;
}

export default function ReviewQueuePage() {
  const [items, setItems] = useState<ReviewItem[]>([]);
  const [answersMap, setAnswersMap] = useState<Record<string, Record<string, string>>>({});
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

  const approve = async (matchId: string, simulateFailure = false) => {
    setBusyId(matchId);
    setFeedback("");
    try {
      const res = await apiFetch<{ message: string; credit_balance: number; credit_refunded: boolean }>(
        `/api/v1/review-queue/${matchId}/approve`,
        {
          method: "POST",
          body: JSON.stringify({
            custom_answers: answersMap[matchId] || {},
            simulate_failure: simulateFailure,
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

  const skip = async (matchId: string) => {
    await apiFetch(`/api/v1/review-queue/${matchId}/skip`, { method: "POST" });
    await load();
  };

  return (
    <div className="mx-auto max-w-6xl space-y-6">
      <div>
        <h1 className="text-2xl font-bold">Human-in-the-Loop Swarm Review Queue</h1>
        <p className="text-sm text-slate-500">
          Inspect exact verified resume diffs &amp; ATS screening answers before a single application leaves SmartResume.
        </p>
      </div>

      {feedback && (
        <div className="rounded-xl border border-indigo-200 bg-indigo-50 px-4 py-3 text-sm font-medium text-indigo-800 dark:border-indigo-900 dark:bg-indigo-950/40 dark:text-indigo-200">
          {feedback}
        </div>
      )}

      {items.length === 0 && (
        <div className="rounded-2xl border border-dashed border-slate-300 p-10 text-center text-sm text-slate-500 dark:border-slate-700">
          Queue is empty — go to <strong>Job Search</strong> and click <strong>Tailor &amp; Review</strong> on any matched job.
        </div>
      )}

      {items.map((item) => (
        <div
          key={item.match_id}
          className="rounded-3xl border border-slate-200 bg-white p-6 shadow-sm dark:border-slate-800 dark:bg-slate-900"
        >
          <div className="flex flex-wrap items-center justify-between gap-3">
            <div>
              <div className="flex items-center gap-2">
                <h2 className="text-lg font-bold">
                  {item.role} — {item.company}
                </h2>
                <span className="rounded-full bg-amber-100 px-2.5 py-0.5 text-xs font-semibold text-amber-800">
                  {item.status}
                </span>
                <span className="rounded-full bg-slate-100 px-2.5 py-0.5 text-xs uppercase dark:bg-slate-800">
                  {item.ats_provider}
                </span>
              </div>
              <p className="text-xs text-slate-500">{item.location}</p>
            </div>

            <div className="flex flex-wrap gap-2">
              <button
                onClick={() => approve(item.match_id, false)}
                disabled={busyId === item.match_id}
                className="btn-brand inline-flex items-center gap-1.5 rounded-full px-5 py-2 text-xs font-semibold text-white"
              >
                <CheckCircle2 className="h-4 w-4" />
                Approve &amp; Submit (-1 credit)
              </button>
              <button
                onClick={() => approve(item.match_id, true)}
                disabled={busyId === item.match_id}
                className="rounded-full border border-emerald-300 px-3.5 py-2 text-xs font-semibold text-emerald-700 hover:bg-emerald-50 dark:border-emerald-800 dark:text-emerald-300"
              >
                Simulate Failed ATS (+1 Refund)
              </button>
              <button
                onClick={() => skip(item.match_id)}
                className="inline-flex items-center gap-1 rounded-full border border-slate-300 px-3.5 py-2 text-xs font-medium text-slate-600 dark:border-slate-700 dark:text-slate-300"
              >
                <SkipForward className="h-3.5 w-3.5" /> Skip
              </button>
            </div>
          </div>

          {/* Side-by-Side Diff Viewer */}
          <div className="mt-5">
            <div className="mb-2 flex items-center gap-1.5 text-xs font-bold uppercase tracking-wide text-indigo-600">
              <FileDiff className="h-4 w-4" /> Verified Side-by-Side Resume Diff
            </div>
            <div className="space-y-2">
              {item.diff.slice(0, 4).map((d, idx) => (
                <div
                  key={idx}
                  className="grid gap-3 rounded-xl border border-slate-100 bg-slate-50 p-3 text-xs dark:border-slate-800 dark:bg-slate-950/60 md:grid-cols-2"
                >
                  <div>
                    <div className="mb-1 flex items-center gap-1 font-semibold text-slate-500">
                      <ShieldCheck className="h-3.5 w-3.5 text-emerald-500" />
                      {d.citation_label}
                    </div>
                    <p className="text-slate-600 dark:text-slate-400">{d.original_text || "(Base node)"}</p>
                  </div>
                  <div className="border-l border-emerald-200 pl-3 dark:border-emerald-900">
                    <div className="mb-1 font-semibold text-emerald-700 dark:text-emerald-400">Tailored Output</div>
                    <p>{d.tailored_text}</p>
                  </div>
                </div>
              ))}
            </div>
          </div>

          {/* Pre-Filled ATS Questions */}
          {Object.keys(item.prefilled_answers || {}).length > 0 && (
            <div className="mt-5 space-y-2.5">
              <div className="text-xs font-bold uppercase tracking-wide text-slate-500">
                ATS Screening Questions (Auto-Saved to Answer Library)
              </div>
              {Object.entries(item.prefilled_answers).map(([q, info]) => (
                <div key={q} className="space-y-1">
                  <label className="text-xs font-medium">
                    {q}{" "}
                    <span className="text-emerald-600">
                      ({info.source === "answer_library" ? `Matched ${Math.round(info.confidence * 100)}%` : "Needs input"})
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
      ))}
    </div>
  );
}
