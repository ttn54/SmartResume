"use client";

import Link from "next/link";
import { useEffect, useState } from "react";
import { CheckCircle2, Loader2, XCircle } from "lucide-react";
import { BrandMark } from "@/components/BrandMark";
import { PublicNavbar } from "@/components/Navbar";
import { apiFetch } from "@/lib/api";

export default function VerifyEmailPage() {
  const [status, setStatus] = useState<"verifying" | "success" | "error">("verifying");
  const [email, setEmail] = useState("");
  const [message, setMessage] = useState("");

  useEffect(() => {
    if (typeof window === "undefined") return;
    const token = new URLSearchParams(window.location.search).get("token") || "";
    if (!token.trim()) {
      setStatus("error");
      setMessage("Missing verification token. Please request a fresh verification email from Settings.");
      return;
    }

    apiFetch<{ verified: boolean; email: string }>("/api/v1/auth/verify-email", {
      method: "POST",
      body: JSON.stringify({ token: token.trim() }),
    })
      .then((res) => {
        setEmail(res.email || "");
        setStatus("success");
        setMessage("Your email address has been verified.");
      })
      .catch((err) => {
        setStatus("error");
        setMessage(err instanceof Error ? err.message : "Invalid or expired verification link.");
      });
  }, []);

  return (
    <div className="min-h-screen bg-[#fafafa] dark:bg-[#09090b]">
      <PublicNavbar />
      <main className="mx-auto max-w-md px-4 py-16">
        <div className="rounded-xl border border-zinc-200 bg-white p-7 text-center shadow-xs dark:border-zinc-800 dark:bg-[#111114]">
          <div className="flex justify-center">
            <BrandMark size={28} />
          </div>

          {status === "verifying" && (
            <div className="mt-5 space-y-2">
              <Loader2 className="mx-auto h-8 w-8 animate-spin text-zinc-500" />
              <h1 className="text-lg font-semibold text-zinc-950 dark:text-white">Verifying your email...</h1>
              <p className="text-xs text-zinc-500 dark:text-zinc-400">This only takes a moment.</p>
            </div>
          )}

          {status === "success" && (
            <div className="mt-5 space-y-3">
              <CheckCircle2 className="mx-auto h-9 w-9 text-emerald-600 dark:text-emerald-400" />
              <h1 className="text-lg font-semibold text-zinc-950 dark:text-white">Email verified</h1>
              <p className="text-xs text-zinc-600 dark:text-zinc-400">
                {email ? `${email} is now verified.` : message} You can safely return to your workspace.
              </p>
              <div className="flex flex-col gap-2 pt-2 sm:flex-row">
                <Link
                  href="/app/settings"
                  className="btn-brand flex-1 rounded-lg px-4 py-2 text-xs font-medium"
                >
                  Open Workspace
                </Link>
                <Link
                  href="/login"
                  className="flex-1 rounded-lg border border-zinc-300 px-4 py-2 text-xs font-medium text-zinc-800 transition hover:bg-zinc-50 dark:border-zinc-700 dark:text-zinc-200 dark:hover:bg-zinc-900"
                >
                  Sign in
                </Link>
              </div>
            </div>
          )}

          {status === "error" && (
            <div className="mt-5 space-y-3">
              <XCircle className="mx-auto h-9 w-9 text-rose-600 dark:text-rose-400" />
              <h1 className="text-lg font-semibold text-zinc-950 dark:text-white">Verification failed</h1>
              <p className="text-xs text-rose-700 dark:text-rose-300">{message}</p>
              <div className="flex flex-col gap-2 pt-2 sm:flex-row">
                <Link
                  href="/login?next=/app/settings"
                  className="btn-brand flex-1 rounded-lg px-4 py-2 text-xs font-medium"
                >
                  Sign in to resend link
                </Link>
                <Link
                  href="/"
                  className="flex-1 rounded-lg border border-zinc-300 px-4 py-2 text-xs font-medium text-zinc-800 transition hover:bg-zinc-50 dark:border-zinc-700 dark:text-zinc-200 dark:hover:bg-zinc-900"
                >
                  Back home
                </Link>
              </div>
            </div>
          )}
        </div>
      </main>
    </div>
  );
}
