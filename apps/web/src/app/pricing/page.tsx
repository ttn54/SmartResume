import Link from "next/link";
import { Check, ShieldCheck } from "lucide-react";
import { PublicNavbar } from "@/components/Navbar";

const PLANS = [
  {
    code: "free",
    name: "Free (Beta)",
    price: "$0",
    period: "/month",
    subtitle: "Generous Beta tier — explore live matches & tailor resumes free, no credit card required.",
    cta: "Start Free",
    featured: false,
    features: [
      "10 fact-grounded tailored resumes / month",
      "5 formal 1-page cover letters / month",
      "2 AI STAR Mock Interviews / month",
      "Unlimited job search & Match Evidence cards",
      "Permanent tracker & ZIP/CSV export forever",
    ],
  },
  {
    code: "pro_monthly",
    name: "Pro",
    price: "$10",
    period: "/month",
    subtitle: "Beta launch pricing — everything you need to run a precision job search.",
    cta: "Choose Pro",
    featured: true,
    features: [
      "Unlimited tailored resumes & cover letters (PDF / DOCX / TXT)",
      "Hosted shareable resume links (/r/{slug}) + view analytics",
      "Answer Library + Dedicated Smart Reply Inbox",
      "Unlimited STAR Mock Interviews",
      "50 non-expiring Auto-Apply credits / month (Review Mode)",
      "Automatic +1 credit refund on failed or closed jobs",
    ],
  },
  {
    code: "power_monthly",
    name: "Ultra",
    price: "$25",
    period: "/month",
    subtitle: "Full autonomous swarm speed with flagship AI routing and candidate-owned safeguards.",
    cta: "Choose Ultra",
    featured: false,
    features: [
      "Everything in Pro + flagship AI priority routing",
      "250 non-expiring Auto-Apply credits / month",
      "Production Chrome Extension unlimited autofill",
      "Full Remote MCP Server (/mcp) read+write access",
      "One-click self-serve cancel — never lose your history",
    ],
  },
];

export default function PricingPage() {
  return (
    <div className="min-h-screen">
      <PublicNavbar />
      <main className="mx-auto max-w-6xl px-4 py-16">
        <div className="text-center">
          <div className="mx-auto mb-3 inline-flex items-center gap-2 rounded-full bg-emerald-100 px-3.5 py-1 text-xs font-semibold text-emerald-800 dark:bg-emerald-950 dark:text-emerald-300">
            <ShieldCheck className="h-3.5 w-3.5" />
            No hidden quiz paywall · No stacked surprise add-ons
          </div>
          <h1 className="text-4xl font-bold tracking-tight sm:text-5xl">Simple, Honest Pricing</h1>
          <p className="mx-auto mt-3 max-w-xl text-slate-600 dark:text-slate-300">
            Credits never expire, failed submissions refund automatically, and you keep permanent read/export access to
            your resumes and application history even if you cancel.
          </p>
        </div>

        <div className="mt-12 grid gap-6 md:grid-cols-3">
          {PLANS.map((plan) => (
            <div
              key={plan.code}
              className={`flex flex-col justify-between rounded-3xl border p-7 ${
                plan.featured
                  ? "border-indigo-500 bg-white shadow-xl ring-2 ring-indigo-500/20 dark:bg-slate-900"
                  : "border-slate-200 bg-white dark:border-slate-800 dark:bg-slate-900"
              }`}
            >
              <div>
                <div className="flex items-center justify-between">
                  <h2 className="text-xl font-bold">{plan.name}</h2>
                  {plan.featured && (
                    <span className="rounded-full bg-indigo-600 px-3 py-0.5 text-xs font-semibold text-white">
                      Most Popular
                    </span>
                  )}
                </div>
                <p className="mt-1.5 text-sm text-slate-500">{plan.subtitle}</p>
                <div className="mt-5 flex items-baseline gap-1">
                  <span className="text-4xl font-extrabold">{plan.price}</span>
                  <span className="text-sm text-slate-500">{plan.period}</span>
                </div>
                <ul className="mt-6 space-y-2.5 text-sm">
                  {plan.features.map((f) => (
                    <li key={f} className="flex items-start gap-2">
                      <Check className="mt-0.5 h-4 w-4 shrink-0 text-emerald-500" />
                      <span>{f}</span>
                    </li>
                  ))}
                </ul>
              </div>
              <Link
                href="/signup"
                className={`mt-8 block rounded-full py-2.5 text-center text-sm font-semibold transition ${
                  plan.featured
                    ? "btn-brand text-white"
                    : "border border-slate-300 hover:bg-slate-50 dark:border-slate-700 dark:hover:bg-slate-800"
                }`}
              >
                {plan.cta}
              </Link>
            </div>
          ))}
        </div>

        <div className="mt-10 rounded-3xl border border-slate-200 bg-white p-6 text-center dark:border-slate-800 dark:bg-slate-900">
          <h3 className="text-lg font-bold">Need Extra Non-Expiring Credits?</h3>
          <p className="mt-1 text-sm text-slate-600 dark:text-slate-300">
            Top up anytime inside your workspace: <strong>100 credits for $15</strong> or{" "}
            <strong>300 credits for $35</strong>. Credits never expire, unlock extra tailored resumes / cover letters /
            interviews past your Free monthly allowance (1 credit each), and auto-refund on dead links.
          </p>
        </div>
      </main>
    </div>
  );
}
