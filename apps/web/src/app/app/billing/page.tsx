"use client";

import { useEffect, useState } from "react";
import { Check, CreditCard, ExternalLink, Loader2, ShieldCheck, Sparkles } from "lucide-react";
import { apiFetch } from "@/lib/api";

interface UsageBucket {
  used: number;
  limit: number | null;
}

interface BillingSummary {
  plan_code: string;
  subscription_status: string;
  cancel_at_period_end?: boolean;
  has_stripe_customer?: boolean;
  stripe_configured?: boolean;
  credit_balance: number;
  usage?: {
    plan_code: string;
    tailor: UsageBucket;
    cover_letter: UsageBucket;
    interview: UsageBucket;
  };
  ledger: Array<{
    id: string;
    delta: number;
    tx_type: string;
    note: string;
    created_at: string;
  }>;
}

function UsageBar({ label, bucket }: { label: string; bucket?: UsageBucket }) {
  const used = bucket?.used ?? 0;
  const limit = bucket?.limit ?? null;
  const pct = limit ? Math.min(100, Math.round((used / limit) * 100)) : 100;
  return (
    <div className="space-y-1">
      <div className="flex items-center justify-between text-xs">
        <span className="font-medium text-slate-600 dark:text-slate-300">{label}</span>
        <span className="font-bold">
          {used} / {limit === null ? "Unlimited" : limit}
        </span>
      </div>
      <div className="h-2 overflow-hidden rounded-full bg-slate-100 dark:bg-slate-800">
        <div
          className={`h-full rounded-full transition-all ${
            limit !== null && used >= limit ? "bg-amber-500" : "bg-indigo-600"
          }`}
          style={{ width: `${limit === null ? 100 : pct}%` }}
        />
      </div>
    </div>
  );
}

