import Link from "next/link";
import { ArrowRight, Check, ShieldCheck, Sparkles, X } from "lucide-react";
import { BrandMark } from "@/components/BrandMark";
import { HeroActions, HeroResumeDemo, WorkspaceTour } from "@/components/HomeShowcase";
import { PublicNavbar } from "@/components/Navbar";
import { PricingActionLink } from "@/components/PricingActionLink";

const INDUSTRIES = [
  "Software & Data",
  "Healthcare & Nursing",
  "Finance & Accounting",
  "Retail & Operations",
  "Sales & Marketing",
  "Students & Co-op",
];

const WORKFLOW_STEPS = [
  {
    step: "01",
    title: "Upload your CV once",
    detail:
      "Drop in a PDF, DOCX, TXT, or resume photo (plus optional GitHub repos and certifications). SmartResume saves your verified Master Profile so you never re-type your history.",
  },
  {
    step: "02",
    title: "Tailor honestly to any job",
    detail:
      "Paste any job description, search live postings with Match Scores, or import a direct job URL on Pro. Every bullet is tailored using only your real experience, with missing requirements flagged honestly.",
  },
  {
    step: "03",
    title: "Export, track & prep interviews",
    detail:
      "Download a crisp 1-page PDF or DOCX and formal cover letter, track stages on your Applications Kanban board with follow-up reminders, draft recruiter replies, and practice STAR interviews.",
  },
];

const COMPARISON_ROWS = [
  {
    feature: "Zero made-up skills or fake metrics",
    smartresume: "Strict citation grounding + honest missing-skill list",
    chatgpt: "Regularly invents tools and numbers you never used",
  },
  {
    feature: "Ready-to-send 1-page PDF & DOCX",
    smartresume: "4 executive templates with auto 1-page fit & full Unicode fonts",
    chatgpt: "Plain text output you still have to format in Word or LaTeX",
  },
  {
    feature: "Live ATS keyword check & inline editing",
    smartresume: "Edit bullets, skills & certs inline with instant ATS rescoring",
    chatgpt: "No real ATS score or visual side-by-side diff",
  },
  {
    feature: "Reuse your Master CV across every job",
    smartresume: "Saved once, automatically ranks your strongest roles & projects",
    chatgpt: "Copy-paste your full resume into every new chat thread",
  },
  {
    feature: "Full job-search workspace in one place",
    smartresume: "Live job search, Kanban tracker, Reply Assistant & STAR coach",
    chatgpt: "Disconnected chat history with no tracking or exports",
  },
];

const HOME_PLANS = [
  {
    code: "free",
    name: "Free",
    badge: "Beta",
    price: "$0",
    period: "/month",
    subtitle: "Everything you need to start tailoring resumes, searching live jobs, and tracking applications.",
    cta: "Start Free",
    featured: false,
    features: [
      "10 fact-grounded tailored resumes / month",
      "5 formal 1-page cover letters / month",
      "2 AI STAR Mock Interviews / month (voice or text)",
      "Unlimited live job search, Match Evidence & Kanban tracker",
      "AI Reply Assistant, ATS Answer Library & manual inline edits",
      "Permanent PDF, DOCX & TXT export access forever",
    ],
  },
  {
    code: "pro_monthly",
    name: "Pro",
    badge: "Coming Soon",
    price: "$10",
    period: "/month ($8/mo billed annually)",
    subtitle: "For active job seekers who want unlimited tailoring, faster workflows, and hosted recruiter links. Stripe Checkout launches after Beta.",
    cta: "Pro Coming Soon · Try Free Beta",
    featured: true,
    features: [
      "Unlimited tailored resumes & AI single-bullet rewriter",
      "Unlimited formal 1-page cover letters (PDF & DOCX)",
      "Direct Job URL extractor + 5-file Application Packet .zip",
      "Clean hosted resume links (/r/{slug}) + private recruiter analytics",
      "Unlimited multi-industry STAR Mock Interviews",
      "Formal Stripe PDF invoices & one-click self-serve cancel",
    ],
  },
];

