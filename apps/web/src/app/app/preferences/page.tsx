"use client";

import { useEffect, useState } from "react";
import { Loader2 } from "lucide-react";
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
}

const ALL_WORK_MODES = [
  { id: "remote", label: "Remote" },
  { id: "hybrid", label: "Hybrid" },
  { id: "onsite", label: "On-site" },
];

export default function PreferencesPage() {
  const [rolesText, setRolesText] = useState("");
  const [excludedText, setExcludedText] = useState("");
  const [blocklistText, setBlocklistText] = useState("");
  const [minSalary, setMinSalary] = useState("");
  const [workModes, setWorkModes] = useState<string[]>(["remote", "hybrid", "onsite"]);
  const [usAuth, setUsAuth] = useState("ANY");
  const [caAuth, setCaAuth] = useState("ANY");
  const [saving, setSaving] = useState(false);
  const [savedMsg, setSavedMsg] = useState("");
  const [errorMsg, setErrorMsg] = useState("");

  useEffect(() => {
    apiFetch<Prefs>("/api/v1/preferences")
      .then((p) => {
        if (p.target_roles?.length) setRolesText(p.target_roles.join(", "));
        if (p.excluded_title_keywords?.length) setExcludedText(p.excluded_title_keywords.join(", "));
        if (p.company_blocklist?.length) setBlocklistText(p.company_blocklist.join(", "));
        setMinSalary(p.min_salary ? String(p.min_salary) : "");
        if (p.work_modes?.length) setWorkModes(p.work_modes);

        const rawUs = p.work_auth_matrix?.US;
        const rawCa = p.work_auth_matrix?.CA;
        setUsAuth(rawUs || (p.allowed_countries?.length && !p.allowed_countries.includes("US") ? "NONE" : "ANY"));
        setCaAuth(rawCa || (p.allowed_countries?.length && !p.allowed_countries.includes("CA") ? "NONE" : "ANY"));
      })
      .catch((err) => {
        setErrorMsg(err instanceof Error ? err.message : "Could not load saved preferences.");
      });
  }, []);

  const toggleWorkMode = (wm: string) => {
    setWorkModes((prev) => (prev.includes(wm) ? prev.filter((x) => x !== wm) : [...prev, wm]));
  };

  const save = async (e: React.FormEvent) => {
    e.preventDefault();
    setSaving(true);
    setSavedMsg("");
    setErrorMsg("");

    const splitCsv = (s: string) =>
      s
        .split(",")
        .map((x) => x.trim())
        .filter(Boolean);

    const allowedCountries: string[] = [];
    const authMatrix: Record<string, string> = {};

    if (usAuth === "NONE") {
      authMatrix.US = "NONE";
    } else if (usAuth !== "ANY") {
      allowedCountries.push("US");
      authMatrix.US = usAuth;
    }

    if (caAuth === "NONE") {
      authMatrix.CA = "NONE";
    } else if (caAuth !== "ANY") {
      allowedCountries.push("CA");
      authMatrix.CA = caAuth;
    }

    // If one country is explicitly excluded and the other is open (ANY), include the open one cleanly
    if (usAuth === "NONE" && caAuth === "ANY") {
      allowedCountries.push("CA");
    } else if (caAuth === "NONE" && usAuth === "ANY") {
      allowedCountries.push("US");
    }

    try {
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
          automation_mode: "MANUAL",
          auto_apply_min_score: 80,
          daily_apply_cap: 20,
        }),
      });

      const countrySummary =
        allowedCountries.length > 0 ? allowedCountries.join(" + ") : "All countries (no country filter)";
      setSavedMsg(`Saved! Active target countries: ${countrySummary}. Job Search re-scores immediately.`);
    } catch (err) {
      setErrorMsg(err instanceof Error ? err.message : "Failed to save preferences");
    } finally {
      setSaving(false);
    }
  };

  return (
    <div className="mx-auto max-w-4xl space-y-6">
      <div>
        <h1 className="text-2xl font-bold">Job Search Filters &amp; Work Authorization</h1>
        <p className="text-sm text-zinc-500">
          Every rule below is enforced deterministically before scoring jobs in Job Search. Leave countries as Open if
          you do not want a country filter.
        </p>
      </div>

      {savedMsg && (
        <div className="rounded-xl bg-emerald-50 px-4 py-2.5 text-sm font-medium text-emerald-800 dark:bg-emerald-950/40 dark:text-emerald-300">
          {savedMsg}
        </div>
      )}
      {errorMsg && (
        <div className="rounded-xl bg-rose-50 px-4 py-2.5 text-sm font-medium text-rose-700 dark:bg-rose-950/50 dark:text-rose-300">
          {errorMsg}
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
            placeholder="e.g. Software Engineer Intern, Backend Engineer, Product Analyst"
            className="mt-1 w-full rounded-xl border border-zinc-300 bg-transparent px-3 py-2 text-sm dark:border-zinc-700"
          />
        </div>

        <div className="grid gap-4 md:grid-cols-2">
          <div>
            <label className="text-xs font-semibold uppercase text-zinc-500">Excluded Title Keywords</label>
            <input
              value={excludedText}
              onChange={(e) => setExcludedText(e.target.value)}
              placeholder="e.g. Director, Staff, Principal"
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
              <option value="ANY">Open - No restriction</option>
              <option value="US_CITIZEN">US Citizen</option>
              <option value="GREEN_CARD">Green Card</option>
              <option value="TN">TN Visa</option>
              <option value="OPT">F-1 OPT</option>
              <option value="REQUIRES_SPONSORSHIP">Requires Visa Sponsorship</option>
              <option value="NONE">Not applying in US (filter out)</option>
            </select>
          </div>

          <div>
            <label className="text-xs font-semibold uppercase text-zinc-500">Canada Work Authorization</label>
            <select
              value={caAuth}
              onChange={(e) => setCaAuth(e.target.value)}
              className="mt-1 w-full rounded-xl border border-zinc-300 bg-white px-3 py-2 text-sm dark:border-zinc-700 dark:bg-[#111114]"
            >
              <option value="ANY">Open - No restriction</option>
              <option value="CA_CITIZEN">Canadian Citizen</option>
              <option value="PR">Permanent Resident</option>
              <option value="PGWP">PGWP / Open Work Permit</option>
              <option value="STUDY_PERMIT">Study Permit (Co-op)</option>
              <option value="LMIA_NEEDED">LMIA Needed</option>
              <option value="NONE">Not applying in Canada (filter out)</option>
            </select>
          </div>
        </div>

        <button
          type="submit"
          disabled={saving}
          className="btn-brand inline-flex items-center gap-1.5 rounded-lg px-6 py-2.5 text-sm font-semibold text-white disabled:opacity-50"
        >
          {saving && <Loader2 className="h-4 w-4 animate-spin" />}
          {saving ? "Saving..." : "Save Filters"}
        </button>
      </form>
    </div>
  );
}
