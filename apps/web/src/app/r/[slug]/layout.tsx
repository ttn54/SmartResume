import type { Metadata } from "next";

interface HostedMeta {
  slug: string;
  candidate_name?: string;
  role?: string;
  company?: string;
}

export async function generateMetadata({
  params,
}: {
  params: Promise<{ slug: string }>;
}): Promise<Metadata> {
  const { slug } = await params;
  const internalApi =
    process.env.INTERNAL_API_URL ||
    process.env.NEXT_PUBLIC_API_BASE_URL ||
    "http://api:8000";

  try {
    const controller = new AbortController();
    const timer = setTimeout(() => controller.abort(), 2000);
    const res = await fetch(`${internalApi.replace(/\/$/, "")}/api/v1/r/${encodeURIComponent(slug)}/meta`, {
      cache: "no-store",
      signal: controller.signal,
    });
    clearTimeout(timer);
    if (res.ok) {
      const meta = (await res.json()) as HostedMeta;
      const who = meta.candidate_name ? `${meta.candidate_name} - ` : "";
      const rolePart = meta.role || "Resume";
      const compPart = meta.company ? ` (${meta.company})` : "";
      const title = `${who}${rolePart}${compPart}`;
      const description = `Verified 1-page tailored resume hosted on SmartResume for ${rolePart}${
        meta.company ? ` at ${meta.company}` : ""
      }.`;
      return {
        title,
        description,
        openGraph: {
          title: `${title} | SmartResume`,
          description,
          url: `https://smartresume.dev/r/${slug}`,
        },
        robots: { index: false, follow: false },
      };
    }
  } catch {
    // Fall back cleanly if API is unreachable during build or network blip
  }

  return {
    title: "Hosted Resume",
    description: "Verified 1-page tailored resume hosted on SmartResume.",
    robots: { index: false, follow: false },
  };
}

export default function HostedResumeLayout({ children }: { children: React.ReactNode }) {
  return children;
}
