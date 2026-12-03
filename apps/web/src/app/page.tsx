import Link from "next/link";
import {
  Archive,
  ArrowRight,
  Check,
  FileDiff,
  Globe,
  MessageSquareCode,
  ShieldCheck,
  X,
} from "lucide-react";
import { BrandMark } from "@/components/BrandMark";
import { PublicNavbar } from "@/components/Navbar";

const CAPABILITIES = [
  {
    index: "01",
    icon: FileDiff,
    title: "Inline Resume Studio & Live ATS Audit",
    description:
      "Switch between 4 executive layouts (LaTeX SWE, Harvard, Modern, Classic), edit skills and bullets inline with grounded rewrite variants, and recalculate ATS keyword coverage live on a strict 1-page PDF.",
  },
  {
    index: "02",
    icon: Archive,
    title: "Direct ATS URL Extraction & 5-File Packet",
    description:
      "Paste any Greenhouse, Lever, Ashby, SmartRecruiters, LinkedIn, or career-page URL to extract structured role requirements and download a complete .zip packet (Resume PDF & DOCX, Cover Letter PDF & DOCX, Screening Answers).",
  },
  {
    index: "03",
    icon: Globe,
    title: "Hosted Resume Links & Recruiter Analytics",
    description:
      "Publish custom /r/{slug} links with toggleable PDF downloads and track real-time recruiter views, PDF downloads, traffic sources, and device splits from a single dashboard.",
  },
  {
    index: "04",
    icon: MessageSquareCode,
    title: "Multi-Industry STAR Interview Coach",
    description:
      "Run structured mock interviews grounded in your actual experience and target role across tech, healthcare, finance, retail, and operations, with STAR rubric grading, final readiness scorecards, and tailored thank-you notes.",
  },
];

const METRICS = [
  { value: "0%", label: "Fabricated claims or unverified skills" },
  { value: "1 Page", label: "Strict US Letter PDF auto-fit guarantee" },
  { value: "5 Files", label: "Complete PDF, DOCX & answers packet" },
  { value: "100%", label: "Permanent candidate-owned export history" },
];

const WORKFLOW_STEPS = [
  {
    step: "STEP 01",
    title: "Upload Your Master CV Once",
    detail:
      "Upload any PDF, DOCX, TXT, or resume image (and optionally import public GitHub repositories) to build a single verified Experience Graph.",
  },
  {
    step: "STEP 02",
    title: "Paste Any Job URL or Search Live Roles",
    detail:
      "Drop in a direct job posting link or browse live company boards. SmartResume scores your honest fit, ranks your strongest projects, and rewrites bullets using only verified claims.",
  },
  {
    step: "STEP 03",
    title: "Export 1-Page PDF, Cover Letter & Track",
    detail:
      "Download a print-ready 1-page PDF, DOCX, or 5-file Application Packet .zip, publish a tracked /r/{slug} link, and track stages on your Applications Kanban board.",
  },
];

const COMPARISON_ROWS = [
  {
    feature: "Zero hallucinated skills or invented metrics",
    smartresume: "Strict citation grounding + honest gap list",
    chatgpt: "Frequently invents tools & numbers you never used",
  },
  {
    feature: "Strict 1-page US Letter PDF formatting",
    smartresume: "4 executive templates with automatic 1-page fit",
    chatgpt: "Plain text output requiring manual Word/LaTeX cleanup",
  },
  {
    feature: "Live ATS keyword audit & inline bullet editor",
    smartresume: "Real-time score recalculation as you edit",
    chatgpt: "No deterministic ATS parser or visual diff",
  },
  {
    feature: "Persistent profile + GitHub project ranking",
    smartresume: "One Experience Graph reused across every role",
    chatgpt: "Re-paste your resume and projects in every new chat",
  },
  {
    feature: "End-to-end application workflow",
    smartresume: "5-file .zip packet, /r/{slug} analytics, Kanban & STAR coach",
    chatgpt: "Disconnected chat threads with no tracking or exports",
  },
];

