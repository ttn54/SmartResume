"use client";

import { useEffect, useState } from "react";
import { Check, CreditCard, Download, ExternalLink, FileText, Loader2, ShieldCheck } from "lucide-react";
import { apiFetch } from "@/lib/api";

interface UsageBucket {
  used: number;
  limit: number | null;
}

interface BillingInvoice {
  id: string;
  number: string;
  status: string;
  amount_paid_cents: number;
  amount_due_cents: number;
  currency: string;
  description: string;
  created_at: string;
  hosted_invoice_url: string;
  invoice_pdf: string;
}

interface BillingSummary {
  plan_code: string;
  is_admin?: boolean;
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
    <div className="space-y-1.5">
      <div className="flex items-center justify-between text-xs">
        <span className="font-medium text-zinc-600 dark:text-zinc-400">{label}</span>
        <span className="font-mono-code font-semibold tabular-nums text-zinc-950 dark:text-white">
          {used} / {limit === null ? "Unlimited" : limit}
        </span>
      </div>
      <div className="h-1.5 overflow-hidden rounded-sm bg-zinc-100 dark:bg-zinc-800">
        <div
          className={`h-full rounded-sm transition-all ${
            limit !== null && used >= limit ? "bg-amber-500" : "bg-zinc-900 dark:bg-zinc-200"
          }`}
          style={{ width: `${limit === null ? 100 : pct}%` }}
        />
      </div>
    </div>
  );
}

