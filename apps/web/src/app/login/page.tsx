"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useEffect, useState } from "react";
import { BrandMark } from "@/components/BrandMark";
import { PublicNavbar } from "@/components/Navbar";
import { API_BASE, apiFetch, setStoredToken } from "@/lib/api";

export default function LoginPage() {
  const router = useRouter();
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(false);
  const [oauth, setOauth] = useState<{ google: boolean; github: boolean }>({ google: false, github: false });

  useEffect(() => {
    apiFetch<{ google: boolean; github: boolean }>("/api/v1/auth/oauth/providers")
      .then(setOauth)
      .catch(() => undefined);
  }, []);

  const onSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setLoading(true);
    setError("");
    try {
      const data = await apiFetch<{ access_token: string }>("/api/v1/auth/login", {
        method: "POST",
        body: JSON.stringify({ email, password }),
      });
      setStoredToken(data.access_token);
      let dest = "/app";
      if (typeof window !== "undefined") {
        const nextParam = new URLSearchParams(window.location.search).get("next") || "";
        if (nextParam.startsWith("/") && !nextParam.startsWith("//")) {
          dest = nextParam;
        }
      }
      router.push(dest);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Login failed");
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="min-h-screen bg-[#fafafa] dark:bg-[#09090b]">
      <PublicNavbar />
      <main className="mx-auto max-w-md px-4 py-16">
        <div className="rounded-xl border border-zinc-200 bg-white p-7 shadow-xs dark:border-zinc-800 dark:bg-[#111114]">
          <BrandMark size={28} />
          <h1 className="mt-4 text-xl font-semibold tracking-tight text-zinc-950 dark:text-white">
            Sign in to SmartResume
          </h1>
          <p className="mt-1 text-xs text-zinc-500 dark:text-zinc-400">
            Access your experience profile, tailored kits, and application pipeline.
          </p>

          {(oauth.google || oauth.github) && (
            <div className="mt-5 space-y-2">
              {oauth.google && (
                <a
                  href={`${API_BASE}/api/v1/auth/oauth/google/start`}
                  className="flex w-full items-center justify-center gap-2 rounded-lg border border-zinc-300 bg-white py-2 text-sm font-medium text-zinc-800 transition hover:bg-zinc-50 dark:border-zinc-700 dark:bg-zinc-900 dark:text-zinc-100 dark:hover:bg-zinc-800"
                >
                  Continue with Google
                </a>
              )}
              {oauth.github && (
                <a
                  href={`${API_BASE}/api/v1/auth/oauth/github/start`}
                  className="flex w-full items-center justify-center gap-2 rounded-lg border border-zinc-300 bg-white py-2 text-sm font-medium text-zinc-800 transition hover:bg-zinc-50 dark:border-zinc-700 dark:bg-zinc-900 dark:text-zinc-100 dark:hover:bg-zinc-800"
                >
                  Continue with GitHub
                </a>
              )}
              <div className="relative my-4 flex items-center justify-center">
                <span className="w-full border-t border-zinc-200 dark:border-zinc-800" />
                <span className="absolute bg-white px-2.5 text-[11px] text-zinc-400 dark:bg-[#111114]">
                  or continue with email
                </span>
              </div>
            </div>
          )}

          <form onSubmit={onSubmit} className="mt-5 space-y-4">
            <div>
              <label className="text-xs font-medium text-zinc-700 dark:text-zinc-300">Work or personal email</label>
              <input
                type="email"
                required
                value={email}
                onChange={(e) => setEmail(e.target.value)}
                placeholder="name@company.com"
                className="mt-1.5 w-full rounded-lg border border-zinc-300 bg-white px-3 py-2 text-sm text-zinc-950 outline-none transition focus:border-zinc-950 focus:ring-2 focus:ring-zinc-950/10 dark:border-zinc-700 dark:bg-zinc-950 dark:text-white dark:focus:border-zinc-300"
              />
            </div>
            <div>
              <div className="flex items-center justify-between">
                <label className="text-xs font-medium text-zinc-700 dark:text-zinc-300">Password</label>
                <Link href="/forgot-password" className="text-xs font-medium text-blue-600 hover:underline dark:text-blue-400">
                  Forgot password?
                </Link>
              </div>
              <input
                type="password"
                required
                value={password}
                onChange={(e) => setPassword(e.target.value)}
                className="mt-1.5 w-full rounded-lg border border-zinc-300 bg-white px-3 py-2 text-sm text-zinc-950 outline-none transition focus:border-zinc-950 focus:ring-2 focus:ring-zinc-950/10 dark:border-zinc-700 dark:bg-zinc-950 dark:text-white dark:focus:border-zinc-300"
              />
            </div>
            {error && (
              <p className="rounded-lg border border-rose-200 bg-rose-50 px-3 py-2 text-xs font-medium text-rose-700 dark:border-rose-900 dark:bg-rose-950/50 dark:text-rose-300">
                {error}
              </p>
            )}
            <button
              type="submit"
              disabled={loading}
              className="btn-brand w-full rounded-lg py-2.5 text-sm font-medium disabled:opacity-50"
            >
              {loading ? "Signing in..." : "Sign in"}
            </button>
          </form>

          <p className="mt-5 text-center text-xs text-zinc-500 dark:text-zinc-400">
            New to SmartResume?{" "}
            <Link href="/signup" className="font-medium text-zinc-950 underline underline-offset-2 dark:text-white">
              Create free account
            </Link>
          </p>
        </div>
      </main>
    </div>
  );
}
