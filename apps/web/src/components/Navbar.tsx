"use client";

import Link from "next/link";
import { Moon, Sparkles, Sun } from "lucide-react";
import { useEffect, useState } from "react";

export function ThemeToggle() {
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
      className="inline-flex h-9 w-9 items-center justify-center rounded-full border border-slate-200 bg-white/80 text-slate-700 transition hover:bg-slate-100 dark:border-slate-700 dark:bg-slate-800/80 dark:text-slate-200 dark:hover:bg-slate-700"
    >
      {dark ? <Sun className="h-4 w-4" /> : <Moon className="h-4 w-4" />}
    </button>
  );
}

export function PublicNavbar() {
  return (
    <header className="sticky top-0 z-40 px-4 pt-3">
      <div className="mx-auto flex max-w-6xl items-center justify-between rounded-full border border-slate-200/80 bg-white/75 px-5 py-2.5 shadow-sm backdrop-blur-md dark:border-slate-800 dark:bg-slate-900/75">
        <Link href="/" className="flex items-center gap-2 text-lg font-bold tracking-tight">
          <span className="inline-flex h-8 w-8 items-center justify-center rounded-full bg-indigo-600 text-white">
            <Sparkles className="h-4 w-4" />
          </span>
          <span>
            Smart<span className="text-indigo-600 dark:text-indigo-400">Resume</span>
          </span>
        </Link>

        <nav className="hidden items-center gap-6 text-sm font-medium text-slate-600 dark:text-slate-300 md:flex">
          <Link href="/start" className="hover:text-indigo-600 dark:hover:text-indigo-400">
            60s Live Preview
          </Link>
          <Link href="/tools" className="hover:text-indigo-600 dark:hover:text-indigo-400">
            Free Tools
          </Link>
          <Link href="/pricing" className="hover:text-indigo-600 dark:hover:text-indigo-400">
            Pricing
          </Link>
          <Link href="/app" className="hover:text-indigo-600 dark:hover:text-indigo-400">
            Workspace
          </Link>
        </nav>

        <div className="flex items-center gap-2.5">
          <ThemeToggle />
          <Link
            href="/login"
            className="rounded-full px-3.5 py-1.5 text-sm font-medium text-slate-700 hover:bg-slate-100 dark:text-slate-200 dark:hover:bg-slate-800"
          >
            Log in
          </Link>
          <Link
            href="/start"
            className="btn-brand rounded-full px-4 py-1.5 text-sm font-semibold text-white transition"
          >
            Try Free →
          </Link>
        </div>
      </div>
    </header>
  );
}
