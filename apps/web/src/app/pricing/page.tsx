import type { Metadata } from "next";
import Link from "next/link";
import { Check, ShieldCheck } from "lucide-react";
import { PublicNavbar } from "@/components/Navbar";

export const metadata: Metadata = {
  title: "Pricing",
  description:
    "Simple transparent pricing for SmartResume: Free Beta (10 tailored resumes/month) and Pro ($10/month unlimited). Cancel anytime with permanent export access.",
  openGraph: {
    title: "Pricing | SmartResume",
    description:
      "Start free with 10 tailored resumes/month or upgrade to Pro ($10/mo, $8/mo annual) for unlimited resumes, cover letters, hosted links, and mock interviews.",
    url: "https://smartresume.dev/pricing",
  },
};

const PLANS = [
  {
    code: "free",
    name: "Free",
    badge: "Beta",
    price: "$0",
    period: "/month",
    subtitle: "Tailor resumes, search live jobs, and track applications with no credit card required.",
    cta: "Start Free",
    featured: false,
    features: [
      "10 fact-grounded tailored resumes / month",
      "5 formal 1-page cover letters / month",
      "2 AI STAR Mock Interviews / month",
      "Unlimited job search, Match Evidence & Kanban tracker",
      "AI Reply Assistant & ATS Answer Library",
      "Permanent export & application history forever",
    ],
  },
  {
    code: "pro_monthly",
    name: "Pro",
    badge: "Unlimited",
    price: "$10",
    period: "/month ($8/mo billed annually)",
    subtitle: "Unlimited resume studio, cover letters, hosted links, and interview coaching.",
    cta: "Get Pro",
    featured: true,
    features: [
      "Unlimited tailored resumes & live ATS inline editor",
      "Unlimited formal 1-page cover letters (PDF & DOCX)",
      "Direct Job URL extractor + 5-file Application Packet .zip",
      "Hosted resume links (/r/{slug}) + recruiter view & PDF analytics",
      "Unlimited multi-industry STAR Mock Interviews",
      "AI Reply Assistant, ATS Answer Library & formal Stripe PDF invoices",
      "One-click self-serve cancel with permanent data access",
    ],
  },
];

export default function PricingPage() {
  return (
    <div className="min-h-screen bg-[#fafafa] dark:bg-[#09090b]">
      <PublicNavbar />
      <main className="mx-auto max-w-4xl px-4 py-16 sm:px-6">
        <div className="max-w-2xl">
          <div className="inline-flex items-center gap-2 rounded-md border border-zinc-200 bg-white px-2.5 py-1 text-[11px] font-medium uppercase tracking-wider text-zinc-700 dark:border-zinc-800 dark:bg-zinc-900 dark:text-zinc-300">
            <ShieldCheck className="h-3.5 w-3.5 text-emerald-600 dark:text-emerald-400" />
            Simple Transparent Pricing · Cancel Anytime
          </div>
          <h1 className="mt-4 text-3xl font-semibold tracking-[-0.03em] text-zinc-950 dark:text-white sm:text-4xl">
            Two simple plans. Zero hidden limits or dark patterns.
          </h1>
          <p className="mt-3 text-[15px] leading-relaxed text-zinc-600 dark:text-zinc-400">
            Start free with generous monthly allowances. Upgrade to Pro when you want unlimited tailoring, cover
            letters, and mock interviews, and keep permanent read and export access to all your documents even after
            canceling.
          </p>
        </div>

        <div className="mt-10 grid gap-5 md:grid-cols-2">
          {PLANS.map((plan) => (
            <div
              key={plan.code}
              className={`flex flex-col justify-between rounded-xl border bg-white p-6 dark:bg-[#111114] ${
                plan.featured
                  ? "border-zinc-950 shadow-sm dark:border-zinc-200"
                  : "border-zinc-200 dark:border-zinc-800"
              }`}
            >
              <div>
                <div className="flex items-center justify-between gap-2">
                  <h2 className="text-base font-semibold text-zinc-950 dark:text-white">{plan.name}</h2>
                  <span
                    className={`rounded-md px-2 py-0.5 text-[11px] font-medium ${
                      plan.featured
                        ? "bg-zinc-950 text-white dark:bg-white dark:text-zinc-950"
                        : "border border-zinc-200 bg-zinc-50 text-zinc-600 dark:border-zinc-800 dark:bg-zinc-900 dark:text-zinc-400"
                    }`}
                  >
                    {plan.badge}
                  </span>
                </div>
                <p className="mt-2 text-xs leading-relaxed text-zinc-500 dark:text-zinc-400">{plan.subtitle}</p>
                <div className="mt-5 flex flex-wrap items-baseline gap-1.5 border-b border-zinc-100 pb-5 dark:border-zinc-800/80">
                  <span className="text-3xl font-semibold tracking-tight tabular-nums text-zinc-950 dark:text-white">
                    {plan.price}
                  </span>
                  <span className="text-xs text-zinc-500">{plan.period}</span>
                </div>
                <ul className="mt-5 space-y-2.5 text-[13px] text-zinc-700 dark:text-zinc-300">
                  {plan.features.map((f) => (
                    <li key={f} className="flex items-start gap-2.5">
                      <Check className="mt-0.5 h-4 w-4 shrink-0 text-emerald-600 dark:text-emerald-400" />
                      <span>{f}</span>
                    </li>
                  ))}
                </ul>
              </div>
              <Link
                href="/signup"
                className={`mt-8 block rounded-lg py-2.5 text-center text-sm font-medium transition ${
                  plan.featured
                    ? "btn-brand"
                    : "border border-zinc-300 bg-white text-zinc-900 hover:bg-zinc-50 dark:border-zinc-700 dark:bg-zinc-900 dark:text-zinc-100 dark:hover:bg-zinc-800"
                }`}
              >
                {plan.cta}
              </Link>
            </div>
          ))}
        </div>
      </main>
    </div>
  );
}