const FAQS = [
  {
    q: "Will SmartResume ever invent skills or experience I do not have?",
    a: "Never in Grounded Mode. Every tailored bullet and skill must trace directly to your verified Experience Graph. Missing job requirements are flagged transparently in an honest gaps list rather than fabricated on your resume.",
  },
  {
    q: "What is Stretch + Study Guide mode?",
    a: "When you want to apply to ambitious roles where you are missing 1 to 3 adjacent skills, optional Stretch mode highlights transferable framing and generates a structured interview study guide so you know exactly what to prepare before your call.",
  },
  {
    q: "Does every resume really fit on 1 page?",
    a: "Yes. Our PDF renderer automatically balances typography and spacing on US Letter so your tailored resume stays crisp, scannable, and strictly 1 page across LaTeX SWE, Harvard, Modern, and Classic layouts.",
  },
  {
    q: "Does SmartResume work outside software engineering?",
    a: "Yes. SmartResume automatically adapts keyword extraction, cover letters, and STAR mock interviews across software engineering, finance, healthcare, retail operations, sales, marketing, and internships.",
  },
  {
    q: "How does Pro billing and cancellation work?",
    a: "Start free with 10 tailored resumes, 5 cover letters, and 2 mock interviews per month. Pro is $10/month ($8/month billed annually) for unlimited access, cancels in one click inside Stripe Billing Portal, and never locks you out of your previously generated exports.",
  },
  {
    q: "Can I export or permanently delete all of my data?",
    a: "Yes. From Account Settings you can download a full JSON archive of your profile, Experience Graph, kits, and application history, or permanently delete your account and all stored files in one click.",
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
      "Fact-grounded AI resume tailoring platform with strict 1-page PDF templates, live ATS keyword audits, formal cover letters, hosted resume links, and STAR interview coaching.",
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

      {/* Editorial Enterprise Hero */}
      <section className="relative border-b border-zinc-200/80 bg-white dark:border-zinc-800/80 dark:bg-[#09090b]">
        <div className="bg-enterprise-grid pointer-events-none absolute inset-0 opacity-60 [mask-image:linear-gradient(to_bottom,black_40%,transparent_100%)]" />
        <div className="relative mx-auto max-w-6xl px-4 py-16 sm:px-6 lg:py-24">
          <div className="grid items-center gap-12 lg:grid-cols-12">
            {/* Left Copy */}
            <div className="lg:col-span-6">
              <div className="inline-flex items-center gap-2 rounded-md border border-zinc-200 bg-zinc-50 px-2.5 py-1 text-[11px] font-medium uppercase tracking-wider text-zinc-700 dark:border-zinc-800 dark:bg-zinc-900 dark:text-zinc-300">
                <ShieldCheck className="h-3.5 w-3.5 text-emerald-600 dark:text-emerald-400" />
                Fact-Grounded Career Infrastructure
              </div>

              <h1 className="mt-5 text-4xl font-semibold tracking-[-0.03em] text-zinc-950 dark:text-white sm:text-5xl sm:leading-[1.08]">
                Precision-tailored resumes built strictly from verified experience.
              </h1>

              <p className="mt-5 max-w-xl text-[15px] leading-relaxed text-zinc-600 dark:text-zinc-400">
                Maintain one verified Experience Graph. Paste any job URL to generate an ATS-audited 1-page PDF,
                formal cover letter, hosted recruiter link, and STAR interview prep, without ever inventing a single skill.
              </p>

              <div className="mt-8 flex flex-wrap items-center gap-3">
                <Link
                  href="/start"
                  className="btn-brand inline-flex items-center gap-2 rounded-lg px-5 py-2.5 text-sm font-medium"
                >
                  Launch 60s Live Demo
                  <ArrowRight className="h-4 w-4" />
                </Link>
                <Link
                  href="/tools"
                  className="inline-flex items-center gap-2 rounded-lg border border-zinc-300 bg-white px-5 py-2.5 text-sm font-medium text-zinc-800 transition hover:bg-zinc-50 dark:border-zinc-700 dark:bg-zinc-900 dark:text-zinc-200 dark:hover:bg-zinc-800"
                >
                  Free ATS Scanner
                </Link>
              </div>

              <div className="mt-6 flex flex-wrap items-center gap-x-5 gap-y-2 text-xs text-zinc-500 dark:text-zinc-400">
                <span className="inline-flex items-center gap-1.5">
                  <Check className="h-3.5 w-3.5 text-zinc-900 dark:text-zinc-200" />
                  10 free tailored resumes / mo (Beta)
                </span>
                <span className="inline-flex items-center gap-1.5">
                  <Check className="h-3.5 w-3.5 text-zinc-900 dark:text-zinc-200" />
                  No credit card required
                </span>
                <span className="inline-flex items-center gap-1.5">
                  <Check className="h-3.5 w-3.5 text-zinc-900 dark:text-zinc-200" />
                  All industries supported
                </span>
              </div>
            </div>

            {/* Right Structured Product Audit Panel */}
            <div className="lg:col-span-6">
              <div className="overflow-hidden rounded-xl border border-zinc-200 bg-white shadow-sm dark:border-zinc-800 dark:bg-[#111114]">
                {/* Window Header */}
                <div className="flex items-center justify-between border-b border-zinc-200 bg-zinc-50/80 px-4 py-2.5 dark:border-zinc-800 dark:bg-zinc-900/60">
                  <div className="flex items-center gap-2">
                    <span className="font-mono-code text-[11px] font-medium text-zinc-600 dark:text-zinc-400">
                      verification.diff
                    </span>
                    <span className="rounded bg-zinc-200/80 px-1.5 py-0.5 font-mono-code text-[10px] font-medium text-zinc-700 dark:bg-zinc-800 dark:text-zinc-300">
                      STRICT GROUNDING
                    </span>
                  </div>
                  <div className="flex items-center gap-2 font-mono-code text-[11px] tabular-nums">
                    <span className="text-zinc-500">ATS</span>
                    <span className="text-zinc-400">54</span>
                    <span className="text-zinc-400">→</span>
                    <span className="font-semibold text-emerald-700 dark:text-emerald-400">91 (+37)</span>
                  </div>
                </div>

                {/* Diff Content */}
                <div className="divide-y divide-zinc-200/80 dark:divide-zinc-800/80">
                  <div className="p-4">
                    <div className="flex items-center justify-between text-[11px]">
                      <span className="font-mono-code uppercase tracking-wider text-zinc-500">
                        Source Claim [EXP-01]
                      </span>
                      <span className="text-zinc-400">Master CV</span>
                    </div>
                    <div className="mt-2 rounded-md border border-zinc-200 bg-zinc-50 px-3 py-2.5 text-[13px] text-zinc-500 line-through decoration-zinc-400 dark:border-zinc-800 dark:bg-zinc-950/60 dark:text-zinc-400">
                      Helped restock store shelves, checked inventory counts, and assisted customers on the sales floor.
                    </div>
                  </div>

                  <div className="p-4">
                    <div className="flex items-center justify-between text-[11px]">
                      <span className="font-mono-code uppercase tracking-wider text-emerald-700 dark:text-emerald-400">
                        Verified Rewrite · Cited [EXP-01]
                      </span>
                      <span className="rounded bg-emerald-50 px-1.5 py-0.5 font-mono-code text-[10px] font-medium text-emerald-700 dark:bg-emerald-950/60 dark:text-emerald-300">
                        1-PAGE FIT
                      </span>
                    </div>
                    <div className="mt-2 rounded-md border border-emerald-200/80 bg-emerald-50/40 px-3 py-2.5 text-[13px] leading-relaxed text-zinc-900 dark:border-emerald-900/60 dark:bg-emerald-950/20 dark:text-zinc-100">
                      Executed overnight <strong className="font-semibold">replenishment</strong> and cycle-count{" "}
                      <strong className="font-semibold">inventory accuracy</strong> audits while guiding 60+ daily
                      customers to maintain floor-set readiness.
                    </div>
                    <div className="mt-3 flex flex-wrap gap-1.5">
                      {["Inventory Accuracy", "Replenishment", "Order Fulfillment", "Customer Experience"].map((kw) => (
                        <span
                          key={kw}
                          className="inline-flex items-center gap-1 rounded-md border border-zinc-200 bg-white px-2 py-0.5 text-[11px] font-medium text-zinc-700 dark:border-zinc-800 dark:bg-zinc-900 dark:text-zinc-300"
                        >
                          <Check className="h-3 w-3 text-emerald-600 dark:text-emerald-400" />
                          {kw}
                        </span>
                      ))}
                    </div>
                  </div>

                  {/* Honest Gap Audit Footer */}
                  <div className="flex flex-wrap items-center justify-between gap-2 bg-zinc-50/70 px-4 py-3 text-xs dark:bg-zinc-900/40">
                    <span className="font-medium text-zinc-600 dark:text-zinc-400">Unverified JD Requirement</span>
                    <span className="inline-flex items-center gap-1 rounded-md border border-rose-200 bg-rose-50 px-2 py-0.5 font-mono-code text-[11px] font-medium text-rose-700 dark:border-rose-900/70 dark:bg-rose-950/40 dark:text-rose-300">
                      <X className="h-3 w-3" />
                      Forklift Certification (kept off resume)
                    </span>
                  </div>
                </div>
              </div>
            </div>
          </div>

          {/* 4-Column Architectural Metrics Strip */}
          <div className="mt-16 grid grid-cols-2 divide-y divide-zinc-200 overflow-hidden rounded-xl border border-zinc-200 bg-white dark:divide-zinc-800 dark:border-zinc-800 dark:bg-[#111114] sm:grid-cols-4 sm:divide-x sm:divide-y-0">
            {METRICS.map((m) => (
              <div key={m.label} className="p-5">
                <div className="font-mono-code text-2xl font-semibold tracking-tight tabular-nums text-zinc-950 dark:text-white">
                  {m.value}
                </div>
                <div className="mt-1 text-xs leading-snug text-zinc-500 dark:text-zinc-400">{m.label}</div>
              </div>
            ))}
          </div>
        </div>
      </section>

      {/* How It Works in 3 Steps */}
      <section className="mx-auto max-w-6xl px-4 pt-16 sm:px-6 lg:pt-20">
        <div className="max-w-2xl">
          <div className="font-mono-code text-[11px] font-medium uppercase tracking-widest text-zinc-500">
            How It Works
          </div>
          <h2 className="mt-2 text-2xl font-semibold tracking-[-0.02em] text-zinc-950 dark:text-white sm:text-3xl">
            From Master CV to tailored 1-page PDF in under 60 seconds.
          </h2>
        </div>

        <div className="mt-8 grid gap-4 md:grid-cols-3">
          {WORKFLOW_STEPS.map((item) => (
            <div
              key={item.step}
              className="rounded-xl border border-zinc-200 bg-white p-6 dark:border-zinc-800 dark:bg-[#111114]"
            >
              <div className="font-mono-code text-[11px] font-semibold tracking-wider text-emerald-700 dark:text-emerald-400">
                {item.step}
              </div>
              <h3 className="mt-2.5 text-base font-semibold tracking-tight text-zinc-950 dark:text-white">
                {item.title}
              </h3>
              <p className="mt-2 text-xs leading-relaxed text-zinc-600 dark:text-zinc-400">{item.detail}</p>
            </div>
          ))}
        </div>
      </section>

      {/* Core Capabilities - Hairline Enterprise Grid */}
      <section className="mx-auto max-w-6xl px-4 py-16 sm:px-6 lg:py-20">
        <div className="max-w-2xl">
          <div className="font-mono-code text-[11px] font-medium uppercase tracking-widest text-zinc-500">
            Platform Architecture
          </div>
          <h2 className="mt-2 text-2xl font-semibold tracking-[-0.02em] text-zinc-950 dark:text-white sm:text-3xl">
            Built for accuracy, auditability, and speed across every stage of hiring.
          </h2>
        </div>

        <div className="mt-8 grid overflow-hidden rounded-xl border border-zinc-200 bg-white dark:border-zinc-800 dark:bg-[#111114] md:grid-cols-2">
          {CAPABILITIES.map((cap, idx) => {
            const Icon = cap.icon;
            return (
              <div
                key={cap.index}
                className={`p-7 ${
                  idx % 2 === 1 ? "md:border-l md:border-zinc-200 md:dark:border-zinc-800" : ""
                } ${idx >= 2 ? "border-t border-zinc-200 dark:border-zinc-800" : idx === 1 ? "border-t border-zinc-200 md:border-t-0 dark:border-zinc-800" : ""}`}
              >
                <div className="flex items-center justify-between">
                  <span className="inline-flex h-9 w-9 items-center justify-center rounded-lg border border-zinc-200 bg-zinc-50 text-zinc-900 dark:border-zinc-800 dark:bg-zinc-900 dark:text-zinc-100">
                    <Icon className="h-4 w-4" />
                  </span>
                  <span className="font-mono-code text-xs text-zinc-400">{cap.index}</span>
                </div>
                <h3 className="mt-5 text-base font-semibold tracking-tight text-zinc-950 dark:text-white">
                  {cap.title}
                </h3>
                <p className="mt-2 text-sm leading-relaxed text-zinc-600 dark:text-zinc-400">{cap.description}</p>
              </div>
            );
          })}
        </div>

        {/* SmartResume vs Generic ChatGPT Comparison */}
        <div className="mt-16">
          <div className="max-w-2xl">
            <div className="font-mono-code text-[11px] font-medium uppercase tracking-widest text-zinc-500">
              Why Not Generic Chat Prompts
            </div>
            <h2 className="mt-2 text-2xl font-semibold tracking-[-0.02em] text-zinc-950 dark:text-white sm:text-3xl">
              SmartResume vs pasting your resume into ChatGPT.
            </h2>
          </div>

          <div className="mt-6 overflow-x-auto rounded-xl border border-zinc-200 bg-white dark:border-zinc-800 dark:bg-[#111114]">
            <table className="w-full min-w-[600px] border-collapse text-left text-xs">
              <thead>
                <tr className="border-b border-zinc-200 bg-zinc-50/80 dark:border-zinc-800 dark:bg-zinc-900/60">
                  <th className="px-5 py-3.5 font-semibold text-zinc-700 dark:text-zinc-300">Capability</th>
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
        </div>

        {/* Frequently Asked Questions */}
        <div className="mt-16">
          <div className="max-w-2xl">
            <div className="font-mono-code text-[11px] font-medium uppercase tracking-widest text-zinc-500">
              FAQ
            </div>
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
        </div>

        {/* Bottom Enterprise CTA Banner */}
        <div className="mt-14 flex flex-wrap items-center justify-between gap-6 rounded-xl border border-zinc-200 bg-white px-7 py-6 dark:border-zinc-800 dark:bg-[#111114]">
          <div>
            <h3 className="text-lg font-semibold tracking-tight text-zinc-950 dark:text-white">
              Test your resume against any live job posting in 60 seconds.
            </h3>
            <p className="mt-1 text-sm text-zinc-600 dark:text-zinc-400">
              Start on the Free Beta tier with 10 tailored resumes/month. Upgrade to Pro ($10/mo) anytime with one-click cancel.
            </p>
          </div>
          <div className="flex flex-wrap items-center gap-2.5">
            <Link
              href="/pricing"
              className="rounded-lg border border-zinc-300 bg-white px-4 py-2 text-sm font-medium text-zinc-800 transition hover:bg-zinc-50 dark:border-zinc-700 dark:bg-zinc-900 dark:text-zinc-200 dark:hover:bg-zinc-800"
            >
              View Pricing
            </Link>
            <Link
              href="/signup"
              className="btn-brand inline-flex items-center gap-1.5 rounded-lg px-4 py-2 text-sm font-medium"
            >
              Create Free Account
              <ArrowRight className="h-4 w-4" />
            </Link>
          </div>
        </div>
      </section>

      {/* Enterprise Footer */}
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
