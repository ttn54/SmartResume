"use client";

import Link from "next/link";
import { useEffect, useMemo, useState } from "react";
import {
  ArrowLeft,
  Bookmark,
  CheckCircle2,
  ChevronRight,
  ExternalLink,
  FileText,
  Loader2,
  MapPin,
  RefreshCw,
  Search,
  Sparkles,
  Star,
  X,
  XCircle,
} from "lucide-react";
import { KitSummary, ResumePreviewPane, TemplateId } from "@/components/ResumePreviewPane";
import { apiFetch } from "@/lib/api";

interface MatchedJob {
  match_id: string;
  job_id: string;
  company: string;
  role: string;
  location: string;
  work_mode: string;
  ats_provider: string;
  apply_url: string;
  salary_min: number | null;
  salary_max: number | null;
  salary_currency: string;
  description: string;
  required_skills: string[];
  posted_at: string | null;
  status: string;
  overall_score: number;
  hard_filter_passed: boolean;
  is_bookmarked?: boolean;
  evidence: {
    passed_checks: string[];
    failed_reasons: string[];
    matched_skills: string[];
    missing_skills: string[];
  };
}

const AVATAR_PALETTE = [
  "bg-indigo-600",
  "bg-emerald-600",
  "bg-sky-600",
  "bg-violet-600",
  "bg-amber-600",
  "bg-rose-600",
  "bg-teal-600",
  "bg-slate-800",
];

function companyColor(name: string): string {
  let hash = 0;
  for (let i = 0; i < name.length; i += 1) {
    hash = (hash * 31 + name.charCodeAt(i)) % AVATAR_PALETTE.length;
  }
  return AVATAR_PALETTE[Math.abs(hash) % AVATAR_PALETTE.length];
}

function relativeTime(iso: string | null): string {
  if (!iso) return "Recently";
  const diffDays = Math.max(0, Math.floor((Date.now() - new Date(iso).getTime()) / 86400000));
  if (diffDays === 0) return "Today";
  if (diffDays === 1) return "1 day ago";
  if (diffDays < 7) return `${diffDays} days ago`;
  const weeks = Math.floor(diffDays / 7);
  if (weeks < 5) return weeks === 1 ? "1 week ago" : `${weeks} weeks ago`;
  const months = Math.floor(diffDays / 30);
  return months === 1 ? "1 month ago" : `${months} months ago`;
}

const JOBS_STATE_KEY = "sr_jobs_search_state_v1";

interface PersistedJobsState {
  query: string;
  location: string;
  workMode: string;
  skill: string;
  company: string;
  seniority: string;
  sort: "relevant" | "newest" | "salary";
  hideFailed: boolean;
  bookmarkedOnly: boolean;
  tailorMode: "grounded" | "stretch";
  liveOffset?: number;
  resultLimit?: number;
  jobs: MatchedJob[];
  selectedMatchId?: string | null;
}

