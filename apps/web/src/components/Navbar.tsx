"use client";

import Link from "next/link";
import { ArrowRight, Menu, Moon, Sun, X } from "lucide-react";
import { useEffect, useState } from "react";
import { BrandMark } from "@/components/BrandMark";
import { useIsSignedIn } from "@/lib/session";

const PUBLIC_NAV_LINKS = [
  { href: "/#how-it-works", label: "How it works" },
  { href: "/tools", label: "Tools" },
  { href: "/pricing", label: "Pricing" },
  { href: "/app", label: "Workspace" },
];

export function ThemeToggle({ tone = "auto" }: { tone?: "auto" | "editorial" }) {
  const [dark, setDark] = useState(false);

  useEffect(() => {
    const saved = window.localStorage.getItem("sr_theme");
    const isDark = saved === "dark";
    setDark(isDark);
    document.documentElement.classList.toggle("dark", isDark);
  }, []);

  const toggle = () => {
    const next = !dark;
    setDark(next);
    document.documentElement.classList.toggle("dark", next);
    window.localStorage.setItem("sr_theme", next ? "dark" : "light");
  };

  return (
    <button
      onClick={toggle}
      aria-label="Toggle theme"
      className={
        tone === "editorial"
          ? "inline-flex h-8 w-8 items-center justify-center rounded-lg border border-white/10 bg-white/5 text-zinc-300 transition hover:bg-white/10 hover:text-white"
          : "inline-flex h-8 w-8 items-center justify-center rounded-lg border border-zinc-200 bg-white text-zinc-600 transition hover:bg-zinc-100 hover:text-zinc-950 dark:border-zinc-800 dark:bg-zinc-900 dark:text-zinc-400 dark:hover:bg-zinc-800 dark:hover:text-zinc-100"
      }
    >
      {dark ? <Sun className="h-3.5 w-3.5" /> : <Moon className="h-3.5 w-3.5" />}
    </button>
  );
}

