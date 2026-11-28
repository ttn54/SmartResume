"use client";

import { useEffect, useState } from "react";
import { Check, ChevronDown, ChevronUp, Copy, Mail, Send, Sparkles } from "lucide-react";
import { apiFetch } from "@/lib/api";

interface InboxData {
  inbox_alias: string;
  forwards_to: string;
  webhook_configured?: boolean;
  messages: Array<{
    id: string;
    sender: string;
    subject: string;
    body_snippet: string;
    classification: string;
    draft_reply?: string;
    forwarded_at: string | null;
    received_at: string;
  }>;
}

export default function InboxPage() {
  const [data, setData] = useState<InboxData | null>(null);
  const [showSandbox, setShowSandbox] = useState(false);
  const [simulating, setSimulating] = useState(false);
  const [copiedId, setCopiedId] = useState<string | null>(null);

  const load = () => {
    apiFetch<InboxData>("/api/v1/inbox").then(setData).catch(() => undefined);
  };

  useEffect(() => {
    load();
  }, []);

  const simulate = async () => {
    setSimulating(true);
    try {
      await apiFetch("/api/v1/inbox/simulate-reply", {
        method: "POST",
        body: JSON.stringify({}),
      });
      load();
    } finally {
      setSimulating(false);
    }
  };

  const copyText = async (id: string, text: string) => {
    await navigator.clipboard.writeText(text);
    setCopiedId(id);
    setTimeout(() => setCopiedId(null), 1800);
  };

  return (
    <div className="mx-auto max-w-5xl space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-2xl font-bold">Dedicated Smart Reply Inbox</h1>
          <p className="text-sm text-slate-500">
            Employer replies &amp; verification codes forward automatically to your email while AI updates your Kanban and drafts replies.
          </p>
        </div>
        <button
          type="button"
          onClick={() => setShowSandbox((v) => !v)}
          className="inline-flex items-center gap-1.5 rounded-full border border-slate-200 bg-white px-4 py-2 text-xs font-semibold text-slate-700 hover:bg-slate-50 dark:border-slate-700 dark:bg-slate-900 dark:text-slate-200"
        >
          Sandbox / Test Mode
          {showSandbox ? <ChevronUp className="h-3.5 w-3.5" /> : <ChevronDown className="h-3.5 w-3.5" />}
        </button>
      </div>

      {data && (
        <div className="rounded-2xl border border-indigo-200 bg-indigo-50/70 p-4 text-sm dark:border-indigo-900 dark:bg-indigo-950/30">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div className="flex items-center gap-2 font-semibold">
              <Mail className="h-4 w-4 text-indigo-600" />
              Alias: <code className="font-mono-code">{data.inbox_alias}</code>
              <button
                type="button"
                onClick={() => copyText("alias", data.inbox_alias)}
                className="rounded-full bg-white px-2.5 py-0.5 text-[11px] font-semibold text-indigo-700 shadow-2xs dark:bg-slate-900 dark:text-indigo-300"
              >
                {copiedId === "alias" ? "Copied ✓" : "Copy Alias"}
              </button>
            </div>
            <span
              className={`rounded-full px-2.5 py-0.5 text-[11px] font-bold ${
                data.webhook_configured
                  ? "bg-emerald-100 text-emerald-700 dark:bg-emerald-950 dark:text-emerald-300"
                  : "bg-amber-100 text-amber-800 dark:bg-amber-950 dark:text-amber-300"
              }`}
            >
              {data.webhook_configured ? "Live Inbound Webhook Active" : "Inbound Webhook Ready (Configure Secret)"}
            </span>
          </div>
          <div className="mt-1 text-xs text-slate-600 dark:text-slate-300">
            Pass-through forwarding target → <strong>{data.forwards_to}</strong> · Endpoint:{" "}
            <code>POST /api/v1/inbox/webhook/inbound</code> (Cloudflare Email Routing / Resend Inbound + HMAC)
          </div>
        </div>
      )}

      {showSandbox && (
        <div className="flex flex-wrap items-center justify-between gap-3 rounded-2xl border border-dashed border-amber-300 bg-amber-50/50 p-4 text-xs dark:border-amber-900 dark:bg-amber-950/20">
          <div>
            <strong>Sandbox Mode:</strong> Test AI classification, Kanban auto-sync, and AI reply drafting with a sample recruiter invite.
          </div>
          <button
            type="button"
            onClick={simulate}
            disabled={simulating}
            className="btn-brand inline-flex items-center gap-1.5 rounded-full px-4 py-1.5 text-xs font-semibold text-white"
          >
            <Send className="h-3.5 w-3.5" />
            {simulating ? "Simulating..." : "Send Sample Interview Invite"}
          </button>
        </div>
      )}

      <div className="space-y-3">
        {data?.messages.map((m) => (
          <div
            key={m.id}
            className="space-y-3 rounded-2xl border border-slate-200 bg-white p-5 dark:border-slate-800 dark:bg-slate-900"
          >
            <div className="flex flex-wrap items-center justify-between gap-2">
              <div className="font-bold">{m.subject}</div>
              <span className="rounded-full bg-indigo-100 px-3 py-0.5 text-xs font-bold text-indigo-700 dark:bg-indigo-950 dark:text-indigo-300">
                {m.classification}
              </span>
            </div>
            <div className="text-xs text-slate-500">
              From: {m.sender} · {new Date(m.received_at).toLocaleString()} · Forwarded ✓
            </div>
            <p className="text-sm text-slate-600 dark:text-slate-300">{m.body_snippet}</p>

            {m.draft_reply && (
              <div className="rounded-xl border border-emerald-200 bg-emerald-50/50 p-3.5 text-xs dark:border-emerald-900 dark:bg-emerald-950/20">
                <div className="mb-1.5 flex items-center justify-between">
                  <span className="inline-flex items-center gap-1 font-bold text-emerald-700 dark:text-emerald-400">
                    <Sparkles className="h-3.5 w-3.5" /> Suggested AI Reply Draft
                  </span>
                  <button
                    type="button"
                    onClick={() => copyText(m.id, m.draft_reply || "")}
                    className="inline-flex items-center gap-1 rounded-full bg-white px-2.5 py-1 text-[11px] font-semibold text-emerald-700 shadow-2xs dark:bg-slate-900 dark:text-emerald-300"
                  >
                    {copiedId === m.id ? <Check className="h-3 w-3" /> : <Copy className="h-3 w-3" />}
                    {copiedId === m.id ? "Copied" : "Copy Reply"}
                  </button>
                </div>
                <pre className="whitespace-pre-wrap font-sans text-slate-700 dark:text-slate-200">{m.draft_reply}</pre>
              </div>
            )}
          </div>
        ))}
        {data && data.messages.length === 0 && (
          <div className="rounded-2xl border border-dashed border-slate-300 p-8 text-center text-sm text-slate-500 dark:border-slate-700">
            No employer replies yet. Use your Smart Inbox alias on job applications or open{" "}
            <strong>Sandbox / Test Mode</strong> above to test automatic triage and AI reply drafts.
          </div>
        )}
      </div>
    </div>
  );
}
