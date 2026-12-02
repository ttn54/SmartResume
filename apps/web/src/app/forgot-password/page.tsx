"use client";

import Link from "next/link";
import { useState } from "react";
import { PublicNavbar } from "@/components/Navbar";
import { apiFetch } from "@/lib/api";

export default function ForgotPasswordPage() {
  const [email, setEmail] = useState("");
  const [sent, setSent] = useState(false);
  const [serverMsg, setServerMsg] = useState("");
  const [devResetUrl, setDevResetUrl] = useState("");
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");

  const onSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setLoading(true);
    setError("");
    setDevResetUrl("");
    try {
      const res = await apiFetch<{ message?: string; dev_reset_url?: string }>(
        "/api/v1/auth/forgot-password",
        {
          method: "POST",
          body: JSON.stringify({ email }),
        }
      );
      setServerMsg(res.message || "");
      if (res.dev_reset_url) {
        setDevResetUrl(res.dev_reset_url);
      }
      setSent(true);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not send reset link");
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="min-h-screen">
      <PublicNavbar />
      <main className="mx-auto max-w-md px-4 py-16">
        <div className="rounded-xl border border-zinc-200 bg-white p-7 shadow-xs dark:border-zinc-800 dark:bg-[#111114]">
          <h1 className="text-xl font-semibold tracking-tight text-zinc-950 dark:text-white">
            Reset your password
          </h1>
          <p className="mt-1 text-xs text-zinc-500 dark:text-zinc-400">
            Enter your account email and we&apos;ll send you a secure password reset link.
          </p>

          {sent ? (
            <div className="mt-6 space-y-4">
              <div className="rounded-lg border border-emerald-200 bg-emerald-50 p-4 text-xs text-emerald-800 dark:border-emerald-900 dark:bg-emerald-950/40 dark:text-emerald-300">
                {serverMsg || (
                  <>
                    If an account exists for <strong>{email}</strong>, a password reset link has been sent. Check
                    your inbox and spam folder within the next 30 minutes.
                  </>
                )}
              </div>
              {devResetUrl && (
                <a
                  href={devResetUrl}
                  className="btn-brand block rounded-lg py-2.5 text-center text-xs font-medium"
                >
                  Open Local Dev Reset Link
                </a>
              )}
              <Link
                href="/login"
                className="block text-center text-xs font-medium text-zinc-950 underline dark:text-white"
              >
                ← Back to Sign in
              </Link>
            </div>
          ) : (
            <form onSubmit={onSubmit} className="mt-6 space-y-4">
              <div>
                <label className="text-xs font-medium text-zinc-700 dark:text-zinc-300">Email</label>
                <input
                  type="email"
                  required
                  value={email}
                  onChange={(e) => setEmail(e.target.value)}
                  className="mt-1.5 w-full rounded-lg border border-zinc-300 bg-white px-3 py-2 text-sm text-zinc-950 outline-none transition focus:border-zinc-950 focus:ring-2 focus:ring-zinc-950/10 dark:border-zinc-700 dark:bg-zinc-950 dark:text-white"
                />
              </div>
              {error && (
                <div className="rounded-lg border border-rose-200 bg-rose-50 px-3 py-2 text-xs text-rose-700 dark:border-rose-900 dark:bg-rose-950/40 dark:text-rose-300">
                  {error}
                </div>
              )}
              <button
                type="submit"
                disabled={loading}
                className="btn-brand w-full rounded-lg py-2.5 text-sm font-medium disabled:opacity-50"
              >
                {loading ? "Sending..." : "Send Reset Link"}
              </button>
              <Link href="/login" className="block text-center text-xs text-zinc-500 hover:underline">
                Remembered your password? Sign in
              </Link>
            </form>
          )}
        </div>
      </main>
    </div>
  );
}
