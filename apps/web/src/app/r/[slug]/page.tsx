"use client";

import { use, useEffect, useState } from "react";
import { Download, Eye } from "lucide-react";
import { PublicNavbar } from "@/components/Navbar";
import { ScaledLetterPreview } from "@/components/ResumePreviewPane";
import { API_BASE, apiFetch } from "@/lib/api";

interface HostedPayload {
  slug: string;
  view_count: number;
  last_viewed_at?: string | null;
  allow_download?: boolean;
  role: string;
  company: string;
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

  return (
    <div className="min-h-screen bg-zinc-50 dark:bg-[#09090b]">
      <PublicNavbar />
      <main className="mx-auto max-w-4xl px-3 py-6 sm:px-4 sm:py-10">
        {loading && (
          <div className="rounded-xl border border-zinc-200 bg-white p-10 text-center text-sm text-zinc-500 dark:border-zinc-800 dark:bg-[#111114]">
            Loading hosted resume...
          </div>
        )}
        {error && !loading && (
          <div className="rounded-xl border border-rose-200 bg-rose-50 p-6 text-sm text-rose-700 dark:border-rose-900 dark:bg-rose-950/40 dark:text-rose-300">
            {error}
          </div>
        )}
        {data && (
          <div className="space-y-4">
            <div className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-zinc-200 bg-white px-4 py-3 text-xs text-zinc-600 shadow-2xs dark:border-zinc-800 dark:bg-[#111114] dark:text-zinc-300">
              <span>
                Hosted SmartResume · <strong className="text-zinc-950 dark:text-white">{data.role}</strong> @{" "}
                {data.company}
              </span>
              <div className="flex items-center gap-2.5">
                <span className="inline-flex items-center gap-1 rounded-full bg-zinc-100 px-2.5 py-1 font-medium text-zinc-600 dark:bg-zinc-800 dark:text-zinc-300">
                  <Eye className="h-3.5 w-3.5" /> {data.view_count} {data.view_count === 1 ? "view" : "views"}
                </span>
                {data.allow_download !== false && (
                  <a
                    href={`${API_BASE}/api/v1/r/${slug}/pdf`}
                    className="inline-flex items-center gap-1.5 rounded-full bg-zinc-950 px-3.5 py-1.5 font-medium text-white hover:bg-zinc-800 dark:bg-white dark:text-zinc-950 dark:hover:bg-zinc-200"
                  >
                    <Download className="h-3.5 w-3.5" /> Download PDF
                  </a>
                )}
              </div>
            </div>
            <ScaledLetterPreview
              title={`Hosted Resume — ${data.role} at ${data.company}`}
              htmlDoc={data.html}
              compact={false}
              loading={false}
              templateName={data.template_name || "resume"}
            />
          </div>
        )}
      </main>
    </div>
  );
}
