"use client";

import { useEffect, useMemo, useState } from "react";
import { Check, Copy, Loader2, Pencil, Plus, Save, Search, Sparkles, Trash2, X } from "lucide-react";
import { apiFetch } from "@/lib/api";

interface AnswerEntry {
  id: string;
  canonical_key: string | null;
  question_text: string;
  answer_text: string;
  source: string;
}

const STARTER_TEMPLATES = [
  {
    label: "Work Authorization",
    key: "work_authorization",
    question: "Are you legally authorized to work in the country where this role is located?",
  },
  {
    label: "Visa Sponsorship",
    key: "visa_sponsorship",
    question: "Will you now or in the future require sponsorship for employment visa status?",
  },
  {
    label: "Start Date",
    key: "availability_start_date",
    question: "What is your earliest available start date and co-op/internship term length?",
  },
  {
    label: "Hybrid / Relocation",
    key: "relocation_hybrid",
    question: "Are you comfortable working in a hybrid or onsite model, or relocating for this role?",
  },
  {
    label: "Why This Role",
    key: "why_this_role",
    question: "Why are you interested in this role and what relevant project experience do you bring?",
  },
  {
    label: "Salary Expectations",
    key: "salary_expectations",
    question: "What are your compensation expectations for this position?",
  },
];

export default function AnswerLibraryPage() {
  const [entries, setEntries] = useState<AnswerEntry[]>([]);
  const [question, setQuestion] = useState("");
  const [answer, setAnswer] = useState("");
  const [canonicalKey, setCanonicalKey] = useState("");
  const [roleContext, setRoleContext] = useState("");
  const [searchQuery, setSearchQuery] = useState("");
  const [draftingAi, setDraftingAi] = useState(false);
  const [savingNew, setSavingNew] = useState(false);
  const [statusMsg, setStatusMsg] = useState("");
  const [isError, setIsError] = useState(false);

  // Inline edit state
  const [editingId, setEditingId] = useState<string | null>(null);
  const [editQ, setEditQ] = useState("");
  const [editA, setEditA] = useState("");
  const [editKey, setEditKey] = useState("");
  const [savingEdit, setSavingEdit] = useState(false);
  const [copiedId, setCopiedId] = useState<string | null>(null);

  const load = () => {
    apiFetch<AnswerEntry[]>("/api/v1/answers")
      .then(setEntries)
      .catch((err) => {
        setIsError(true);
        setStatusMsg(err instanceof Error ? err.message : "Could not load Answer Library.");
      });
  };

  useEffect(() => {
    load();
  }, []);

  const draftWithAi = async () => {
    if (!question.trim()) {
      setIsError(true);
      setStatusMsg("Enter a screening question (or click a starter template) before drafting with AI.");
      return;
    }
    setDraftingAi(true);
    setStatusMsg("");
    setIsError(false);
    try {
      const res = await apiFetch<{ answer_text: string; suggested_key?: string }>("/api/v1/answers/draft-ai", {
        method: "POST",
        body: JSON.stringify({ question_text: question.trim(), role_context: roleContext.trim() }),
      });
      setAnswer(res.answer_text);
      if (!canonicalKey.trim() && res.suggested_key) {
        setCanonicalKey(res.suggested_key);
      }
      setStatusMsg("Drafted answer grounded in your Master CV. Review and click Save.");
    } catch (err) {
      setIsError(true);
      setStatusMsg(err instanceof Error ? err.message : "Failed to draft answer");
    } finally {
      setDraftingAi(false);
    }
  };

  const addEntry = async (e: React.FormEvent) => {
    e.preventDefault();
    setSavingNew(true);
    setStatusMsg("");
    setIsError(false);
    try {
      await apiFetch("/api/v1/answers", {
        method: "POST",
        body: JSON.stringify({
          question_text: question.trim(),
          answer_text: answer.trim(),
          canonical_key: canonicalKey.trim() || null,
        }),
      });
      setQuestion("");
      setAnswer("");
      setCanonicalKey("");
      setRoleContext("");
      setStatusMsg("Saved to Answer Library (automatically included in your 5-file Application Packet .zip).");
      load();
    } catch (err) {
      setIsError(true);
      setStatusMsg(err instanceof Error ? err.message : "Failed to save answer");
    } finally {
      setSavingNew(false);
    }
  };

  const startEdit = (e: AnswerEntry) => {
    setEditingId(e.id);
    setEditQ(e.question_text);
    setEditA(e.answer_text);
    setEditKey(e.canonical_key || "");
  };

  const saveEdit = async (id: string) => {
    setSavingEdit(true);
    setStatusMsg("");
    setIsError(false);
    try {
      await apiFetch(`/api/v1/answers/${id}`, {
        method: "PATCH",
        body: JSON.stringify({
          question_text: editQ.trim(),
          answer_text: editA.trim(),
          canonical_key: editKey.trim(),
        }),
      });
      setEditingId(null);
      setStatusMsg("Updated answer.");
      load();
    } catch (err) {
      setIsError(true);
      setStatusMsg(err instanceof Error ? err.message : "Failed to update answer");
    } finally {
      setSavingEdit(false);
    }
  };

  const removeEntry = async (id: string) => {
    await apiFetch(`/api/v1/answers/${id}`, { method: "DELETE" });
    if (editingId === id) setEditingId(null);
    load();
  };

  const copyAnswer = async (id: string, text: string) => {
    await navigator.clipboard.writeText(text);
    setCopiedId(id);
    setTimeout(() => setCopiedId(null), 1600);
  };

  const filteredEntries = useMemo(() => {
    const q = searchQuery.trim().toLowerCase();
    if (!q) return entries;
    return entries.filter((e) =>
      `${e.question_text} ${e.answer_text} ${e.canonical_key || ""}`.toLowerCase().includes(q)
    );
  }, [entries, searchQuery]);

  return (
    <div className="mx-auto max-w-5xl space-y-5">
      <div className="border-b border-zinc-200 pb-4 dark:border-zinc-800">
        <h1 className="text-xl font-semibold tracking-tight text-zinc-950 dark:text-white">
          ATS Answer Library
        </h1>
        <p className="mt-0.5 text-xs text-zinc-500 dark:text-zinc-400">
          Store verified answers once - auto-included in your 5-file Application Packet .zip.
        </p>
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

      {/* Quick Starter Templates */}
      <div className="rounded-xl border border-zinc-200 bg-white p-4 dark:border-zinc-800 dark:bg-[#111114]">
        <div className="mb-2 text-[11px] font-semibold uppercase tracking-wider text-zinc-500">
          Quick Starter ATS Questions
        </div>
        <div className="flex flex-wrap gap-1.5">
          {STARTER_TEMPLATES.map((tpl) => (
            <button
              key={tpl.key}
              type="button"
              onClick={() => {
                setQuestion(tpl.question);
                setCanonicalKey(tpl.key);
              }}
              className="rounded-md border border-zinc-200 bg-zinc-50 px-2.5 py-1 text-xs font-medium text-zinc-700 transition hover:border-zinc-400 hover:bg-zinc-100 dark:border-zinc-800 dark:bg-zinc-900 dark:text-zinc-300 dark:hover:border-zinc-600"
            >
              + {tpl.label}
            </button>
          ))}
        </div>
      </div>

      <form
        onSubmit={addEntry}
        className="space-y-3 rounded-xl border border-zinc-200 bg-white p-5 dark:border-zinc-800 dark:bg-[#111114]"
      >
        <div className="grid gap-3 md:grid-cols-3">
          <input
            required
            value={question}
            onChange={(e) => setQuestion(e.target.value)}
            placeholder="ATS question (e.g. Will you require visa sponsorship?)"
            className="rounded-lg border border-zinc-300 bg-transparent px-3 py-2 text-xs dark:border-zinc-700 md:col-span-2"
          />
          <input
            value={canonicalKey}
            onChange={(e) => setCanonicalKey(e.target.value)}
            placeholder="Key (optional, e.g. visa_sponsorship)"
            className="rounded-lg border border-zinc-300 bg-transparent px-3 py-2 font-mono-code text-xs dark:border-zinc-700"
          />
        </div>
        <input
          value={roleContext}
          onChange={(e) => setRoleContext(e.target.value)}
          placeholder="Optional role/company context for AI drafting (e.g. Backend SWE Intern at Stripe)"
          className="w-full rounded-lg border border-zinc-200 bg-transparent px-3 py-1.5 text-xs dark:border-zinc-800"
        />
        <textarea
          required
          rows={3}
          value={answer}
          onChange={(e) => setAnswer(e.target.value)}
          placeholder="Your approved answer (or click Draft with AI below)..."
          className="w-full rounded-lg border border-zinc-300 bg-transparent p-3 text-xs leading-relaxed dark:border-zinc-700"
        />
        <div className="flex flex-wrap items-center gap-2">
          <button
            type="submit"
            disabled={savingNew}
            className="btn-brand inline-flex items-center gap-1.5 rounded-lg px-4 py-2 text-xs font-medium text-white disabled:opacity-50"
          >
            {savingNew ? <Loader2 className="h-3.5 w-3.5 animate-spin" /> : <Plus className="h-3.5 w-3.5" />}
            Save to Answer Library
          </button>
          <button
            type="button"
            onClick={draftWithAi}
            disabled={draftingAi || !question.trim()}
            className="inline-flex items-center gap-1.5 rounded-lg border border-zinc-300 bg-white px-3.5 py-2 text-xs font-medium text-zinc-800 hover:bg-zinc-50 disabled:opacity-50 dark:border-zinc-700 dark:bg-zinc-900 dark:text-zinc-200 dark:hover:bg-zinc-800"
          >
            {draftingAi ? <Loader2 className="h-3.5 w-3.5 animate-spin" /> : <Sparkles className="h-3.5 w-3.5" />}
            {draftingAi ? "Drafting from Master CV..." : "Draft with AI (from Master CV)"}
          </button>
        </div>
      </form>

      {entries.length > 0 && (
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div className="text-xs font-semibold uppercase tracking-wider text-zinc-500">
            Saved Answers ({filteredEntries.length})
          </div>
          <div className="relative w-full sm:w-64">
            <Search className="pointer-events-none absolute left-2.5 top-2 h-3.5 w-3.5 text-zinc-400" />
            <input
              value={searchQuery}
              onChange={(e) => setSearchQuery(e.target.value)}
              placeholder="Search saved answers..."
              className="w-full rounded-lg border border-zinc-200 bg-white py-1.5 pl-8 pr-3 text-xs dark:border-zinc-800 dark:bg-zinc-900"
            />
          </div>
        </div>
      )}

      <div className="space-y-3">
        {filteredEntries.map((e) => {
          const isEditing = editingId === e.id;
          return (
            <div
              key={e.id}
              className="rounded-xl border border-zinc-200 bg-white p-4 dark:border-zinc-800 dark:bg-[#111114]"
            >
              {isEditing ? (
                <div className="space-y-2.5">
                  <div className="grid gap-2 md:grid-cols-3">
                    <input
                      value={editQ}
                      onChange={(ev) => setEditQ(ev.target.value)}
                      className="rounded-lg border border-zinc-300 bg-transparent px-3 py-1.5 text-xs dark:border-zinc-700 md:col-span-2"
                    />
                    <input
                      value={editKey}
                      onChange={(ev) => setEditKey(ev.target.value)}
                      placeholder="canonical_key"
                      className="rounded-lg border border-zinc-300 bg-transparent px-3 py-1.5 font-mono-code text-xs dark:border-zinc-700"
                    />
                  </div>
                  <textarea
                    rows={3}
                    value={editA}
                    onChange={(ev) => setEditA(ev.target.value)}
                    className="w-full rounded-lg border border-zinc-300 bg-transparent p-2.5 text-xs dark:border-zinc-700"
                  />
                  <div className="flex items-center gap-2">
                    <button
                      type="button"
                      onClick={() => saveEdit(e.id)}
                      disabled={savingEdit}
                      className="btn-brand inline-flex items-center gap-1 rounded-md px-3 py-1.5 text-xs font-medium text-white"
                    >
                      {savingEdit ? <Loader2 className="h-3 w-3 animate-spin" /> : <Save className="h-3 w-3" />}
                      Save Changes
                    </button>
                    <button
                      type="button"
                      onClick={() => setEditingId(null)}
                      className="inline-flex items-center gap-1 rounded-md border border-zinc-300 px-3 py-1.5 text-xs font-medium text-zinc-600 dark:border-zinc-700 dark:text-zinc-300"
                    >
                      <X className="h-3 w-3" /> Cancel
                    </button>
                  </div>
                </div>
              ) : (
                <div className="flex items-start justify-between gap-4">
                  <div className="min-w-0 flex-1">
                    <div className="flex flex-wrap items-center gap-2">
                      <span className="text-sm font-semibold text-zinc-950 dark:text-white">{e.question_text}</span>
                      {e.canonical_key && (
                        <code className="font-mono-code rounded bg-zinc-100 px-2 py-0.5 text-[10px] text-zinc-600 dark:bg-zinc-800 dark:text-zinc-300">
                          {e.canonical_key}
                        </code>
                      )}
                    </div>
                    <p className="mt-1.5 whitespace-pre-wrap text-xs leading-relaxed text-zinc-600 dark:text-zinc-300">
                      {e.answer_text}
                    </p>
                  </div>
                  <div className="flex shrink-0 items-center gap-1">
                    <button
                      type="button"
                      onClick={() => copyAnswer(e.id, e.answer_text)}
                      title="Copy answer"
                      className="rounded-lg p-1.5 text-zinc-400 hover:bg-zinc-100 hover:text-zinc-800 dark:hover:bg-zinc-800 dark:hover:text-zinc-200"
                    >
                      {copiedId === e.id ? <Check className="h-3.5 w-3.5 text-emerald-600" /> : <Copy className="h-3.5 w-3.5" />}
                    </button>
                    <button
                      type="button"
                      onClick={() => startEdit(e)}
                      title="Edit answer"
                      className="rounded-lg p-1.5 text-zinc-400 hover:bg-zinc-100 hover:text-zinc-800 dark:hover:bg-zinc-800 dark:hover:text-zinc-200"
                    >
                      <Pencil className="h-3.5 w-3.5" />
                    </button>
                    <button
                      type="button"
                      onClick={() => removeEntry(e.id)}
                      title="Delete answer"
                      className="rounded-lg p-1.5 text-zinc-400 hover:bg-rose-50 hover:text-rose-600 dark:hover:bg-rose-950/40"
                    >
                      <Trash2 className="h-3.5 w-3.5" />
                    </button>
                  </div>
                </div>
              )}
            </div>
          );
        })}
        {entries.length === 0 && (
          <div className="rounded-xl border border-dashed border-zinc-300 p-8 text-center text-xs text-zinc-500 dark:border-zinc-700">
            No saved answers yet. Click any <strong>Quick Starter ATS Question</strong> above and use{" "}
            <strong>Draft with AI</strong> to populate your library in seconds.
          </div>
        )}
      </div>
    </div>
  );
}