export function PublicNavbar({ variant = "auto" }: { variant?: "auto" | "editorial" }) {
  const [mobileOpen, setMobileOpen] = useState(false);
  const signedIn = useIsSignedIn();
  const isEditorial = variant === "editorial";

  if (isEditorial) {
    return (
      <header className="sticky top-0 z-50 px-3 pt-3.5 sm:px-6">
        <div className="mx-auto flex h-12 max-w-3xl items-center justify-between rounded-2xl border border-white/10 bg-[#1a1917]/85 px-3 shadow-[0_12px_36px_rgba(0,0,0,0.45)] backdrop-blur-xl sm:px-4">
          <Link
            href="/"
            onClick={() => setMobileOpen(false)}
            className="flex items-center gap-2 text-[14px] font-semibold tracking-tight text-[#f4f2ec]"
          >
            <BrandMark size={22} />
            <span className="font-display">SmartResume</span>
            <span className="rounded border border-emerald-400/30 bg-emerald-500/15 px-1.5 py-0.5 font-mono-code text-[9px] font-semibold uppercase tracking-wider text-emerald-300">
              Beta
            </span>
          </Link>

          <nav className="hidden items-center gap-5 text-[12px] font-medium text-zinc-400 md:flex">
            {PUBLIC_NAV_LINKS.map((item) => (
              <Link
                key={item.href}
                href={item.href}
                className="transition hover:text-[#f4f2ec]"
              >
                {item.label}
              </Link>
            ))}
          </nav>

          <div className="flex items-center gap-1.5">
            {signedIn ? (
              <Link
                href="/app"
                className="inline-flex items-center gap-1.5 rounded-xl border border-white/15 bg-[#f4f2ec] px-3 py-1.5 text-[12px] font-semibold text-[#111214] transition hover:bg-white"
              >
                Workspace <ArrowRight className="h-3.5 w-3.5" />
              </Link>
            ) : (
              <>
                <Link
                  href="/login"
                  className="hidden rounded-lg px-2.5 py-1.5 text-[12px] font-medium text-zinc-300 transition hover:text-white sm:inline-flex"
                >
                  Log in
                </Link>
                <Link
                  href="/start"
                  className="inline-flex items-center gap-1.5 rounded-xl border border-white/10 bg-[#2a2c31] px-3 py-1.5 text-[12px] font-semibold text-[#f4f2ec] transition hover:border-emerald-400/40 hover:bg-[#32353b]"
                >
                  <span>Try free</span>
                  <span className="inline-flex h-4 w-4 items-center justify-center rounded-md bg-white/10">
                    <ArrowRight className="h-3 w-3" />
                  </span>
                </Link>
              </>
            )}
            <button
              type="button"
              onClick={() => setMobileOpen((v) => !v)}
              aria-label={mobileOpen ? "Close menu" : "Open menu"}
              aria-expanded={mobileOpen}
              className="inline-flex h-8 w-8 items-center justify-center rounded-lg border border-white/10 bg-white/5 text-zinc-200 transition hover:bg-white/10 md:hidden"
            >
              {mobileOpen ? <X className="h-4 w-4" /> : <Menu className="h-4 w-4" />}
            </button>
          </div>
        </div>

        {mobileOpen && (
          <div className="mx-auto mt-2 max-w-3xl rounded-2xl border border-white/10 bg-[#18191c]/95 p-3 shadow-2xl backdrop-blur-xl md:hidden">
            <nav className="flex flex-col space-y-1 text-sm font-medium text-zinc-200">
              {PUBLIC_NAV_LINKS.map((item) => (
                <Link
                  key={item.href}
                  href={item.href}
                  onClick={() => setMobileOpen(false)}
                  className="rounded-xl px-3 py-2 transition hover:bg-white/10 hover:text-white"
                >
                  {item.label}
                </Link>
              ))}
              <div className="mt-2 flex items-center gap-2 border-t border-white/10 pt-3">
                {signedIn ? (
                  <Link
                    href="/app"
                    onClick={() => setMobileOpen(false)}
                    className="flex-1 rounded-xl bg-[#f4f2ec] px-3 py-2 text-center text-xs font-semibold text-[#111214]"
                  >
                    Open Workspace
                  </Link>
                ) : (
                  <>
                    <Link
                      href="/login"
                      onClick={() => setMobileOpen(false)}
                      className="flex-1 rounded-xl border border-white/15 px-3 py-2 text-center text-xs font-medium text-zinc-200"
                    >
                      Log in
                    </Link>
                    <Link
                      href="/start"
                      onClick={() => setMobileOpen(false)}
                      className="flex-1 rounded-xl bg-[#f4f2ec] px-3 py-2 text-center text-xs font-semibold text-[#111214]"
                    >
                      Try Free in 60s
                    </Link>
                  </>
                )}
              </div>
            </nav>
          </div>
        )}
      </header>
    );
  }

  return (
    <header className="sticky top-0 z-40 border-b border-zinc-200/80 bg-white/90 backdrop-blur-md dark:border-zinc-800/80 dark:bg-zinc-950/90">
      <div className="mx-auto flex h-14 max-w-6xl items-center justify-between px-4 sm:px-6">
        <div className="flex items-center gap-8">
          <Link
            href="/"
            onClick={() => setMobileOpen(false)}
            className="flex items-center gap-2.5 text-[15px] font-semibold tracking-tight text-zinc-950 dark:text-white"
          >
            <BrandMark size={24} />
            <span className="font-display">SmartResume</span>
            <span className="rounded-md border border-emerald-200 bg-emerald-50 px-1.5 py-0.5 text-[10px] font-semibold uppercase tracking-wider text-emerald-700 dark:border-emerald-900/70 dark:bg-emerald-950/50 dark:text-emerald-300">
              Beta
            </span>
          </Link>

          <nav className="hidden items-center gap-6 text-[13px] font-medium text-zinc-600 dark:text-zinc-400 md:flex">
            {PUBLIC_NAV_LINKS.map((item) => (
              <Link
                key={item.href}
                href={item.href}
                className="transition hover:text-zinc-950 dark:hover:text-white"
              >
                {item.label}
              </Link>
            ))}
          </nav>
        </div>

        <div className="flex items-center gap-2">
          <ThemeToggle />
          {signedIn ? (
            <Link
              href="/app"
              className="btn-brand rounded-lg px-3.5 py-1.5 text-[13px] font-medium"
            >
              Open Workspace
            </Link>
          ) : (
            <>
              <Link
                href="/login"
                className="hidden rounded-lg px-3 py-1.5 text-[13px] font-medium text-zinc-600 transition hover:bg-zinc-100 hover:text-zinc-950 sm:inline-flex dark:text-zinc-300 dark:hover:bg-zinc-800 dark:hover:text-white"
              >
                Sign in
              </Link>
              <Link
                href="/start"
                className="btn-brand rounded-lg px-3.5 py-1.5 text-[13px] font-medium"
              >
                Get started
              </Link>
            </>
          )}
          <button
            type="button"
            onClick={() => setMobileOpen((v) => !v)}
            aria-label={mobileOpen ? "Close menu" : "Open menu"}
            aria-expanded={mobileOpen}
            className="inline-flex h-8 w-8 items-center justify-center rounded-lg border border-zinc-200 bg-white text-zinc-700 transition hover:bg-zinc-100 md:hidden dark:border-zinc-800 dark:bg-zinc-900 dark:text-zinc-200 dark:hover:bg-zinc-800"
          >
            {mobileOpen ? <X className="h-4 w-4" /> : <Menu className="h-4 w-4" />}
          </button>
        </div>
      </div>

      {mobileOpen && (
        <div className="border-t border-zinc-200/80 bg-white px-4 py-3 md:hidden dark:border-zinc-800/80 dark:bg-zinc-950">
          <nav className="flex flex-col space-y-1 text-sm font-medium text-zinc-700 dark:text-zinc-300">
            {PUBLIC_NAV_LINKS.map((item) => (
              <Link
                key={item.href}
                href={item.href}
                onClick={() => setMobileOpen(false)}
                className="rounded-lg px-3 py-2 transition hover:bg-zinc-100 hover:text-zinc-950 dark:hover:bg-zinc-900 dark:hover:text-white"
              >
                {item.label}
              </Link>
            ))}
            <div className="mt-2 flex items-center gap-2 border-t border-zinc-100 pt-3 dark:border-zinc-800/80">
              {signedIn ? (
                <Link
                  href="/app"
                  onClick={() => setMobileOpen(false)}
                  className="btn-brand flex-1 rounded-lg px-3 py-2 text-center text-xs font-medium"
                >
                  Open Workspace
                </Link>
              ) : (
                <>
                  <Link
                    href="/login"
                    onClick={() => setMobileOpen(false)}
                    className="flex-1 rounded-lg border border-zinc-300 px-3 py-2 text-center text-xs font-medium text-zinc-800 dark:border-zinc-700 dark:text-zinc-200"
                  >
                    Sign in
                  </Link>
                  <Link
                    href="/signup"
                    onClick={() => setMobileOpen(false)}
                    className="btn-brand flex-1 rounded-lg px-3 py-2 text-center text-xs font-medium"
                  >
                    Create Free Account
                  </Link>
                </>
              )}
            </div>
          </nav>
        </div>
      )}
    </header>
  );
}
