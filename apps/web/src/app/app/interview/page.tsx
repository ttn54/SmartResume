"use client";

import { useEffect, useRef, useState } from "react";
import { Award, Check, Copy, Loader2, Mail, Mic, MicOff, Plus, Sparkles, Trash2 } from "lucide-react";
import { apiFetch } from "@/lib/api";

interface Turn {
  role: string;
  content: string;
  evaluation?: {
    overall_score: number;
    star_breakdown: Record<string, number>;
    strengths: string[];
    improvements: string[];
    suggested_upgrade?: string;
  };
}

interface SessionSummary {
  verdict: string;
  average_score: number;
  answered: number;
  total_questions: number;
  star_averages: Record<string, number>;
}

interface InterviewSession {
  id: string;
  target_role: string;
  company: string;
  average_score: number;
  answered_count?: number;
  total_questions?: number;
  is_completed?: boolean;
  summary?: SessionSummary | null;
  turns: Turn[];
  created_at?: string;
}

interface KitOption {
  id: string;
  role: string;
  company: string;
}

export default function InterviewCoachPage() {
  const [sessions, setSessions] = useState<InterviewSession[]>([]);
  const [kits, setKits] = useState<KitOption[]>([]);
  const [selectedKitId, setSelectedKitId] = useState("");
  const [role, setRole] = useState("Software Engineer");
  const [company, setCompany] = useState("Target Company");
  const [customJd, setCustomJd] = useState("");
  const [session, setSession] = useState<InterviewSession | null>(null);
  const [showNewForm, setShowNewForm] = useState(false);
  const [answer, setAnswer] = useState("");
  const [busy, setBusy] = useState(false);
  const [errorMsg, setErrorMsg] = useState("");
  const [thankYou, setThankYou] = useState<{ subject: string; body: string } | null>(null);
  const [copiedTy, setCopiedTy] = useState(false);
  const [listening, setListening] = useState(false);
  const recognitionRef = useRef<{ stop: () => void } | null>(null);

  useEffect(() => {
    Promise.all([
      apiFetch<InterviewSession[]>("/api/v1/interviews"),
      apiFetch<KitOption[]>("/api/v1/kits").catch(() => []),
    ])
      .then(([hist, kitList]) => {
        setSessions(hist);
        setKits(kitList);
        if (hist.length > 0) {
          setSession(hist[0]);
        } else {
          setShowNewForm(true);
        }
      })
      .catch((err) => {
        setErrorMsg(err instanceof Error ? err.message : "Could not load interview sessions.");
        setShowNewForm(true);
      });
  }, []);

  const pickKit = (kitId: string) => {
    setSelectedKitId(kitId);
    const found = kits.find((k) => k.id === kitId);
    if (found) {
      setRole(found.role);
      setCompany(found.company);
    }
  };

  const start = async () => {
    if (role.trim().length < 2 || !company.trim()) {
      setErrorMsg("Enter a target role and company before starting a mock interview.");
      return;
    }
    setBusy(true);
    setErrorMsg("");
    setThankYou(null);
    try {
      const s = await apiFetch<InterviewSession>("/api/v1/interviews/start", {
        method: "POST",
        body: JSON.stringify({
          role: role.trim(),
          company: company.trim(),
          mode: "mock",
          kit_id: selectedKitId || undefined,
          job_description: customJd.trim() || undefined,
        }),
      });
      setSession(s);
      setSessions((prev) => [s, ...prev]);
      setShowNewForm(false);
      setCustomJd("");
    } catch (err) {
      setErrorMsg(err instanceof Error ? err.message : "Could not start mock interview.");
    } finally {
      setBusy(false);
    }
  };

  const submitAnswer = async () => {
    if (!session) return;
    if (answer.trim().length < 5) {
      setErrorMsg("Please write at least a brief sentence (5+ characters) before submitting.");
      return;
    }
    setBusy(true);
    setErrorMsg("");
    try {
      const res = await apiFetch<{ session: InterviewSession }>(`/api/v1/interviews/${session.id}/answer`, {
        method: "POST",
        body: JSON.stringify({ answer_text: answer.trim() }),
      });
      setSession(res.session);
      setSessions((prev) => prev.map((x) => (x.id === res.session.id ? res.session : x)));
      setAnswer("");
    } catch (err) {
      setErrorMsg(err instanceof Error ? err.message : "Could not grade answer.");
    } finally {
      setBusy(false);
    }
  };

  const generateThankYou = async () => {
    if (!session) return;
    setBusy(true);
    setErrorMsg("");
    try {
      const res = await apiFetch<{ subject: string; body: string }>(
        `/api/v1/interviews/${session.id}/thank-you`,
        { method: "POST", body: JSON.stringify({ interviewer_name: "Hiring Team" }) }
      );
      setThankYou(res);
    } catch (err) {
      setErrorMsg(err instanceof Error ? err.message : "Could not generate thank-you email.");
    } finally {
      setBusy(false);
    }
  };

  const deleteSession = async (e: React.MouseEvent, target: InterviewSession) => {
    e.stopPropagation();
    if (!window.confirm(`Delete mock interview for ${target.target_role} at ${target.company}?`)) return;
    setErrorMsg("");
    try {
      await apiFetch(`/api/v1/interviews/${target.id}`, { method: "DELETE" });
      setSessions((prev) => {
        const remaining = prev.filter((x) => x.id !== target.id);
        if (session?.id === target.id) {
          setSession(remaining[0] || null);
          setThankYou(null);
          if (remaining.length === 0) setShowNewForm(true);
        }
        return remaining;
      });
    } catch (err) {
      setErrorMsg(err instanceof Error ? err.message : "Could not delete session.");
    }
  };

  const toggleVoice = () => {
    if (typeof window === "undefined") return;
    if (listening && recognitionRef.current) {
      recognitionRef.current.stop();
      setListening(false);
      return;
    }
    const w = window as unknown as {
      SpeechRecognition?: new () => {
        continuous: boolean;
        interimResults: boolean;
        lang: string;
        onresult: (ev: { results: ArrayLike<ArrayLike<{ transcript: string }>> }) => void;
        onerror: () => void;
        onend: () => void;
        start: () => void;
        stop: () => void;
      };
      webkitSpeechRecognition?: new () => {
        continuous: boolean;
        interimResults: boolean;
        lang: string;
        onresult: (ev: { results: ArrayLike<ArrayLike<{ transcript: string }>> }) => void;
        onerror: () => void;
        onend: () => void;
        start: () => void;
        stop: () => void;
      };
    };
    const SpeechRec = w.SpeechRecognition || w.webkitSpeechRecognition;
    if (!SpeechRec) {
      setErrorMsg("Voice input is not supported in this browser (try Chrome or Edge), or type your response below.");
      return;
    }
    setErrorMsg("");
    const rec = new SpeechRec();
    rec.continuous = true;
    rec.interimResults = false;
    rec.lang = "en-US";
    rec.onresult = (ev) => {
      const last = ev.results[ev.results.length - 1]?.[0]?.transcript || "";
      if (last) setAnswer((prev) => (prev ? `${prev} ${last}` : last));
    };
    rec.onerror = () => {
      setListening(false);
      setErrorMsg("Microphone permission denied or unavailable. You can type your STAR answer below.");
    };
    rec.onend = () => setListening(false);
    recognitionRef.current = rec;
    rec.start();
    setListening(true);
  };

  const answeredCount = session ? (session.answered_count ?? Math.floor(session.turns.length / 3)) : 0;
  const totalQuestions = session?.total_questions ?? 4;

  return (
    <div className="mx-auto max-w-6xl space-y-5">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div>
          <h1 className="text-2xl font-bold">Grounded AI Interview Coach (STAR Rubric)</h1>
          <p className="text-sm text-zinc-500">
            Practice role-specific interviews across any industry, speak answers via Voice Input, get STAR grading, and generate post-interview thank-you emails.
          </p>
        </div>
        <button
          type="button"
          onClick={() => {
            setShowNewForm((v) => !v);
            setThankYou(null);
            setErrorMsg("");
          }}
          className="btn-brand inline-flex items-center gap-1.5 rounded-lg px-5 py-2 text-xs font-semibold text-white"
        >
          <Plus className="h-3.5 w-3.5" />
          New Mock Interview
        </button>
      </div>

      {errorMsg && (
        <div className="rounded-xl border border-rose-200 bg-rose-50 px-4 py-2.5 text-xs font-medium text-rose-700 dark:border-rose-900 dark:bg-rose-950/50 dark:text-rose-300">
          {errorMsg}
        </div>
      )}

      {showNewForm && (
        <div className="space-y-3 rounded-xl border border-indigo-200 bg-white p-5 dark:border-indigo-900 dark:bg-[#111114]">
          <div className="text-xs font-bold uppercase text-indigo-600">Start a New Mock Interview</div>
          {kits.length > 0 && (
            <div>
              <label className="text-xs font-semibold text-zinc-500">Link to a Tailored Resume Kit (Optional)</label>
              <select
                value={selectedKitId}
                onChange={(e) => pickKit(e.target.value)}
                className="mt-1 w-full rounded-xl border border-zinc-300 bg-white px-3 py-2 text-sm dark:border-zinc-700 dark:bg-[#111114]"
              >
                <option value="">- Custom Role &amp; Company -</option>
                {kits.map((k) => (
                  <option key={k.id} value={k.id}>
                    {k.role} @ {k.company}
                  </option>
                ))}
              </select>
            </div>
          )}
          <div className="grid gap-3 md:grid-cols-2">
            <input
              value={role}
              onChange={(e) => setRole(e.target.value)}
              placeholder="Target Role (e.g. Software Engineer, Registered Nurse, Analyst)"
              className="rounded-xl border border-zinc-300 bg-transparent px-3 py-2 text-sm dark:border-zinc-700"
            />
            <input
              value={company}
              onChange={(e) => setCompany(e.target.value)}
              placeholder="Target Company"
              className="rounded-xl border border-zinc-300 bg-transparent px-3 py-2 text-sm dark:border-zinc-700"
            />
          </div>
          {!selectedKitId && (
            <textarea
              rows={2}
              value={customJd}
              onChange={(e) => setCustomJd(e.target.value)}
              placeholder="Optional: paste a job description to tailor questions even more closely..."
              className="w-full rounded-xl border border-zinc-300 bg-transparent p-3 text-xs dark:border-zinc-700"
            />
          )}
          <button
            type="button"
            onClick={start}
            disabled={busy}
            className="btn-brand inline-flex items-center gap-1.5 rounded-lg px-6 py-2 text-sm font-semibold text-white disabled:opacity-50"
          >
            {busy ? <Loader2 className="h-4 w-4 animate-spin" /> : <Sparkles className="h-4 w-4" />}
            {busy ? "Generating Questions..." : "Start Mock Interview →"}
          </button>
        </div>
      )}

      <div className="grid gap-5 lg:grid-cols-12">
        {/* Past Sessions Rail */}
        {sessions.length > 0 && (
          <div className="space-y-2 lg:col-span-4">
            <div className="text-xs font-bold uppercase tracking-wider text-zinc-500">
              Saved Sessions ({sessions.length})
            </div>
            {sessions.map((s) => {
              const sAns = s.answered_count ?? Math.floor(s.turns.length / 3);
              const sTotal = s.total_questions ?? 4;
              return (
                <div
                  key={s.id}
                  onClick={() => {
                    setSession(s);
                    setThankYou(null);
                    setErrorMsg("");
                  }}
                  role="button"
                  tabIndex={0}
                  onKeyDown={(e) => {
                    if (e.key === "Enter" || e.key === " ") {
                      setSession(s);
                      setThankYou(null);
                    }
                  }}
                  className={`w-full cursor-pointer rounded-xl border p-3.5 text-left transition ${
                    session?.id === s.id
                      ? "border-indigo-600 bg-indigo-50/50 dark:border-indigo-500 dark:bg-indigo-950/30"
                      : "border-zinc-200 bg-white hover:border-zinc-300 dark:border-zinc-800 dark:bg-[#111114]"
                  }`}
                >
                  <div className="flex items-start justify-between gap-2">
                    <div className="min-w-0">
                      <div className="truncate text-sm font-bold">{s.target_role}</div>
                      <div className="truncate text-xs text-zinc-500">{s.company}</div>
                    </div>
                    <button
                      type="button"
                      onClick={(e) => deleteSession(e, s)}
                      title="Delete session"
                      className="rounded-lg p-1 text-zinc-400 hover:bg-rose-50 hover:text-rose-600 dark:hover:bg-rose-950/50"
                    >
                      <Trash2 className="h-3.5 w-3.5" />
                    </button>
                  </div>
                  <div className="mt-1.5 flex items-center justify-between text-[11px]">
                    <span className="rounded-full bg-emerald-100 px-2 py-0.5 font-semibold text-emerald-700 dark:bg-emerald-950 dark:text-emerald-300">
                      Avg STAR: {s.average_score}/100
                    </span>
                    <span className="text-zinc-400">
                      {s.is_completed ? "✓ Completed" : `${sAns}/${sTotal} answered`}
                    </span>
                  </div>
                </div>
              );
            })}
          </div>
        )}

        {/* Active Session */}
        <div className={sessions.length > 0 ? "space-y-4 lg:col-span-8" : "space-y-4 lg:col-span-12"}>
          {session && (
            <>
              <div className="flex flex-wrap items-center justify-between gap-2 rounded-xl border border-zinc-200 bg-white p-4 dark:border-zinc-800 dark:bg-[#111114]">
                <div>
                  <div className="flex flex-wrap items-center gap-2">
                    <span className="text-sm font-bold">
                      {session.target_role} @ {session.company}
                    </span>
                    <span className="rounded-full bg-indigo-50 px-2.5 py-0.5 text-[11px] font-semibold text-indigo-700 dark:bg-indigo-950/60 dark:text-indigo-300">
                      {session.is_completed
                        ? `Completed (${answeredCount}/${totalQuestions})`
                        : `Question ${Math.min(answeredCount + 1, totalQuestions)} of ${totalQuestions}`}
                    </span>
                  </div>
                  <div className="mt-0.5 text-xs text-zinc-500">Avg STAR Score: {session.average_score}/100</div>
                </div>
                <button
                  type="button"
                  onClick={generateThankYou}
                  disabled={busy}
                  className="inline-flex items-center gap-1.5 rounded-full border border-indigo-300 bg-indigo-50 px-3.5 py-1.5 text-xs font-semibold text-indigo-700 hover:bg-indigo-100 disabled:opacity-50 dark:border-indigo-800 dark:bg-indigo-950/50 dark:text-indigo-300"
                >
                  <Mail className="h-3.5 w-3.5" /> Thank-You Email
                </button>
              </div>

              {/* Final Readiness Scorecard when all questions answered */}
              {session.is_completed && session.summary && (
                <div className="rounded-xl border border-emerald-300 bg-emerald-50/70 p-4 dark:border-emerald-800 dark:bg-emerald-950/30">
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <div className="flex items-center gap-2">
                      <Award className="h-5 w-5 text-emerald-600 dark:text-emerald-400" />
                      <div>
                        <div className="text-sm font-bold text-emerald-900 dark:text-emerald-200">
                          Interview Scorecard: {session.summary.verdict}
                        </div>
                        <div className="text-xs text-emerald-700 dark:text-emerald-300">
                          Overall Readiness: <strong>{session.summary.average_score}/100</strong> across{" "}
                          {session.summary.answered} graded answers
                        </div>
                      </div>
                    </div>
                  </div>
                  {Object.keys(session.summary.star_averages || {}).length > 0 && (
                    <div className="mt-3 grid grid-cols-2 gap-2 sm:grid-cols-4">
                      {Object.entries(session.summary.star_averages).map(([k, v]) => (
                        <div key={k} className="rounded-xl bg-white/90 p-2.5 text-center dark:bg-[#111114]/90">
                          <div className="text-[10px] font-bold uppercase text-zinc-500">{k}</div>
                          <div className="mt-0.5 text-lg font-extrabold text-indigo-600 dark:text-indigo-400">
                            {v}
                          </div>
                        </div>
                      ))}
                    </div>
                  )}
                </div>
              )}

              {thankYou && (
                <div className="space-y-2 rounded-xl border border-emerald-200 bg-emerald-50/60 p-4 text-xs dark:border-emerald-900 dark:bg-emerald-950/30">
                  <div className="flex items-center justify-between">
                    <span className="font-bold text-emerald-700 dark:text-emerald-300">
                      Subject: {thankYou.subject}
                    </span>
                    <button
                      type="button"
                      onClick={() => {
                        navigator.clipboard.writeText(`${thankYou.subject}\n\n${thankYou.body}`);
                        setCopiedTy(true);
                        setTimeout(() => setCopiedTy(false), 1800);
                      }}
                      className="inline-flex items-center gap-1 rounded-full bg-white px-3 py-1 font-semibold text-emerald-700 dark:bg-[#111114]"
                    >
                      {copiedTy ? <Check className="h-3 w-3" /> : <Copy className="h-3 w-3" />}
                      {copiedTy ? "Copied" : "Copy"}
                    </button>
                  </div>
                  <pre className="whitespace-pre-wrap font-sans text-zinc-700 dark:text-zinc-200">
                    {thankYou.body}
                  </pre>
                </div>
              )}

              <div className="space-y-3">
                {session.turns.map((t, i) => (
                  <div
                    key={i}
                    className={`rounded-xl p-4 text-sm ${
                      t.role === "interviewer"
                        ? "border border-indigo-200 bg-indigo-50/70 dark:border-indigo-900 dark:bg-indigo-950/30"
                        : t.role === "feedback"
                        ? "border border-emerald-200 bg-emerald-50/70 dark:border-emerald-900 dark:bg-emerald-950/30"
                        : "border border-zinc-200 bg-white dark:border-zinc-800 dark:bg-[#111114]"
                    }`}
                  >
                    <div className="mb-1 text-xs font-bold uppercase text-zinc-500">
                      {t.role === "feedback" ? "Coach Feedback & Model STAR Upgrade" : t.role}
                    </div>
                    <p>{t.content}</p>
                    {t.evaluation && (
                      <div className="mt-3 space-y-2.5 text-xs">
                        <div className="flex flex-wrap gap-2">
                          <span className="rounded-full bg-emerald-600 px-2.5 py-0.5 font-bold text-white">
                            Overall: {t.evaluation.overall_score}/100
                          </span>
                          {Object.entries(t.evaluation.star_breakdown).map(([k, v]) => (
                            <span key={k} className="rounded-full bg-white px-2.5 py-0.5 font-semibold dark:bg-[#111114]">
                              {k.toUpperCase()}: {v}
                            </span>
                          ))}
                        </div>
                        <div className="grid gap-2 md:grid-cols-2">
                          {t.evaluation.strengths?.length > 0 && (
                            <div className="rounded-xl bg-white/80 p-2.5 dark:bg-[#111114]/80">
                              <div className="font-bold text-emerald-700 dark:text-emerald-400">Strengths</div>
                              <ul className="mt-1 list-disc space-y-0.5 pl-4">
                                {t.evaluation.strengths.map((s, si) => (
                                  <li key={si}>{s}</li>
                                ))}
                              </ul>
                            </div>
                          )}
                          {t.evaluation.improvements?.length > 0 && (
                            <div className="rounded-xl bg-white/80 p-2.5 dark:bg-[#111114]/80">
                              <div className="font-bold text-amber-700 dark:text-amber-400">How to Improve</div>
                              <ul className="mt-1 list-disc space-y-0.5 pl-4">
                                {t.evaluation.improvements.map((s, si) => (
                                  <li key={si}>{s}</li>
                                ))}
                              </ul>
                            </div>
                          )}
                        </div>
                      </div>
                    )}
                  </div>
                ))}
              </div>

              <div className="rounded-xl border border-zinc-200 bg-white p-4 dark:border-zinc-800 dark:bg-[#111114]">
                <textarea
                  rows={4}
                  value={answer}
                  onChange={(e) => setAnswer(e.target.value)}
                  onKeyDown={(e) => {
                    if ((e.ctrlKey || e.metaKey) && e.key === "Enter" && !busy && answer.trim().length >= 5) {
                      void submitAnswer();
                    }
                  }}
                  placeholder="Write or speak your STAR response (Situation, Task, Action, quantified Result)... Press Ctrl+Enter to submit."
                  className="w-full rounded-xl border border-zinc-300 bg-transparent p-3 text-sm dark:border-zinc-700"
                />
                <div className="mt-3 flex flex-wrap items-center justify-between gap-2">
                  <div className="flex items-center gap-2">
                    <button
                      type="button"
                      onClick={toggleVoice}
                      className={`inline-flex items-center gap-1.5 rounded-full border px-4 py-2 text-xs font-semibold ${
                        listening
                          ? "border-rose-500 bg-rose-50 text-rose-600"
                          : "border-zinc-300 text-zinc-700 hover:bg-zinc-50 dark:border-zinc-700 dark:text-zinc-200"
                      }`}
                    >
                      {listening ? <MicOff className="h-3.5 w-3.5" /> : <Mic className="h-3.5 w-3.5" />}
                      {listening ? "Stop Mic" : "Voice Input"}
                    </button>
                    {answer.trim().length > 0 && answer.trim().length < 5 && (
                      <span className="text-[11px] text-amber-600">Type at least 5 characters</span>
                    )}
                  </div>
                  <button
                    type="button"
                    onClick={submitAnswer}
                    disabled={busy || answer.trim().length < 5}
                    className="btn-brand rounded-lg px-6 py-2 text-sm font-semibold text-white disabled:opacity-50"
                  >
                    {busy ? "Grading..." : "Submit Answer & Grade"}
                  </button>
                </div>
              </div>
            </>
          )}
        </div>
      </div>
    </div>
  );
}
