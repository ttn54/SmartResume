import type { MetadataRoute } from "next";

export default function robots(): MetadataRoute.Robots {
  const base = process.env.NEXT_PUBLIC_APP_URL || "https://smartresume.dev";
  return {
    rules: [
      {
        userAgent: "*",
        allow: ["/", "/start", "/tools", "/pricing", "/privacy", "/terms"],
        disallow: ["/app/", "/api/"],
      },
    ],
    sitemap: `${base}/sitemap.xml`,
  };
}