export default function JobsPage() {
  const [jobs, setJobs] = useState<MatchedJob[]>([]);
  const [query, setQuery] = useState("");
  const [location, setLocation] = useState("");
  const [workMode, setWorkMode] = useState("");
  const [skill, setSkill] = useState("");
  const [company, setCompany] = useState("");
  const [seniority, setSeniority] = useState("");
  const [sort, setSort] = useState<"relevant" | "newest" | "salary">("relevant");
  const [hideFailed, setHideFailed] = useState(false);
  const [bookmarkedOnly, setBookmarkedOnly] = useState(false);
  const [hydrated, setHydrated] = useState(false);
  const [savedSearches, setSavedSearches] = useState<
    Array<{ id: string; name: string; query: string; location: string; industry: string }>
  >([]);

  const INDUSTRY_PRESETS = [
    { label: "Software & Data", q: "Software Engineer" },
    { label: "Retail & Operations", q: "Retail Operations Specialist" },
    { label: "Customer & Sales", q: "Account Executive" },
    { label: "Finance & Accounting", q: "Financial Analyst" },
    { label: "Healthcare", q: "Registered Nurse" },
    { label: "Co-op & Internships", q: "Intern" },
  ];

  const [searching, setSearching] = useState(false);
  const [loadingMore, setLoadingMore] = useState(false);
  const [liveOffset, setLiveOffset] = useState(20);
  const [resultLimit, setResultLimit] = useState(60);
  const [noMoreLive, setNoMoreLive] = useState(false);
  const [syncingBoards, setSyncingBoards] = useState(false);
  const [tailoringId, setTailoringId] = useState<string | null>(null);
  const [markingAppliedId, setMarkingAppliedId] = useState<string | null>(null);
  const [selectedJob, setSelectedJob] = useState<MatchedJob | null>(null);
  const [drawerTab, setDrawerTab] = useState<"details" | "resume">("details");
  const [tailorMode, setTailorMode] = useState<"grounded" | "stretch">("grounded");
  const [kitsByJobId, setKitsByJobId] = useState<Record<string, KitSummary>>({});
  const [toast, setToast] = useState("");

  const buildParams = (overrides?: Partial<PersistedJobsState>) => {
    const q = (overrides?.query ?? query).trim();
    const loc = (overrides?.location ?? location).trim();
    const wm = overrides?.workMode ?? workMode;
    const sk = overrides?.skill ?? skill;
    const comp = overrides?.company ?? company;
    const sen = overrides?.seniority ?? seniority;
    const srt = overrides?.sort ?? sort;
    const hf = overrides?.hideFailed ?? hideFailed;
    const bm = overrides?.bookmarkedOnly ?? bookmarkedOnly;
    const lim = overrides?.resultLimit ?? resultLimit;
    const params = new URLSearchParams();
    if (q) params.set("q", q);
    if (loc) params.set("location", loc);
    if (wm) params.set("work_mode", wm);
    if (sk) params.set("skill", sk);
    if (comp) params.set("company", comp);
    if (sen) params.set("seniority", sen);
    params.set("sort", srt);
    params.set("hide_failed", String(hf));
    params.set("limit", String(lim));
    if (bm) params.set("bookmarked_only", "true");
    return params.toString();
  };

  const loadJobs = async (overrides?: Partial<PersistedJobsState>): Promise<MatchedJob[]> => {
    const data = await apiFetch<MatchedJob[]>(`/api/v1/jobs?${buildParams(overrides)}`);
    setJobs(data);
    return data;
  };

  const loadSavedSearches = async () => {
    const rows = await apiFetch<Array<{ id: string; name: string; query: string; location: string; industry: string }>>(
      "/api/v1/jobs/saved-searches"
    ).catch(() => []);
    setSavedSearches(rows);
  };

  const toggleBookmark = async (e: React.MouseEvent, matchId: string) => {
    e.stopPropagation();
    const res = await apiFetch<{ is_bookmarked: boolean }>(`/api/v1/jobs/${matchId}/bookmark`, { method: "POST" });
    setJobs((prev) => prev.map((j) => (j.match_id === matchId ? { ...j, is_bookmarked: res.is_bookmarked } : j)));
  };

  const saveCurrentSearch = async () => {
    if (!query.trim()) return;
    await apiFetch("/api/v1/jobs/saved-searches", {
      method: "POST",
      body: JSON.stringify({
        name: `${query.trim()}${location.trim() ? ` · ${location.trim()}` : ""}`,
        query: query.trim(),
        location: location.trim(),
        remote_only: workMode === "REMOTE",
      }),
    });
    setToast(`Saved search "${query.trim()}"!`);
    await loadSavedSearches();
  };

  const deleteSavedSearch = async (id: string) => {
    await apiFetch(`/api/v1/jobs/saved-searches/${id}`, { method: "DELETE" });
    setSavedSearches((prev) => prev.filter((s) => s.id !== id));
  };

  // Restore previous search query, filters & results across tab switches immediately (zero lost search!)
  useEffect(() => {
    if (typeof window !== "undefined") {
      try {
        const raw = window.sessionStorage.getItem(JOBS_STATE_KEY);
        if (raw) {
          const saved = JSON.parse(raw) as Partial<PersistedJobsState>;
          if (typeof saved.query === "string") setQuery(saved.query);
          if (typeof saved.location === "string") setLocation(saved.location);
          if (typeof saved.workMode === "string") setWorkMode(saved.workMode);
          if (typeof saved.skill === "string") setSkill(saved.skill);
          if (typeof saved.company === "string") setCompany(saved.company);
          if (typeof saved.seniority === "string") setSeniority(saved.seniority);
          if (saved.sort === "relevant" || saved.sort === "newest" || saved.sort === "salary") {
            setSort(saved.sort);
          }
          if (typeof saved.hideFailed === "boolean") setHideFailed(saved.hideFailed);
          if (typeof saved.bookmarkedOnly === "boolean") setBookmarkedOnly(saved.bookmarkedOnly);
          if (saved.tailorMode === "grounded" || saved.tailorMode === "stretch") {
            setTailorMode(saved.tailorMode);
          }
          if (typeof saved.liveOffset === "number" && saved.liveOffset >= 0) setLiveOffset(saved.liveOffset);
          if (typeof saved.resultLimit === "number" && saved.resultLimit >= 20) setResultLimit(saved.resultLimit);
          if (Array.isArray(saved.jobs) && saved.jobs.length > 0) {
            setJobs(saved.jobs);
            // On desktop (xl+), also restore the open right-side job pane; keep mobile list clean
            if (saved.selectedMatchId && window.matchMedia("(min-width: 1280px)").matches) {
              const found = saved.jobs.find((j) => j.match_id === saved.selectedMatchId);
              if (found) setSelectedJob(found);
            }
          }
        }
      } catch {
        // Ignore corrupted storage
      }
    }
    setHydrated(true);

    apiFetch<KitSummary[]>("/api/v1/kits")
      .then((kitList) => {
        const byMatch: Record<string, KitSummary> = {};
        for (const k of kitList) {
          if (k.match_id && !byMatch[k.match_id]) {
            byMatch[k.match_id] = k;
          }
        }
        setKitsByJobId((prev) => ({ ...byMatch, ...prev }));
      })
      .catch(() => undefined);
    loadSavedSearches().catch(() => undefined);
  }, []);

  // Persist current search inputs, filters & results so switching tabs never loses them
  useEffect(() => {
    if (!hydrated || typeof window === "undefined") return;
    try {
      const state: PersistedJobsState = {
        query,
        location,
        workMode,
        skill,
        company,
        seniority,
        sort,
        hideFailed,
        bookmarkedOnly,
        tailorMode,
        liveOffset,
        resultLimit,
        jobs: jobs.slice(0, 120),
        selectedMatchId: selectedJob?.match_id || null,
      };
      window.sessionStorage.setItem(JOBS_STATE_KEY, JSON.stringify(state));
    } catch {
      // Ignore storage quota errors
    }
  }, [hydrated, query, location, workMode, skill, company, seniority, sort, hideFailed, bookmarkedOnly, tailorMode, liveOffset, resultLimit, jobs, selectedJob]);

  useEffect(() => {
    if (!hydrated) return;
    loadJobs().catch(() => undefined);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [hydrated, workMode, skill, company, seniority, sort, hideFailed, bookmarkedOnly]);

  // On mobile (< xl), lock background body scroll while the full-screen job/resume sheet is open & allow Esc to close
  useEffect(() => {
    if (!selectedJob || typeof window === "undefined") return;
    const onKeyDown = (e: KeyboardEvent) => {
      if (e.key === "Escape") setSelectedJob(null);
    };
    window.addEventListener("keydown", onKeyDown);
    const mq = window.matchMedia("(max-width: 1279px)");
    const prevOverflow = document.body.style.overflow;
    if (mq.matches) {
      document.body.style.overflow = "hidden";
    }
    return () => {
      window.removeEventListener("keydown", onKeyDown);
      document.body.style.overflow = prevOverflow;
    };
  }, [selectedJob]);

  const handleSearch = async (e?: React.FormEvent) => {
    if (e) e.preventDefault();
    setSearching(true);
    setNoMoreLive(false);
    setResultLimit(60);
    setToast("");
    try {
      if (query.trim().length >= 2) {
        const live = await apiFetch<{ fetched_live: number; next_offset?: number }>("/api/v1/jobs/live-search", {
          method: "POST",
          body: JSON.stringify({
            role: query.trim(),
            location: location.trim(),
            results_wanted: 20,
            offset: 0,
            limit: 60,
          }),
        });
        setLiveOffset(live.next_offset ?? 20);
        if (live.fetched_live > 0) {
          setToast(
            `Found ${live.fetched_live} live openings for "${query.trim()}"${location ? ` in ${location}` : ""}. Click "Load More Jobs" below to fetch additional pages.`
          );
        }
      }
      await loadJobs({ resultLimit: 60 });
    } catch (err) {
      setToast(err instanceof Error ? err.message : "Search failed");
    } finally {
      setSearching(false);
    }
  };

  const handleLoadMore = async () => {
    setLoadingMore(true);
    setToast("");
    const prevCount = jobs.length;
    const nextLimit = Math.min(250, Math.max(resultLimit + 40, prevCount + 40));
    try {
      let fetchedLive = 0;
      if (query.trim().length >= 2) {
        const live = await apiFetch<{ fetched_live: number; next_offset?: number }>("/api/v1/jobs/live-search", {
          method: "POST",
          body: JSON.stringify({
            role: query.trim(),
            location: location.trim(),
            results_wanted: 25,
            offset: liveOffset,
            limit: nextLimit,
          }),
        });
        fetchedLive = live.fetched_live || 0;
        setLiveOffset(live.next_offset ?? liveOffset + 25);
      }
      setResultLimit(nextLimit);
      const updated = await loadJobs({ resultLimit: nextLimit });
      const added = Math.max(0, updated.length - prevCount);
      if (added > 0) {
        setToast(`Loaded +${added} more job openings (${updated.length} total).`);
      } else if (fetchedLive === 0) {
        setNoMoreLive(true);
        setToast("No additional live openings found at this offset - try a broader title or location.");
      } else {
        setToast(`Checked ${fetchedLive} more listings (duplicates merged · ${updated.length} unique openings shown).`);
      }
    } catch (err) {
      setToast(err instanceof Error ? err.message : "Could not load more jobs");
    } finally {
      setLoadingMore(false);
    }
  };

  const syncCompanyBoards = async () => {
    setSyncingBoards(true);
    setToast("");
    try {
      const res = await apiFetch<{ total_synced: number }>("/api/v1/jobs/sync-live", {
        method: "POST",
        body: JSON.stringify({ per_board_limit: 8 }),
      });
      setToast(`Refreshed ${res.total_synced} live roles from top tech company ATS boards.`);
      await loadJobs();
    } catch (err) {
      setToast(err instanceof Error ? err.message : "Sync failed");
    } finally {
      setSyncingBoards(false);
    }
  };

  // Primary Action: Tailor Resume right inside Job Search & immediately show live 1-page preview
  const tailorForJob = async (
    e: React.MouseEvent | null,
    job: MatchedJob,
    forceRegenerate = false,
    modeOverride?: "grounded" | "stretch"
  ) => {
    e?.stopPropagation();
    setSelectedJob(job);
    setDrawerTab("resume");

    const effectiveMode = modeOverride ?? tailorMode;
    const existing = kitsByJobId[job.match_id] || kitsByJobId[job.job_id];
    const modeMismatch = Boolean(existing && (existing.payload?.tailor_mode || "grounded") !== effectiveMode);
    if (existing && !forceRegenerate && !modeMismatch) {
      return;
    }

    setTailoringId(job.job_id);
    setToast("");
    try {
      const jdText =
        job.description && job.description.trim().length >= 20
          ? job.description
          : `${job.role} at ${job.company} (${job.location}). Required skills: ${(job.required_skills || []).join(", ")}.`;
      const kit = await apiFetch<KitSummary>("/api/v1/kits/tailor", {
        method: "POST",
        body: JSON.stringify({
          role: job.role,
          company: job.company,
          job_description: jdText,
          template_name: "latex_swe",
          match_id: job.match_id,
          tailor_mode: effectiveMode,
        }),
      });
      setKitsByJobId((prev) => ({ ...prev, [job.job_id]: kit, [job.match_id]: kit }));
    } catch (err) {
      setToast(err instanceof Error ? err.message : "Tailoring failed");
    } finally {
      setTailoringId(null);
    }
  };

  // 1-Click Track as Applied directly on Applications Kanban
  const markJobApplied = async (job: MatchedJob) => {
    setMarkingAppliedId(job.match_id);
    setToast("");
    try {
      await apiFetch(`/api/v1/review-queue/${job.match_id}/mark-applied`, {
        method: "POST",
        body: JSON.stringify({ notes: "" }),
      });
      setJobs((prev) =>
        prev.map((j) => (j.match_id === job.match_id ? { ...j, status: "SUBMITTED" } : j))
      );
      setSelectedJob((prev) => (prev && prev.match_id === job.match_id ? { ...prev, status: "SUBMITTED" } : prev));
      setToast(`Marked ${job.role} at ${job.company} as Applied in your Applications board.`);
    } catch (err) {
      setToast(err instanceof Error ? err.message : "Failed to mark job as applied");
    } finally {
      setMarkingAppliedId(null);
    }
  };

  const uniqueCompanies = useMemo(
    () => Array.from(new Set(jobs.map((j) => j.company))).sort().slice(0, 30),
    [jobs]
  );
  const uniqueSkills = useMemo(
    () => Array.from(new Set(jobs.flatMap((j) => j.required_skills || []))).sort().slice(0, 30),
    [jobs]
  );

  const hasFilters = Boolean(query.trim() || location.trim() || workMode || skill || company || seniority || hideFailed || bookmarkedOnly);
  const activeKit = selectedJob ? kitsByJobId[selectedJob.match_id] || kitsByJobId[selectedJob.job_id] : null;

  return (
    <div className={`mx-auto space-y-6 transition-all ${selectedJob ? "max-w-7xl" : "max-w-5xl"}`}>
      {/* Clean Header */}
      <div className="flex flex-wrap items-start justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold tracking-tight">Search Jobs</h1>
          <p className="mt-1 text-sm text-zinc-500">
            Click <strong>Tailor Resume</strong> on any role to generate &amp; preview a 1-page tailored resume right here.
          </p>
        </div>
        <button
          onClick={syncCompanyBoards}
          disabled={syncingBoards}
          className="inline-flex items-center gap-1.5 rounded-full border border-zinc-200 bg-white px-3.5 py-1.5 text-xs font-medium text-zinc-600 transition hover:bg-zinc-50 dark:border-zinc-800 dark:bg-[#111114] dark:text-zinc-300 dark:hover:bg-zinc-800"
        >
          <RefreshCw className={`h-3.5 w-3.5 ${syncingBoards ? "animate-spin" : ""}`} />
          {syncingBoards ? "Refreshing..." : "Refresh Top Tech Boards"}
        </button>
      </div>

      {/* Unified Split Pill Search Bar */}
      <form
        onSubmit={handleSearch}
        className="flex flex-col gap-2 rounded-xl border border-zinc-200 bg-white p-2 shadow-sm dark:border-zinc-800 dark:bg-[#111114] md:flex-row md:items-center md:rounded-full"
      >
        <div className="flex flex-1 items-center gap-2.5 px-3.5 py-1.5">
          <Search className="h-4 w-4 shrink-0 text-zinc-400" />
          <input
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            placeholder="Job title, keyword, or company (e.g. Software engineer intern)"
            className="w-full bg-transparent text-sm outline-none placeholder:text-zinc-400"
          />
        </div>

        <div className="hidden h-6 w-px bg-slate-200 dark:bg-zinc-800 md:block" />

        <div className="flex items-center gap-2 px-3.5 py-1.5 md:w-64">
          <MapPin className="h-4 w-4 shrink-0 text-zinc-400" />
          <input
            value={location}
            onChange={(e) => setLocation(e.target.value)}
            placeholder="City, country, or Remote"
            className="w-full bg-transparent text-sm outline-none placeholder:text-zinc-400"
          />
        </div>

        <button
          type="submit"
          disabled={searching}
          className="inline-flex items-center justify-center gap-1.5 rounded-full bg-emerald-500 px-6 py-2.5 text-sm font-semibold text-white transition hover:bg-emerald-600 disabled:opacity-60"
        >
          {searching ? <Loader2 className="h-4 w-4 animate-spin" /> : null}
          {searching ? "Searching..." : "Search"}
        </button>
      </form>

      {/* Multi-Industry Quick Presets + Saved Searches */}
      <div className="space-y-2">
        <div className="flex flex-wrap items-center gap-1.5">
          <span className="text-[11px] font-semibold uppercase text-zinc-400">Quick Presets:</span>
          {INDUSTRY_PRESETS.map((p) => (
            <button
              key={p.label}
              type="button"
              onClick={() => setQuery(p.q)}
              className="rounded-full border border-zinc-200 bg-white px-3 py-1 text-xs font-medium text-zinc-600 hover:border-indigo-400 hover:text-indigo-600 dark:border-zinc-800 dark:bg-[#111114] dark:text-zinc-300"
            >
              {p.label}
            </button>
          ))}
          {query.trim() && (
            <button
              type="button"
              onClick={saveCurrentSearch}
              className="inline-flex items-center gap-1 rounded-full bg-indigo-50 px-3 py-1 text-xs font-semibold text-indigo-700 hover:bg-indigo-100 dark:bg-indigo-950/60 dark:text-indigo-300"
            >
              <Bookmark className="h-3 w-3" /> Save Search
            </button>
          )}
          <button
            type="button"
            onClick={() => setBookmarkedOnly((v) => !v)}
            className={`inline-flex items-center gap-1 rounded-full px-3 py-1 text-xs font-semibold ${
              bookmarkedOnly
                ? "bg-amber-500 text-white"
                : "border border-zinc-200 bg-white text-zinc-600 dark:border-zinc-800 dark:bg-[#111114] dark:text-zinc-300"
            }`}
          >
            <Star className="h-3 w-3" /> Saved Jobs
          </button>
        </div>

        {savedSearches.length > 0 && (
          <div className="flex flex-wrap items-center gap-1.5">
            <span className="text-[11px] font-semibold uppercase text-zinc-400">Saved Searches:</span>
            {savedSearches.map((s) => (
              <span
                key={s.id}
                className="inline-flex items-center gap-1.5 rounded-full bg-zinc-100 px-3 py-1 text-xs dark:bg-zinc-800"
              >
                <button
                  type="button"
                  onClick={() => {
                    setQuery(s.query);
                    setLocation(s.location);
                  }}
                  className="font-semibold hover:text-indigo-600"
                >
                  {s.name}
                </button>
                <button
                  type="button"
                  onClick={() => deleteSavedSearch(s.id)}
                  className="text-zinc-400 hover:text-rose-600"
                  aria-label="Delete saved search"
                >
                  <X className="h-3 w-3" />
                </button>
              </span>
            ))}
          </div>
        )}
      </div>

      {/* Compact Filter Pill Row */}
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div className="flex flex-wrap items-center gap-2">
          <select
            value={workMode}
            onChange={(e) => setWorkMode(e.target.value)}
            className="rounded-full border border-zinc-200 bg-white px-3.5 py-1.5 text-xs font-medium text-zinc-700 outline-none dark:border-zinc-800 dark:bg-[#111114] dark:text-zinc-200"
          >
            <option value="">Work mode</option>
            <option value="remote">Remote</option>
            <option value="hybrid">Hybrid</option>
            <option value="onsite">On-site</option>
          </select>

          <select
            value={skill}
            onChange={(e) => setSkill(e.target.value)}
            className="rounded-full border border-zinc-200 bg-white px-3.5 py-1.5 text-xs font-medium text-zinc-700 outline-none dark:border-zinc-800 dark:bg-[#111114] dark:text-zinc-200"
          >
            <option value="">Skills</option>
            {uniqueSkills.map((sk) => (
              <option key={sk} value={sk}>
                {sk}
              </option>
            ))}
          </select>

          <select
            value={company}
            onChange={(e) => setCompany(e.target.value)}
            className="rounded-full border border-zinc-200 bg-white px-3.5 py-1.5 text-xs font-medium text-zinc-700 outline-none dark:border-zinc-800 dark:bg-[#111114] dark:text-zinc-200"
          >
            <option value="">Company</option>
            {uniqueCompanies.map((c) => (
              <option key={c} value={c}>
                {c}
              </option>
            ))}
          </select>

          <select
            value={seniority}
            onChange={(e) => setSeniority(e.target.value)}
            className="rounded-full border border-zinc-200 bg-white px-3.5 py-1.5 text-xs font-medium text-zinc-700 outline-none dark:border-zinc-800 dark:bg-[#111114] dark:text-zinc-200"
          >
            <option value="">Seniority</option>
            <option value="intern">Intern / Co-op</option>
            <option value="junior">Junior / Entry</option>
            <option value="mid">Mid-level</option>
            <option value="senior">Senior</option>
            <option value="staff">Staff / Lead</option>
          </select>

          <button
            type="button"
            onClick={() => setHideFailed((v) => !v)}
            className={`rounded-full border px-3.5 py-1.5 text-xs font-medium transition ${
              hideFailed
                ? "border-indigo-500 bg-indigo-50 text-indigo-700 dark:bg-indigo-950/60 dark:text-indigo-300"
                : "border-zinc-200 bg-white text-zinc-600 dark:border-zinc-800 dark:bg-[#111114] dark:text-zinc-300"
            }`}
          >
            {hideFailed ? "✓ Only Passing Filters" : "Hide Blocked"}
          </button>

          {hasFilters && (
            <button
              type="button"
              onClick={() => {
                setQuery("");
                setLocation("");
                setWorkMode("");
                setSkill("");
                setCompany("");
                setSeniority("");
                setHideFailed(false);
                setBookmarkedOnly(false);
                loadJobs({
                  query: "",
                  location: "",
                  workMode: "",
                  skill: "",
                  company: "",
                  seniority: "",
                  hideFailed: false,
                  bookmarkedOnly: false,
                }).catch(() => undefined);
              }}
              className="text-xs font-medium text-zinc-500 hover:text-indigo-600"
            >
              Reset
            </button>
          )}
        </div>

        <select
          value={sort}
          onChange={(e) => setSort(e.target.value as "relevant" | "newest" | "salary")}
          className="rounded-full border border-zinc-200 bg-white px-3.5 py-1.5 text-xs font-medium text-zinc-700 outline-none dark:border-zinc-800 dark:bg-[#111114] dark:text-zinc-200"
        >
          <option value="relevant">Most Relevant</option>
          <option value="newest">Newest First</option>
          <option value="salary">Highest Salary</option>
        </select>
      </div>

      {toast && (
        <div className="rounded-xl border border-emerald-200 bg-emerald-50 px-4 py-2.5 text-xs font-medium text-emerald-800 dark:border-emerald-900 dark:bg-emerald-950/40 dark:text-emerald-300">
          {toast}
        </div>
      )}

      {/* Split View: Left = Live Job List, Right = Sticky Job Details + Live 1-Page Resume Preview */}
      <div className={selectedJob ? "grid items-start gap-5 xl:grid-cols-12" : ""}>
        <div className={`space-y-2.5 ${selectedJob ? "xl:col-span-5" : ""}`}>
          {jobs.map((job) => {
            const initials = job.company.slice(0, 2).toUpperCase();
            const hasTailored = Boolean(kitsByJobId[job.match_id] || kitsByJobId[job.job_id]);
            const isTailoring = tailoringId === job.job_id;
            const isSelected = selectedJob?.match_id === job.match_id;
            return (
              <div
                key={job.match_id}
                onClick={() => {
                  setSelectedJob(job);
                  setDrawerTab(hasTailored ? "resume" : "details");
                }}
                className={`group flex cursor-pointer items-center justify-between gap-3 rounded-xl border px-4 py-3.5 transition ${
                  isSelected
                    ? "border-indigo-600 bg-indigo-50/50 shadow-xs dark:border-indigo-500 dark:bg-indigo-950/30"
                    : "border-zinc-200/80 bg-white hover:border-indigo-300 hover:shadow-sm dark:border-zinc-800 dark:bg-[#111114]/90 dark:hover:border-indigo-700"
                }`}
              >
                <div className="flex min-w-0 items-center gap-3">
                  <div
                    className={`flex h-10 w-10 shrink-0 items-center justify-center rounded-xl text-xs font-bold text-white shadow-xs ${companyColor(
                      job.company
                    )}`}
                  >
                    {initials}
                  </div>
                  <div className="min-w-0">
                    <div className="flex items-center gap-1.5">
                      <span className="truncate text-[14px] font-semibold group-hover:text-indigo-600 dark:group-hover:text-indigo-400">
                        {job.role}
                      </span>
                      <button
                        type="button"
                        onClick={(e) => toggleBookmark(e, job.match_id)}
                        title={job.is_bookmarked ? "Remove bookmark" : "Save job"}
                        className={`rounded p-0.5 transition ${
                          job.is_bookmarked ? "text-amber-500" : "text-slate-300 hover:text-amber-500"
                        }`}
                      >
                        <Star className={`h-3.5 w-3.5 ${job.is_bookmarked ? "fill-amber-400" : ""}`} />
                      </button>
                      <ChevronRight className="h-4 w-4 shrink-0 text-zinc-400 transition group-hover:translate-x-0.5" />
                    </div>
                    <div className="mt-0.5 flex flex-wrap items-center gap-x-2 gap-y-0.5 text-xs text-zinc-500">
                      <span className="font-medium text-zinc-700 dark:text-zinc-300">{job.company}</span>
                      <span>·</span>
                      <span className="truncate">{job.location || job.work_mode}</span>
                      {job.salary_min && !selectedJob && (
                        <>
                          <span>·</span>
                          <span className="font-medium text-emerald-600 dark:text-emerald-400">
                            {job.salary_currency || "$"} {Math.round(job.salary_min / 1000)}k
                            {job.salary_max ? `–${Math.round(job.salary_max / 1000)}k` : "+"}
                          </span>
                        </>
                      )}
                      <span>·</span>
                      <span
                        className={`font-semibold ${
                          job.hard_filter_passed
                            ? "text-emerald-600 dark:text-emerald-400"
                            : "text-rose-500"
                        }`}
                      >
                        {job.hard_filter_passed ? `${job.overall_score}% match` : "Filtered out"}
                      </span>
                    </div>
                  </div>
                </div>

                <div className="flex shrink-0 items-center gap-3">
                  {!selectedJob && (
                    <span className="hidden text-xs text-zinc-400 sm:inline">
                      {relativeTime(job.posted_at)}
                    </span>
                  )}
                  <button
                    onClick={(e) => tailorForJob(e, job)}
                    disabled={isTailoring}
                    className={`inline-flex items-center gap-1.5 rounded-lg px-3 py-1.5 text-xs font-medium transition ${
                      hasTailored
                        ? "border border-emerald-500/30 bg-emerald-500/10 text-emerald-700 hover:bg-emerald-500/20 dark:text-emerald-400"
                        : "bg-zinc-950 text-white hover:bg-zinc-800 dark:bg-white dark:text-zinc-950 dark:hover:bg-zinc-200"
                    }`}
                  >
                    {isTailoring ? (
                      <Loader2 className="h-3.5 w-3.5 animate-spin" />
                    ) : hasTailored ? (
                      <FileText className="h-3.5 w-3.5" />
                    ) : (
                      <Sparkles className="h-3.5 w-3.5" />
                    )}
                    {isTailoring ? "Tailoring..." : hasTailored ? "View" : "Tailor"}
                  </button>
                </div>
              </div>
            );
          })}

          {/* Expand More / Load More Live Openings Footer */}
          {jobs.length > 0 && (
            <div className="flex flex-col items-center justify-between gap-3 rounded-xl border border-zinc-200 bg-white px-4 py-3.5 sm:flex-row dark:border-zinc-800 dark:bg-[#111114]">
              <div className="text-xs text-zinc-500 dark:text-zinc-400">
                Showing <strong className="font-mono-code tabular-nums text-zinc-950 dark:text-white">{jobs.length}</strong>{" "}
                matching {jobs.length === 1 ? "opening" : "openings"}
                {noMoreLive && " · All available listings fetched for this query"}
              </div>
              <button
                type="button"
                onClick={handleLoadMore}
                disabled={loadingMore || searching || jobs.length >= 250}
                className="inline-flex items-center gap-2 rounded-lg border border-zinc-300 bg-white px-4 py-2 text-xs font-medium text-zinc-900 transition hover:bg-zinc-50 disabled:opacity-50 dark:border-zinc-700 dark:bg-zinc-900 dark:text-zinc-100 dark:hover:bg-zinc-800"
              >
                {loadingMore ? (
                  <>
                    <Loader2 className="h-3.5 w-3.5 animate-spin" />
                    Fetching more openings...
                  </>
                ) : (
                  <>
                    {query.trim().length >= 2 ? "Load More Jobs (+25 live)" : "Show More Jobs"}
                  </>
                )}
              </button>
            </div>
          )}

          {jobs.length === 0 && !searching && (
            <div className="rounded-xl border border-dashed border-zinc-300 p-12 text-center text-sm text-zinc-500 dark:border-zinc-700">
              Type a role (e.g. <strong>Software engineer intern</strong>) and location (e.g.{" "}
              <strong>Burnaby, Canada</strong>) above and click <strong>Search</strong> to pull live jobs immediately.
            </div>
          )}
        </div>

        {/* Responsive Job & Resume Pane: full-screen overlay sheet on mobile (< xl), sticky side-by-side right pane on desktop (xl+) */}
        {selectedJob && (
          <div className="fixed inset-0 z-50 flex flex-col bg-white dark:bg-[#09090b] xl:static xl:z-auto xl:col-span-7 xl:block xl:rounded-xl xl:border xl:border-zinc-200 xl:p-5 xl:shadow-lg xl:sticky xl:top-6 xl:dark:border-zinc-800">
            {/* Mobile Sticky Back Bar */}
            <div className="sticky top-0 z-20 flex items-center justify-between gap-2 border-b border-zinc-200 bg-white/95 px-4 py-3 backdrop-blur dark:border-zinc-800 dark:bg-[#09090b]/95 xl:hidden">
              <button
                type="button"
                onClick={() => setSelectedJob(null)}
                className="inline-flex items-center gap-1.5 rounded-full bg-zinc-100 px-3 py-1.5 text-xs font-semibold text-zinc-900 dark:bg-zinc-800 dark:text-zinc-100"
              >
                <ArrowLeft className="h-3.5 w-3.5" />
                Back to Jobs
              </button>
              <span className="truncate text-xs font-semibold text-zinc-500">
                {selectedJob.company}
              </span>
              <button
                type="button"
                onClick={() => setSelectedJob(null)}
                aria-label="Close panel"
                className="rounded-full p-1.5 text-zinc-500 hover:bg-zinc-100 dark:hover:bg-zinc-800"
              >
                <X className="h-5 w-5" />
              </button>
            </div>

            <div className="flex-1 overflow-y-auto p-4 pb-10 xl:overflow-visible xl:p-0">
            {/* Pane Header */}
            <div className="flex items-start justify-between gap-3">
              <div className="min-w-0">
                <div className="text-xs font-semibold uppercase tracking-wide text-indigo-600">
                  {selectedJob.company} · {selectedJob.ats_provider}
                </div>
                <h2 className="mt-1 text-base font-bold sm:text-lg">{selectedJob.role}</h2>
                <div className="mt-0.5 text-xs text-zinc-500">
                  {selectedJob.location} ({selectedJob.work_mode}) · {relativeTime(selectedJob.posted_at)}
                </div>
              </div>
              <button
                onClick={() => setSelectedJob(null)}
                title="Close panel"
                className="hidden rounded-full p-1.5 text-zinc-400 hover:bg-zinc-100 dark:hover:bg-zinc-800 xl:inline-flex"
              >
                <X className="h-5 w-5" />
              </button>
            </div>

            {/* Action Bar & Tabs */}
            <div className="mt-4 flex flex-wrap items-center justify-between gap-2 border-b border-zinc-200 pb-3.5 dark:border-zinc-800">
              <div className="flex items-center gap-1 rounded-full bg-zinc-100 p-1 dark:bg-[#111114]">
                <button
                  type="button"
                  onClick={() => setDrawerTab("details")}
                  className={`rounded-full px-3 py-1 text-xs font-semibold transition ${
                    drawerTab === "details"
                      ? "bg-white text-zinc-950 shadow-xs dark:bg-zinc-800 dark:text-white"
                      : "text-zinc-500 hover:text-zinc-900 dark:hover:text-slate-200"
                  }`}
                >
                  Job &amp; Match ({selectedJob.overall_score}%)
                </button>
                <button
                  type="button"
                  onClick={() => {
                    setDrawerTab("resume");
                    if (activeKit && (activeKit.payload?.tailor_mode || "grounded") !== tailorMode) {
                      void tailorForJob(null, selectedJob, true, tailorMode);
                    }
                  }}
                  className={`inline-flex items-center gap-1.5 rounded-full px-3 py-1 text-xs font-semibold transition ${
                    drawerTab === "resume"
                      ? "bg-zinc-950 text-white dark:bg-white dark:text-zinc-950"
                      : "text-zinc-500 hover:text-zinc-900 dark:hover:text-slate-200"
                  }`}
                >
                  <FileText className="h-3.5 w-3.5" />
                  Tailored Resume {activeKit ? "✓" : ""}
                </button>
              </div>

              <div className="flex flex-wrap items-center gap-1.5">
                <button
                  type="button"
                  disabled={tailoringId === selectedJob.job_id}
                  onClick={() => {
                    const nextMode = tailorMode === "grounded" ? "stretch" : "grounded";
                    setTailorMode(nextMode);
                    if (activeKit && drawerTab === "resume") {
                      void tailorForJob(null, selectedJob, true, nextMode);
                    }
                  }}
                  title="Switch between 100% Grounded and Stretch + Study Guide mode (auto re-tailors when viewing a resume)"
                  className={`rounded-lg px-2.5 py-1.5 text-[11px] font-medium transition disabled:opacity-50 ${
                    tailorMode === "stretch"
                      ? "border border-amber-500/40 bg-amber-500/15 text-amber-700 hover:bg-amber-500/25 dark:text-amber-300"
                      : "border border-zinc-200 bg-zinc-50 text-zinc-600 hover:bg-zinc-100 dark:border-zinc-700 dark:bg-[#111114] dark:text-zinc-300 dark:hover:bg-zinc-800"
                  }`}
                >
                  {tailorMode === "stretch" ? "Mode: Stretch + Study" : "Mode: Grounded"}
                </button>
                <button
                  type="button"
                  onClick={(e) => tailorForJob(e, selectedJob, Boolean(activeKit))}
                  disabled={tailoringId === selectedJob.job_id}
                  className="btn-brand inline-flex items-center gap-1.5 rounded-lg px-3.5 py-1.5 text-xs font-semibold text-white"
                >
                  {tailoringId === selectedJob.job_id ? (
                    <Loader2 className="h-3.5 w-3.5 animate-spin" />
                  ) : (
                    <Sparkles className="h-3.5 w-3.5" />
                  )}
                  {tailoringId === selectedJob.job_id
                    ? "Tailoring..."
                    : activeKit
                    ? "Re-Tailor"
                    : "Tailor Resume"}
                </button>
                {["SUBMITTED", "ASSESSMENT", "INTERVIEW", "OFFER"].includes(selectedJob.status) ? (
                  <Link
                    href="/app/applications"
                    className="inline-flex items-center gap-1 rounded-full border border-emerald-500/30 bg-emerald-500/10 px-3 py-1.5 text-xs font-semibold text-emerald-700 hover:bg-emerald-500/20 dark:text-emerald-400"
                  >
                    <CheckCircle2 className="h-3.5 w-3.5" /> Applied
                  </Link>
                ) : (
                  <button
                    type="button"
                    onClick={() => markJobApplied(selectedJob)}
                    disabled={markingAppliedId === selectedJob.match_id}
                    className="inline-flex items-center gap-1 rounded-full border border-zinc-300 px-3 py-1.5 text-xs font-semibold text-zinc-700 hover:bg-zinc-50 disabled:opacity-50 dark:border-zinc-700 dark:text-zinc-200 dark:hover:bg-zinc-900"
                  >
                    {markingAppliedId === selectedJob.match_id ? (
                      <Loader2 className="h-3 w-3 animate-spin" />
                    ) : (
                      <CheckCircle2 className="h-3.5 w-3.5" />
                    )}
                    {markingAppliedId === selectedJob.match_id ? "Saving..." : "Mark Applied"}
                  </button>
                )}
                <a
                  href={selectedJob.apply_url}
                  target="_blank"
                  rel="noreferrer"
                  className="inline-flex items-center gap-1 rounded-full border border-zinc-300 px-3 py-1.5 text-xs font-semibold hover:bg-zinc-50 dark:border-zinc-700 dark:hover:bg-zinc-900"
                >
                  Listing <ExternalLink className="h-3 w-3" />
                </a>
              </div>
            </div>

            {/* Tab Content */}
            {drawerTab === "resume" ? (
              <div className="mt-4">
                {tailoringId === selectedJob.job_id ? (
                  <div className="flex flex-col items-center justify-center rounded-xl border border-dashed border-indigo-300 bg-indigo-50/40 py-20 text-center dark:border-indigo-900 dark:bg-indigo-950/20">
                    <Loader2 className="h-7 w-7 animate-spin text-indigo-600" />
                    <div className="mt-3 text-sm font-bold">
                      Tailoring your 1-page resume for {selectedJob.role} @ {selectedJob.company}...
                    </div>
                    <p className="mt-1 text-xs text-zinc-500">
                      Matching verified ExperienceGraph projects &amp; skills with zero hallucinations.
                    </p>
                  </div>
                ) : activeKit ? (
                  <div className="space-y-3">
                    <ResumePreviewPane
                      kit={activeKit}
                      compact
                      onTemplateChanged={(kitId, nextTpl: TemplateId) => {
                        setKitsByJobId((prev) => {
                          const updated = { ...prev };
                          for (const key of Object.keys(updated)) {
                            if (updated[key].id === kitId) {
                              updated[key] = { ...updated[key], template_name: nextTpl };
                            }
                          }
                          return updated;
                        });
                      }}
                      onKitUpdated={(updatedKit) => {
                        if (updatedKit.payload?.tailor_mode) {
                          setTailorMode(updatedKit.payload.tailor_mode);
                        }
                        setKitsByJobId((prev) => {
                          const updated = { ...prev };
                          for (const key of Object.keys(updated)) {
                            if (updated[key].id === updatedKit.id) {
                              updated[key] = updatedKit;
                            }
                          }
                          return updated;
                        });
                      }}
                      onDeleted={(kitId) => {
                        setKitsByJobId((prev) => {
                          const updated = { ...prev };
                          for (const key of Object.keys(updated)) {
                            if (updated[key].id === kitId) {
                              delete updated[key];
                            }
                          }
                          return updated;
                        });
                      }}
                    />
                    <div className="flex justify-end">
                      <Link
                        href="/app/resumes"
                        className="text-xs font-semibold text-indigo-600 hover:underline dark:text-indigo-400"
                      >
                        Manage all saved resumes in Resume Studio →
                      </Link>
                    </div>
                  </div>
                ) : (
                  <div className="flex flex-col items-center justify-center rounded-xl border border-dashed border-zinc-300 py-16 text-center dark:border-zinc-700">
                    <Sparkles className="h-7 w-7 text-indigo-600" />
                    <div className="mt-2 text-sm font-bold">No tailored resume yet for this role</div>
                    <p className="mt-1 max-w-sm text-xs text-zinc-500">
                      Click <strong>Tailor Resume</strong> above to build a fact-grounded 1-page resume and preview it
                      instantly here.
                    </p>
                  </div>
                )}
              </div>
            ) : (
              <div className="max-h-[720px] overflow-y-auto pr-1">
                {/* Transparent Match Evidence Panel */}
                <div className="mt-4 rounded-xl border border-zinc-200 bg-zinc-50 p-4 dark:border-zinc-800 dark:bg-[#111114]">
                  <div className="flex items-center justify-between">
                    <span className="text-xs font-bold uppercase tracking-wider text-indigo-600">
                      Match Evidence &amp; Hard-Filters
                    </span>
                    <span
                      className={`rounded-full px-2.5 py-0.5 text-xs font-bold ${
                        selectedJob.hard_filter_passed
                          ? "bg-emerald-100 text-emerald-800"
                          : "bg-rose-100 text-rose-800"
                      }`}
                    >
                      {selectedJob.overall_score}/100
                    </span>
                  </div>

                  <div className="mt-3 space-y-1.5 text-xs">
                    {selectedJob.evidence.passed_checks.map((c) => (
                      <div key={c} className="flex items-center gap-1.5 text-emerald-700 dark:text-emerald-400">
                        <CheckCircle2 className="h-3.5 w-3.5 shrink-0" /> {c}
                      </div>
                    ))}
                    {selectedJob.evidence.failed_reasons.map((r) => (
                      <div key={r} className="flex items-center gap-1.5 text-rose-600">
                        <XCircle className="h-3.5 w-3.5 shrink-0" /> {r}
                      </div>
                    ))}
                  </div>

                  {(selectedJob.evidence.matched_skills.length > 0 ||
                    selectedJob.evidence.missing_skills.length > 0) && (
                    <div className="mt-3 flex flex-wrap gap-1.5 border-t border-zinc-200 pt-3 dark:border-zinc-800">
                      {selectedJob.evidence.matched_skills.map((s) => (
                        <span
                          key={s}
                          className="rounded-full bg-emerald-100 px-2.5 py-0.5 text-[11px] font-medium text-emerald-800 dark:bg-emerald-950 dark:text-emerald-300"
                        >
                          ✓ {s}
                        </span>
                      ))}
                      {selectedJob.evidence.missing_skills.map((s) => (
                        <span
                          key={s}
                          className="rounded-full bg-rose-100 px-2.5 py-0.5 text-[11px] font-medium text-rose-800 dark:bg-rose-950 dark:text-rose-300"
                        >
                          ✗ {s}
                        </span>
                      ))}
                    </div>
                  )}
                </div>

                {/* Full Job Description */}
                <div className="mt-5">
                  <div className="text-xs font-bold uppercase tracking-wider text-zinc-500">
                    Job Description
                  </div>
                  <p className="mt-2 whitespace-pre-wrap text-sm leading-relaxed text-zinc-600 dark:text-zinc-300">
                    {selectedJob.description || "Open listing link above to view full job description."}
                  </p>
                </div>
              </div>
            )}
            </div>
          </div>
        )}
      </div>
    </div>
  );
}
