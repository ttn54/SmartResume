"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useEffect, useState } from "react";
import { Eye, EyeOff } from "lucide-react";
import { BrandMark } from "@/components/BrandMark";
import { PublicNavbar } from "@/components/Navbar";
import { API_BASE, apiFetch, setStoredToken } from "@/lib/api";
import { resetSessionCache } from "@/lib/session";

export default function SignupPage() {
  const router = useRouter();
  const [fullName, setFullName] = useState("");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [showPassword, setShowPassword] = useState(false);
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
      resetSessionCache();

      // Carry over demo resume text from /start into Resume Studio automatically
      const pendingCv = typeof window !== "undefined" ? window.sessionStorage.getItem("sr_demo_resume_text") : null;
      if (pendingCv && pendingCv.trim().length >= 30) {
        try {
          const fd = new FormData();
          fd.append("file", new Blob([pendingCv], { type: "text/plain" }), "demo_resume.txt");
          await apiFetch("/api/v1/experience-graph/upload-cv", { method: "POST", body: fd });
          window.sessionStorage.removeItem("sr_demo_resume_text");
          router.push("/app?onboarding=review");
          return;
        } catch {
          // Proceed normally if auto-import fails
        }
      }
      router.push("/app?onboarding=1");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Signup failed");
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
            Create your account
          </h1>
          <p className="mt-1 text-xs text-zinc-500 dark:text-zinc-400">
            Includes 10 free tailored resumes/month, 5 cover letters, and 2 STAR mock interviews. No credit card required.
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
                  or sign up with email
                </span>
              </div>
            </div>
          )}

          <form onSubmit={onSubmit} className="mt-5 space-y-4">
            <div>
              <label className="text-xs font-medium text-zinc-700 dark:text-zinc-300">Full Name</label>
              <input
                required
                value={fullName}
                onChange={(e) => setFullName(e.target.value)}
                placeholder="Alex Rivera"
                className="mt-1.5 w-full rounded-lg border border-zinc-300 bg-white px-3 py-2 text-sm text-zinc-950 outline-none transition focus:border-zinc-950 focus:ring-2 focus:ring-zinc-950/10 dark:border-zinc-700 dark:bg-zinc-950 dark:text-white dark:focus:border-zinc-300"
              />
            </div>
            <div>
              <label className="text-xs font-medium text-zinc-700 dark:text-zinc-300">Email</label>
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
              <label className="text-xs font-medium text-zinc-700 dark:text-zinc-300">Password (8+ characters)</label>
              <div className="relative mt-1.5">
                <input
                  type={showPassword ? "text" : "password"}
                  required
                  minLength={8}
                  value={password}
                  onChange={(e) => setPassword(e.target.value)}
                  className="w-full rounded-lg border border-zinc-300 bg-white px-3 py-2 pr-10 text-sm text-zinc-950 outline-none transition focus:border-zinc-950 focus:ring-2 focus:ring-zinc-950/10 dark:border-zinc-700 dark:bg-zinc-950 dark:text-white dark:focus:border-zinc-300"
                />
                <button
                  type="button"
                  onClick={() => setShowPassword((v) => !v)}
                  aria-label={showPassword ? "Hide password" : "Show password"}
                  className="absolute right-2.5 top-1/2 -translate-y-1/2 rounded p-1 text-zinc-400 hover:text-zinc-700 dark:hover:text-zinc-200"
                >
                  {showPassword ? <EyeOff className="h-4 w-4" /> : <Eye className="h-4 w-4" />}
                </button>
              </div>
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
              {loading ? "Creating account..." : "Create Free Account"}
            </button>
          </form>

          <p className="mt-4 text-center text-[11px] text-zinc-400">
            By continuing you agree to our{" "}
            <Link href="/terms" className="underline">
              Terms
            </Link>{" "}
            and{" "}
            <Link href="/privacy" className="underline">
              Privacy Policy
            </Link>
            .
          </p>

          <p className="mt-4 text-center text-xs text-zinc-500 dark:text-zinc-400">
            Already have an account?{" "}
            <Link href="/login" className="font-medium text-zinc-950 underline underline-offset-2 dark:text-white">
              Sign in
            </Link>
          </p>
        </div>
      </main>
    </div>
  );
}
