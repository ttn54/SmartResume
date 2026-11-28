"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useEffect, useState } from "react";
import { PublicNavbar } from "@/components/Navbar";
import { API_BASE, apiFetch, setStoredToken } from "@/lib/api";

export default function SignupPage() {
  const router = useRouter();
  const [fullName, setFullName] = useState("");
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
      const data = await apiFetch<{ access_token: string }>("/api/v1/auth/register", {
        method: "POST",
        body: JSON.stringify({ full_name: fullName, email, password }),
      });
      setStoredToken(data.access_token);

      // Carry over demo resume text from /start into Resume Studio automatically
      const pendingCv = typeof window !== "undefined" ? window.sessionStorage.getItem("sr_demo_resume_text") : null;
      if (pendingCv && pendingCv.trim().length >= 30) {
        try {
          const fd = new FormData();
          fd.append("file", new Blob([pendingCv], { type: "text/plain" }), "demo_resume.txt");
          await apiFetch("/api/v1/experience-graph/upload-cv", { method: "POST", body: fd });
          window.sessionStorage.removeItem("sr_demo_resume_text");
          router.push("/app/resumes");
          return;
        } catch {
          // Proceed normally if auto-import fails
        }
      }
      router.push("/app");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Signup failed");
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="min-h-screen">
      <PublicNavbar />
      <main className="mx-auto max-w-md px-4 py-16">
        <div className="rounded-3xl border border-slate-200 bg-white p-8 shadow-sm dark:border-slate-800 dark:bg-slate-900">
          <h1 className="text-2xl font-bold">Create your SmartResume account</h1>
          <p className="mt-1 text-sm text-slate-500">
            Start free with 3 tailored resumes/month, 5 bonus credits, and your own Smart Reply Inbox alias.
          </p>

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
                <span className="bg-white px-2 dark:bg-slate-900">or sign up with email</span>
              </div>
            </div>
          )}

          <form onSubmit={onSubmit} className="mt-6 space-y-4">
            <div>
              <label className="text-xs font-semibold uppercase text-slate-500">Full Name</label>
              <input
                required
                value={fullName}
                onChange={(e) => setFullName(e.target.value)}
                placeholder="Alex Rivera"
                className="mt-1 w-full rounded-xl border border-slate-300 bg-transparent px-3.5 py-2.5 text-sm dark:border-slate-700"
              />
            </div>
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
              <label className="text-xs font-semibold uppercase text-slate-500">Password (8+ chars)</label>
              <input
                type="password"
                required
                minLength={8}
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
              {loading ? "Creating account..." : "Create Free Account →"}
            </button>
          </form>

          <p className="mt-4 text-center text-[11px] text-slate-400">
            By signing up you agree to our{" "}
            <Link href="/terms" className="underline">
              Terms
            </Link>{" "}
            and{" "}
            <Link href="/privacy" className="underline">
              Privacy Policy
            </Link>
            .
          </p>

          <p className="mt-4 text-center text-sm text-slate-500">
            Already have an account?{" "}
            <Link href="/login" className="font-semibold text-indigo-600 hover:underline">
              Log in
            </Link>
          </p>
        </div>
      </main>
    </div>
  );
}
