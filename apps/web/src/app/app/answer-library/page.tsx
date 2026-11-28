"use client";

import { useEffect, useState } from "react";
import { Plus, Trash2 } from "lucide-react";
import { apiFetch } from "@/lib/api";

interface AnswerEntry {
  id: string;
  canonical_key: string | null;
  question_text: string;
  answer_text: string;
  source: string;
}

export default function AnswerLibraryPage() {
  const [entries, setEntries] = useState<AnswerEntry[]>([]);
  const [question, setQuestion] = useState("");
  const [answer, setAnswer] = useState("");
  const [canonicalKey, setCanonicalKey] = useState("");

  const load = () => {
    apiFetch<AnswerEntry[]>("/api/v1/answers").then(setEntries).catch(() => undefined);
  };

  useEffect(() => {
    load();
  }, []);

  const addEntry = async (e: React.FormEvent) => {
    e.preventDefault();
    await apiFetch("/api/v1/answers", {
      method: "POST",
      body: JSON.stringify({
        question_text: question,
        answer_text: answer,
        canonical_key: canonicalKey || null,
      }),
    });
    setQuestion("");
    setAnswer("");
    setCanonicalKey("");
    load();
  };

  const removeEntry = async (id: string) => {
    await apiFetch(`/api/v1/answers/${id}`, { method: "DELETE" });
    load();
  };

  return (
    <div className="mx-auto max-w-5xl space-y-6">
      <div>
        <h1 className="text-2xl font-bold">ATS Answer Library</h1>
        <p className="text-sm text-slate-500">
          Store verified answers once — auto-filled in Review Queue, Tier-1 ATS APIs, and the Chrome Extension.
        </p>
      </div>

      <form
        onSubmit={addEntry}
        className="space-y-3 rounded-2xl border border-slate-200 bg-white p-5 dark:border-slate-800 dark:bg-slate-900"
      >
        <div className="grid gap-3 md:grid-cols-3">
          <input
            required
            value={question}
            onChange={(e) => setQuestion(e.target.value)}
            placeholder="ATS question (e.g. Will you require visa sponsorship?)"
            className="rounded-xl border border-slate-300 bg-transparent px-3 py-2 text-sm dark:border-slate-700 md:col-span-2"
          />
          <input
            value={canonicalKey}
            onChange={(e) => setCanonicalKey(e.target.value)}
            placeholder="Key (optional, e.g. visa_sponsorship)"
            className="rounded-xl border border-slate-300 bg-transparent px-3 py-2 text-sm dark:border-slate-700"
          />
        </div>
        <textarea
          required
          rows={2}
          value={answer}
          onChange={(e) => setAnswer(e.target.value)}
          placeholder="Your approved answer..."
          className="w-full rounded-xl border border-slate-300 bg-transparent p-3 text-sm dark:border-slate-700"
        />
        <button
          type="submit"
          className="btn-brand inline-flex items-center gap-1.5 rounded-full px-5 py-2 text-xs font-semibold text-white"
        >
          <Plus className="h-4 w-4" /> Save to Answer Library
        </button>
      </form>

      <div className="space-y-3">
        {entries.map((e) => (
          <div
            key={e.id}
            className="flex items-start justify-between gap-4 rounded-2xl border border-slate-200 bg-white p-4 dark:border-slate-800 dark:bg-slate-900"
          >
            <div>
              <div className="flex items-center gap-2">
                <span className="font-semibold">{e.question_text}</span>
                {e.canonical_key && (
                  <code className="font-mono-code rounded bg-slate-100 px-2 py-0.5 text-[11px] dark:bg-slate-800">
                    {e.canonical_key}
                  </code>
                )}
              </div>
              <p className="mt-1 text-sm text-slate-600 dark:text-slate-300">{e.answer_text}</p>
            </div>
            <button
              onClick={() => removeEntry(e.id)}
              className="rounded-lg p-2 text-slate-400 hover:bg-rose-50 hover:text-rose-600"
            >
              <Trash2 className="h-4 w-4" />
            </button>
          </div>
        ))}
      </div>
    </div>
  );
}
