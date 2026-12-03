import type { Metadata } from "next";

export const metadata: Metadata = {
  title: "Free ATS Resume Scanner, Cover Letter & Bullet Rewriter",
  description:
    "Free zero-signup career tools: deterministic ATS keyword & PDF scanner, formal 1-page cover letter PDF generator, and fact-grounded AI resume bullet rewriter.",
  openGraph: {
    title: "Free ATS Resume Scanner & Cover Letter Tools | SmartResume",
    description:
      "Scan your resume against any job description, rewrite weak bullets, and export a formal 1-page cover letter PDF with zero signup.",
    url: "https://smartresume.dev/tools",
  },
};

export default function ToolsLayout({ children }: { children: React.ReactNode }) {
  return children;
}
