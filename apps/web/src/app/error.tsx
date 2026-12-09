"use client";

import Link from "next/link";
import { useEffect } from "react";
import { AlertTriangle, RefreshCw } from "lucide-react";
import { BrandMark } from "@/components/BrandMark";

export default function GlobalErrorPage({
  error,
  reset,
}: {
  error: Error & { digest?: string };
  reset: () => void;
}) {
  useEffect(() => {
    // Surface client runtime error cleanly in console for debugging without exposing internals in UI
    console.error("SmartResume UI error:", error);
  }, [error]);

  return (
    <div className="flex min-h-screen flex-col items-center justify-center bg-[#fafafa] px-4 py-20 text-center dark:bg-[#09090b]">
      <div className="w-full max-w-md rounded-xl border border-zinc-200 bg-white p-8 shadow-xs dark:border-zinc-800 dark:bg-[#111114]">
        <div className="flex justify-center">
          <BrandMark size={28} />
        </div>
        <div className="mx-auto mt-5 inline-flex h-10 w-10 items-center justify-center rounded-lg border border-rose-200 bg-rose-50 text-rose-600 dark:border-rose-900 dark:bg-rose-950/40 dark:text-rose-400">
          <AlertTriangle className="h-5 w-5" />
        </div>
        <h1 className="mt-4 text-lg font-semibold text-zinc-950 dark:text-white">Something went wrong</h1>
        <p className="mt-1.5 text-xs leading-relaxed text-zinc-600 dark:text-zinc-400">
          An unexpected error occurred while rendering this view. Your saved resumes and applications are safe.
        </p>
        <div className="mt-6 flex flex-col gap-2 sm:flex-row">
          <button
            type="button"
            onClick={() => reset()}
            className="btn-brand flex-1 inline-flex items-center justify-center gap-1.5 rounded-lg px-4 py-2 text-xs font-medium"
          >
            <RefreshCw className="h-3.5 w-3.5" /> Try Again
          </button>
          <Link
            href="/app"
            className="flex-1 rounded-lg border border-zinc-300 px-4 py-2 text-xs font-medium text-zinc-800 transition hover:bg-zinc-50 dark:border-zinc-700 dark:text-zinc-200 dark:hover:bg-zinc-900"
          >
            Go to Workspace
          </Link>
        </div>
      </div>
    </div>
  );
}
