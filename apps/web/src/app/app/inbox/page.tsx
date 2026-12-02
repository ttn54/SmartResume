"use client";

import { useEffect, useMemo, useState } from "react";
import {
  Check,
  ChevronDown,
  ChevronUp,
  Copy,
  ExternalLink,
  Loader2,
  Mail,
  Pencil,
  RefreshCw,
  Save,
  Search,
  Send,
  Sparkles,
  Trash2,
} from "lucide-react";
import { apiFetch } from "@/lib/api";

interface InboxMessage {
  id: string;
  match_id?: string | null;
  sender: string;
  subject: string;
  body_snippet: string;
  classification: string;
  draft_reply?: string;
  forwarded_at: string | null;
  received_at: string;
}

interface InboxData {
  inbox_alias: string;
  forwards_to: string;
  webhook_configured?: boolean;
  messages: InboxMessage[];
}

const TAG_FILTERS = [
  "ALL",
  "INTERVIEW_INVITE",
  "ASSESSMENT",
  "OFFER",
  "FOLLOW_UP",
  "REJECTION",
  "CONFIRMATION",
] as const;

const TAG_COLORS: Record<string, string> = {
  INTERVIEW_INVITE: "border-emerald-500/30 bg-emerald-500/10 text-emerald-700 dark:text-emerald-400",
  OFFER: "border-emerald-500/40 bg-emerald-500/15 text-emerald-800 dark:text-emerald-300",
  ASSESSMENT: "border-indigo-500/30 bg-indigo-500/10 text-indigo-700 dark:text-indigo-300",
  FOLLOW_UP: "border-amber-500/30 bg-amber-500/10 text-amber-700 dark:text-amber-300",
  REJECTION: "border-rose-500/30 bg-rose-500/10 text-rose-700 dark:text-rose-300",
  CONFIRMATION: "border-zinc-300 bg-zinc-100 text-zinc-700 dark:border-zinc-700 dark:bg-zinc-800 dark:text-zinc-300",
};

