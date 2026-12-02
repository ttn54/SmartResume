import Link from "next/link";
import { Check, ShieldCheck } from "lucide-react";
import { PublicNavbar } from "@/components/Navbar";

const PLANS = [
  {
    code: "free",
    name: "Free",
    badge: "Beta",
    price: "$0",
    period: "/month",
    subtitle: "Explore live matches and tailor resumes with zero credit card required.",
    cta: "Start Free",
    featured: false,
    features: [
      "10 fact-grounded tailored resumes / month",
      "5 formal 1-page cover letters / month",
      "2 AI STAR Mock Interviews / month",
      "Unlimited job search & Match Evidence cards",
      "Permanent tracker & export history forever",
    ],
  },
  {
    code: "pro_monthly",
    name: "Pro",
    badge: "Recommended",
    price: "$10",
    period: "/month",
    subtitle: "Complete precision job search toolkit with unlimited studio exports.",
    cta: "Get Pro",
    featured: true,
    features: [
      "Unlimited tailored resumes & live ATS inline editor",
      "Unlimited formal 1-page cover letters (PDF & DOCX)",
      "Direct Job URL extractor + 5-file Application Packet .zip",
      "Hosted resume links (/r/{slug}) + recruiter view & PDF analytics",
      "Unlimited multi-industry STAR Mock Interviews",
      "50 non-expiring credits / month + auto-refund on failed runs",
    ],
  },
  {
    code: "power_monthly",
    name: "Ultra",
    badge: "High Volume",
    price: "$25",
    period: "/month",
    subtitle: "High-volume monthly credit capacity and AI career inbox automation.",
    cta: "Get Ultra",
    featured: false,
    features: [
      "Everything in Pro",
      "250 non-expiring credits / month",
      "AI Reply Assistant for recruiter email triage, Kanban sync & reply drafts",
      "AI Answer Library grounded in your Master CV",
      "Prorated instant upgrades & formal Stripe PDF invoices",
      "One-click self-serve cancel - permanent data access",
    ],
  },
];

export default function PricingPage() {
  return (
    <div className="min-h-screen bg-[#fafafa] dark:bg-[#09090b]">
      <PublicNavbar />
      <main className="mx-auto max-w-6xl px-4 py-16 sm:px-6">
        <div className="max-w-2xl">
          <div className="inline-flex items-center gap-2 rounded-md border border-zinc-200 bg-white px-2.5 py-1 text-[11px] font-medium uppercase tracking-wider text-zinc-700 dark:border-zinc-800 dark:bg-zinc-900 dark:text-zinc-300">
            <ShieldCheck className="h-3.5 w-3.5 text-emerald-600 dark:text-emerald-400" />
            Transparent Pricing · Cancel Anytime
          </div>
          <h1 className="mt-4 text-3xl font-semibold tracking-[-0.03em] text-zinc-950 dark:text-white sm:text-4xl">
            Predictable pricing with zero dark patterns.
          </h1>
          <p className="mt-3 text-[15px] leading-relaxed text-zinc-600 dark:text-zinc-400">
            Credits never expire, failed runs refund automatically, and you retain permanent read and export access to
            every resume and application record even after canceling.
          </p>
        </div>

        <div className="mt-10 grid gap-5 md:grid-cols-3">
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
                <div className="mt-5 flex items-baseline gap-1 border-b border-zinc-100 pb-5 dark:border-zinc-800/80">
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

        {/* Non-Expiring Credit Packs Strip */}
        <div className="mt-8 flex flex-wrap items-center justify-between gap-4 rounded-xl border border-zinc-200 bg-white p-6 dark:border-zinc-800 dark:bg-[#111114]">
          <div className="max-w-2xl">
            <h3 className="text-sm font-semibold text-zinc-950 dark:text-white">Pay-As-You-Go Non-Expiring Credit Packs</h3>
            <p className="mt-1 text-xs leading-relaxed text-zinc-600 dark:text-zinc-400">
              Top up anytime inside Billing: <strong className="text-zinc-900 dark:text-zinc-200">100 credits for $15</strong> or{" "}
              <strong className="text-zinc-900 dark:text-zinc-200">300 credits for $35</strong>. Credits never expire,
              automatically unlock extra tailored resumes, cover letters, or mock interviews past your Free monthly allowance
              (1 credit each), and generate formal Stripe PDF invoices.
            </p>
          </div>
          <Link
            href="/app/billing"
            className="rounded-lg border border-zinc-300 bg-white px-4 py-2 text-xs font-medium text-zinc-900 transition hover:bg-zinc-50 dark:border-zinc-700 dark:bg-zinc-900 dark:text-zinc-100 dark:hover:bg-zinc-800"
          >
            Manage in Billing
          </Link>
        </div>
      </main>
    </div>
  );
}
