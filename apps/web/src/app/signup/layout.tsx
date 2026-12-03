import type { Metadata } from "next";

export const metadata: Metadata = {
  title: "Create Free Account",
  description:
    "Create a free SmartResume account with 10 tailored 1-page resumes/month, 5 formal cover letters, and 2 STAR mock interviews. No credit card required.",
};

export default function SignupLayout({ children }: { children: React.ReactNode }) {
  return children;
}
