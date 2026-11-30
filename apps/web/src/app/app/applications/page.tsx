"use client";

import { useEffect, useState } from "react";
import { Calendar, Download, ExternalLink, FileText, Save, Trash2 } from "lucide-react";
import { apiFetch, apiFetchBlob } from "@/lib/api";

interface ApplicationRow {
  match_id: string;
  kit_id?: string | null;
  has_cover_letter?: boolean;
  company: string;
  role: string;
  location: string;
  ats_provider: string;
  apply_url?: string;
  status: string;
  overall_score: number;
  notes?: string;
  next_followup_at?: string | null;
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
  { title: "Applied", statuses: ["SUBMITTED", "QUEUED", "SUBMITTING"] },
  { title: "Assessment & Interview", statuses: ["ASSESSMENT", "INTERVIEW", "OFFER"] },
  { title: "Closed", statuses: ["REJECTED", "FAILED_REFUNDED", "SKIPPED"] },
];

export default function ApplicationsKanbanPage() {
  const [rows, setRows] = useState<ApplicationRow[]>([]);
  const [editingId, setEditingId] = useState<string | null>(null);
  const [noteDraft, setNoteDraft] = useState("");
  const [followupDraft, setFollowupDraft] = useState("");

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

  const saveDetails = async (matchId: string) => {
    await apiFetch(`/api/v1/applications/${matchId}`, {
      method: "PATCH",
      body: JSON.stringify({
        notes: noteDraft,
        next_followup_at: followupDraft ? new Date(followupDraft).toISOString() : undefined,
      }),
    });
    setEditingId(null);
    load();
  };

  const removeApp = async (matchId: string, company: string) => {
    if (!window.confirm(`Remove ${company} from your tracker?`)) return;
    await apiFetch(`/api/v1/applications/${matchId}`, { method: "DELETE" });
    setRows((prev) => prev.filter((r) => r.match_id !== matchId));
  };

  const exportCsv = async () => {
    const blob = await apiFetchBlob("/api/v1/applications/export.csv");
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = "smartresume_applications.csv";
    a.click();
    URL.revokeObjectURL(url);
  };

  const downloadKitPdf = async (kitId: string, company: string) => {
    const blob = await apiFetchBlob(`/api/v1/kits/${kitId}/download?format=pdf`);
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = `resume_${company.toLowerCase().replace(/[^a-z0-9]+/g, "_")}.pdf`;
    a.click();
    URL.revokeObjectURL(url);
  };

  return (
    <div className="mx-auto max-w-7xl space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-2xl font-bold">Application Kanban Pipeline</h1>
          <p className="text-sm text-zinc-500">
            Track stages, follow-up dates, notes, tailored PDFs, and export your full history anytime.
          </p>
        </div>
        <button
          type="button"
          onClick={exportCsv}
          className="inline-flex items-center gap-1.5 rounded-full border border-zinc-300 bg-white px-4 py-2 text-xs font-semibold hover:bg-zinc-50 dark:border-zinc-700 dark:bg-[#111114]"
        >
          <Download className="h-3.5 w-3.5" /> Export CSV
        </button>
      </div>

      <div className="grid gap-4 md:grid-cols-2 xl:grid-cols-4">
        {COLUMNS.map((col) => {
          const cards = rows.filter((r) => col.statuses.includes(r.status));
          return (
            <div
              key={col.title}
              className="rounded-xl border border-zinc-200 bg-zinc-50/70 p-4 dark:border-zinc-800 dark:bg-[#111114]/50"
            >
              <div className="mb-3 flex items-center justify-between">
                <h2 className="text-sm font-bold">{col.title}</h2>
                <span className="rounded-full bg-white px-2.5 py-0.5 text-xs font-semibold dark:bg-zinc-800">
                  {cards.length}
                </span>
              </div>
              <div className="space-y-3">
                {cards.map((card) => (
                  <div
                    key={card.match_id}
                    className="space-y-2 rounded-xl border border-zinc-200 bg-white p-3.5 shadow-xs dark:border-zinc-800 dark:bg-[#09090b]"
                  >
                    <div className="flex items-start justify-between gap-2">
                      <div className="min-w-0">
                        <div className="truncate text-sm font-bold">{card.company}</div>
                        <div className="truncate text-xs text-zinc-600 dark:text-zinc-300">{card.role}</div>
                      </div>
                      <button
                        type="button"
                        onClick={() => removeApp(card.match_id, card.company)}
                        title="Delete application"
                        className="rounded p-1 text-zinc-400 hover:bg-rose-50 hover:text-rose-600 dark:hover:bg-rose-950/40"
                      >
                        <Trash2 className="h-3.5 w-3.5" />
                      </button>
                    </div>

                    <div className="flex items-center justify-between text-[11px] text-zinc-500">
                      <span>{card.overall_score}/100 match</span>
                      <span className="uppercase">{card.ats_provider}</span>
                    </div>

                    {/* Quick Action Links: Portal + Tailored PDF + Notes */}
                    <div className="flex flex-wrap gap-1.5 text-[11px]">
                      {card.apply_url && (
                        <a
                          href={card.apply_url}
                          target="_blank"
                          rel="noreferrer"
                          className="inline-flex items-center gap-1 rounded-full border border-zinc-200 px-2 py-0.5 font-medium hover:border-indigo-400 dark:border-zinc-700"
                        >
                          Portal <ExternalLink className="h-3 w-3" />
                        </a>
                      )}
                      {card.kit_id && (
                        <button
                          type="button"
                          onClick={() => downloadKitPdf(card.kit_id!, card.company)}
                          className="inline-flex items-center gap-1 rounded-full bg-indigo-50 px-2 py-0.5 font-semibold text-indigo-700 hover:bg-indigo-100 dark:bg-indigo-950/60 dark:text-indigo-300"
                        >
                          <FileText className="h-3 w-3" /> PDF
                        </button>
                      )}
                      <button
                        type="button"
                        onClick={() => {
                          if (editingId === card.match_id) {
                            setEditingId(null);
                          } else {
                            setEditingId(card.match_id);
                            setNoteDraft(card.notes || "");
                            setFollowupDraft(card.next_followup_at ? card.next_followup_at.slice(0, 10) : "");
                          }
                        }}
                        className="inline-flex items-center gap-1 rounded-full border border-zinc-200 px-2 py-0.5 font-medium hover:border-indigo-400 dark:border-zinc-700"
                      >
                        <Calendar className="h-3 w-3" /> Notes
                      </button>
                    </div>

                    {card.next_followup_at && (
                      <div className="text-[11px] font-medium text-amber-700 dark:text-amber-400">
                        Follow-up: {new Date(card.next_followup_at).toLocaleDateString()}
                      </div>
                    )}
                    {card.notes && editingId !== card.match_id && (
                      <p className="rounded-lg bg-zinc-50 p-2 text-[11px] text-zinc-600 dark:bg-[#111114] dark:text-zinc-300">
                        {card.notes}
                      </p>
                    )}

                    {editingId === card.match_id && (
                      <div className="space-y-2 rounded-lg border border-indigo-200 bg-indigo-50/40 p-2 dark:border-indigo-900 dark:bg-indigo-950/20">
                        <input
                          type="date"
                          value={followupDraft}
                          onChange={(e) => setFollowupDraft(e.target.value)}
                          className="w-full rounded border border-zinc-300 bg-white px-2 py-1 text-xs dark:border-zinc-700 dark:bg-[#111114]"
                        />
                        <textarea
                          rows={2}
                          value={noteDraft}
                          onChange={(e) => setNoteDraft(e.target.value)}
                          placeholder="Recruiter name, referral, interview notes..."
                          className="w-full rounded border border-zinc-300 bg-white p-1.5 text-xs dark:border-zinc-700 dark:bg-[#111114]"
                        />
                        <button
                          type="button"
                          onClick={() => saveDetails(card.match_id)}
                          className="inline-flex items-center gap-1 rounded-full bg-zinc-950 px-3 py-1 text-[11px] font-medium text-white dark:bg-white dark:text-zinc-950"
                        >
                          <Save className="h-3 w-3" /> Save
                        </button>
                      </div>
                    )}

                    <select
                      value={card.status}
                      onChange={(e) => changeStatus(card.match_id, e.target.value)}
                      className="w-full rounded-lg border border-zinc-200 bg-transparent px-2 py-1 text-xs dark:border-zinc-700"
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
