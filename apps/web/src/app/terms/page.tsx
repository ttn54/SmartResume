import Link from "next/link";
import { PublicNavbar } from "@/components/Navbar";

export const metadata = {
  title: "Terms of Service — SmartResume",
  description: "SmartResume Terms of Service, transparent billing guarantees, and acceptable use.",
};

export default function TermsOfServicePage() {
  return (
    <div className="min-h-screen">
      <PublicNavbar />
      <main className="mx-auto max-w-3xl space-y-6 px-4 py-14 text-sm leading-relaxed text-slate-700 dark:text-slate-300">
        <h1 className="text-3xl font-bold text-slate-900 dark:text-white">Terms of Service</h1>
        <p className="text-xs text-slate-500">Last updated: November 2026</p>

        <section className="space-y-2">
          <h2 className="text-lg font-bold text-slate-900 dark:text-white">1. Service Description</h2>
          <p>
            SmartResume provides fact-grounded AI resume tailoring, formal cover letter generation, ATS keyword
            analysis, interview coaching, and guided application tools across all industries. You are responsible for
            reviewing all generated documents before submitting them to employers.
          </p>
        </section>

        <section className="space-y-2">
          <h2 className="text-lg font-bold text-slate-900 dark:text-white">2. Transparent Billing &amp; Cancellations</h2>
          <p>
            Paid subscriptions renew monthly or annually via Stripe and can be cancelled in one click from the Stripe
            Customer Portal inside{" "}
            <Link href="/app/billing" className="font-semibold text-indigo-600 underline">
              Billing &amp; Credits
            </Link>
            . Purchased credit packs never expire. Cancelling never locks you out of downloading your previously
            generated resumes or exporting your application history.
          </p>
        </section>

        <section className="space-y-2">
          <h2 className="text-lg font-bold text-slate-900 dark:text-white">3. Acceptable Use</h2>
          <p>
            You agree not to abuse public tools via automated scraping/bot traffic, attempt unauthorized access to
            other users&apos; data, or submit fraudulent credentials to employers.
          </p>
        </section>
      </main>
    </div>
  );
}
