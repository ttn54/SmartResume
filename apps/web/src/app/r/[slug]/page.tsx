"use client";

import { use, useEffect, useState } from "react";
import { Download, Eye } from "lucide-react";
import { PublicNavbar } from "@/components/Navbar";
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

  useEffect(() => {
    apiFetch<HostedPayload>(`/api/v1/r/${slug}`)
      .then(setData)
      .catch((e) => setError(e instanceof Error ? e.message : "Resume not found"));
  }, [slug]);

  return (
    <div className="min-h-screen">
      <PublicNavbar />
      <main className="mx-auto max-w-4xl px-4 py-10">
        {error && <div className="rounded-2xl bg-rose-50 p-6 text-sm text-rose-700">{error}</div>}
        {data && (
          <div>
            <div className="mb-4 flex flex-wrap items-center justify-between gap-3 text-xs text-slate-500">
              <span>
                Hosted SmartResume · <strong>{data.role}</strong> @ {data.company}
              </span>
              <div className="flex items-center gap-3">
                <span className="inline-flex items-center gap-1 rounded-full bg-slate-100 px-2.5 py-1 font-medium text-slate-600 dark:bg-slate-800 dark:text-slate-300">
                  <Eye className="h-3.5 w-3.5" /> {data.view_count} views
                </span>
                {data.allow_download !== false && (
                  <a
                    href={`${API_BASE}/api/v1/r/${slug}/pdf`}
                    className="inline-flex items-center gap-1.5 rounded-full bg-indigo-600 px-3.5 py-1.5 font-semibold text-white hover:bg-indigo-500"
                  >
                    <Download className="h-3.5 w-3.5" /> Download PDF
                  </a>
                )}
              </div>
            </div>
            <iframe
              title="Hosted Resume"
              srcDoc={data.html}
              className="h-[1080px] w-full rounded-2xl border border-slate-200 bg-white shadow-lg"
            />
          </div>
        )}
      </main>
    </div>
  );
}
