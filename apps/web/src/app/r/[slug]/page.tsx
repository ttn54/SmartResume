"use client";

import { use, useEffect, useState } from "react";
import { PublicNavbar } from "@/components/Navbar";
import { apiFetch } from "@/lib/api";

interface HostedPayload {
  slug: string;
  view_count: number;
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
            <div className="mb-4 flex items-center justify-between text-xs text-slate-500">
              <span>
                Hosted SmartResume · {data.role} @ {data.company}
              </span>
              <span>{data.view_count} views</span>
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