export default function BillingPage() {
  const [summary, setSummary] = useState<BillingSummary | null>(null);
  const [invoices, setInvoices] = useState<BillingInvoice[]>([]);
  const [annual, setAnnual] = useState(false);
  const [busyKey, setBusyKey] = useState<string | null>(null);
  const [msg, setMsg] = useState("");
  const [isError, setIsError] = useState(false);

  const load = () => {
    apiFetch<BillingSummary>("/api/v1/billing/summary").then(setSummary).catch(() => undefined);
    apiFetch<{ invoices: BillingInvoice[] }>("/api/v1/billing/invoices")
      .then((res) => setInvoices(res.invoices || []))
      .catch(() => setInvoices([]));
  };

  useEffect(() => {
    load();
    if (typeof window !== "undefined") {
      const sp = new URLSearchParams(window.location.search);
      const checkoutState = sp.get("checkout");
      if (checkoutState === "success") {
        setIsError(false);
        setMsg("Payment confirmed! Your plan, credits, and formal Stripe PDF invoice are updated below.");
        window.history.replaceState({}, "", "/app/billing");
      } else if (checkoutState === "cancelled") {
        setIsError(false);
        setMsg("Checkout cancelled. No charges were made.");
        window.history.replaceState({}, "", "/app/billing");
      }
    }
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
      <div className="flex flex-wrap items-end justify-between gap-3 border-b border-zinc-200 pb-5 dark:border-zinc-800">
        <div>
          <h1 className="text-2xl font-semibold tracking-tight text-zinc-950 dark:text-white">
            Billing, Usage &amp; Credit Ledger
          </h1>
          <p className="mt-1 text-xs text-zinc-500 dark:text-zinc-400">
            Track monthly plan usage, manage Stripe subscriptions and invoices, and audit every credit transaction.
          </p>
        </div>
        {stripeReady && summary?.has_stripe_customer && (
          <button
            type="button"
            onClick={openPortal}
            disabled={busyKey === "portal"}
            className="inline-flex items-center gap-1.5 rounded-lg border border-zinc-300 bg-white px-3.5 py-2 text-xs font-medium text-zinc-800 transition hover:bg-zinc-50 disabled:opacity-50 dark:border-zinc-700 dark:bg-zinc-900 dark:text-zinc-200 dark:hover:bg-zinc-800"
          >
            {busyKey === "portal" ? <Loader2 className="h-3.5 w-3.5 animate-spin" /> : <ExternalLink className="h-3.5 w-3.5" />}
            Manage Subscription &amp; Invoices
          </button>
        )}
      </div>

      {!stripeReady && summary && (
        <div className="rounded-xl border border-zinc-200 bg-zinc-50 p-4 text-xs text-zinc-700 dark:border-zinc-800 dark:bg-zinc-900 dark:text-zinc-300">
          <strong>Public Beta Mode:</strong> Stripe Checkout keys are not enabled on this deployment yet. Paid upgrades
          and credit top-ups activate automatically once <code>STRIPE_SECRET_KEY</code> is configured.
        </div>
      )}

      {msg && (
        <div
          className={`rounded-lg border px-4 py-2.5 text-xs font-medium ${
            isError
              ? "border-rose-200 bg-rose-50 text-rose-700 dark:border-rose-900 dark:bg-rose-950/50 dark:text-rose-300"
              : "border-emerald-200 bg-emerald-50 text-emerald-800 dark:border-emerald-900 dark:bg-emerald-950/40 dark:text-emerald-300"
          }`}
        >
          {msg}
        </div>
      )}

      {/* Top Row: Plan Status, Monthly Usage Meters, Credit Balance */}
      <div className="grid gap-4 md:grid-cols-3">
        <div className="rounded-xl border border-zinc-200 bg-white p-5 dark:border-zinc-800 dark:bg-[#111114]">
          <div className="text-[11px] font-medium uppercase tracking-wider text-zinc-500">Active Plan</div>
          <div className="mt-1.5 text-xl font-semibold uppercase tracking-tight text-zinc-950 dark:text-white">
            {(summary?.plan_code || "free").replace(/^power/, "ultra").replace("_", " ")}
          </div>
          <div className="mt-1 text-xs text-zinc-500">
            Status:{" "}
            <span className="font-semibold text-emerald-700 dark:text-emerald-400">
              {summary?.subscription_status || "active"}
            </span>
          </div>
          {summary?.cancel_at_period_end && (
            <div className="mt-2 inline-flex rounded-md border border-amber-200 bg-amber-50 px-2 py-0.5 text-[11px] font-medium text-amber-800 dark:border-amber-900/60 dark:bg-amber-950/50 dark:text-amber-300">
              Cancels at end of current billing period
            </div>
          )}
          <div className="mt-4 flex items-center gap-1.5 text-xs text-zinc-500 dark:text-zinc-400">
            <ShieldCheck className="h-3.5 w-3.5 shrink-0 text-emerald-600 dark:text-emerald-400" />
            <span>Self-serve cancel · Keep full exports forever</span>
          </div>
        </div>

        <div className="space-y-3 rounded-xl border border-zinc-200 bg-white p-5 dark:border-zinc-800 dark:bg-[#111114]">
          <div className="text-[11px] font-medium uppercase tracking-wider text-zinc-500">This Month&apos;s Usage</div>
          <UsageBar label="Tailored Resumes" bucket={summary?.usage?.tailor} />
          <UsageBar label="Cover Letters" bucket={summary?.usage?.cover_letter} />
          <UsageBar label="Mock Interviews" bucket={summary?.usage?.interview} />
        </div>

        <div className="rounded-xl border border-zinc-200 bg-white p-5 dark:border-zinc-800 dark:bg-[#111114]">
          <div className="text-[11px] font-medium uppercase tracking-wider text-zinc-500">Credit Balance</div>
          <div className="mt-1.5 font-mono-code text-3xl font-semibold tabular-nums text-zinc-950 dark:text-white">
            {summary?.credit_balance ?? 0}
          </div>
          <p className="mt-1 text-[11px] leading-relaxed text-zinc-500 dark:text-zinc-400">
            Non-expiring credits. Automatically cover 1-credit overages past your Free monthly allowance.
          </p>
          <div className="mt-3 flex flex-wrap gap-2">
            <button
              type="button"
              disabled={!stripeReady || busyKey !== null}
              onClick={() => startCreditPack("pack_100")}
              className="btn-brand rounded-lg px-3 py-1.5 text-xs font-medium disabled:opacity-50"
            >
              {busyKey === "pack_100" ? "Redirecting..." : "+100 ($15)"}
            </button>
            <button
              type="button"
              disabled={!stripeReady || busyKey !== null}
              onClick={() => startCreditPack("pack_300")}
              className="rounded-lg border border-zinc-300 bg-white px-3 py-1.5 text-xs font-medium text-zinc-900 hover:bg-zinc-50 disabled:opacity-50 dark:border-zinc-700 dark:bg-zinc-900 dark:text-zinc-100 dark:hover:bg-zinc-800"
            >
              {busyKey === "pack_300" ? "Redirecting..." : "+300 ($35)"}
            </button>
          </div>
        </div>
      </div>

      {/* Plans Section */}
      <div className="rounded-xl border border-zinc-200 bg-white p-6 dark:border-zinc-800 dark:bg-[#111114]">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div>
            <h2 className="text-base font-semibold text-zinc-950 dark:text-white">Plans &amp; Subscriptions</h2>
            <p className="text-xs text-zinc-500">Promo codes and formal PDF invoices supported inside Stripe Checkout.</p>
          </div>
          <div className="inline-flex items-center rounded-lg border border-zinc-200 bg-zinc-50 p-0.5 text-xs dark:border-zinc-800 dark:bg-zinc-950">
            <button
              type="button"
              onClick={() => setAnnual(false)}
              className={`rounded-md px-3 py-1 font-medium transition ${
                !annual
                  ? "bg-white text-zinc-950 shadow-2xs dark:bg-zinc-800 dark:text-white"
                  : "text-zinc-500 hover:text-zinc-800 dark:text-zinc-400"
              }`}
            >
              Monthly
            </button>
            <button
              type="button"
              onClick={() => setAnnual(true)}
              className={`rounded-md px-3 py-1 font-medium transition ${
                annual
                  ? "bg-white text-zinc-950 shadow-2xs dark:bg-zinc-800 dark:text-white"
                  : "text-zinc-500 hover:text-zinc-800 dark:text-zinc-400"
              }`}
            >
              Annual (Save 20%)
            </button>
          </div>
        </div>

        <div className="mt-5 grid gap-4 md:grid-cols-2">
          {/* Pro Card */}
          <div className="flex flex-col justify-between rounded-xl border border-zinc-950 bg-white p-5 dark:border-zinc-300 dark:bg-zinc-950/40">
            <div>
              <div className="flex items-center justify-between">
                <h3 className="text-base font-semibold text-zinc-950 dark:text-white">Pro</h3>
                <span className="rounded-md bg-zinc-950 px-2 py-0.5 text-[10px] font-semibold uppercase tracking-wider text-white dark:bg-white dark:text-zinc-950">
                  Recommended
                </span>
              </div>
              <div className="mt-3 flex items-baseline gap-1">
                <span className="text-3xl font-semibold tracking-tight tabular-nums text-zinc-950 dark:text-white">
                  ${annual ? 8 : 10}
                </span>
                <span className="text-xs text-zinc-500">/month{annual ? " billed annually" : ""}</span>
              </div>
              <ul className="mt-4 space-y-2 text-xs text-zinc-600 dark:text-zinc-300">
                {[
                  "Unlimited tailored resumes & live ATS inline editor",
                  "Unlimited formal 1-page Cover Letters (PDF & DOCX)",
                  "Direct Job URL extractor + 5-file Application Packet .zip",
                  "Hosted resume links (/r/{slug}) + recruiter view & PDF analytics",
                  "Unlimited STAR Mock Interviews + 50 non-expiring credits / mo",
                ].map((f) => (
                  <li key={f} className="flex items-start gap-2">
                    <Check className="mt-0.5 h-3.5 w-3.5 shrink-0 text-emerald-600 dark:text-emerald-400" />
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
                  className="btn-brand mt-5 inline-flex w-full items-center justify-center gap-1.5 rounded-lg py-2.5 text-xs font-medium disabled:opacity-50"
                >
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

          {/* Ultra Card */}
          <div className="flex flex-col justify-between rounded-xl border border-zinc-200 bg-white p-5 dark:border-zinc-800 dark:bg-zinc-950/40">
            <div>
              <div className="flex items-center justify-between">
                <h3 className="text-base font-semibold text-zinc-950 dark:text-white">Ultra</h3>
                <span className="rounded-md border border-zinc-200 bg-zinc-50 px-2 py-0.5 text-[10px] font-semibold uppercase tracking-wider text-zinc-600 dark:border-zinc-800 dark:bg-zinc-900 dark:text-zinc-400">
                  High Volume
                </span>
              </div>
              <div className="mt-3 flex items-baseline gap-1">
                <span className="text-3xl font-semibold tracking-tight tabular-nums text-zinc-950 dark:text-white">
                  ${annual ? 20 : 25}
                </span>
                <span className="text-xs text-zinc-500">/month{annual ? " billed annually" : ""}</span>
              </div>
              <ul className="mt-4 space-y-2 text-xs text-zinc-600 dark:text-zinc-300">
                {[
                  "Everything in Pro",
                  "250 non-expiring credits / month",
                  "AI Reply Assistant for recruiter email triage, Kanban sync & reply drafts",
                  "AI Answer Library grounded in your Master CV",
                  "Prorated instant upgrades & formal Stripe PDF invoices",
                ].map((f) => (
                  <li key={f} className="flex items-start gap-2">
                    <Check className="mt-0.5 h-3.5 w-3.5 shrink-0 text-emerald-600 dark:text-emerald-400" />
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
                  className="mt-5 inline-flex w-full items-center justify-center gap-1.5 rounded-lg border border-zinc-300 bg-white py-2.5 text-xs font-medium text-zinc-950 transition hover:bg-zinc-50 disabled:opacity-50 dark:border-zinc-700 dark:bg-zinc-900 dark:text-white dark:hover:bg-zinc-800"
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

      {/* Formal Stripe PDF Invoices */}
      <div className="overflow-hidden rounded-xl border border-zinc-200 bg-white dark:border-zinc-800 dark:bg-[#111114]">
        <div className="flex flex-wrap items-center justify-between gap-2 border-b border-zinc-200/80 px-5 py-3 dark:border-zinc-800">
          <div className="flex items-center gap-1.5 text-xs font-semibold uppercase tracking-wider text-zinc-500">
            <FileText className="h-3.5 w-3.5" />
            <span>Formal Stripe PDF Invoices</span>
          </div>
          {stripeReady && summary?.has_stripe_customer && (
            <button
              type="button"
              onClick={openPortal}
              className="text-[11px] font-medium text-zinc-600 underline hover:text-zinc-950 dark:text-zinc-400 dark:hover:text-white"
            >
              Open Full Stripe Billing Portal
            </button>
          )}
        </div>
        {invoices.length === 0 ? (
          <div className="px-5 py-6 text-xs text-zinc-500 dark:text-zinc-400">
            No Stripe invoices yet. Formal PDF receipts appear here automatically after any subscription payment or credit pack purchase.
          </div>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs">
              <thead className="border-b border-zinc-100 bg-zinc-50/70 text-[11px] font-medium text-zinc-500 dark:border-zinc-800 dark:bg-zinc-950/60">
                <tr>
                  <th className="px-5 py-2.5">Invoice #</th>
                  <th className="px-5 py-2.5">Description</th>
                  <th className="px-5 py-2.5">Amount</th>
                  <th className="px-5 py-2.5">Status</th>
                  <th className="px-5 py-2.5">Date</th>
                  <th className="px-5 py-2.5 text-right">PDF</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-zinc-100 dark:divide-zinc-800/80">
                {invoices.map((inv) => {
                  const amt = ((inv.amount_paid_cents || inv.amount_due_cents) / 100).toFixed(2);
                  return (
                    <tr key={inv.id} className="hover:bg-zinc-50/60 dark:hover:bg-zinc-900/40">
                      <td className="font-mono-code px-5 py-2.5 text-[11px] font-medium text-zinc-800 dark:text-zinc-200">
                        {inv.number}
                      </td>
                      <td className="px-5 py-2.5 text-zinc-700 dark:text-zinc-300">{inv.description}</td>
                      <td className="font-mono-code px-5 py-2.5 font-semibold tabular-nums text-zinc-950 dark:text-white">
                        ${amt} {inv.currency}
                      </td>
                      <td className="px-5 py-2.5">
                        <span
                          className={`rounded-md border px-2 py-0.5 text-[10px] font-semibold uppercase ${
                            inv.status === "paid"
                              ? "border-emerald-500/30 bg-emerald-500/10 text-emerald-700 dark:text-emerald-400"
                              : "border-amber-500/30 bg-amber-500/10 text-amber-700 dark:text-amber-300"
                          }`}
                        >
                          {inv.status}
                        </span>
                      </td>
                      <td className="font-mono-code px-5 py-2.5 text-[11px] tabular-nums text-zinc-500">
                        {inv.created_at ? new Date(inv.created_at).toLocaleDateString() : "-"}
                      </td>
                      <td className="px-5 py-2.5 text-right">
                        <div className="inline-flex items-center gap-1.5">
                          {inv.hosted_invoice_url && (
                            <a
                              href={inv.hosted_invoice_url}
                              target="_blank"
                              rel="noreferrer"
                              className="inline-flex items-center gap-1 rounded-md border border-zinc-200 bg-white px-2 py-1 text-[11px] font-medium text-zinc-700 hover:bg-zinc-50 dark:border-zinc-700 dark:bg-zinc-900 dark:text-zinc-200"
                            >
                              <ExternalLink className="h-3 w-3" /> View
                            </a>
                          )}
                          {inv.invoice_pdf && (
                            <a
                              href={inv.invoice_pdf}
                              target="_blank"
                              rel="noreferrer"
                              className="inline-flex items-center gap-1 rounded-md bg-zinc-950 px-2.5 py-1 text-[11px] font-medium text-white hover:bg-zinc-800 dark:bg-white dark:text-zinc-950"
                            >
                              <Download className="h-3 w-3" /> PDF
                            </a>
                          )}
                        </div>
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        )}
      </div>

      {/* Immutable Credit Audit Table */}
      <div className="overflow-hidden rounded-xl border border-zinc-200 bg-white dark:border-zinc-800 dark:bg-[#111114]">
        <div className="border-b border-zinc-200/80 px-5 py-3 text-xs font-semibold uppercase tracking-wider text-zinc-500 dark:border-zinc-800">
          Immutable Credit Ledger
        </div>
        <div className="overflow-x-auto">
          <table className="w-full text-left text-xs">
            <thead className="border-b border-zinc-100 bg-zinc-50/70 text-[11px] font-medium text-zinc-500 dark:border-zinc-800 dark:bg-zinc-950/60">
              <tr>
                <th className="px-5 py-2.5">Type</th>
                <th className="px-5 py-2.5">Delta</th>
                <th className="px-5 py-2.5">Note</th>
                <th className="px-5 py-2.5">Timestamp</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-zinc-100 dark:divide-zinc-800/80">
              {summary?.ledger.map((e) => (
                <tr key={e.id} className="hover:bg-zinc-50/60 dark:hover:bg-zinc-900/40">
                  <td className="font-mono-code px-5 py-2.5 text-[11px] text-zinc-700 dark:text-zinc-300">
                    {e.tx_type}
                  </td>
                  <td
                    className={`font-mono-code px-5 py-2.5 font-semibold tabular-nums ${
                      e.delta > 0 ? "text-emerald-700 dark:text-emerald-400" : "text-rose-700 dark:text-rose-400"
                    }`}
                  >
                    {e.delta > 0 ? `+${e.delta}` : e.delta}
                  </td>
                  <td className="px-5 py-2.5 text-zinc-700 dark:text-zinc-300">{e.note}</td>
                  <td className="font-mono-code px-5 py-2.5 text-[11px] tabular-nums text-zinc-500">
                    {new Date(e.created_at).toLocaleString()}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
}
