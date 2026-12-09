"use client";

import Link from "next/link";
import { use, useEffect, useState } from "react";
import { Download, Printer } from "lucide-react";
import { BrandMark } from "@/components/BrandMark";
import { ThemeToggle } from "@/components/Navbar";
import { ScaledLetterPreview } from "@/components/ResumePreviewPane";
import { API_BASE, apiFetch } from "@/lib/api";

interface HostedPayload {
  slug: string;
  candidate_name?: string;
  allow_download?: boolean;
  role: string;
  template_name: string;
  html: string;
}

export default function HostedResumePage({
  params,
}: {
  params: Promise<{ slug: string }>;
}) {
  const { slug } = use(params);
  const [data, setData] = useState<HostedPayload | null>(null);
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    setLoading(true);
    apiFetch<HostedPayload>(`/api/v1/r/${slug}`)
      .then(setData)
      .catch((e) => setError(e instanceof Error ? e.message : "Resume not found"))
      .finally(() => setLoading(false));
  }, [slug]);

  const titleLabel = data?.candidate_name || data?.role || "Resume";

  return (
    <div className="min-h-screen bg-zinc-50 dark:bg-[#09090b]">
      <header className="sticky top-0 z-30 border-b border-zinc-200/80 bg-white/90 backdrop-blur-md dark:border-zinc-800/80 dark:bg-zinc-950/90">
        <div className="mx-auto flex h-14 max-w-4xl items-center justify-between gap-3 px-4">
          <div className="flex min-w-0 items-center gap-2.5">
            <BrandMark size={20} />
            <span className="truncate text-sm font-semibold text-zinc-950 dark:text-white">{titleLabel}</span>
          </div>
          <div className="flex shrink-0 items-center gap-2">
            <ThemeToggle />
            {data && (
              <button
                type="button"
                onClick={() => window.print()}
                className="hidden items-center gap-1.5 rounded-lg border border-zinc-200 bg-white px-3 py-1.5 text-xs font-medium text-zinc-700 transition hover:bg-zinc-50 sm:inline-flex dark:border-zinc-800 dark:bg-zinc-900 dark:text-zinc-200 dark:hover:bg-zinc-800"
              >
                <Printer className="h-3.5 w-3.5" /> Print
              </button>
            )}
            {data && data.allow_download !== false && (
              <a
                href={`${API_BASE}/api/v1/r/${slug}/pdf`}
                className="inline-flex items-center gap-1.5 rounded-lg bg-zinc-950 px-3.5 py-1.5 text-xs font-medium text-white transition hover:bg-zinc-800 dark:bg-white dark:text-zinc-950 dark:hover:bg-zinc-200"
              >
                <Download className="h-3.5 w-3.5" /> Download PDF
              </a>
            )}
          </div>
        </div>
      </header>

      <main className="mx-auto max-w-4xl px-3 py-6 sm:px-4 sm:py-8">
        {loading && (
          <div className="rounded-xl border border-zinc-200 bg-white p-10 text-center text-sm text-zinc-500 dark:border-zinc-800 dark:bg-[#111114]">
            Loading resume...
          </div>
        )}
        {error && !loading && (
          <div className="rounded-xl border border-rose-200 bg-rose-50 p-6 text-center text-sm text-rose-700 dark:border-rose-900 dark:bg-rose-950/40 dark:text-rose-300">
            <p className="font-medium">{error}</p>
            <Link
              href="/"
              className="mt-3 inline-flex text-xs font-medium text-zinc-700 underline underline-offset-2 dark:text-zinc-300"
            >
              Return to SmartResume
            </Link>
          </div>
        )}
        {data && (
          <div className="space-y-4">
            <ScaledLetterPreview
              title={`${titleLabel} - Resume`}
              htmlDoc={data.html}
              compact={false}
              loading={false}
              templateName={data.template_name || "resume"}
            />
          </div>
        )}
      </main>

      <footer className="pb-8 pt-2 text-center text-[11px] text-zinc-400 dark:text-zinc-500">
        Hosted with{" "}
        <Link href="/" className="font-medium text-zinc-600 hover:underline dark:text-zinc-300">
          SmartResume
        </Link>
      </footer>
    </div>
  );
}
