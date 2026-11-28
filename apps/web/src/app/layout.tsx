import type { Metadata } from "next";
import "./globals.css";

export const metadata: Metadata = {
  title: "SmartResume — Fact-Grounded, Agent-Native Career Automation",
  description:
    "Beat spray-and-pray job bots. Deterministic hard-filters, verified ExperienceGraph resume diffs, 3-tier Auto-Apply with automatic credit refunds, and Smart Reply Inbox.",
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
