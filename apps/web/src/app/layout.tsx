import type { Metadata } from "next";
import "./globals.css";

export const metadata: Metadata = {
  metadataBase: new URL(process.env.NEXT_PUBLIC_APP_URL || "https://smartresume.dev"),
  title: {
    default: "SmartResume — Fact-Grounded AI Resume & Career Studio",
    template: "%s | SmartResume",
  },
  description:
    "Tailor 1-page resumes and formal cover letters for any industry in 60 seconds with zero hallucinated skills, live ATS checklists, guided apply, and STAR interview coaching.",
  openGraph: {
    type: "website",
    siteName: "SmartResume",
    title: "SmartResume — Fact-Grounded AI Resume & Career Studio",
    description:
      "One verified profile. Tailored 1-page PDFs, formal cover letters, Application Packets, and guided job tracking across every industry.",
    url: "https://smartresume.dev",
  },
  twitter: {
    card: "summary_large_image",
    title: "SmartResume — Fact-Grounded AI Resume & Career Studio",
    description:
      "Tailor 1-page resumes & formal cover letters for any industry with zero hallucinated skills.",
  },
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en" suppressHydrationWarning>
      <head>
        <link rel="preconnect" href="https://fonts.googleapis.com" />
        <link rel="preconnect" href="https://fonts.gstatic.com" crossOrigin="anonymous" />
        <link
          href="https://fonts.googleapis.com/css2?family=JetBrains+Mono:wght@400;500;600&family=Outfit:wght@400;500;600;700;800&display=swap"
          rel="stylesheet"
        />
      </head>
      <body className="min-h-screen antialiased">{children}</body>
    </html>
  );
}
