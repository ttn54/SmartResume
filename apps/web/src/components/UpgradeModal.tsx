"use client";

import Link from "next/link";
import { useEffect, useState } from "react";
import { Check, Crown, Sparkles, X } from "lucide-react";

interface QuotaDetail {
  code: string;
  feature: string;
  limit: number;
  used: number;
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

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-slate-950/60 p-4 backdrop-blur-xs">
      <div className="relative w-full max-w-md rounded-3xl border border-indigo-200 bg-white p-6 shadow-2xl dark:border-indigo-900 dark:bg-slate-900">
        <button
          type="button"
          onClick={() => setDetail(null)}
          className="absolute right-4 top-4 rounded-full p-1 text-slate-400 hover:bg-slate-100 hover:text-slate-700 dark:hover:bg-slate-800"
          aria-label="Close upgrade modal"
        >
          <X className="h-4 w-4" />
        </button>

        <div className="inline-flex h-11 w-11 items-center justify-center rounded-2xl bg-indigo-100 text-indigo-600 dark:bg-indigo-950 dark:text-indigo-300">
          <Crown className="h-5 w-5" />
        </div>
        <h2 className="mt-3 text-xl font-bold">Unlock Unlimited with Pro</h2>
        <p className="mt-1.5 text-sm text-slate-600 dark:text-slate-300">{detail.message}</p>

        <ul className="mt-4 space-y-2 text-xs text-slate-700 dark:text-slate-200">
          {[
            "Unlimited fact-grounded 1-page tailored resumes & inline live ATS editor",
            "Unlimited formal 1-page Cover Letters (PDF / DOCX) + Application Packet .zip",
            "Paste Any Job URL auto-extractor + Hosted Resume recruiter analytics",
            "Unlimited AI STAR Mock Interviews + 50 non-expiring credits / month",
          ].map((item) => (
            <li key={item} className="flex items-start gap-2">
              <Check className="mt-0.5 h-3.5 w-3.5 shrink-0 text-emerald-500" />
              <span>{item}</span>
            </li>
          ))}
        </ul>

        <div className="mt-6 flex flex-wrap items-center gap-2">
          <Link
            href={detail.upgrade_url || "/app/billing"}
            onClick={() => setDetail(null)}
            className="btn-brand flex-1 inline-flex items-center justify-center gap-1.5 rounded-full py-2.5 text-sm font-semibold text-white"
          >
            <Sparkles className="h-4 w-4" /> Pro ($10/mo) or Top Up Credits
          </Link>
          <button
            type="button"
            onClick={() => setDetail(null)}
            className="rounded-full border border-slate-200 px-4 py-2.5 text-xs font-semibold text-slate-600 hover:bg-slate-50 dark:border-slate-700 dark:text-slate-300"
          >
            Later
          </button>
        </div>
      </div>
    </div>
  );
}
