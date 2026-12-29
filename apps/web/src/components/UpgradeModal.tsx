"use client";

import Link from "next/link";
import { useEffect, useState } from "react";
import { ArrowRight, Check, ShieldCheck, X } from "lucide-react";

interface QuotaDetail {
  code: string;
  feature: string;
  feature_label?: string;
  limit?: number;
  used?: number;
  plan_code: string;
  message: string;
  upgrade_url?: string;
}

export function UpgradeModal() {
  const [detail, setDetail] = useState<QuotaDetail | null>(null);

  useEffect(() => {
    const handler = (ev: Event) => {
      const custom = ev as CustomEvent<QuotaDetail>;
      if (custom.detail) setDetail(custom.detail);
    };
    window.addEventListener("smartresume:quota-exceeded", handler);
    return () => window.removeEventListener("smartresume:quota-exceeded", handler);
  }, []);

  if (!detail) return null;
  const isProFeature = detail.code === "PRO_REQUIRED";

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-zinc-950/60 p-4 backdrop-blur-xs">
      <div className="relative w-full max-w-md rounded-xl border border-zinc-200 bg-white p-6 shadow-xl dark:border-zinc-800 dark:bg-[#111114]">
        <button
          type="button"
          onClick={() => setDetail(null)}
          className="absolute right-4 top-4 rounded-md p-1 text-zinc-400 hover:bg-zinc-100 hover:text-zinc-700 dark:hover:bg-zinc-800"
          aria-label="Close upgrade modal"
        >
          <X className="h-4 w-4" />
        </button>

        <div className="inline-flex h-9 w-9 items-center justify-center rounded-lg border border-zinc-200 bg-zinc-50 text-zinc-900 dark:border-zinc-800 dark:bg-zinc-900 dark:text-zinc-100">
          <ShieldCheck className="h-4 w-4" />
        </div>
        <h2 className="mt-3 text-lg font-semibold tracking-tight text-zinc-950 dark:text-white">
          {isProFeature ? `Unlock ${detail.feature_label || "Pro feature"}` : "Monthly allowance reached"}
        </h2>
        <p className="mt-1.5 text-xs leading-relaxed text-zinc-600 dark:text-zinc-400">{detail.message}</p>

        <ul className="mt-4 space-y-2 border-t border-zinc-100 pt-4 text-xs text-zinc-700 dark:border-zinc-800 dark:text-zinc-300">
          {[
            "Unlimited tailored 1-page resumes & AI bullet rewriter",
            "Unlimited formal 1-page Cover Letters (PDF & DOCX) + 5-file Packet .zip",
            "Direct Job URL extractor + Hosted Resume links (/r/{slug}) & analytics",
            "Unlimited STAR Mock Interviews, AI Reply Assistant & Answer Library",
          ].map((item) => (
            <li key={item} className="flex items-start gap-2">
              <Check className="mt-0.5 h-3.5 w-3.5 shrink-0 text-emerald-600 dark:text-emerald-400" />
              <span>{item}</span>
            </li>
          ))}
        </ul>

        <p className="mt-4 rounded-lg border border-zinc-200 bg-zinc-50 px-3 py-2 text-[11px] leading-relaxed text-zinc-600 dark:border-zinc-800 dark:bg-zinc-900 dark:text-zinc-400">
          <strong>Public Beta:</strong> Live Stripe Checkout for Pro is coming soon. View your current monthly beta
          allowances in Billing.
        </p>

        <div className="mt-5 flex items-center gap-2">
          <Link
            href={detail.upgrade_url || "/app/billing"}
            onClick={() => setDetail(null)}
            className="btn-brand flex-1 inline-flex items-center justify-center gap-1.5 rounded-lg py-2.5 text-xs font-medium"
          >
            View Billing &amp; Beta Status <ArrowRight className="h-3.5 w-3.5" />
          </Link>
          <button
            type="button"
            onClick={() => setDetail(null)}
            className="rounded-lg border border-zinc-300 px-4 py-2.5 text-xs font-medium text-zinc-700 hover:bg-zinc-50 dark:border-zinc-700 dark:text-zinc-300 dark:hover:bg-zinc-800"
          >
            Dismiss
          </button>
        </div>
      </div>
    </div>
  );
}
