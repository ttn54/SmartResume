"use client";

import Link from "next/link";
import { useIsSignedIn } from "@/lib/session";

export function PricingActionLink({
  planCode,
  featured,
  label,
}: {
  planCode: string;
  featured: boolean;
  label: string;
}) {
  const signedIn = useIsSignedIn();
  const isPro = planCode.startsWith("pro");
  const href = signedIn ? (isPro ? "/app/billing" : "/app") : "/signup";
  const resolvedLabel = signedIn ? (isPro ? "View Pro Status in Billing" : "Open Workspace") : label;

  return (
    <Link
      href={href}
      className={`mt-8 block rounded-lg py-2.5 text-center text-sm font-medium transition ${
        featured
          ? "btn-brand"
          : "border border-zinc-300 bg-white text-zinc-900 hover:bg-zinc-50 dark:border-zinc-700 dark:bg-zinc-900 dark:text-zinc-100 dark:hover:bg-zinc-800"
      }`}
    >
      {resolvedLabel}
    </Link>
  );
}
