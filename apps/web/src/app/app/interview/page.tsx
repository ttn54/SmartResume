"use client";

import { useState } from "react";
import { apiFetch } from "@/lib/api";

interface Turn {
  role: string;
  content: string;
  evaluation?: {
    overall_score: number;
    star_breakdown: Record<string, number>;
    strengths: string[];
    improvements: string[];
  };
}

interface InterviewSession {
  id: string;
  target_role: string;
  company: string;
  average_score: number;
  turns: Turn[];
}

export default function InterviewCoachPage() {
  const [role, setRole] = useState("Backend Software Engineer");
  const [company, setCompany] = useState("Stripe");
  const [session, setSession] = useState<InterviewSession | null>(null);
  const [answer, setAnswer] = useState("");
  const [busy, setBusy] = useState(false);

  const start = async () => {
    setBusy(true);
    try {
      const s = await apiFetch<InterviewSession>("/api/v1/interviews/start", {
        method: "POST",
        body: JSON.stringify({ role, company, mode: "mock" }),
      });
      setSession(s);
    } finally {
      setBusy(false);
    }
  };

  const submitAnswer = async () => {
    if (!session || !answer.trim()) return;
    setBusy(true);
    try {
      const res = await apiFetch<{ session: InterviewSession }>(`/api/v1/interviews/${session.id}/answer`, {
        method: "POST",
        body: JSON.stringify({ answer_text: answer }),
      });
      setSession(res.session);
      setAnswer("");
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="mx-auto max-w-4xl space-y-6">
      <div>
        <h1 className="text-2xl font-bold">Grounded AI Interview Coach (STAR Rubric)</h1>
        <p className="text-sm text-slate-500">
          Questions reference your real ExperienceGraph projects and grade your answers across Situation, Task, Action, and Result.
        </p>
      </div>

      {!session ? (
        <div className="rounded-2xl border border-slate-200 bg-white p-6 dark:border-slate-800 dark:bg-slate-900">
          <div className="grid gap-3 md:grid-cols-2">
            <input
              value={role}
              onChange={(e) => setRole(e.target.value)}
              placeholder="Target Role"
              className="rounded-xl border border-slate-300 bg-transparent px-3 py-2 text-sm dark:border-slate-700"
            />
            <input
              value={company}
              onChange={(e) => setCompany(e.target.value)}
              placeholder="Target Company"
              className="rounded-xl border border-slate-300 bg-transparent px-3 py-2 text-sm dark:border-slate-700"
            />
          </div>
          <button
            onClick={start}
            disabled={busy}
            className="btn-brand mt-4 rounded-full px-6 py-2.5 text-sm font-semibold text-white"
          >
            {busy ? "Starting..." : "Start Mock Interview →"}
          </button>
        </div>
      ) : (
        <div className="space-y-4">
          <div className="flex items-center justify-between rounded-2xl border border-slate-200 bg-white p-4 dark:border-slate-800 dark:bg-slate-900">
            <div className="text-sm font-bold">
              {session.target_role} @ {session.company}
            </div>
            <div className="rounded-full bg-emerald-100 px-3 py-1 text-xs font-bold text-emerald-800">
              Avg STAR Score: {session.average_score}/100
            </div>
          </div>

          <div className="space-y-3">
            {session.turns.map((t, i) => (
              <div
                key={i}
                className={`rounded-2xl p-4 text-sm ${
                  t.role === "interviewer"
                    ? "border border-indigo-200 bg-indigo-50/70 dark:border-indigo-900 dark:bg-indigo-950/30"
                    : t.role === "feedback"
                    ? "border border-emerald-200 bg-emerald-50/70 dark:border-emerald-900 dark:bg-emerald-950/30"
                    : "border border-slate-200 bg-white dark:border-slate-800 dark:bg-slate-900"
                }`}
              >
                <div className="mb-1 text-xs font-bold uppercase text-slate-500">{t.role}</div>
                <p>{t.content}</p>
                {t.evaluation && (
                  <div className="mt-2 flex flex-wrap gap-2 text-xs">
                    {Object.entries(t.evaluation.star_breakdown).map(([k, v]) => (
                      <span key={k} className="rounded-full bg-white px-2.5 py-0.5 font-semibold dark:bg-slate-900">
                        {k.toUpperCase()}: {v}
                      </span>
                    ))}
                  </div>
                )}
              </div>
            ))}
          </div>

          <div className="rounded-2xl border border-slate-200 bg-white p-4 dark:border-slate-800 dark:bg-slate-900">
            <textarea
              rows={4}
              value={answer}
              onChange={(e) => setAnswer(e.target.value)}
              placeholder="Write your STAR response (include Situation, Action, and quantified Result)..."
              className="w-full rounded-xl border border-slate-300 bg-transparent p-3 text-sm dark:border-slate-700"
            />
            <button
              onClick={submitAnswer}
              disabled={busy}
              className="btn-brand mt-3 rounded-full px-6 py-2 text-sm font-semibold text-white"
            >
              {busy ? "Grading..." : "Submit Answer & Grade"}
            </button>
          </div>
        </div>
      )}
    </div>
  );
}