const FAQS = [
  {
    q: "Will SmartResume ever invent skills or experience I do not have?",
    a: "Never in Grounded Mode. Every tailored bullet, skill, and certification traces directly to your saved Master Profile. Missing requirements from the job description are shown in an honest gap list rather than fabricated on your resume.",
  },
  {
    q: "What is Stretch + Study Guide mode?",
    a: "If you are applying to a stretch role where you are missing 1 to 3 adjacent skills, optional Stretch mode reframes your transferable experience honestly and creates a focused interview study checklist so you know what to brush up on before the call.",
  },
  {
    q: "Does every resume really fit on 1 page, and does it support international names?",
    a: "Yes. Our PDF engine balances typography and spacing automatically so your resume stays clean on 1 US Letter page across LaTeX SWE, Harvard, Modern, and Classic layouts, using Unicode TTF fonts so Vietnamese, European accents, and symbols render cleanly.",
  },
  {
    q: "Does SmartResume work outside software engineering?",
    a: "Yes. SmartResume adapts section titles, skills, cover letters, and STAR interview questions across software, data, healthcare, finance, retail operations, sales, marketing, and student/co-op applications.",
  },
  {
    q: "What is included in Free vs Pro ($10/month)?",
    a: "Free gives you 10 tailored resumes, 5 cover letters, 2 mock interviews per month, plus unlimited job search, Kanban tracking, Reply Assistant, Answer Library, and manual inline edits. Pro ($10/mo or $8/mo annual) unlocks unlimited usage plus Direct Job URL extraction, AI bullet rewrites, 5-file Packet .zip exports, and hosted /r/{slug} links with recruiter analytics.",
  },
  {
    q: "Can I cancel anytime and export or delete my data?",
    a: "Yes. You can cancel in one click through the Stripe Billing Portal and keep permanent read and export access to all your documents. From Settings you can download a full JSON archive or permanently delete your account and stored files anytime.",
  },
];

const JSON_LD = [
  {
    "@context": "https://schema.org",
    "@type": "SoftwareApplication",
    name: "SmartResume",
    url: "https://smartresume.dev",
    applicationCategory: "BusinessApplication",
    operatingSystem: "Web",
    description:
      "Fact-grounded AI resume tailor and all-in-one job search workspace with 1-page Unicode PDF templates, formal cover letters, live job search, Kanban tracking, AI reply drafts, and STAR mock interviews.",
    offers: [
      {
        "@type": "Offer",
        name: "Free Beta",
        price: "0",
        priceCurrency: "USD",
      },
      {
        "@type": "Offer",
        name: "Pro Unlimited",
        price: "10",
        priceCurrency: "USD",
      },
    ],
  },
  {
    "@context": "https://schema.org",
    "@type": "FAQPage",
    mainEntity: FAQS.map((item) => ({
      "@type": "Question",
      name: item.q,
      acceptedAnswer: {
        "@type": "Answer",
        text: item.a,
      },
    })),
  },
];

