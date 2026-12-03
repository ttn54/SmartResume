import type { Metadata } from "next";
import Link from "next/link";
import { PublicNavbar } from "@/components/Navbar";

export const metadata: Metadata = {
  title: "Terms of Service",
  description: "SmartResume Terms of Service, transparent billing, cancellation, and refund policy.",
};

export default function TermsOfServicePage() {
  return (
    <div className="min-h-screen">
      <PublicNavbar />
      <main className="mx-auto max-w-3xl space-y-6 px-4 py-14 text-sm leading-relaxed text-zinc-700 dark:text-zinc-300">
        <h1 className="text-3xl font-bold text-zinc-950 dark:text-white">Terms of Service</h1>
        <p className="text-xs text-zinc-500">Last updated: December 2026</p>

        <section className="space-y-2">
          <h2 className="text-lg font-bold text-zinc-950 dark:text-white">1. Service Description</h2>
          <p>
            SmartResume provides fact-grounded AI resume tailoring, formal cover letter generation, ATS keyword
            analysis, interview coaching, and application tracking tools across all industries. You are responsible for
            reviewing all generated documents before submitting them to employers.
          </p>
        </section>

        <section className="space-y-2">
          <h2 className="text-lg font-bold text-zinc-950 dark:text-white">2. Transparent Billing, Cancellations &amp; Refunds</h2>
          <p>
            Paid Pro subscriptions ($10/month or $8/month billed annually) renew automatically via Stripe until
            canceled. You can cancel in one click anytime from the Stripe Customer Portal inside{" "}
            <Link href="/app/billing" className="font-semibold text-indigo-600 underline">
              Billing
            </Link>
            . Canceling takes effect at the end of your current billing period and never locks you out of downloading
            your previously generated resumes or exporting your application history.
          </p>
          <p>
            <strong>Refund Policy:</strong> If you are billed in error or request a refund within 7 days of an initial
            Pro subscription charge or renewal without substantial usage in that billing period, email{" "}
            <a href="mailto:support@smartresume.dev" className="font-semibold text-indigo-600 underline">
              support@smartresume.dev
            </a>{" "}
            with your account email and invoice number and we will issue a prompt refund through Stripe.
          </p>
        </section>

        <section className="space-y-2">
          <h2 className="text-lg font-bold text-zinc-950 dark:text-white">3. Acceptable Use</h2>
          <p>
            You agree not to abuse public tools via automated scraping or bot traffic, attempt unauthorized access to
            other users&apos; data, or submit fraudulent credentials to employers.
          </p>
        </section>

        <section className="space-y-2">
          <h2 className="text-lg font-bold text-zinc-950 dark:text-white">4. Support &amp; Contact</h2>
          <p>
            Questions about billing, subscriptions, or your account? Reach us anytime at{" "}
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
