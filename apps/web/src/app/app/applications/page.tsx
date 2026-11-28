"use client";

import { useEffect, useState } from "react";
import { apiFetch } from "@/lib/api";

interface ApplicationRow {
  match_id: string;
  company: string;
  role: string;
  location: string;
  ats_provider: string;
  status: string;
  overall_score: number;
  applied_at: string | null;
  latest_run: {
    id: string;
    tier: string;
    status: string;
    proof_key: string | null;
    error_message: string | null;
  } | null;
}

const COLUMNS = [
  { title: "Matched & Review", statuses: ["MATCHED", "PENDING_REVIEW", "NEEDS_USER_ACTION"] },
  { title: "Submitted", statuses: ["SUBMITTED", "QUEUED", "SUBMITTING"] },
  { title: "Assessment & Interview", statuses: ["ASSESSMENT", "INTERVIEW", "OFFER"] },
  { title: "Closed / Refunded", statuses: ["REJECTED", "FAILED_REFUNDED", "SKIPPED"] },
];

export default function ApplicationsKanbanPage() {
  const [rows, setRows] = useState<ApplicationRow[]>([]);

  const load = () => {
    apiFetch<ApplicationRow[]>("/api/v1/applications").then(setRows).catch(() => undefined);
  };

  useEffect(() => {
    load();
  }, []);

  const changeStatus = async (matchId: string, status: string) => {
    await apiFetch(`/api/v1/applications/${matchId}/status`, {
      method: "PATCH",
      body: JSON.stringify({ status }),
    });
    load();
  };

  return (
    <div className="mx-auto max-w-7xl space-y-6">
      <div>
        <h1 className="text-2xl font-bold">Application Kanban Pipeline</h1>
        <p className="text-sm text-slate-500">
          Auto-updated by your Smart Reply Inbox and backed by permanent read &amp; export ownership.
        </p>
      </div>

      <div className="grid gap-4 md:grid-cols-2 xl:grid-cols-4">
        {COLUMNS.map((col) => {
          const cards = rows.filter((r) => col.statuses.includes(r.status));
          return (
            <div
              key={col.title}
              className="rounded-2xl border border-slate-200 bg-slate-50/70 p-4 dark:border-slate-800 dark:bg-slate-900/50"
            >
              <div className="mb-3 flex items-center justify-between">
                <h2 className="text-sm font-bold">{col.title}</h2>
                <span className="rounded-full bg-white px-2.5 py-0.5 text-xs font-semibold dark:bg-slate-800">
                  {cards.length}
                </span>
              </div>
              <div className="space-y-3">
                {cards.map((card) => (
                  <div
                    key={card.match_id}
                    className="rounded-xl border border-slate-200 bg-white p-3.5 shadow-xs dark:border-slate-800 dark:bg-slate-950"
                  >
                    <div className="text-sm font-bold">{card.company}</div>
                    <div className="text-xs text-slate-600 dark:text-slate-300">{card.role}</div>
                    <div className="mt-2 flex items-center justify-between text-[11px] text-slate-500">
                      <span>{card.overall_score}/100</span>
                      <span className="uppercase">{card.ats_provider}</span>
                    </div>
                    {card.latest_run?.proof_key && (
                      <div className="mt-2 rounded-lg bg-emerald-50 px-2 py-1 text-[11px] text-emerald-700 dark:bg-emerald-950/60 dark:text-emerald-300">
                        ✓ Proof archived ({card.latest_run.tier})
                      </div>
                    )}
                    <select
                      value={card.status}
                      onChange={(e) => changeStatus(card.match_id, e.target.value)}
                      className="mt-2.5 w-full rounded-lg border border-slate-200 bg-transparent px-2 py-1 text-xs dark:border-slate-700"
                    >
                      {["MATCHED", "PENDING_REVIEW", "SUBMITTED", "ASSESSMENT", "INTERVIEW", "OFFER", "REJECTED", "NEEDS_USER_ACTION"].map(
                        (s) => (
                          <option key={s} value={s}>
                            {s}
                          </option>
                        )
                      )}
                    </select>
                  </div>
                ))}
              </div>
            </div>
          );
        })}
      </div>
    </div>
  );
}
