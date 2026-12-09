import Link from "next/link";
import { ArrowLeft, Compass } from "lucide-react";
import { PublicNavbar } from "@/components/Navbar";

export default function NotFoundPage() {
  return (
    <div className="min-h-screen bg-[#fafafa] dark:bg-[#09090b]">
      <PublicNavbar />
      <main className="mx-auto flex max-w-lg flex-col items-center px-4 py-24 text-center">
        <div className="inline-flex h-12 w-12 items-center justify-center rounded-xl border border-zinc-200 bg-white text-zinc-700 shadow-2xs dark:border-zinc-800 dark:bg-zinc-900 dark:text-zinc-300">
          <Compass className="h-5 w-5" />
        </div>
        <p className="mt-5 text-xs font-semibold uppercase tracking-widest text-zinc-400">404</p>
        <h1 className="mt-2 text-2xl font-semibold tracking-tight text-zinc-950 dark:text-white">
          Page not found
        </h1>
        <p className="mt-2 text-sm text-zinc-600 dark:text-zinc-400">
          The page or resume link you are looking for does not exist or may have been made private.
        </p>
        <div className="mt-6 flex flex-wrap items-center justify-center gap-2.5">
          <Link
            href="/"
            className="inline-flex items-center gap-1.5 rounded-lg border border-zinc-300 bg-white px-4 py-2 text-xs font-medium text-zinc-800 transition hover:bg-zinc-50 dark:border-zinc-700 dark:bg-zinc-900 dark:text-zinc-200 dark:hover:bg-zinc-800"
          >
            <ArrowLeft className="h-3.5 w-3.5" /> Back to Home
          </Link>
          <Link href="/app" className="btn-brand rounded-lg px-4 py-2 text-xs font-medium">
            Open Workspace
          </Link>
        </div>
      </main>
    </div>
  );
}
