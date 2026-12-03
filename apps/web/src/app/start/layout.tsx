import type { Metadata } from "next";

export const metadata: Metadata = {
  title: "60-Second Live Resume Tailor Demo",
  description:
    "Upload your PDF, DOCX, or TXT resume to preview a strict 1-page tailored resume, grounded bullet diffs, and honest ATS keyword coverage before signing up.",
  openGraph: {
    title: "60-Second Live Resume Tailor Demo | SmartResume",
    description:
      "Test your real resume against any job description in 60 seconds with zero signup required.",
    url: "https://smartresume.dev/start",
  },
};

export default function StartLayout({ children }: { children: React.ReactNode }) {
  return children;
}