export default function HomePage() {
  return (
    <div className="min-h-screen bg-[#fafafa] text-zinc-950 dark:bg-[#09090b] dark:text-zinc-50">
      <script
        type="application/ld+json"
        dangerouslySetInnerHTML={{ __html: JSON.stringify(JSON_LD) }}
      />
      <PublicNavbar />

      {/* Outcome-First Interactive Hero */}
      <section className="relative border-b border-zinc-200/80 bg-white dark:border-zinc-800/80 dark:bg-[#09090b]">
        <div className="bg-enterprise-grid pointer-events-none absolute inset-0 opacity-50 [mask-image:linear-gradient(to_bottom,black_35%,transparent_100%)]" />
        <div className="relative mx-auto max-w-6xl px-4 py-14 sm:px-6 lg:py-20">
          <div className="grid items-center gap-10 lg:grid-cols-12 lg:gap-12">
            {/* Left Value Proposition */}
            <div className="lg:col-span-6">
              <div className="inline-flex items-center gap-2 rounded-full border border-emerald-200 bg-emerald-50/80 px-3 py-1 text-xs font-medium text-emerald-800 dark:border-emerald-900/70 dark:bg-emerald-950/40 dark:text-emerald-300">
                <ShieldCheck className="h-3.5 w-3.5" />
                Public Beta · Zero fabricated skills · Works for any industry
              </div>

              <h1 className="mt-5 text-4xl font-semibold tracking-[-0.03em] text-zinc-950 dark:text-white sm:text-5xl sm:leading-[1.06]">
                Tailor a truthful 1-page resume for any job in 60 seconds.
              </h1>

              <p className="mt-4 max-w-lg text-[15px] leading-relaxed text-zinc-600 dark:text-zinc-400">
                Upload your CV once (PDF, DOCX, or photo). Generate ATS-ready 1-page resumes and cover letters with zero
                invented skills, search live jobs with match scores, track applications, and practice STAR interviews.
              </p>

              <HeroActions />

              <div className="mt-6 flex flex-wrap items-center gap-x-5 gap-y-2 text-xs text-zinc-500 dark:text-zinc-400">
                <span className="inline-flex items-center gap-1.5">
                  <Check className="h-3.5 w-3.5 text-emerald-600 dark:text-emerald-400" />
                  10 free tailored resumes / month
                </span>
                <span className="inline-flex items-center gap-1.5">
                  <Check className="h-3.5 w-3.5 text-emerald-600 dark:text-emerald-400" />
                  No credit card required
                </span>
                <span className="inline-flex items-center gap-1.5">
                  <Check className="h-3.5 w-3.5 text-emerald-600 dark:text-emerald-400" />
                  Keep all your exports forever
                </span>
              </div>
            </div>

            {/* Right Interactive 4-Template Resume + Honest Diff Preview */}
            <div className="lg:col-span-6">
              <HeroResumeDemo />
            </div>
          </div>

          {/* Multi-Industry + Grounded vs Stretch Strip */}
          <div className="mt-14 rounded-2xl border border-zinc-200 bg-zinc-50/70 p-5 dark:border-zinc-800 dark:bg-[#111114]">
            <div className="flex flex-col justify-between gap-4 md:flex-row md:items-center">
              <div>
                <div className="text-xs font-semibold uppercase tracking-wider text-zinc-500">
                  Built for real job seekers across every field
                </div>
                <div className="mt-2 flex flex-wrap gap-1.5">
                  {INDUSTRIES.map((ind) => (
                    <span
                      key={ind}
                      className="rounded-full border border-zinc-200 bg-white px-3 py-1 text-xs font-medium text-zinc-700 dark:border-zinc-800 dark:bg-zinc-900 dark:text-zinc-300"
                    >
                      {ind}
                    </span>
                  ))}
                </div>
              </div>
              <div className="flex items-start gap-2.5 rounded-xl border border-indigo-200/80 bg-white px-4 py-3 text-xs dark:border-indigo-900/60 dark:bg-zinc-900/70 md:max-w-sm">
                <Sparkles className="mt-0.5 h-4 w-4 shrink-0 text-indigo-600 dark:text-indigo-400" />
                <div className="text-zinc-600 dark:text-zinc-300">
                  <strong className="text-zinc-950 dark:text-white">Grounded or Stretch Mode:</strong> Stay 100% strict
                  to your CV, or opt into Stretch + Study Guide to prepare for 1 to 3 adjacent skills before interviews.
                </div>
              </div>
            </div>
          </div>
        </div>
      </section>

      {/* Complete Interactive Workspace Tour */}
      <section className="mx-auto max-w-6xl px-4 pt-16 sm:px-6 lg:pt-20">
        <div className="max-w-2xl">
          <div className="text-xs font-semibold uppercase tracking-widest text-indigo-600 dark:text-indigo-400">
            Inside the Workspace
          </div>
          <h2 className="mt-2 text-2xl font-semibold tracking-[-0.02em] text-zinc-950 dark:text-white sm:text-3xl">
            Every tool you need from first application to final offer.
          </h2>
          <p className="mt-2 text-sm text-zinc-600 dark:text-zinc-400">
            Click through each module below to see what is included in Free Beta and what unlocks with Pro.
          </p>
        </div>

        <WorkspaceTour />
      </section>

      {/* How It Works in 3 Steps */}
      <section className="mx-auto max-w-6xl px-4 pt-16 sm:px-6 lg:pt-20">
        <div className="max-w-2xl">
          <div className="text-xs font-semibold uppercase tracking-widest text-zinc-500">How It Works</div>
          <h2 className="mt-2 text-2xl font-semibold tracking-[-0.02em] text-zinc-950 dark:text-white sm:text-3xl">
            Upload once. Apply cleanly in under a minute.
          </h2>
        </div>

        <div className="mt-7 grid gap-4 md:grid-cols-3">
          {WORKFLOW_STEPS.map((item) => (
            <div
              key={item.step}
              className="rounded-xl border border-zinc-200 bg-white p-6 dark:border-zinc-800 dark:bg-[#111114]"
            >
              <div className="inline-flex h-7 w-7 items-center justify-center rounded-md bg-zinc-950 font-mono-code text-xs font-semibold text-white dark:bg-white dark:text-zinc-950">
                {item.step}
              </div>
              <h3 className="mt-4 text-base font-semibold tracking-tight text-zinc-950 dark:text-white">
                {item.title}
              </h3>
              <p className="mt-2 text-xs leading-relaxed text-zinc-600 dark:text-zinc-400">{item.detail}</p>
            </div>
          ))}
        </div>
      </section>

      {/* SmartResume vs ChatGPT */}
      <section className="mx-auto max-w-6xl px-4 pt-16 sm:px-6 lg:pt-20">
        <div className="max-w-2xl">
          <div className="text-xs font-semibold uppercase tracking-widest text-zinc-500">Why SmartResume</div>
          <h2 className="mt-2 text-2xl font-semibold tracking-[-0.02em] text-zinc-950 dark:text-white sm:text-3xl">
            SmartResume vs pasting your resume into ChatGPT.
          </h2>
        </div>

        <div className="mt-6 overflow-x-auto rounded-xl border border-zinc-200 bg-white dark:border-zinc-800 dark:bg-[#111114]">
          <table className="w-full min-w-[600px] border-collapse text-left text-xs">
            <thead>
              <tr className="border-b border-zinc-200 bg-zinc-50/80 dark:border-zinc-800 dark:bg-zinc-900/60">
                <th className="px-5 py-3.5 font-semibold text-zinc-700 dark:text-zinc-300">What Matters</th>
                <th className="px-5 py-3.5 font-semibold text-emerald-700 dark:text-emerald-400">SmartResume</th>
                <th className="px-5 py-3.5 font-semibold text-zinc-500">Generic ChatGPT</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-zinc-200/80 dark:divide-zinc-800/80">
              {COMPARISON_ROWS.map((row) => (
                <tr key={row.feature}>
                  <td className="px-5 py-3.5 font-medium text-zinc-900 dark:text-zinc-100">{row.feature}</td>
                  <td className="px-5 py-3.5 text-zinc-800 dark:text-zinc-200">
                    <span className="inline-flex items-start gap-2">
                      <Check className="mt-0.5 h-3.5 w-3.5 shrink-0 text-emerald-600 dark:text-emerald-400" />
                      <span>{row.smartresume}</span>
                    </span>
                  </td>
                  <td className="px-5 py-3.5 text-zinc-500 dark:text-zinc-400">
                    <span className="inline-flex items-start gap-2">
                      <X className="mt-0.5 h-3.5 w-3.5 shrink-0 text-rose-500" />
                      <span>{row.chatgpt}</span>
                    </span>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </section>

      {/* Transparent 2-Tier Pricing Right on Home Page */}
      <section className="mx-auto max-w-6xl px-4 pt-16 sm:px-6 lg:pt-20">
        <div className="max-w-2xl">
          <div className="text-xs font-semibold uppercase tracking-widest text-zinc-500">Public Beta Pricing</div>
          <h2 className="mt-2 text-2xl font-semibold tracking-[-0.02em] text-zinc-950 dark:text-white sm:text-3xl">
            Free during Public Beta. Planned Pro tier below.
          </h2>
          <p className="mt-2 text-sm text-zinc-600 dark:text-zinc-400">
            SmartResume is currently in Public Beta with no credit card required. Pro Stripe Checkout is built and
            opening soon, with permanent access to every document you create even if you cancel.
          </p>
        </div>

        <div className="mt-7 grid gap-5 md:grid-cols-2">
          {HOME_PLANS.map((plan) => (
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
                  <h3 className="text-base font-semibold text-zinc-950 dark:text-white">{plan.name}</h3>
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
              <PricingActionLink planCode={plan.code} featured={plan.featured} label={plan.cta} />
            </div>
          ))}
        </div>
      </section>

      {/* Frequently Asked Questions */}
      <section className="mx-auto max-w-6xl px-4 py-16 sm:px-6 lg:py-20">
        <div className="max-w-2xl">
          <div className="text-xs font-semibold uppercase tracking-widest text-zinc-500">FAQ</div>
          <h2 className="mt-2 text-2xl font-semibold tracking-[-0.02em] text-zinc-950 dark:text-white sm:text-3xl">
            Straight answers before you sign up.
          </h2>
        </div>

        <div className="mt-6 grid gap-4 md:grid-cols-2">
          {FAQS.map((item) => (
            <div
              key={item.q}
              className="rounded-xl border border-zinc-200 bg-white p-5 dark:border-zinc-800 dark:bg-[#111114]"
            >
              <h3 className="text-sm font-semibold text-zinc-950 dark:text-white">{item.q}</h3>
              <p className="mt-2 text-xs leading-relaxed text-zinc-600 dark:text-zinc-400">{item.a}</p>
            </div>
          ))}
        </div>

        {/* Bottom CTA Banner */}
        <div className="mt-14 flex flex-wrap items-center justify-between gap-6 rounded-2xl border border-zinc-200 bg-white px-7 py-6 dark:border-zinc-800 dark:bg-[#111114]">
          <div>
            <h3 className="text-lg font-semibold tracking-tight text-zinc-950 dark:text-white">
              See your own resume tailored in 60 seconds, with zero signup required.
            </h3>
            <p className="mt-1 text-sm text-zinc-600 dark:text-zinc-400">
              Try a sample role or upload your real PDF/DOCX right now and judge the quality for yourself.
            </p>
          </div>
          <div className="flex flex-wrap items-center gap-2.5">
            <Link
              href="/start"
              className="btn-brand inline-flex items-center gap-1.5 rounded-lg px-5 py-2.5 text-sm font-medium"
            >
              Try Free in 60 Seconds
              <ArrowRight className="h-4 w-4" />
            </Link>
            <Link
              href="/tools"
              className="rounded-lg border border-zinc-300 bg-white px-4 py-2.5 text-sm font-medium text-zinc-800 transition hover:bg-zinc-50 dark:border-zinc-700 dark:bg-zinc-900 dark:text-zinc-200 dark:hover:bg-zinc-800"
            >
              Free ATS Scanner
            </Link>
          </div>
        </div>
      </section>

      {/* Footer */}
      <footer className="border-t border-zinc-200 bg-white py-8 dark:border-zinc-800 dark:bg-[#09090b]">
        <div className="mx-auto flex max-w-6xl flex-wrap items-center justify-between gap-4 px-4 text-xs text-zinc-500 sm:px-6">
          <div className="flex items-center gap-2.5">
            <BrandMark size={20} />
            <span className="font-medium text-zinc-700 dark:text-zinc-300">SmartResume</span>
            <span>· © {new Date().getFullYear()} All rights reserved.</span>
          </div>
          <div className="flex flex-wrap items-center gap-6">
            <Link href="/start" className="transition hover:text-zinc-950 dark:hover:text-white">
              Live Demo
            </Link>
            <Link href="/tools" className="transition hover:text-zinc-950 dark:hover:text-white">
              ATS Tools
            </Link>
            <Link href="/pricing" className="transition hover:text-zinc-950 dark:hover:text-white">
              Pricing
            </Link>
            <Link href="/privacy" className="transition hover:text-zinc-950 dark:hover:text-white">
              Privacy
            </Link>
            <Link href="/terms" className="transition hover:text-zinc-950 dark:hover:text-white">
              Terms
            </Link>
            <a href="mailto:support@smartresume.dev" className="transition hover:text-zinc-950 dark:hover:text-white">
              support@smartresume.dev
            </a>
          </div>
        </div>
      </footer>
    </div>
  );
}
