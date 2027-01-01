"use client";

import Link from "next/link";
import { useIsSignedIn } from "@/lib/session";

export function PricingActionLink({
  planCode,
  featured,
  label,
  variant = "auto",
}: {
  planCode: string;
  featured: boolean;
  label: string;
  variant?: "auto" | "editorial";
}) {
  const signedIn = useIsSignedIn();
  const isPro = planCode.startsWith("pro");
  const href = signedIn ? (isPro ? "/app/billing" : "/app") : "/signup";
  const resolvedLabel = signedIn ? (isPro ? "View Pro Status in Billing" : "Open Workspace") : label;

  const editorialClass = featured
    ? "bg-[#f4f2ec] text-[#111214] hover:bg-white"
    : "border border-white/15 bg-white/5 text-[#f4f2ec] hover:bg-white/10";

  const autoClass = featured
    ? "btn-brand"
    : "border border-zinc-300 bg-white text-zinc-900 hover:bg-zinc-50 dark:border-zinc-700 dark:bg-zinc-900 dark:text-zinc-100 dark:hover:bg-zinc-800";

  return (
    <Link
      href={href}
      className={`mt-8 block rounded-xl py-2.5 text-center text-sm font-semibold transition ${
        variant === "editorial" ? editorialClass : autoClass
      }`}
    >
      {resolvedLabel}
    </Link>
  );
}
