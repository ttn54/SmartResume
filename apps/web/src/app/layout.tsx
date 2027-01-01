import type { Metadata } from "next";
import "./globals.css";

export const metadata: Metadata = {
  metadataBase: new URL(process.env.NEXT_PUBLIC_APP_URL || "https://smartresume.dev"),
  title: {
    default: "SmartResume - Fact-Grounded Resume & Career Platform",
    template: "%s | SmartResume",
  },
  description:
    "Tailor 1-page resumes and formal cover letters for any industry with zero hallucinated skills, live ATS audits, hosted recruiter analytics, and STAR interview coaching.",
  openGraph: {
    type: "website",
    siteName: "SmartResume",
    title: "SmartResume - Fact-Grounded Resume & Career Platform",
    description:
      "One verified experience profile. Tailored 1-page PDFs, formal cover letters, Application Packets, and structured job tracking.",
    url: "https://smartresume.dev",
  },
  twitter: {
    card: "summary_large_image",
    title: "SmartResume - Fact-Grounded Resume & Career Platform",
    description:
      "Tailor 1-page resumes and formal cover letters with zero fabricated claims.",
  },
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en" suppressHydrationWarning>
      <head>
        <meta name="color-scheme" content="light dark" />
        <script
          dangerouslySetInnerHTML={{
            __html: `(function(){try{if(localStorage.getItem("sr_theme")==="dark"){document.documentElement.classList.add("dark");}}catch(e){}})();`,
          }}
        />
        <link rel="preconnect" href="https://fonts.googleapis.com" />
        <link rel="preconnect" href="https://fonts.gstatic.com" crossOrigin="anonymous" />
        <link
          href="https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700&family=JetBrains+Mono:wght@400;500;600&family=Plus+Jakarta+Sans:wght@500;600;700;800&display=swap"
          rel="stylesheet"
        />
      </head>
      <body className="min-h-screen antialiased selection:bg-zinc-900 selection:text-white dark:selection:bg-white dark:selection:text-zinc-950">
        {children}
      </body>
    </html>
  );
}
