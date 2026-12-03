import type { Metadata } from "next";
import Link from "next/link";
import { PublicNavbar } from "@/components/Navbar";

export const metadata: Metadata = {
  title: "Privacy Policy",
  description: "How SmartResume protects, stores, exports, and deletes your career data.",
};

export default function PrivacyPolicyPage() {
  return (
    <div className="min-h-screen">
      <PublicNavbar />
      <main className="mx-auto max-w-3xl space-y-6 px-4 py-14 text-sm leading-relaxed text-zinc-700 dark:text-zinc-300">
        <h1 className="text-3xl font-bold text-zinc-950 dark:text-white">Privacy Policy</h1>
        <p className="text-xs text-zinc-500">Last updated: December 2026</p>

        <section className="space-y-2">
          <h2 className="text-lg font-bold text-zinc-950 dark:text-white">1. Data We Collect</h2>
          <p>
            SmartResume stores only the information you provide to tailor your job applications: your account email,
            contact details, uploaded resumes, ExperienceGraph entries, saved job matches, tailored resumes/cover
            letters, and optional Answer Library or Reply Assistant entries.
          </p>
        </section>

        <section className="space-y-2">
          <h2 className="text-lg font-bold text-zinc-950 dark:text-white">2. How We Use Your Data</h2>
          <p>
            Your career data is used strictly to generate fact-grounded resumes, cover letters, ATS analyses, interview
            practice feedback, and tailored recruiter reply drafts for your own account. We never sell your resume or
            personal data to third-party data brokers or recruiters without your explicit opt-in (such as enabling a
            public <code>/r/slug</code> link).
          </p>
        </section>

        <section className="space-y-2">
          <h2 className="text-lg font-bold text-zinc-950 dark:text-white">3. Payments &amp; Sub-Processors</h2>
          <p>
            Payments are processed securely by Stripe; SmartResume never stores raw credit card numbers. AI tailoring
            requests are sent only to configured LLM providers over encrypted HTTPS connections. Transactional emails
            (password reset and verification) are delivered via Resend.
          </p>
        </section>

        <section className="space-y-2">
          <h2 className="text-lg font-bold text-zinc-950 dark:text-white">4. Your Rights (GDPR / CCPA)</h2>
          <p>
            You own your data permanently. Inside{" "}
            <Link href="/app/settings" className="font-semibold text-indigo-600 underline">
              Account Settings
            </Link>
            , you can export a complete JSON archive of your data or permanently delete your account and all stored
            files at any time.
          </p>
        </section>

        <section className="space-y-2">
          <h2 className="text-lg font-bold text-zinc-950 dark:text-white">5. Contact</h2>
          <p>
            For privacy questions, data deletion assistance, or security reports, email{" "}
            <a href="mailto:support@smartresume.dev" className="font-semibold text-indigo-600 underline">
              support@smartresume.dev
            </a>
            .
          </p>
        </section>
      </main>
    </div>
  );
}
