"use client";

import { useEffect, useState } from "react";
import { Mail, Send } from "lucide-react";
import { apiFetch } from "@/lib/api";

interface InboxData {
  inbox_alias: string;
  forwards_to: string;
  messages: Array<{
    id: string;
    sender: string;
    subject: string;
    body_snippet: string;
    classification: string;
    forwarded_at: string | null;
    received_at: string;
  }>;
}

export default function InboxPage() {
  const [data, setData] = useState<InboxData | null>(null);
  const [simulating, setSimulating] = useState(false);

  const load = () => {
    apiFetch<InboxData>("/api/v1/inbox").then(setData).catch(() => undefined);
  };

  useEffect(() => {
    load();
  }, []);

  const simulate = async () => {
    setSimulating(true);
    await apiFetch("/api/v1/inbox/simulate-reply", {
      method: "POST",
      body: JSON.stringify({}),
    });
    load();
    setSimulating(false);
  };

  return (
    <div className="mx-auto max-w-5xl space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-2xl font-bold">Dedicated Smart Reply Inbox</h1>
          <p className="text-sm text-slate-500">
            Every email &amp; verification code forwards immediately to your personal inbox while AI updates your Kanban.
          </p>
        </div>
        <button
          onClick={simulate}
          disabled={simulating}
          className="btn-brand inline-flex items-center gap-1.5 rounded-full px-5 py-2 text-xs font-semibold text-white"
        >
          <Send className="h-3.5 w-3.5" />
          {simulating ? "Simulating..." : "Simulate Stripe Interview Invite"}
        </button>
      </div>

      {data && (
        <div className="rounded-2xl border border-indigo-200 bg-indigo-50/70 p-4 text-sm dark:border-indigo-900 dark:bg-indigo-950/30">
          <div className="flex items-center gap-2 font-semibold">
            <Mail className="h-4 w-4 text-indigo-600" />
            Alias: <code className="font-mono-code">{data.inbox_alias}</code>
          </div>
          <div className="mt-1 text-xs text-slate-600 dark:text-slate-300">
            Instant pass-through forwarding enabled → <strong>{data.forwards_to}</strong>
          </div>
        </div>
      )}

      <div className="space-y-3">
        {data?.messages.map((m) => (
          <div
            key={m.id}
            className="rounded-2xl border border-slate-200 bg-white p-4 dark:border-slate-800 dark:bg-slate-900"
          >
            <div className="flex flex-wrap items-center justify-between gap-2">
              <div className="font-bold">{m.subject}</div>
              <span className="rounded-full bg-indigo-100 px-3 py-0.5 text-xs font-bold text-indigo-700 dark:bg-indigo-950 dark:text-indigo-300">
                {m.classification}
              </span>
            </div>
            <div className="mt-1 text-xs text-slate-500">
              From: {m.sender} · Forwarded ✓
            </div>
            <p className="mt-2 text-sm text-slate-600 dark:text-slate-300">{m.body_snippet}</p>
          </div>
        ))}
        {data && data.messages.length === 0 && (
          <div className="rounded-2xl border border-dashed border-slate-300 p-8 text-center text-sm text-slate-500 dark:border-slate-700">
            No employer replies yet. Click <strong>Simulate Stripe Interview Invite</strong> above to test AI reply triage &amp; auto-Kanban sync.
          </div>
        )}
      </div>
    </div>
  );
}
