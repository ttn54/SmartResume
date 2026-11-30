"use client";

import { useEffect, useState } from "react";
import { apiFetch } from "@/lib/api";

interface Prefs {
  target_roles: string[];
  excluded_title_keywords: string[];
  company_blocklist: string[];
  min_salary: number | null;
  salary_currency: string;
  include_unlisted_salary: boolean;
  work_modes: string[];
  allowed_countries: string[];
  work_auth_matrix: Record<string, string>;
  max_job_age_days: number;
  automation_mode: "MANUAL" | "REVIEW" | "HYBRID" | "AUTO";
  auto_apply_min_score: number;
  daily_apply_cap: number;
}

const ALL_WORK_MODES = [
  { id: "remote", label: "Remote" },
  { id: "hybrid", label: "Hybrid" },
  { id: "onsite", label: "On-site" },
];

export default function PreferencesPage() {
  const [rolesText, setRolesText] = useState("Software Engineer Intern, Backend Software Engineer");
  const [excludedText, setExcludedText] = useState("Director, Staff, Principal");
  const [blocklistText, setBlocklistText] = useState("");
  const [minSalary, setMinSalary] = useState("");
  const [workModes, setWorkModes] = useState<string[]>(["remote", "hybrid", "onsite"]);
  const [usAuth, setUsAuth] = useState("NONE");
  const [caAuth, setCaAuth] = useState("CA_CITIZEN");
  const [mode, setMode] = useState<Prefs["automation_mode"]>("REVIEW");
  const [savedMsg, setSavedMsg] = useState("");

  useEffect(() => {
    apiFetch<Prefs>("/api/v1/preferences")
      .then((p) => {
        if (p.target_roles.length) setRolesText(p.target_roles.join(", "));
        if (p.excluded_title_keywords.length) setExcludedText(p.excluded_title_keywords.join(", "));
        if (p.company_blocklist.length) setBlocklistText(p.company_blocklist.join(", "));
        setMinSalary(p.min_salary ? String(p.min_salary) : "");
        if (p.work_modes?.length) setWorkModes(p.work_modes);

        const hasUS = p.allowed_countries?.includes("US") || Boolean(p.work_auth_matrix?.US && p.work_auth_matrix.US !== "NONE");
        const hasCA = p.allowed_countries?.includes("CA") || Boolean(p.work_auth_matrix?.CA && p.work_auth_matrix.CA !== "NONE");
        setUsAuth(hasUS ? p.work_auth_matrix?.US || "REQUIRES_SPONSORSHIP" : "NONE");
        setCaAuth(hasCA ? p.work_auth_matrix?.CA || "CA_CITIZEN" : "NONE");
        setMode(p.automation_mode);
      })
      .catch(() => undefined);
  }, []);

  const toggleWorkMode = (wm: string) => {
    setWorkModes((prev) => (prev.includes(wm) ? prev.filter((x) => x !== wm) : [...prev, wm]));
  };

  const save = async (e: React.FormEvent) => {
    e.preventDefault();
    const splitCsv = (s: string) =>
      s
        .split(",")
        .map((x) => x.trim())
        .filter(Boolean);

    const allowedCountries: string[] = [];
    const authMatrix: Record<string, string> = {};
    if (usAuth !== "NONE") {
      allowedCountries.push("US");
      authMatrix.US = usAuth;
    } else {
      authMatrix.US = "NONE";
    }
    if (caAuth !== "NONE") {
      allowedCountries.push("CA");
      authMatrix.CA = caAuth;
    } else {
      authMatrix.CA = "NONE";
    }

    await apiFetch("/api/v1/preferences", {
      method: "PUT",
      body: JSON.stringify({
        target_roles: splitCsv(rolesText),
        excluded_title_keywords: splitCsv(excludedText),
        company_blocklist: splitCsv(blocklistText),
        min_salary: minSalary.trim() ? Number(minSalary) : null,
        salary_currency: "USD",
        include_unlisted_salary: true,
        work_modes: workModes,
        allowed_countries: allowedCountries,
        work_auth_matrix: authMatrix,
        max_job_age_days: 30,
        automation_mode: mode,
        auto_apply_min_score: 80,
        daily_apply_cap: 20,
      }),
    });

    const countrySummary =
      allowedCountries.length > 0 ? allowedCountries.join(" + ") : "All countries (no country filter)";
    setSavedMsg(`Saved! Active target countries: ${countrySummary}. Job Search re-scores immediately.`);
  };

  return (
    <div className="mx-auto max-w-4xl space-y-6">
      <div>
        <h1 className="text-2xl font-bold">Deterministic Hard-Filters &amp; Work Authorization Matrix</h1>
        <p className="text-sm text-zinc-500">
          Set either country to <strong>None</strong> if you aren&apos;t applying there — every rule is enforced before scoring.
        </p>
      </div>

      {savedMsg && (
        <div className="rounded-xl bg-emerald-50 px-4 py-2.5 text-sm font-medium text-emerald-800 dark:bg-emerald-950/40 dark:text-emerald-300">
          {savedMsg}
        </div>
      )}

      <form
        onSubmit={save}
        className="space-y-5 rounded-xl border border-zinc-200 bg-white p-6 dark:border-zinc-800 dark:bg-[#111114]"
      >
        <div>
          <label className="text-xs font-semibold uppercase text-zinc-500">Target Roles (comma-separated)</label>
          <input
            value={rolesText}
            onChange={(e) => setRolesText(e.target.value)}
            className="mt-1 w-full rounded-xl border border-zinc-300 bg-transparent px-3 py-2 text-sm dark:border-zinc-700"
          />
        </div>

        <div className="grid gap-4 md:grid-cols-2">
          <div>
            <label className="text-xs font-semibold uppercase text-zinc-500">Excluded Title Keywords</label>
            <input
              value={excludedText}
              onChange={(e) => setExcludedText(e.target.value)}
              className="mt-1 w-full rounded-xl border border-zinc-300 bg-transparent px-3 py-2 text-sm dark:border-zinc-700"
            />
          </div>
          <div>
            <label className="text-xs font-semibold uppercase text-zinc-500">Company Blocklist</label>
            <input
              value={blocklistText}
              onChange={(e) => setBlocklistText(e.target.value)}
              placeholder="e.g. DefenseCorp Systems"
              className="mt-1 w-full rounded-xl border border-zinc-300 bg-transparent px-3 py-2 text-sm dark:border-zinc-700"
            />
          </div>
        </div>

        {/* Work Modes */}
        <div>
          <label className="text-xs font-semibold uppercase text-zinc-500">Allowed Work Modes</label>
          <div className="mt-2 flex flex-wrap gap-2">
            {ALL_WORK_MODES.map((wm) => {
              const active = workModes.includes(wm.id);
              return (
                <button
                  key={wm.id}
                  type="button"
                  onClick={() => toggleWorkMode(wm.id)}
                  className={`rounded-full border px-4 py-1.5 text-xs font-semibold transition ${
                    active
                      ? "border-zinc-950 bg-zinc-950 text-white dark:border-white dark:bg-white dark:text-zinc-950"
                      : "border-zinc-300 text-zinc-600 hover:bg-zinc-50 dark:border-zinc-700 dark:text-zinc-300 dark:hover:bg-zinc-800"
                  }`}
                >
                  {active ? "✓ " : ""}
                  {wm.label}
                </button>
              );
            })}
          </div>
        </div>

        <div className="grid gap-4 md:grid-cols-3">
          <div>
            <label className="text-xs font-semibold uppercase text-zinc-500">Min Annual Salary (Optional)</label>
            <input
              type="number"
              value={minSalary}
              onChange={(e) => setMinSalary(e.target.value)}
              placeholder="Blank = any (good for co-op)"
              className="mt-1 w-full rounded-xl border border-zinc-300 bg-transparent px-3 py-2 text-sm dark:border-zinc-700"
            />
          </div>

          <div>
            <label className="text-xs font-semibold uppercase text-zinc-500">US Work Authorization</label>
            <select
              value={usAuth}
              onChange={(e) => setUsAuth(e.target.value)}
              className="mt-1 w-full rounded-xl border border-zinc-300 bg-white px-3 py-2 text-sm dark:border-zinc-700 dark:bg-[#111114]"
            >
              <option value="NONE">None — Not applying in US</option>
              <option value="US_CITIZEN">US Citizen</option>
              <option value="GREEN_CARD">Green Card</option>
              <option value="TN">TN Visa</option>
              <option value="OPT">F-1 OPT</option>
              <option value="REQUIRES_SPONSORSHIP">Requires Visa Sponsorship</option>
            </select>
          </div>

          <div>
            <label className="text-xs font-semibold uppercase text-zinc-500">Canada Work Authorization</label>
            <select
              value={caAuth}
              onChange={(e) => setCaAuth(e.target.value)}
              className="mt-1 w-full rounded-xl border border-zinc-300 bg-white px-3 py-2 text-sm dark:border-zinc-700 dark:bg-[#111114]"
            >
              <option value="NONE">None — Not applying in Canada</option>
              <option value="CA_CITIZEN">Canadian Citizen</option>
              <option value="PR">Permanent Resident</option>
              <option value="PGWP">PGWP / Open Work Permit</option>
              <option value="STUDY_PERMIT">Study Permit (Co-op)</option>
              <option value="LMIA_NEEDED">LMIA Needed</option>
            </select>
          </div>
        </div>

        <div>
          <label className="text-xs font-semibold uppercase text-zinc-500">Automation Mode</label>
          <select
            value={mode}
            onChange={(e) => setMode(e.target.value as Prefs["automation_mode"])}
            className="mt-1 w-full rounded-xl border border-zinc-300 bg-white px-3 py-2 text-sm dark:border-zinc-700 dark:bg-[#111114]"
          >
            <option value="MANUAL">Manual — Tailor &amp; download resumes yourself</option>
            <option value="REVIEW">Review Mode (Recommended) — Inspect diffs &amp; approve 1-by-1</option>
            <option value="HYBRID">Hybrid — Auto-apply &ge; 80 score, review borderline</option>
            <option value="AUTO">Full Auto — Continuous capped daily submissions</option>
          </select>
        </div>

        <button type="submit" className="btn-brand rounded-lg px-6 py-2.5 text-sm font-semibold text-white">
          Save Hard-Filters
        </button>
      </form>
    </div>
  );
}
