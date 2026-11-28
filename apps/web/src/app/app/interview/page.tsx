"use client";

import { useEffect, useRef, useState } from "react";
import { Check, Copy, Loader2, Mail, Mic, MicOff, Plus, Sparkles } from "lucide-react";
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

interface InterviewSession {
  id: string;
  target_role: string;
  company: string;
  average_score: number;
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
  const [session, setSession] = useState<InterviewSession | null>(null);
  const [showNewForm, setShowNewForm] = useState(false);
  const [answer, setAnswer] = useState("");
  const [busy, setBusy] = useState(false);
  const [thankYou, setThankYou] = useState<{ subject: string; body: string } | null>(null);
  const [copiedTy, setCopiedTy] = useState(false);
  const [listening, setListening] = useState(false);
  const recognitionRef = useRef<{ stop: () => void } | null>(null);

  useEffect(() => {
    Promise.all([
      apiFetch<InterviewSession[]>("/api/v1/interviews").catch(() => []),
      apiFetch<KitOption[]>("/api/v1/kits").catch(() => []),
    ]).then(([hist, kitList]) => {
      setSessions(hist);
      setKits(kitList);
      if (hist.length > 0) {
        setSession(hist[0]);
      } else {
        setShowNewForm(true);
      }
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
    setBusy(true);
    setThankYou(null);
    try {
      const s = await apiFetch<InterviewSession>("/api/v1/interviews/start", {
        method: "POST",
        body: JSON.stringify({
          role,
          company,
          mode: "mock",
          kit_id: selectedKitId || undefined,
        }),
      });
      setSession(s);
      setSessions((prev) => [s, ...prev]);
      setShowNewForm(false);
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
      setSessions((prev) => prev.map((x) => (x.id === res.session.id ? res.session : x)));
      setAnswer("");
    } finally {
      setBusy(false);
    }
  };

  const generateThankYou = async () => {
    if (!session) return;
    setBusy(true);
    try {
      const res = await apiFetch<{ subject: string; body: string }>(
        `/api/v1/interviews/${session.id}/thank-you`,
        { method: "POST", body: JSON.stringify({ interviewer_name: "Hiring Team" }) }
      );
      setThankYou(res);
    } finally {
      setBusy(false);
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
        onend: () => void;
        start: () => void;
        stop: () => void;
      };
      webkitSpeechRecognition?: new () => {
        continuous: boolean;
        interimResults: boolean;
        lang: string;
        onresult: (ev: { results: ArrayLike<ArrayLike<{ transcript: string }>> }) => void;
        onend: () => void;
        start: () => void;
        stop: () => void;
      };
    };
    const SpeechRec = w.SpeechRecognition || w.webkitSpeechRecognition;
    if (!SpeechRec) return;
    const rec = new SpeechRec();
    rec.continuous = true;
    rec.interimResults = false;
    rec.lang = "en-US";
    rec.onresult = (ev) => {
      const last = ev.results[ev.results.length - 1]?.[0]?.transcript || "";
      if (last) setAnswer((prev) => (prev ? `${prev} ${last}` : last));
    };
    rec.onend = () => setListening(false);
    recognitionRef.current = rec;
    rec.start();
    setListening(true);
  };

  return (
    <div className="mx-auto max-w-6xl space-y-5">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div>
          <h1 className="text-2xl font-bold">Grounded AI Interview Coach (STAR Rubric)</h1>
          <p className="text-sm text-slate-500">
            Practice role-specific interviews linked to your tailored kits, speak answers via Voice Input, and generate post-interview thank-you emails.
          </p>
        </div>
        <button
          type="button"
          onClick={() => {
            setShowNewForm((v) => !v);
            setThankYou(null);
          }}
          className="btn-brand inline-flex items-center gap-1.5 rounded-full px-5 py-2 text-xs font-semibold text-white"
        >
          <Plus className="h-3.5 w-3.5" />
          New Mock Interview
        </button>
      </div>

      {showNewForm && (
        <div className="space-y-3 rounded-2xl border border-indigo-200 bg-white p-5 dark:border-indigo-900 dark:bg-slate-900">
          <div className="text-xs font-bold uppercase text-indigo-600">Start a New Mock Interview</div>
          {kits.length > 0 && (
            <div>
              <label className="text-xs font-semibold text-slate-500">Link to a Tailored Resume Kit (Optional)</label>
              <select
                value={selectedKitId}
                onChange={(e) => pickKit(e.target.value)}
                className="mt-1 w-full rounded-xl border border-slate-300 bg-white px-3 py-2 text-sm dark:border-slate-700 dark:bg-slate-900"
              >
                <option value="">— Custom Role &amp; Company —</option>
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
            type="button"
            onClick={start}
            disabled={busy}
            className="btn-brand inline-flex items-center gap-1.5 rounded-full px-6 py-2 text-sm font-semibold text-white"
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
            <div className="text-xs font-bold uppercase tracking-wider text-slate-500">
              Saved Sessions ({sessions.length})
            </div>
            {sessions.map((s) => (
              <button
                key={s.id}
                type="button"
                onClick={() => {
                  setSession(s);
                  setThankYou(null);
                }}
                className={`w-full rounded-2xl border p-3.5 text-left transition ${
                  session?.id === s.id
                    ? "border-indigo-600 bg-indigo-50/50 dark:border-indigo-500 dark:bg-indigo-950/30"
                    : "border-slate-200 bg-white hover:border-slate-300 dark:border-slate-800 dark:bg-slate-900"
                }`}
              >
                <div className="truncate text-sm font-bold">{s.target_role}</div>
                <div className="truncate text-xs text-slate-500">{s.company}</div>
                <div className="mt-1.5 flex items-center justify-between text-[11px]">
                  <span className="rounded-full bg-emerald-100 px-2 py-0.5 font-semibold text-emerald-700 dark:bg-emerald-950 dark:text-emerald-300">
                    Avg STAR: {s.average_score}/100
                  </span>
                  <span className="text-slate-400">{Math.floor(s.turns.length / 3)} answered</span>
                </div>
              </button>
            ))}
          </div>
        )}

        {/* Active Session */}
        <div className={sessions.length > 0 ? "space-y-4 lg:col-span-8" : "space-y-4 lg:col-span-12"}>
          {session && (
            <>
              <div className="flex flex-wrap items-center justify-between gap-2 rounded-2xl border border-slate-200 bg-white p-4 dark:border-slate-800 dark:bg-slate-900">
                <div>
                  <div className="text-sm font-bold">
                    {session.target_role} @ {session.company}
                  </div>
                  <div className="text-xs text-slate-500">Avg STAR Score: {session.average_score}/100</div>
                </div>
                <button
                  type="button"
                  onClick={generateThankYou}
                  disabled={busy}
                  className="inline-flex items-center gap-1.5 rounded-full border border-indigo-300 bg-indigo-50 px-3.5 py-1.5 text-xs font-semibold text-indigo-700 hover:bg-indigo-100 dark:border-indigo-800 dark:bg-indigo-950/50 dark:text-indigo-300"
                >
                  <Mail className="h-3.5 w-3.5" /> Thank-You Email
                </button>
              </div>

              {thankYou && (
                <div className="space-y-2 rounded-2xl border border-emerald-200 bg-emerald-50/60 p-4 text-xs dark:border-emerald-900 dark:bg-emerald-950/30">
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
                      className="inline-flex items-center gap-1 rounded-full bg-white px-3 py-1 font-semibold text-emerald-700 dark:bg-slate-900"
                    >
                      {copiedTy ? <Check className="h-3 w-3" /> : <Copy className="h-3 w-3" />}
                      {copiedTy ? "Copied" : "Copy"}
                    </button>
                  </div>
                  <pre className="whitespace-pre-wrap font-sans text-slate-700 dark:text-slate-200">
                    {thankYou.body}
                  </pre>
                </div>
              )}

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
                    <div className="mb-1 text-xs font-bold uppercase text-slate-500">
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
                            <span key={k} className="rounded-full bg-white px-2.5 py-0.5 font-semibold dark:bg-slate-900">
                              {k.toUpperCase()}: {v}
                            </span>
                          ))}
                        </div>
                        <div className="grid gap-2 md:grid-cols-2">
                          {t.evaluation.strengths?.length > 0 && (
                            <div className="rounded-xl bg-white/80 p-2.5 dark:bg-slate-900/70">
                              <div className="font-bold text-emerald-700 dark:text-emerald-400">Strengths</div>
                              <ul className="mt-1 list-disc space-y-0.5 pl-4">
                                {t.evaluation.strengths.map((s, si) => (
                                  <li key={si}>{s}</li>
                                ))}
                              </ul>
                            </div>
                          )}
                          {t.evaluation.improvements?.length > 0 && (
                            <div className="rounded-xl bg-white/80 p-2.5 dark:bg-slate-900/70">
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

              <div className="rounded-2xl border border-slate-200 bg-white p-4 dark:border-slate-800 dark:bg-slate-900">
                <textarea
                  rows={4}
                  value={answer}
                  onChange={(e) => setAnswer(e.target.value)}
                  placeholder="Write or speak your STAR response (Situation, Task, Action, quantified Result)..."
                  className="w-full rounded-xl border border-slate-300 bg-transparent p-3 text-sm dark:border-slate-700"
                />
                <div className="mt-3 flex flex-wrap items-center justify-between gap-2">
                  <button
                    type="button"
                    onClick={toggleVoice}
                    className={`inline-flex items-center gap-1.5 rounded-full border px-4 py-2 text-xs font-semibold ${
                      listening
                        ? "border-rose-500 bg-rose-50 text-rose-600"
                        : "border-slate-300 text-slate-700 hover:bg-slate-50 dark:border-slate-700 dark:text-slate-200"
                    }`}
                  >
                    {listening ? <MicOff className="h-3.5 w-3.5" /> : <Mic className="h-3.5 w-3.5" />}
                    {listening ? "Stop Mic" : "Voice Input"}
                  </button>
                  <button
                    type="button"
                    onClick={submitAnswer}
                    disabled={busy || !answer.trim()}
                    className="btn-brand rounded-full px-6 py-2 text-sm font-semibold text-white disabled:opacity-50"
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
