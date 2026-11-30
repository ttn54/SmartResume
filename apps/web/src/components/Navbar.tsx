"use client";

import Link from "next/link";
import { Moon, Sun } from "lucide-react";
import { useEffect, useState } from "react";
import { BrandMark } from "@/components/BrandMark";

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
      className="inline-flex h-8 w-8 items-center justify-center rounded-lg border border-zinc-200 bg-white text-zinc-600 transition hover:bg-zinc-100 hover:text-zinc-950 dark:border-zinc-800 dark:bg-zinc-900 dark:text-zinc-400 dark:hover:bg-zinc-800 dark:hover:text-zinc-100"
    >
      {dark ? <Sun className="h-3.5 w-3.5" /> : <Moon className="h-3.5 w-3.5" />}
    </button>
  );
}

export function PublicNavbar() {
  return (
    <header className="sticky top-0 z-40 border-b border-zinc-200/80 bg-white/90 backdrop-blur-md dark:border-zinc-800/80 dark:bg-zinc-950/90">
      <div className="mx-auto flex h-14 max-w-6xl items-center justify-between px-4 sm:px-6">
        <div className="flex items-center gap-8">
          <Link href="/" className="flex items-center gap-2.5 text-[15px] font-semibold tracking-tight text-zinc-950 dark:text-white">
            <BrandMark size={24} />
            <span>SmartResume</span>
          </Link>

          <nav className="hidden items-center gap-6 text-[13px] font-medium text-zinc-600 dark:text-zinc-400 md:flex">
            <Link href="/start" className="transition hover:text-zinc-950 dark:hover:text-white">
              Live Demo
            </Link>
            <Link href="/tools" className="transition hover:text-zinc-950 dark:hover:text-white">
              ATS Tools
            </Link>
            <Link href="/pricing" className="transition hover:text-zinc-950 dark:hover:text-white">
              Pricing
            </Link>
            <Link href="/app" className="transition hover:text-zinc-950 dark:hover:text-white">
              Workspace
            </Link>
          </nav>
        </div>

        <div className="flex items-center gap-2">
          <ThemeToggle />
          <Link
            href="/login"
            className="rounded-lg px-3 py-1.5 text-[13px] font-medium text-zinc-600 transition hover:bg-zinc-100 hover:text-zinc-950 dark:text-zinc-300 dark:hover:bg-zinc-800 dark:hover:text-white"
          >
            Sign in
          </Link>
          <Link
            href="/start"
            className="btn-brand rounded-lg px-3.5 py-1.5 text-[13px] font-medium"
          >
            Get started
          </Link>
        </div>
      </div>
    </header>
  );
}
