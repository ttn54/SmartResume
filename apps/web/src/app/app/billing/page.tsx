"use client";

import { useEffect, useState } from "react";
import { ShieldCheck } from "lucide-react";
import { apiFetch } from "@/lib/api";

interface BillingSummary {
  plan_code: string;
  subscription_status: string;
  credit_balance: number;
  ledger: Array<{
    id: string;
    delta: number;
    tx_type: string;
    note: string;
    created_at: string;
  }>;
}

export default function BillingPage() {
  const [summary, setSummary] = useState<BillingSummary | null>(null);
  const [msg, setMsg] = useState("");

  const load = () => {
    apiFetch<BillingSummary>("/api/v1/billing/summary").then(setSummary).catch(() => undefined);
  };

  useEffect(() => {
    load();
  }, []);

  const switchPlan = async (planCode: string) => {
    await apiFetch("/api/v1/billing/plan", {
      method: "POST",
      body: JSON.stringify({ plan_code: planCode }),
    });
    setMsg(`Plan updated to ${planCode}!`);
    load();
  };

  const buyPack = async (packCode: string) => {
    const res = await apiFetch<{ credits_added: number }>("/api/v1/billing/packs", {
      method: "POST",
      body: JSON.stringify({ pack_code: packCode }),
    });
    setMsg(`Added +${res.credits_added} non-expiring credits to your wallet!`);
    load();
  };

  return (
    <div className="mx-auto max-w-5xl space-y-6">
      <div>
        <h1 className="text-2xl font-bold">Billing &amp; Double-Entry Credit Ledger</h1>
        <p className="text-sm text-slate-500">
          Every credit grant, submission reservation, and automatic +1 failure/handoff refund is transparently audited below.
        </p>
      </div>

      {msg && (
        <div className="rounded-xl bg-emerald-50 px-4 py-2.5 text-sm font-medium text-emerald-800 dark:bg-emerald-950/40 dark:text-emerald-300">
          {msg}
        </div>
      )}

      <div className="grid gap-4 md:grid-cols-3">
        <div className="rounded-2xl border border-slate-200 bg-white p-5 dark:border-slate-800 dark:bg-slate-900">
          <div className="text-xs text-slate-500">Active Plan</div>
          <div className="mt-1 text-2xl font-bold uppercase">{summary?.plan_code || "free"}</div>
          <div className="mt-3 flex flex-wrap gap-2">
            {["free", "pro_monthly", "power_monthly"].map((code) => (
              <button
                key={code}
                onClick={() => switchPlan(code)}
                className="rounded-full border border-slate-300 px-3 py-1 text-xs font-semibold hover:border-indigo-500 dark:border-slate-700"
              >
                {code.replace("_monthly", "")}
              </button>
            ))}
          </div>
        </div>

        <div className="rounded-2xl border border-slate-200 bg-white p-5 dark:border-slate-800 dark:bg-slate-900">
          <div className="text-xs text-slate-500">Non-Expiring Credit Balance</div>
          <div className="mt-1 text-3xl font-extrabold text-indigo-600">{summary?.credit_balance ?? 0}</div>
          <div className="mt-3 flex gap-2">
            <button
              onClick={() => buyPack("pack_100")}
              className="btn-brand rounded-full px-3.5 py-1 text-xs font-semibold text-white"
            >
              +100 ($25)
            </button>
            <button
              onClick={() => buyPack("pack_300")}
              className="rounded-full bg-slate-900 px-3.5 py-1 text-xs font-semibold text-white dark:bg-slate-700"
            >
              +300 ($60)
            </button>
          </div>
        </div>

        <div className="rounded-2xl border border-emerald-200 bg-emerald-50/70 p-5 dark:border-emerald-900 dark:bg-emerald-950/30">
          <ShieldCheck className="h-5 w-5 text-emerald-600" />
          <div className="mt-2 text-sm font-bold">Auto-Refund &amp; Data Ownership</div>
          <p className="mt-1 text-xs text-slate-600 dark:text-slate-300">
            Dead links, ATS failures, and Workday extension handoffs automatically refund +1 credit. Cancel anytime and
            keep permanent read/export access.
          </p>
        </div>
      </div>

      {/* Immutable Credit Audit Table */}
      <div className="overflow-hidden rounded-2xl border border-slate-200 bg-white dark:border-slate-800 dark:bg-slate-900">
        <div className="border-b border-slate-100 px-5 py-3 text-sm font-bold dark:border-slate-800">
          Immutable Credit Ledger
        </div>
        <table className="w-full text-left text-xs">
          <thead className="bg-slate-50 text-slate-500 dark:bg-slate-950">
            <tr>
              <th className="px-5 py-2.5">Type</th>
              <th className="px-5 py-2.5">Delta</th>
              <th className="px-5 py-2.5">Note</th>
              <th className="px-5 py-2.5">Timestamp</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-100 dark:divide-slate-800">
            {summary?.ledger.map((e) => (
              <tr key={e.id}>
                <td className="font-mono-code px-5 py-2.5">{e.tx_type}</td>
                <td className={`px-5 py-2.5 font-bold ${e.delta > 0 ? "text-emerald-600" : "text-rose-600"}`}>
                  {e.delta > 0 ? `+${e.delta}` : e.delta}
                </td>
                <td className="px-5 py-2.5">{e.note}</td>
                <td className="px-5 py-2.5 text-slate-500">{new Date(e.created_at).toLocaleString()}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}
