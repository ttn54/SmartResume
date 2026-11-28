"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useEffect, useState } from "react";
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
      router.push("/app");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Login failed");
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="min-h-screen">
      <PublicNavbar />
      <main className="mx-auto max-w-md px-4 py-16">
        <div className="rounded-3xl border border-slate-200 bg-white p-8 shadow-sm dark:border-slate-800 dark:bg-slate-900">
          <h1 className="text-2xl font-bold">Welcome back</h1>
          <p className="mt-1 text-sm text-slate-500">Sign in to your SmartResume workspace.</p>

          {(oauth.google || oauth.github) && (
            <div className="mt-5 space-y-2">
              {oauth.google && (
                <a
                  href={`${API_BASE}/api/v1/auth/oauth/google/start`}
                  className="flex w-full items-center justify-center gap-2 rounded-full border border-slate-300 py-2.5 text-sm font-semibold hover:bg-slate-50 dark:border-slate-700 dark:hover:bg-slate-800"
                >
                  Continue with Google
                </a>
              )}
              {oauth.github && (
                <a
                  href={`${API_BASE}/api/v1/auth/oauth/github/start`}
                  className="flex w-full items-center justify-center gap-2 rounded-full border border-slate-300 py-2.5 text-sm font-semibold hover:bg-slate-50 dark:border-slate-700 dark:hover:bg-slate-800"
                >
                  Continue with GitHub
                </a>
              )}
              <div className="relative my-4 text-center text-xs text-slate-400">
                <span className="bg-white px-2 dark:bg-slate-900">or sign in with email</span>
              </div>
            </div>
          )}

          <form onSubmit={onSubmit} className="mt-6 space-y-4">
            <div>
              <label className="text-xs font-semibold uppercase text-slate-500">Email</label>
              <input
                type="email"
                required
                value={email}
                onChange={(e) => setEmail(e.target.value)}
                className="mt-1 w-full rounded-xl border border-slate-300 bg-transparent px-3.5 py-2.5 text-sm dark:border-slate-700"
              />
            </div>
            <div>
              <div className="flex items-center justify-between">
                <label className="text-xs font-semibold uppercase text-slate-500">Password</label>
                <Link href="/forgot-password" className="text-xs font-medium text-indigo-600 hover:underline">
                  Forgot password?
                </Link>
              </div>
              <input
                type="password"
                required
                value={password}
                onChange={(e) => setPassword(e.target.value)}
                className="mt-1 w-full rounded-xl border border-slate-300 bg-transparent px-3.5 py-2.5 text-sm dark:border-slate-700"
              />
            </div>
            {error && <p className="text-sm text-rose-600">{error}</p>}
            <button
              type="submit"
              disabled={loading}
              className="btn-brand w-full rounded-full py-2.5 text-sm font-semibold text-white"
            >
              {loading ? "Signing in..." : "Log in"}
            </button>
          </form>

          <p className="mt-5 text-center text-sm text-slate-500">
            New to SmartResume?{" "}
            <Link href="/signup" className="font-semibold text-indigo-600 hover:underline">
              Create free account
            </Link>
          </p>
        </div>
      </main>
    </div>
  );
}
