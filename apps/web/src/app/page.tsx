import Link from "next/link";
import { ArrowRight, Check, ShieldCheck, X } from "lucide-react";
import { BrandMark } from "@/components/BrandMark";
import {
  BentoToolsDeck,
  EditorialProductShowcase,
  GroundedShieldMotif,
  HeroActions,
  InteractiveWorkflowStage,
} from "@/components/HomeShowcase";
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
    subtitle:
      "For active job seekers who want unlimited tailoring, faster workflows, and hosted recruiter links. Stripe Checkout launches after Beta.",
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

const MARQUEE_WORDS = ["Ingest", "Match", "Tailor", "Export", "Interview"];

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
    <div className="min-h-screen overflow-x-clip bg-[#121316] text-[#f4f2ec] selection:bg-emerald-400 selection:text-zinc-950">
      <script
        type="application/ld+json"
        dangerouslySetInnerHTML={{ __html: JSON.stringify(JSON_LD) }}
      />

      <PublicNavbar variant="editorial" />

      {/* ================================================================== */}
      {/* 1. ATMOSPHERIC EDITORIAL HERO WITH FLOATING DEPTH-OF-FIELD CARDS   */}
      {/* ================================================================== */}
      <section className="relative flex min-h-[calc(100vh-4rem)] flex-col justify-center overflow-hidden px-4 pb-20 pt-16 sm:px-6 lg:pt-20">
        {/* Subtle atmospheric lighting */}
        <div className="pointer-events-none absolute inset-0 bg-[radial-gradient(ellipse_60%_45%_at_50%_35%,rgba(16,185,129,0.08),transparent_70%)]" />
        <div className="pointer-events-none absolute inset-0 opacity-[0.18] [background-image:radial-gradient(rgba(255,255,255,0.16)_1px,transparent_1px)] [background-size:28px_28px] [mask-image:radial-gradient(ellipse_75%_65%_at_50%_45%,black,transparent)]" />

        {/* Floating Proof Card 1 (Top-Left, Sharp Foreground) */}
        <div className="animate-sr-float pointer-events-none absolute left-6 top-20 hidden w-56 -rotate-6 rounded-2xl border border-white/10 bg-[#1b1915]/95 p-3.5 shadow-[0_24px_60px_rgba(0,0,0,0.55)] backdrop-blur-md xl:block">
          <div className="flex items-center justify-between text-[10px]">
            <span className="inline-flex items-center gap-1.5 font-semibold text-emerald-300">
              <span className="h-2 w-2 rounded-full bg-emerald-400" />
              Databricks
            </span>
            <span className="font-mono-code text-zinc-500">LIVE ATS</span>
          </div>
          <div className="mt-1.5 text-sm font-semibold text-[#f4f2ec]">Backend SWE Intern</div>
          <div className="mt-1.5 flex gap-1.5 text-[9px] text-zinc-400">
            <span className="rounded-full border border-white/10 px-2 py-0.5">Remote</span>
            <span className="rounded-full border border-white/10 px-2 py-0.5">Full-time</span>
          </div>
          <div className="mt-3 flex items-center justify-between border-t border-white/8 pt-2 text-[10px]">
            <span className="inline-flex items-center gap-1 rounded-md bg-white/8 px-2 py-0.5 text-zinc-200">
              <Check className="h-3 w-3 text-emerald-400" /> Grounded CV
            </span>
            <span className="font-mono-code font-semibold text-emerald-300">92% match</span>
          </div>
        </div>

        {/* Floating Proof Card 2 (Top-Right, Sharp Foreground) */}
        <div className="animate-sr-float-slow pointer-events-none absolute right-8 top-24 hidden w-56 rotate-5 rounded-2xl border border-white/10 bg-[#1b1915]/95 p-3.5 shadow-[0_24px_60px_rgba(0,0,0,0.55)] backdrop-blur-md xl:block">
          <div className="flex items-center justify-between text-[10px]">
            <span className="font-semibold text-sky-300">Fact-Check Audit</span>
            <span className="font-mono-code text-zinc-500">1-PAGE PDF</span>
          </div>
          <div className="mt-1.5 text-sm font-semibold text-[#f4f2ec]">ATS Score 58 -&gt; 92</div>
          <div className="mt-1.5 flex gap-1.5 text-[9px] text-zinc-400">
            <span className="rounded-full border border-white/10 px-2 py-0.5">LaTeX SWE</span>
            <span className="rounded-full border border-white/10 px-2 py-0.5">DOCX</span>
          </div>
          <div className="mt-3 flex items-center justify-between border-t border-white/8 pt-2 text-[10px]">
            <span className="inline-flex items-center gap-1 rounded-md bg-emerald-500/15 px-2 py-0.5 text-emerald-300">
              <ShieldCheck className="h-3 w-3" /> 0 fake skills
            </span>
            <span className="font-mono-code text-zinc-400">60s</span>
          </div>
        </div>

        {/* Floating Proof Card 3 (Bottom-Right, Sharp Foreground) */}
        <div className="animate-sr-float pointer-events-none absolute bottom-14 right-10 hidden w-56 -rotate-4 rounded-2xl border border-white/10 bg-[#191815]/95 p-3.5 shadow-[0_24px_60px_rgba(0,0,0,0.6)] backdrop-blur-md xl:block">
          <div className="flex items-center justify-between font-mono-code text-[9px] uppercase tracking-wider text-zinc-500">
            <span>Interview Coach</span>
            <span className="text-emerald-300">STAR READY</span>
          </div>
          <div className="mt-2.5 text-sm font-semibold text-[#f4f2ec]">Backend Engineer</div>
          <div className="mt-1.5 flex gap-1.5 text-[9px] text-zinc-400">
            <span className="rounded-full border border-white/10 px-2 py-0.5">Clarity 9/10</span>
            <span className="rounded-full border border-white/10 px-2 py-0.5">Voice + Text</span>
          </div>
          <div className="mt-3 flex items-center justify-between border-t border-white/8 pt-2 text-[10px]">
            <span className="rounded-md bg-white/8 px-2 py-0.5 text-zinc-200">Grounded answers</span>
            <span className="font-mono-code font-semibold text-emerald-300">Ready</span>
          </div>
        </div>

        {/* Floating Proof Card 4 (Mid-Left Peripheral Depth-of-Field) */}
        <div className="pointer-events-none absolute -left-8 bottom-36 hidden w-52 rotate-6 rounded-2xl border border-white/8 bg-[#1a1814]/80 p-3.5 opacity-65 blur-[1.2px] xl:block">
          <div className="font-mono-code text-[9px] text-zinc-500">COVER LETTER · FORMAL</div>
          <div className="mt-1 text-xs font-semibold text-zinc-200">Northstar Cloud</div>
          <div className="mt-2 flex items-center justify-between text-[10px] text-zinc-400">
            <span>1-Page PDF</span>
            <span className="text-emerald-300">89% match</span>
          </div>
        </div>

        {/* Floating Proof Card 5 (Bottom-Left Peripheral Depth-of-Field) */}
        <div className="pointer-events-none absolute bottom-12 left-36 hidden w-48 -rotate-5 rounded-2xl border border-white/8 bg-[#1a1814]/75 p-3 opacity-55 blur-[1.6px] 2xl:block">
          <div className="font-mono-code text-[9px] text-amber-300">HONEST GAP FLAGGED</div>
          <div className="mt-1 text-xs font-semibold text-zinc-200">Kubernetes kept off CV</div>
          <div className="mt-1.5 text-[10px] text-zinc-400">Added to Study Guide</div>
        </div>

        {/* Center Hero Statement */}
        <div className="relative z-10 mx-auto max-w-4xl text-center">
          <div className="inline-flex items-center gap-2 rounded-full border border-white/10 bg-[#1c1a17]/90 px-3.5 py-1.5 font-mono-code text-[11px] font-medium text-zinc-300 shadow-lg">
            <span className="h-2 w-2 rounded-full bg-emerald-400 shadow-[0_0_8px_rgba(52,211,153,0.9)]" />
            <span>Public Beta · Zero fabricated skills · Works for any industry</span>
          </div>

          <h1 className="mt-7 font-display text-5xl font-extrabold leading-[0.98] tracking-[-0.045em] text-[#edeae1] sm:text-7xl lg:text-[84px]">
            <span>Stop </span>
            <span className="relative inline-block text-[#edeae1]/95">
              rewriting
              {/* Signature dotted strikethrough accent */}
              <span
                aria-hidden="true"
                className="pointer-events-none absolute left-[-2%] right-[-2%] top-[54%] flex -translate-y-1/2 items-center justify-between gap-1.5 px-1"
              >
                {Array.from({ length: 13 }).map((_, i) => (
                  <span
                    key={i}
                    className="h-2 w-2 rounded-full bg-emerald-400 shadow-[0_0_10px_rgba(52,211,153,0.75)] sm:h-2.5 sm:w-2.5"
                  />
                ))}
              </span>
            </span>
            <br />
            <span>Start </span>
            <span className="mt-1.5 inline-block rounded-md bg-[#262a31] px-4 pb-1 pt-0.5 text-[#f4f2ec] shadow-inner sm:px-5">
              interviewing
            </span>
          </h1>

          <p className="mx-auto mt-7 max-w-xl text-sm leading-relaxed text-zinc-400 sm:text-base">
            Upload your CV once (PDF, DOCX, or photo). SmartResume tailors truthful 1-page resumes and cover letters to
            every role, matches live jobs, and preps you for STAR interviews.
          </p>

          <HeroActions />

          <div className="mt-8 flex flex-wrap items-center justify-center gap-x-6 gap-y-2 text-xs text-zinc-500">
            <span className="inline-flex items-center gap-1.5">
              <Check className="h-3.5 w-3.5 text-emerald-400" />
              10 free tailored resumes / month
            </span>
            <span className="inline-flex items-center gap-1.5">
              <Check className="h-3.5 w-3.5 text-emerald-400" />
              No credit card required
            </span>
            <span className="inline-flex items-center gap-1.5">
              <Check className="h-3.5 w-3.5 text-emerald-400" />
              Keep all your exports forever
            </span>
          </div>
        </div>
      </section>

      {/* ================================================================== */}
      {/* 2. INTERACTIVE 4-STEP ENGINE + DOT-MATRIX PROOF BAR                */}
      {/* ================================================================== */}
      <section id="how-it-works" className="scroll-mt-24 border-t border-white/6 bg-[#141518] py-20 lg:py-28">
        <InteractiveWorkflowStage />
      </section>

      {/* ================================================================== */}
      {/* 3. BOLD EDITORIAL MANIFESTO STATEMENT BAND                         */}
      {/* ================================================================== */}
      <section className="border-y border-white/6 bg-[#1f1d19] px-4 py-24 text-center sm:px-6 lg:py-32">
        <div className="mx-auto max-w-3xl">
          <p className="font-display text-3xl font-bold leading-[1.15] tracking-[-0.035em] text-[#edeae1] sm:text-5xl">
            The job hunt is already
            <br />
            its own full-time job.
          </p>
          <p className="mt-6 font-display text-2xl font-semibold leading-[1.2] tracking-[-0.03em] text-[#edeae1]/85 sm:text-4xl">
            Rewriting bullets. Fighting 2-page PDFs.
            <br />
            Hoping AI didn&apos;t invent a skill.
          </p>

          <GroundedShieldMotif />

          <p className="font-display text-3xl font-bold leading-[1.15] tracking-[-0.035em] text-[#edeae1] sm:text-5xl">
            Meet a workspace grounded in
            <br />
            your <span className="text-emerald-400">real proof</span>.
          </p>

          <div className="mt-10 flex flex-wrap items-center justify-center gap-2">
            {INDUSTRIES.map((ind) => (
              <span
                key={ind}
                className="rounded-full border border-white/10 bg-black/20 px-3 py-1 text-xs font-medium text-zinc-300"
              >
                {ind}
              </span>
            ))}
          </div>
        </div>
      </section>

      {/* ================================================================== */}
      {/* 4. 5-CARD COLOR-BLOCKED BENTO FEATURE DECK (+ OUR TOOLS)           */}
      {/* ================================================================== */}
      <section className="bg-[#121316] px-4 py-20 sm:px-6 lg:py-28">
        <div className="mx-auto max-w-6xl">
          <div className="font-mono-code text-[11px] uppercase tracking-widest text-zinc-500">+ Our Tools</div>
          <h2 className="mt-3 font-display text-4xl font-bold leading-[1.02] tracking-[-0.04em] text-[#f4f2ec] sm:text-6xl">
            The whole hunt,
            <br />
            <span className="mt-1 inline-block rounded-sm bg-[#272a30] px-3 py-0.5 text-[#f4f2ec]">handled.</span>
          </h2>

          <BentoToolsDeck />
        </div>
      </section>

      {/* ================================================================== */}
      {/* 5. INTERACTIVE TABBED PRODUCT SHOWCASE (+ THE PRODUCT)             */}
      {/* ================================================================== */}
      <section id="see-it-working" className="scroll-mt-24 border-t border-white/6 bg-[#141518] py-20 lg:py-28">
        <EditorialProductShowcase />
      </section>

      {/* ================================================================== */}
      {/* 6. KINETIC OVERSIZED MARQUEE BAND                                  */}
      {/* ================================================================== */}
      <div className="overflow-hidden border-y border-white/8 bg-[#121316] py-7 select-none">
        <div className="animate-sr-marquee items-center">
          {[0, 1].map((dup) => (
            <div key={dup} className="flex shrink-0 items-center">
              {MARQUEE_WORDS.map((word) => (
                <div key={`${dup}-${word}`} className="flex items-center">
                  <span className="font-display text-6xl font-bold tracking-[-0.04em] text-[#e7e4dc]/90 sm:text-8xl">
                    {word}
                  </span>
                  <span className="mx-8 h-3.5 w-3.5 rounded-full bg-emerald-400 sm:mx-10 sm:h-4 sm:w-4" />
                </div>
              ))}
            </div>
          ))}
        </div>
      </div>

      {/* ================================================================== */}
      {/* 7. SMARTRESUME VS GENERIC CHATGPT                                  */}
      {/* ================================================================== */}
      <section className="mx-auto max-w-6xl px-4 pt-20 sm:px-6 lg:pt-24">
        <div className="max-w-2xl">
          <div className="font-mono-code text-[11px] uppercase tracking-widest text-zinc-500">+ Why SmartResume</div>
          <h2 className="mt-2 font-display text-3xl font-bold tracking-[-0.03em] text-[#f4f2ec] sm:text-4xl">
            SmartResume vs pasting your resume into ChatGPT.
          </h2>
        </div>

        <div className="mt-7 overflow-x-auto rounded-2xl border border-white/10 bg-[#17181c]">
          <table className="w-full min-w-[600px] border-collapse text-left text-xs">
            <thead>
              <tr className="border-b border-white/10 bg-white/[0.03]">
                <th className="px-5 py-4 font-semibold text-zinc-300">What Matters</th>
                <th className="px-5 py-4 font-semibold text-emerald-400">SmartResume</th>
                <th className="px-5 py-4 font-semibold text-zinc-500">Generic ChatGPT</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-white/8">
              {COMPARISON_ROWS.map((row) => (
                <tr key={row.feature} className="transition hover:bg-white/[0.02]">
                  <td className="px-5 py-4 font-medium text-[#f4f2ec]">{row.feature}</td>
                  <td className="px-5 py-4 text-zinc-200">
                    <span className="inline-flex items-start gap-2">
                      <Check className="mt-0.5 h-3.5 w-3.5 shrink-0 text-emerald-400" />
                      <span>{row.smartresume}</span>
                    </span>
                  </td>
                  <td className="px-5 py-4 text-zinc-500">
                    <span className="inline-flex items-start gap-2">
                      <X className="mt-0.5 h-3.5 w-3.5 shrink-0 text-rose-400/80" />
                      <span>{row.chatgpt}</span>
                    </span>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </section>

      {/* ================================================================== */}
      {/* 8. TRANSPARENT PUBLIC BETA PRICING                                 */}
      {/* ================================================================== */}
      <section className="mx-auto max-w-6xl px-4 pt-20 sm:px-6 lg:pt-24">
        <div className="max-w-2xl">
          <div className="font-mono-code text-[11px] uppercase tracking-widest text-zinc-500">
            + Public Beta Pricing
          </div>
          <h2 className="mt-2 font-display text-3xl font-bold tracking-[-0.03em] text-[#f4f2ec] sm:text-4xl">
            Free during Public Beta. Planned Pro tier below.
          </h2>
          <p className="mt-2.5 text-sm text-zinc-400">
            SmartResume is currently in Public Beta with no credit card required. Pro Stripe Checkout is built and
            opening soon, with permanent access to every document you create even if you cancel.
          </p>
        </div>

        <div className="mt-8 grid gap-5 md:grid-cols-2">
          {HOME_PLANS.map((plan) => (
            <div
              key={plan.code}
              className={`flex flex-col justify-between rounded-2xl border p-6 ${
                plan.featured
                  ? "border-emerald-400/35 bg-[#1b1d22] shadow-[0_20px_60px_rgba(0,0,0,0.45)]"
                  : "border-white/10 bg-[#16171b]"
              }`}
            >
              <div>
                <div className="flex items-center justify-between gap-2">
                  <h3 className="font-display text-lg font-bold text-[#f4f2ec]">{plan.name}</h3>
                  <span
                    className={`rounded-md px-2.5 py-0.5 font-mono-code text-[10px] font-semibold uppercase tracking-wider ${
                      plan.featured
                        ? "bg-emerald-500/20 text-emerald-300"
                        : "border border-white/10 bg-white/5 text-zinc-300"
                    }`}
                  >
                    {plan.badge}
                  </span>
                </div>
                <p className="mt-2 text-xs leading-relaxed text-zinc-400">{plan.subtitle}</p>
                <div className="mt-5 flex flex-wrap items-baseline gap-1.5 border-b border-white/8 pb-5">
                  <span className="font-display text-4xl font-bold tracking-tight tabular-nums text-[#f4f2ec]">
                    {plan.price}
                  </span>
                  <span className="text-xs text-zinc-400">{plan.period}</span>
                </div>
                <ul className="mt-5 space-y-2.5 text-[13px] text-zinc-300">
                  {plan.features.map((f) => (
                    <li key={f} className="flex items-start gap-2.5">
                      <Check className="mt-0.5 h-4 w-4 shrink-0 text-emerald-400" />
                      <span>{f}</span>
                    </li>
                  ))}
                </ul>
              </div>
              <PricingActionLink
                planCode={plan.code}
                featured={plan.featured}
                label={plan.cta}
                variant="editorial"
              />
            </div>
          ))}
        </div>
      </section>

      {/* ================================================================== */}
      {/* 9. FAQ & BOTTOM CTA BANNER                                         */}
      {/* ================================================================== */}
      <section className="mx-auto max-w-6xl px-4 py-20 sm:px-6 lg:py-24">
        <div className="max-w-2xl">
          <div className="font-mono-code text-[11px] uppercase tracking-widest text-zinc-500">+ FAQ</div>
          <h2 className="mt-2 font-display text-3xl font-bold tracking-[-0.03em] text-[#f4f2ec] sm:text-4xl">
            Straight answers before you sign up.
          </h2>
        </div>

        <div className="mt-7 grid gap-4 md:grid-cols-2">
          {FAQS.map((item) => (
            <div key={item.q} className="rounded-2xl border border-white/10 bg-[#17181c] p-5">
              <h3 className="text-sm font-semibold text-[#f4f2ec]">{item.q}</h3>
              <p className="mt-2 text-xs leading-relaxed text-zinc-400">{item.a}</p>
            </div>
          ))}
        </div>

        {/* Bottom CTA Banner */}
        <div className="mt-14 flex flex-wrap items-center justify-between gap-6 rounded-2xl border border-emerald-400/20 bg-gradient-to-r from-[#1a1c20] via-[#181d1b] to-[#1a1c20] px-7 py-8 shadow-2xl">
          <div>
            <h3 className="font-display text-xl font-bold tracking-tight text-[#f4f2ec] sm:text-2xl">
              See your own resume tailored in 60 seconds, with zero signup required.
            </h3>
            <p className="mt-1.5 text-sm text-zinc-400">
              Try a sample role or upload your real PDF/DOCX right now and judge the quality for yourself.
            </p>
          </div>
          <div className="flex flex-wrap items-center gap-2.5">
            <Link
              href="/start"
              className="inline-flex items-center gap-1.5 rounded-xl bg-[#f4f2ec] px-5 py-2.5 text-sm font-semibold text-[#111214] transition hover:bg-white"
            >
              Try Free in 60 Seconds
              <ArrowRight className="h-4 w-4" />
            </Link>
            <Link
              href="/tools"
              className="rounded-xl border border-white/15 bg-white/5 px-4 py-2.5 text-sm font-medium text-zinc-200 transition hover:bg-white/10"
            >
              Free ATS Scanner
            </Link>
          </div>
        </div>
      </section>

      {/* ================================================================== */}
      {/* 10. EDITORIAL FOOTER                                               */}
      {/* ================================================================== */}
      <footer className="border-t border-white/8 bg-[#0e0f11] py-8">
        <div className="mx-auto flex max-w-6xl flex-wrap items-center justify-between gap-4 px-4 text-xs text-zinc-500 sm:px-6">
          <div className="flex items-center gap-2.5">
            <BrandMark size={20} />
            <span className="font-display font-semibold text-zinc-200">SmartResume</span>
            <span>· © {new Date().getFullYear()} All rights reserved.</span>
          </div>
          <div className="flex flex-wrap items-center gap-6">
            <Link href="/start" className="transition hover:text-zinc-200">
              Live Demo
            </Link>
            <Link href="/tools" className="transition hover:text-zinc-200">
              ATS Tools
            </Link>
            <Link href="/pricing" className="transition hover:text-zinc-200">
              Pricing
            </Link>
            <Link href="/privacy" className="transition hover:text-zinc-200">
              Privacy
            </Link>
            <Link href="/terms" className="transition hover:text-zinc-200">
              Terms
            </Link>
            <a href="mailto:support@smartresume.dev" className="transition hover:text-zinc-200">
              support@smartresume.dev
            </a>
          </div>
        </div>
      </footer>
    </div>
  );
}