export default function InboxPage() {
  const [data, setData] = useState<InboxData | null>(null);
  const [showTriageForm, setShowTriageForm] = useState(false);
  const [senderInput, setSenderInput] = useState("");
  const [subjectInput, setSubjectInput] = useState("");
  const [bodyInput, setBodyInput] = useState("");
  const [triaging, setTriaging] = useState(false);
  const [simulating, setSimulating] = useState(false);
  const [statusMsg, setStatusMsg] = useState("");
  const [isError, setIsError] = useState(false);

  const [tagFilter, setTagFilter] = useState<string>("ALL");
  const [searchQuery, setSearchQuery] = useState("");
  const [copiedId, setCopiedId] = useState<string | null>(null);

  // Per-message AI draft controls
  const [editingDraftId, setEditingDraftId] = useState<string | null>(null);
  const [draftEdits, setDraftEdits] = useState<Record<string, string>>({});
  const [draftTone, setDraftTone] = useState<Record<string, "professional" | "enthusiastic" | "concise">>({});
  const [draftHint, setDraftHint] = useState<Record<string, string>>({});
  const [regenId, setRegenId] = useState<string | null>(null);
  const [savingDraftId, setSavingDraftId] = useState<string | null>(null);
  const [deletingId, setDeletingId] = useState<string | null>(null);

  const load = () => {
    apiFetch<InboxData>("/api/v1/inbox").then(setData).catch(() => undefined);
  };

  useEffect(() => {
    load();
  }, []);

  const triageRealEmail = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!senderInput.trim() || !subjectInput.trim() || !bodyInput.trim()) return;
    setTriaging(true);
    setStatusMsg("");
    setIsError(false);
    try {
      const res = await apiFetch<{
        classification: string;
        kanban_updated_to?: string | null;
        linked_company?: string | null;
      }>("/api/v1/inbox/triage", {
        method: "POST",
        body: JSON.stringify({
          sender: senderInput.trim(),
          subject: subjectInput.trim(),
          body: bodyInput.trim(),
        }),
      });
      setSenderInput("");
      setSubjectInput("");
      setBodyInput("");
      setShowTriageForm(false);
      const syncNote =
        res.kanban_updated_to && res.linked_company
          ? ` and updated ${res.linked_company} on Applications Kanban to ${res.kanban_updated_to}`
          : "";
      setStatusMsg(`Triaged as ${res.classification}${syncNote} and generated an AI reply draft.`);
      load();
    } catch (err) {
      setIsError(true);
      setStatusMsg(err instanceof Error ? err.message : "Failed to triage email");
    } finally {
      setTriaging(false);
    }
  };

  const simulateSample = async () => {
    setSimulating(true);
    setStatusMsg("");
    setIsError(false);
    try {
      await apiFetch("/api/v1/inbox/simulate-reply", {
        method: "POST",
        body: JSON.stringify({}),
      });
      setStatusMsg("Added sample recruiter interview invite with AI draft reply.");
      load();
    } catch (err) {
      setIsError(true);
      setStatusMsg(err instanceof Error ? err.message : "Simulation failed");
    } finally {
      setSimulating(false);
    }
  };

  const regenerateDraft = async (msg: InboxMessage) => {
    setRegenId(msg.id);
    setStatusMsg("");
    setIsError(false);
    try {
      const tone = draftTone[msg.id] || "professional";
      const instruction = draftHint[msg.id] || "";
      const res = await apiFetch<{ draft_reply: string }>(`/api/v1/inbox/${msg.id}/regenerate-draft`, {
        method: "POST",
        body: JSON.stringify({ tone, instruction }),
      });
      setData((prev) =>
        prev
          ? {
              ...prev,
              messages: prev.messages.map((m) =>
                m.id === msg.id ? { ...m, draft_reply: res.draft_reply } : m
              ),
            }
          : prev
      );
      setDraftEdits((prev) => ({ ...prev, [msg.id]: res.draft_reply }));
      setStatusMsg(`Regenerated ${tone} AI reply draft.`);
    } catch (err) {
      setIsError(true);
      setStatusMsg(err instanceof Error ? err.message : "Failed to regenerate reply draft");
    } finally {
      setRegenId(null);
    }
  };

  const saveDraftEdit = async (msgId: string) => {
    const text = (draftEdits[msgId] || "").trim();
    if (!text) return;
    setSavingDraftId(msgId);
    try {
      const res = await apiFetch<{ draft_reply: string }>(`/api/v1/inbox/${msgId}/draft`, {
        method: "PATCH",
        body: JSON.stringify({ draft_reply: text }),
      });
      setData((prev) =>
        prev
          ? {
              ...prev,
              messages: prev.messages.map((m) =>
                m.id === msgId ? { ...m, draft_reply: res.draft_reply } : m
              ),
            }
          : prev
      );
      setEditingDraftId(null);
      setStatusMsg("Saved reply draft.");
    } catch (err) {
      setIsError(true);
      setStatusMsg(err instanceof Error ? err.message : "Failed to save draft");
    } finally {
      setSavingDraftId(null);
    }
  };

  const deleteMessage = async (msgId: string) => {
    setDeletingId(msgId);
    try {
      await apiFetch(`/api/v1/inbox/${msgId}`, { method: "DELETE" });
      setData((prev) =>
        prev ? { ...prev, messages: prev.messages.filter((m) => m.id !== msgId) } : prev
      );
    } finally {
      setDeletingId(null);
    }
  };

  const copyText = async (id: string, text: string) => {
    await navigator.clipboard.writeText(text);
    setCopiedId(id);
    setTimeout(() => setCopiedId(null), 1800);
  };

  const messages = data?.messages || [];
  const filteredMessages = useMemo(() => {
    const q = searchQuery.trim().toLowerCase();
    return messages.filter((m) => {
      if (tagFilter !== "ALL" && m.classification !== tagFilter) return false;
      if (q && !`${m.sender} ${m.subject} ${m.body_snippet}`.toLowerCase().includes(q)) return false;
      return true;
    });
  }, [messages, tagFilter, searchQuery]);

  return (
    <div className="mx-auto max-w-5xl space-y-5">
      <div className="flex flex-wrap items-end justify-between gap-3 border-b border-zinc-200 pb-4 dark:border-zinc-800">
        <div>
          <h1 className="text-xl font-semibold tracking-tight text-zinc-950 dark:text-white">
            Smart Reply Inbox
          </h1>
          <p className="mt-0.5 text-xs text-zinc-500 dark:text-zinc-400">
            Triage recruiter emails, auto-update your Applications Kanban board, and generate tailored AI reply drafts.
          </p>
        </div>
        <div className="flex flex-wrap items-center gap-2">
          <button
            type="button"
            onClick={simulateSample}
            disabled={simulating}
            className="inline-flex items-center gap-1.5 rounded-lg border border-zinc-300 bg-white px-3 py-1.5 text-xs font-medium text-zinc-700 hover:bg-zinc-50 disabled:opacity-50 dark:border-zinc-700 dark:bg-zinc-900 dark:text-zinc-200 dark:hover:bg-zinc-800"
          >
            {simulating ? <Loader2 className="h-3.5 w-3.5 animate-spin" /> : <Sparkles className="h-3.5 w-3.5" />}
            Sample Invite
          </button>
          <button
            type="button"
            onClick={() => setShowTriageForm((v) => !v)}
            className="btn-brand inline-flex items-center gap-1.5 rounded-lg px-3.5 py-1.5 text-xs font-medium text-white"
          >
            <Send className="h-3.5 w-3.5" />
            Paste &amp; Triage Email
            {showTriageForm ? <ChevronUp className="h-3.5 w-3.5" /> : <ChevronDown className="h-3.5 w-3.5" />}
          </button>
        </div>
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

      {data && (
        <div className="rounded-xl border border-zinc-200 bg-white p-4 text-xs dark:border-zinc-800 dark:bg-[#111114]">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div className="flex flex-wrap items-center gap-2 font-medium text-zinc-900 dark:text-zinc-100">
              <Mail className="h-4 w-4 text-zinc-500" />
              <span>Smart Alias:</span>
              <code className="rounded bg-zinc-100 px-2 py-0.5 font-mono-code text-[11px] dark:bg-zinc-800">
                {data.inbox_alias}
              </code>
              <button
                type="button"
                onClick={() => copyText("alias", data.inbox_alias)}
                className="rounded-md border border-zinc-200 bg-zinc-50 px-2 py-0.5 text-[11px] font-medium text-zinc-700 hover:bg-zinc-100 dark:border-zinc-700 dark:bg-zinc-900 dark:text-zinc-300"
              >
                {copiedId === "alias" ? "Copied" : "Copy"}
              </button>
            </div>
            <span
              className={`rounded-md border px-2 py-0.5 text-[11px] font-medium ${
                data.webhook_configured
                  ? "border-emerald-500/30 bg-emerald-500/10 text-emerald-700 dark:text-emerald-400"
                  : "border-zinc-200 bg-zinc-50 text-zinc-600 dark:border-zinc-700 dark:bg-zinc-900 dark:text-zinc-400"
              }`}
            >
              {data.webhook_configured
                ? "Auto-Inbound Webhook Active"
                : "Manual Paste Active (Optional MX Webhook Ready)"}
            </span>
          </div>
          <div className="mt-1.5 text-[11px] text-zinc-500">
            Forwards to <strong>{data.forwards_to}</strong> · Webhook endpoint:{" "}
            <code>POST /api/v1/inbox/webhook/inbound</code> (Cloudflare Email Routing / Resend Inbound + HMAC)
          </div>
        </div>
      )}

      {showTriageForm && (
        <form
          onSubmit={triageRealEmail}
          className="space-y-3 rounded-xl border border-zinc-300 bg-white p-5 shadow-2xs dark:border-zinc-700 dark:bg-[#111114]"
        >
          <div className="text-xs font-semibold text-zinc-900 dark:text-white">
            Paste Any Recruiter Email for Instant AI Triage, Kanban Sync &amp; Custom Reply Draft
          </div>
          <div className="grid gap-3 md:grid-cols-2">
            <input
              required
              value={senderInput}
              onChange={(e) => setSenderInput(e.target.value)}
              placeholder="From (e.g. recruiter@brave.com)"
              className="rounded-lg border border-zinc-300 bg-transparent px-3 py-2 text-xs dark:border-zinc-700"
            />
            <input
              required
              value={subjectInput}
              onChange={(e) => setSubjectInput(e.target.value)}
              placeholder="Subject (e.g. Next steps: SWE Intern Interview at Brave)"
              className="rounded-lg border border-zinc-300 bg-transparent px-3 py-2 text-xs dark:border-zinc-700"
            />
          </div>
          <textarea
            required
            rows={4}
            value={bodyInput}
            onChange={(e) => setBodyInput(e.target.value)}
            placeholder="Paste the recruiter email body here..."
            className="w-full rounded-lg border border-zinc-300 bg-transparent p-3 text-xs leading-relaxed dark:border-zinc-700"
          />
          <button
            type="submit"
            disabled={triaging}
            className="btn-brand inline-flex items-center gap-1.5 rounded-lg px-4 py-2 text-xs font-medium text-white disabled:opacity-50"
          >
            {triaging ? <Loader2 className="h-3.5 w-3.5 animate-spin" /> : <Sparkles className="h-3.5 w-3.5" />}
            {triaging ? "Classifying & Drafting..." : "Classify & Generate AI Reply"}
          </button>
        </form>
      )}

      {/* Filter & Search Bar */}
      {messages.length > 0 && (
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div className="flex flex-wrap items-center gap-1.5">
            {TAG_FILTERS.map((tag) => {
              const count = tag === "ALL" ? messages.length : messages.filter((m) => m.classification === tag).length;
              if (tag !== "ALL" && count === 0) return null;
              const active = tagFilter === tag;
              return (
                <button
                  key={tag}
                  type="button"
                  onClick={() => setTagFilter(tag)}
                  className={`rounded-md border px-2.5 py-1 text-[11px] font-medium transition ${
                    active
                      ? "border-zinc-900 bg-zinc-950 text-white dark:border-white dark:bg-white dark:text-zinc-950"
                      : "border-zinc-200 bg-white text-zinc-600 hover:bg-zinc-50 dark:border-zinc-800 dark:bg-zinc-900 dark:text-zinc-300"
                  }`}
                >
                  {tag.replace("_", " ")} ({count})
                </button>
              );
            })}
          </div>
          <div className="relative w-full sm:w-64">
            <Search className="pointer-events-none absolute left-2.5 top-2 h-3.5 w-3.5 text-zinc-400" />
            <input
              value={searchQuery}
              onChange={(e) => setSearchQuery(e.target.value)}
              placeholder="Search sender, subject..."
              className="w-full rounded-lg border border-zinc-200 bg-white py-1.5 pl-8 pr-3 text-xs dark:border-zinc-800 dark:bg-zinc-900"
            />
          </div>
        </div>
      )}

      <div className="space-y-3">
        {filteredMessages.map((m) => {
          const isEditing = editingDraftId === m.id;
          const draftText = isEditing ? (draftEdits[m.id] ?? m.draft_reply ?? "") : (m.draft_reply || "");
          const mailtoHref = `mailto:${encodeURIComponent(m.sender)}?subject=${encodeURIComponent(
            m.subject.toLowerCase().startsWith("re:") ? m.subject : `Re: ${m.subject}`
          )}&body=${encodeURIComponent(draftText)}`;
          return (
            <div
              key={m.id}
              className="space-y-3 rounded-xl border border-zinc-200 bg-white p-5 dark:border-zinc-800 dark:bg-[#111114]"
            >
              <div className="flex flex-wrap items-start justify-between gap-2">
                <div className="min-w-0">
                  <div className="text-sm font-semibold text-zinc-950 dark:text-white">{m.subject}</div>
                  <div className="mt-0.5 text-xs text-zinc-500">
                    From: <span className="font-medium text-zinc-700 dark:text-zinc-300">{m.sender}</span> ·{" "}
                    {new Date(m.received_at).toLocaleString()}
                    {m.match_id && (
                      <span className="ml-2 rounded bg-emerald-500/10 px-1.5 py-0.5 text-[10px] font-medium text-emerald-700 dark:text-emerald-400">
                        Kanban Synced
                      </span>
                    )}
                  </div>
                </div>
                <div className="flex items-center gap-2">
                  <span
                    className={`rounded-md border px-2 py-0.5 text-[10px] font-semibold uppercase ${
                      TAG_COLORS[m.classification] ||
                      "border-zinc-200 bg-zinc-100 text-zinc-700 dark:border-zinc-700 dark:bg-zinc-800 dark:text-zinc-300"
                    }`}
                  >
                    {m.classification.replace("_", " ")}
                  </span>
                  <button
                    type="button"
                    onClick={() => deleteMessage(m.id)}
                    disabled={deletingId === m.id}
                    title="Delete message"
                    className="rounded-md p-1 text-zinc-400 hover:bg-rose-50 hover:text-rose-600 dark:hover:bg-rose-950/40"
                  >
                    {deletingId === m.id ? <Loader2 className="h-3.5 w-3.5 animate-spin" /> : <Trash2 className="h-3.5 w-3.5" />}
                  </button>
                </div>
              </div>

              <p className="whitespace-pre-wrap text-xs leading-relaxed text-zinc-600 dark:text-zinc-300">
                {m.body_snippet}
              </p>

              {/* AI Reply Draft Workspace */}
              <div className="space-y-2.5 rounded-xl border border-zinc-200 bg-zinc-50/70 p-3.5 text-xs dark:border-zinc-800 dark:bg-zinc-950/50">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <span className="inline-flex items-center gap-1.5 font-semibold text-zinc-800 dark:text-zinc-200">
                    <Sparkles className="h-3.5 w-3.5 text-emerald-600 dark:text-emerald-400" /> AI Reply Draft
                  </span>
                  <div className="flex flex-wrap items-center gap-1.5">
                    <select
                      value={draftTone[m.id] || "professional"}
                      onChange={(e) =>
                        setDraftTone((prev) => ({
                          ...prev,
                          [m.id]: e.target.value as "professional" | "enthusiastic" | "concise",
                        }))
                      }
                      className="rounded-md border border-zinc-300 bg-white px-2 py-1 text-[11px] dark:border-zinc-700 dark:bg-zinc-900"
                    >
                      <option value="professional">Professional</option>
                      <option value="enthusiastic">Enthusiastic</option>
                      <option value="concise">Concise</option>
                    </select>
                    <button
                      type="button"
                      onClick={() => regenerateDraft(m)}
                      disabled={regenId === m.id}
                      className="inline-flex items-center gap-1 rounded-md border border-zinc-300 bg-white px-2.5 py-1 text-[11px] font-medium text-zinc-700 hover:bg-zinc-100 disabled:opacity-50 dark:border-zinc-700 dark:bg-zinc-900 dark:text-zinc-200"
                    >
                      {regenId === m.id ? (
                        <Loader2 className="h-3 w-3 animate-spin" />
                      ) : (
                        <RefreshCw className="h-3 w-3" />
                      )}
                      {draftText ? "Regenerate" : "Generate AI Draft"}
                    </button>
                    {draftText && (
                      <>
                        <button
                          type="button"
                          onClick={() => {
                            if (isEditing) {
                              setEditingDraftId(null);
                            } else {
                              setDraftEdits((prev) => ({ ...prev, [m.id]: m.draft_reply || "" }));
                              setEditingDraftId(m.id);
                            }
                          }}
                          className="inline-flex items-center gap-1 rounded-md border border-zinc-300 bg-white px-2.5 py-1 text-[11px] font-medium text-zinc-700 hover:bg-zinc-100 dark:border-zinc-700 dark:bg-zinc-900 dark:text-zinc-200"
                        >
                          <Pencil className="h-3 w-3" /> {isEditing ? "Cancel" : "Edit"}
                        </button>
                        <button
                          type="button"
                          onClick={() => copyText(m.id, draftText)}
                          className="inline-flex items-center gap-1 rounded-md bg-zinc-950 px-2.5 py-1 text-[11px] font-medium text-white hover:bg-zinc-800 dark:bg-white dark:text-zinc-950"
                        >
                          {copiedId === m.id ? <Check className="h-3 w-3" /> : <Copy className="h-3 w-3" />}
                          {copiedId === m.id ? "Copied" : "Copy"}
                        </button>
                        <a
                          href={mailtoHref}
                          className="inline-flex items-center gap-1 rounded-md border border-emerald-500/30 bg-emerald-500/10 px-2.5 py-1 text-[11px] font-medium text-emerald-700 hover:bg-emerald-500/20 dark:text-emerald-300"
                        >
                          <ExternalLink className="h-3 w-3" /> Open in Mail
                        </a>
                      </>
                    )}
                  </div>
                </div>

                <input
                  value={draftHint[m.id] || ""}
                  onChange={(e) => setDraftHint((prev) => ({ ...prev, [m.id]: e.target.value }))}
                  placeholder="Optional custom note before regenerating (e.g. Available Thu/Fri 1-4pm PT, ask about team tech stack)"
                  className="w-full rounded-md border border-zinc-200 bg-white px-2.5 py-1.5 text-[11px] dark:border-zinc-800 dark:bg-zinc-900"
                />

                {isEditing ? (
                  <div className="space-y-2">
                    <textarea
                      rows={5}
                      value={draftText}
                      onChange={(e) => setDraftEdits((prev) => ({ ...prev, [m.id]: e.target.value }))}
                      className="w-full rounded-lg border border-zinc-300 bg-white p-2.5 font-sans text-xs leading-relaxed dark:border-zinc-700 dark:bg-zinc-900"
                    />
                    <button
                      type="button"
                      onClick={() => saveDraftEdit(m.id)}
                      disabled={savingDraftId === m.id}
                      className="btn-brand inline-flex items-center gap-1 rounded-md px-3 py-1.5 text-[11px] font-medium text-white"
                    >
                      {savingDraftId === m.id ? (
                        <Loader2 className="h-3 w-3 animate-spin" />
                      ) : (
                        <Save className="h-3 w-3" />
                      )}
                      Save Draft
                    </button>
                  </div>
                ) : draftText ? (
                  <pre className="whitespace-pre-wrap font-sans text-xs leading-relaxed text-zinc-700 dark:text-zinc-200">
                    {draftText}
                  </pre>
                ) : (
                  <p className="text-[11px] text-zinc-500">
                    No draft generated for this tag yet. Click <strong>Generate AI Draft</strong> above to draft a reply.
                  </p>
                )}
              </div>
            </div>
          );
        })}

        {data && filteredMessages.length === 0 && (
          <div className="rounded-xl border border-dashed border-zinc-300 p-10 text-center text-xs text-zinc-500 dark:border-zinc-700">
            {messages.length === 0 ? (
              <>
                No employer replies yet. Click <strong>Paste &amp; Triage Email</strong> above to classify any real
                recruiter email and draft a reply, or try <strong>Sample Invite</strong>.
              </>
            ) : (
              <>No messages match the current filter.</>
            )}
          </div>
        )}
      </div>
    </div>
  );
}