export default function BillingPage() {
  const [summary, setSummary] = useState<BillingSummary | null>(null);
  const [annual, setAnnual] = useState(false);
  const [busyKey, setBusyKey] = useState<string | null>(null);
  const [msg, setMsg] = useState("");
  const [isError, setIsError] = useState(false);

  const load = () => {
    apiFetch<BillingSummary>("/api/v1/billing/summary").then(setSummary).catch(() => undefined);
  };

  useEffect(() => {
    load();
  }, []);

  const startSubscription = async (tier: "pro" | "power") => {
    const planCode = `${tier}_${annual ? "annual" : "monthly"}`;
    setBusyKey(planCode);
    setMsg("");
    setIsError(false);
    try {
      const res = await apiFetch<{ checkout_url: string }>("/api/v1/billing/checkout/subscription", {
        method: "POST",
        body: JSON.stringify({ plan_code: planCode }),
      });
      window.location.href = res.checkout_url;
    } catch (err) {
      setIsError(true);
      setMsg(err instanceof Error ? err.message : "Unable to start Stripe Checkout");
    } finally {
      setBusyKey(null);
    }
  };

  const startCreditPack = async (packCode: "pack_100" | "pack_300") => {
    setBusyKey(packCode);
    setMsg("");
    setIsError(false);
    try {
      const res = await apiFetch<{ checkout_url: string }>("/api/v1/billing/checkout/credits", {
        method: "POST",
        body: JSON.stringify({ pack_code: packCode }),
      });
      window.location.href = res.checkout_url;
    } catch (err) {
      setIsError(true);
      setMsg(err instanceof Error ? err.message : "Unable to start Stripe Checkout");
    } finally {
      setBusyKey(null);
    }
  };

  const openPortal = async () => {
    setBusyKey("portal");
    setMsg("");
    setIsError(false);
    try {
      const res = await apiFetch<{ portal_url: string }>("/api/v1/billing/portal", {
        method: "POST",
      });
      window.location.href = res.portal_url;
    } catch (err) {
      setIsError(true);
      setMsg(err instanceof Error ? err.message : "Unable to open Stripe Customer Portal");
    } finally {
      setBusyKey(null);
    }
  };

  const stripeReady = Boolean(summary?.stripe_configured);

  return (
    <div className="mx-auto max-w-5xl space-y-6">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div>
          <h1 className="text-2xl font-bold">Billing, Usage &amp; Credit Ledger</h1>
          <p className="text-sm text-slate-500">
            Track monthly plan usage, manage your Stripe subscription &amp; invoices, and audit every credit transaction.
          </p>
        </div>
        {stripeReady && summary?.has_stripe_customer && (
          <button
            type="button"
            onClick={openPortal}
            disabled={busyKey === "portal"}
            className="inline-flex items-center gap-1.5 rounded-full border border-slate-300 bg-white px-4 py-2 text-xs font-semibold hover:bg-slate-50 dark:border-slate-700 dark:bg-slate-900"
          >
            {busyKey === "portal" ? <Loader2 className="h-3.5 w-3.5 animate-spin" /> : <ExternalLink className="h-3.5 w-3.5" />}
            Manage Subscription &amp; Invoices
          </button>
        )}
      </div>

      {!stripeReady && summary && (
        <div className="rounded-2xl border border-indigo-200 bg-indigo-50/70 p-4 text-xs text-indigo-900 dark:border-indigo-900 dark:bg-indigo-950/40 dark:text-indigo-200">
          <strong>Public Beta Mode:</strong> Stripe Checkout keys are not enabled on this deployment yet. Paid upgrades
          and credit top-ups will activate automatically as soon as <code>STRIPE_SECRET_KEY</code> is configured.
        </div>
      )}

      {msg && (
        <div
          className={`rounded-xl px-4 py-2.5 text-sm font-medium ${
            isError
              ? "bg-rose-50 text-rose-700 dark:bg-rose-950/50 dark:text-rose-300"
              : "bg-emerald-50 text-emerald-800 dark:bg-emerald-950/40 dark:text-emerald-300"
          }`}
        >
          {msg}
        </div>
      )}

      {/* Top Row: Plan Status, Monthly Usage Meters, Credit Balance */}
      <div className="grid gap-4 md:grid-cols-3">
        <div className="rounded-2xl border border-slate-200 bg-white p-5 dark:border-slate-800 dark:bg-slate-900">
          <div className="text-xs text-slate-500">Active Plan</div>
          <div className="mt-1 text-2xl font-bold uppercase">
            {(summary?.plan_code || "free").replace(/^power/, "ultra").replace("_", " ")}
          </div>
          <div className="mt-1 text-xs text-slate-500">
            Status: <span className="font-semibold text-emerald-600">{summary?.subscription_status || "active"}</span>
          </div>
          {summary?.cancel_at_period_end && (
            <div className="mt-2 inline-flex rounded-full bg-amber-100 px-2.5 py-0.5 text-[11px] font-semibold text-amber-800 dark:bg-amber-950/60 dark:text-amber-300">
              Cancels at end of current billing period
            </div>
          )}
          <div className="mt-4 flex items-center gap-2 text-xs text-emerald-700 dark:text-emerald-400">
            <ShieldCheck className="h-4 w-4 shrink-0" />
            <span>Self-serve cancel · Keep full export forever</span>
          </div>
        </div>

        <div className="space-y-3 rounded-2xl border border-slate-200 bg-white p-5 dark:border-slate-800 dark:bg-slate-900">
          <div className="text-xs font-bold uppercase tracking-wide text-slate-500">This Month&apos;s Usage</div>
          <UsageBar label="Tailored Resumes" bucket={summary?.usage?.tailor} />
          <UsageBar label="Cover Letters" bucket={summary?.usage?.cover_letter} />
          <UsageBar label="Mock Interviews" bucket={summary?.usage?.interview} />
        </div>

        <div className="rounded-2xl border border-slate-200 bg-white p-5 dark:border-slate-800 dark:bg-slate-900">
          <div className="text-xs text-slate-500">Non-Expiring Credit Balance</div>
          <div className="mt-1 text-3xl font-extrabold text-indigo-600">{summary?.credit_balance ?? 0}</div>
          <p className="mt-1 text-[11px] text-slate-500">
            Credits never expire — use them for Auto-Apply or automatically as 1-credit overage past your Free monthly
            allowance (extra resumes, cover letters, or mock interviews).
          </p>
          <div className="mt-3 flex flex-wrap gap-2">
            <button
              type="button"
              disabled={!stripeReady || busyKey !== null}
              onClick={() => startCreditPack("pack_100")}
              className="btn-brand rounded-full px-3.5 py-1.5 text-xs font-semibold text-white disabled:opacity-50"
            >
              {busyKey === "pack_100" ? "Redirecting..." : "+100 ($15)"}
            </button>
            <button
              type="button"
              disabled={!stripeReady || busyKey !== null}
              onClick={() => startCreditPack("pack_300")}
              className="rounded-full bg-slate-900 px-3.5 py-1.5 text-xs font-semibold text-white disabled:opacity-50 dark:bg-slate-700"
            >
              {busyKey === "pack_300" ? "Redirecting..." : "+300 ($35)"}
            </button>
          </div>
        </div>
      </div>

      {/* Upgrade Plans with Monthly / Annual Toggle */}
      <div className="rounded-2xl border border-slate-200 bg-white p-5 dark:border-slate-800 dark:bg-slate-900">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div>
            <h2 className="text-base font-bold">Upgrade Your Workspace</h2>
            <p className="text-xs text-slate-500">Promo codes supported directly inside Stripe Checkout.</p>
          </div>
          <div className="inline-flex items-center rounded-full border border-slate-200 bg-slate-50 p-1 text-xs dark:border-slate-700 dark:bg-slate-950">
            <button
              type="button"
              onClick={() => setAnnual(false)}
              className={`rounded-full px-3 py-1 font-semibold ${
                !annual ? "bg-indigo-600 text-white" : "text-slate-600 dark:text-slate-300"
              }`}
            >
              Monthly
            </button>
            <button
              type="button"
              onClick={() => setAnnual(true)}
              className={`rounded-full px-3 py-1 font-semibold ${
                annual ? "bg-indigo-600 text-white" : "text-slate-600 dark:text-slate-300"
              }`}
            >
              Annual (Save 20%)
            </button>
          </div>
        </div>

        <div className="mt-4 grid gap-4 md:grid-cols-2">
          <div className="flex flex-col justify-between rounded-2xl border border-indigo-200 p-5 dark:border-indigo-900">
            <div>
              <div className="flex items-center justify-between">
                <h3 className="text-lg font-bold">Pro</h3>
                <span className="rounded-full bg-indigo-100 px-2.5 py-0.5 text-[11px] font-bold text-indigo-700 dark:bg-indigo-950 dark:text-indigo-300">
                  Most Popular
                </span>
              </div>
              <div className="mt-2 flex items-baseline gap-1">
                <span className="text-3xl font-extrabold">${annual ? 8 : 10}</span>
                <span className="text-xs text-slate-500">/month{annual ? " billed annually" : ""}</span>
              </div>
              <ul className="mt-4 space-y-1.5 text-xs text-slate-600 dark:text-slate-300">
                {[
                  "Unlimited tailored resumes & live ATS inline editor",
                  "Unlimited formal 1-page Cover Letters (PDF & DOCX)",
                  "Paste Any Job URL scraper + 1-Click Application Packet .zip",
                  "Hosted resume links (/r/{slug}) + recruiter view analytics",
                  "Unlimited Mock Interviews + 50 monthly credits",
                ].map((f) => (
                  <li key={f} className="flex items-start gap-1.5">
                    <Check className="mt-0.5 h-3.5 w-3.5 shrink-0 text-emerald-500" />
                    <span>{f}</span>
                  </li>
                ))}
              </ul>
            </div>
            {(() => {
              const targetPro = `pro_${annual ? "annual" : "monthly"}`;
              const isCurrentPro = summary?.plan_code === targetPro;
              const isOnUltra = (summary?.plan_code || "").startsWith("power");
              const isOtherPro = (summary?.plan_code || "").startsWith("pro") && !isCurrentPro;
              return (
                <button
                  type="button"
                  disabled={!stripeReady || busyKey !== null || isCurrentPro}
                  onClick={() => startSubscription("pro")}
                  className="btn-brand mt-5 inline-flex w-full items-center justify-center gap-1.5 rounded-full py-2.5 text-xs font-semibold text-white disabled:opacity-50"
                >
                  <Sparkles className="h-3.5 w-3.5" />
                  {!stripeReady
                    ? "Stripe Checkout Coming Soon"
                    : isCurrentPro
                      ? "Current Plan"
                      : isOnUltra
                        ? `Downgrade to Pro ($${annual ? 8 : 10}/mo at period end)`
                        : isOtherPro
                          ? `Switch to Pro ${annual ? "Annual" : "Monthly"} ($${annual ? 8 : 10}/mo)`
                          : `Upgrade to Pro ($${annual ? 8 : 10}/mo)`}
                </button>
              );
            })()}
          </div>

          <div className="flex flex-col justify-between rounded-2xl border border-slate-200 p-5 dark:border-slate-800">
            <div>
              <h3 className="text-lg font-bold">Ultra</h3>
              <div className="mt-2 flex items-baseline gap-1">
                <span className="text-3xl font-extrabold">${annual ? 20 : 25}</span>
                <span className="text-xs text-slate-500">/month{annual ? " billed annually" : ""}</span>
              </div>
              <ul className="mt-4 space-y-1.5 text-xs text-slate-600 dark:text-slate-300">
                {[
                  "Everything in Pro + flagship AI priority routing",
                  "Production Chrome Extension unlimited autofill",
                  "Dedicated Smart Reply Inbox forwarding & AI reply drafts",
                  "250 non-expiring credits / month",
                  "Remote MCP Server read+write access",
                ].map((f) => (
                  <li key={f} className="flex items-start gap-1.5">
                    <Check className="mt-0.5 h-3.5 w-3.5 shrink-0 text-emerald-500" />
                    <span>{f}</span>
                  </li>
                ))}
              </ul>
            </div>
            {(() => {
              const targetUltra = `power_${annual ? "annual" : "monthly"}`;
              const isCurrentUltra = summary?.plan_code === targetUltra;
              const isOtherUltra = (summary?.plan_code || "").startsWith("power") && !isCurrentUltra;
              return (
                <button
                  type="button"
                  disabled={!stripeReady || busyKey !== null || isCurrentUltra}
                  onClick={() => startSubscription("power")}
                  className="mt-5 inline-flex w-full items-center justify-center gap-1.5 rounded-full bg-slate-900 py-2.5 text-xs font-semibold text-white hover:bg-slate-800 disabled:opacity-50 dark:bg-slate-700"
                >
                  <CreditCard className="h-3.5 w-3.5" />
                  {!stripeReady
                    ? "Stripe Checkout Coming Soon"
                    : isCurrentUltra
                      ? "Current Plan"
                      : isOtherUltra
                        ? `Switch to Ultra ${annual ? "Annual" : "Monthly"} ($${annual ? 20 : 25}/mo)`
                        : `Upgrade to Ultra ($${annual ? 20 : 25}/mo)`}
                </button>
              );
            })()}
          </div>
        </div>
      </div>

      {/* Immutable Credit Audit Table */}
      <div className="overflow-hidden rounded-2xl border border-slate-200 bg-white dark:border-slate-800 dark:bg-slate-900">
        <div className="border-b border-slate-100 px-5 py-3 text-sm font-bold dark:border-slate-800">
          Immutable Credit Ledger
        </div>
        <div className="overflow-x-auto">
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
    </div>
  );
}
