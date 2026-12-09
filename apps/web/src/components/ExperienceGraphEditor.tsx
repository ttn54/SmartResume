"use client";

import { useEffect, useMemo, useState } from "react";
import { ArrowDown, ArrowUp, Loader2, Plus, RotateCcw, Save, Trash2, X } from "lucide-react";
import { apiFetch } from "@/lib/api";

export interface ExperienceGraphPayload {
  contact?: {
    full_name?: string;
    email?: string;
    phone?: string;
    location?: string;
    github_url?: string;
    linkedin_url?: string;
    portfolio_url?: string;
  };
  summary: string;
  skills: Array<{ name: string; category: string; source: string }>;
  work_experiences: Array<{
    title: string;
    company: string;
    location?: string;
    start_date: string;
    end_date: string;
    bullets: string[];
  }>;
  projects: Array<{
    name: string;
    date: string;
    url?: string;
    tech_stack: string[];
    github_verified_tech: string[];
    bullets: string[];
  }>;
  educations: Array<{
    institution: string;
    degree: string;
    location?: string;
    start_date: string;
    end_date: string;
    gpa?: string;
    coursework?: string[];
  }>;
  certifications?: string[];
}

interface Props {
  initialGraph: ExperienceGraphPayload;
  onSaved: (updated: ExperienceGraphPayload) => void;
  onClose: () => void;
}

const SKILL_CATEGORIES = [
  "Core Skills",
  "Languages",
  "Frameworks & Libraries",
  "Cloud & DevOps",
  "Databases",
  "Operations & Retail",
  "Business & Leadership",
  "Tools",
];

export function ExperienceGraphEditor({ initialGraph, onSaved, onClose }: Props) {
  const buildInitial = () => ({
    contact: initialGraph.contact || {},
    summary: initialGraph.summary || "",
    skills: initialGraph.skills ? initialGraph.skills.map((s) => ({ ...s })) : [],
    work_experiences: initialGraph.work_experiences
      ? initialGraph.work_experiences.map((w) => ({ ...w, bullets: [...(w.bullets || [])] }))
      : [],
    projects: initialGraph.projects
      ? initialGraph.projects.map((p) => ({
          ...p,
          tech_stack: [...(p.tech_stack || [])],
          github_verified_tech: [...(p.github_verified_tech || [])],
          bullets: [...(p.bullets || [])],
        }))
      : [],
    educations: initialGraph.educations
      ? initialGraph.educations.map((e) => ({ ...e, coursework: [...(e.coursework || [])] }))
      : [],
    certifications: [...(initialGraph.certifications || [])],
  });

  const [graph, setGraph] = useState<ExperienceGraphPayload>(buildInitial);
  const initialSnapshot = useMemo(() => JSON.stringify(buildInitial()), [initialGraph]); // eslint-disable-line react-hooks/exhaustive-deps
  const isDirty = useMemo(() => JSON.stringify(graph) !== initialSnapshot, [graph, initialSnapshot]);

  useEffect(() => {
    if (!isDirty || typeof window === "undefined") return;
    const onBeforeUnload = (e: BeforeUnloadEvent) => {
      e.preventDefault();
      e.returnValue = "";
    };
    window.addEventListener("beforeunload", onBeforeUnload);
    return () => window.removeEventListener("beforeunload", onBeforeUnload);
  }, [isDirty]);

  const handleClose = () => {
    if (isDirty && !window.confirm("You have unsaved Master Profile changes. Discard them and close?")) {
      return;
    }
    onClose();
  };

  const revertChanges = () => {
    setGraph(buildInitial());
    setError("");
  };

  const [newSkill, setNewSkill] = useState("");
  const [newSkillCat, setNewSkillCat] = useState("Core Skills");
  const [newCert, setNewCert] = useState("");
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState("");

  const addCert = () => {
    const clean = newCert.trim();
    if (!clean) return;
    if ((graph.certifications || []).some((c) => c.toLowerCase() === clean.toLowerCase())) {
      setNewCert("");
      return;
    }
    setGraph((prev) => ({
      ...prev,
      certifications: [...(prev.certifications || []), clean],
    }));
    setNewCert("");
  };

  const removeCert = (cert: string) => {
    setGraph((prev) => ({
      ...prev,
      certifications: (prev.certifications || []).filter((c) => c !== cert),
    }));
  };

  const addSkill = () => {
    const clean = newSkill.trim();
    if (!clean) return;
    if (graph.skills.some((s) => s.name.toLowerCase() === clean.toLowerCase())) {
      setNewSkill("");
      return;
    }
    setGraph((prev) => ({
      ...prev,
      skills: [...prev.skills, { name: clean, category: newSkillCat, source: "manual" }],
    }));
    setNewSkill("");
  };

  const removeSkill = (name: string) => {
    setGraph((prev) => ({
      ...prev,
      skills: prev.skills.filter((s) => s.name !== name),
    }));
  };

  const moveWork = (idx: number, dir: -1 | 1) => {
    setGraph((prev) => {
      const next = [...prev.work_experiences];
      const target = idx + dir;
      if (target < 0 || target >= next.length) return prev;
      [next[idx], next[target]] = [next[target], next[idx]];
      return { ...prev, work_experiences: next };
    });
  };

  const saveAll = async () => {
    setSaving(true);
    setError("");
    try {
      const cleaned: ExperienceGraphPayload = {
        ...graph,
        work_experiences: graph.work_experiences.map((w) => ({
          ...w,
          bullets: w.bullets.map((b) => b.trim()).filter(Boolean),
        })),
        projects: graph.projects.map((p) => ({
          ...p,
          bullets: p.bullets.map((b) => b.trim()).filter(Boolean),
          tech_stack: p.tech_stack.map((t) => t.trim()).filter(Boolean),
        })),
        certifications: (graph.certifications || []).map((c) => c.trim()).filter(Boolean),
      };
      const saved = await apiFetch<ExperienceGraphPayload>("/api/v1/experience-graph", {
        method: "PUT",
        body: JSON.stringify(cleaned),
      });
      onSaved(saved);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to save Master Profile");
    } finally {
      setSaving(false);
    }
  };

  return (
    <div className="mt-4 space-y-5 border-t border-zinc-200 pt-4 dark:border-zinc-800">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div>
          <h3 className="text-sm font-bold">Edit Master ExperienceGraph</h3>
          <p className="text-xs text-zinc-500">
            Fix any parsed detail, add skills, or reorder roles. All future tailored resumes pull strictly from this verified graph.
          </p>
        </div>
        <div className="flex flex-wrap items-center gap-2">
          {isDirty && (
            <>
              <span className="rounded-full bg-amber-100 px-2.5 py-0.5 text-[11px] font-semibold text-amber-800 dark:bg-amber-950/70 dark:text-amber-300">
                Unsaved changes
              </span>
              <button
                type="button"
                onClick={revertChanges}
                className="inline-flex items-center gap-1 rounded-full border border-zinc-200 px-3 py-1.5 text-xs font-semibold text-zinc-600 hover:bg-zinc-50 dark:border-zinc-700 dark:text-zinc-300"
              >
                <RotateCcw className="h-3.5 w-3.5" /> Revert
              </button>
            </>
          )}
          <button
            type="button"
            onClick={handleClose}
            className="inline-flex items-center gap-1 rounded-full border border-zinc-200 px-3 py-1.5 text-xs font-semibold text-zinc-600 hover:bg-zinc-50 dark:border-zinc-700 dark:text-zinc-300"
          >
            <X className="h-3.5 w-3.5" /> Close
          </button>
          <button
            type="button"
            onClick={saveAll}
            disabled={saving}
            className="btn-brand inline-flex items-center gap-1.5 rounded-lg px-4 py-1.5 text-xs font-semibold text-white disabled:opacity-60"
          >
            {saving ? <Loader2 className="h-3.5 w-3.5 animate-spin" /> : <Save className="h-3.5 w-3.5" />}
            {saving ? "Saving..." : "Save Master Profile"}
          </button>
        </div>
      </div>

      {error && (
        <div className="rounded-xl bg-rose-50 px-3 py-2 text-xs font-medium text-rose-700 dark:bg-rose-950/50 dark:text-rose-300">
          {error}
        </div>
      )}

      {/* Summary */}
      <div>
        <label className="text-xs font-bold uppercase tracking-wide text-zinc-500">Professional Summary</label>
        <textarea
          rows={2}
          value={graph.summary}
          onChange={(e) => setGraph((prev) => ({ ...prev, summary: e.target.value }))}
          placeholder="Optional 1-2 sentence career summary..."
          className="mt-1.5 w-full rounded-xl border border-zinc-300 bg-transparent p-2.5 text-xs dark:border-zinc-700"
        />
      </div>

      {/* Verified Skills */}
      <div>
        <label className="text-xs font-bold uppercase tracking-wide text-zinc-500">
          Verified Skills ({graph.skills.length})
        </label>
        <div className="mt-1.5 flex flex-wrap gap-1.5">
          {graph.skills.map((s) => (
            <span
              key={s.name}
              className="inline-flex items-center gap-1 rounded-full bg-zinc-100 px-2.5 py-1 text-xs font-medium dark:bg-zinc-800"
            >
              {s.name}
              <button
                type="button"
                onClick={() => removeSkill(s.name)}
                aria-label={`Remove ${s.name}`}
                className="text-zinc-400 hover:text-rose-600"
              >
                <X className="h-3 w-3" />
              </button>
            </span>
          ))}
        </div>
        <div className="mt-2 flex flex-wrap items-center gap-2">
          <input
            value={newSkill}
            onChange={(e) => setNewSkill(e.target.value)}
            onKeyDown={(e) => {
              if (e.key === "Enter") {
                e.preventDefault();
                addSkill();
              }
            }}
            placeholder="Add a verified skill (e.g. FastAPI, Inventory Management)..."
            className="min-w-[220px] flex-1 rounded-xl border border-zinc-300 bg-transparent px-3 py-1.5 text-xs dark:border-zinc-700"
          />
          <select
            value={newSkillCat}
            onChange={(e) => setNewSkillCat(e.target.value)}
            className="rounded-xl border border-zinc-300 bg-white px-2.5 py-1.5 text-xs dark:border-zinc-700 dark:bg-[#111114]"
          >
            {SKILL_CATEGORIES.map((c) => (
              <option key={c} value={c}>
                {c}
              </option>
            ))}
          </select>
          <button
            type="button"
            onClick={addSkill}
            className="inline-flex items-center gap-1 rounded-full bg-zinc-950 px-3 py-1.5 text-xs font-medium text-white dark:bg-white dark:text-zinc-950"
          >
            <Plus className="h-3.5 w-3.5" /> Add
          </button>
        </div>
      </div>

      {/* Work Experiences */}
      <div className="space-y-2.5">
        <div className="flex items-center justify-between">
          <span className="text-xs font-bold uppercase tracking-wide text-zinc-500">
            Work Experience ({graph.work_experiences.length})
          </span>
          <button
            type="button"
            onClick={() =>
              setGraph((prev) => ({
                ...prev,
                work_experiences: [
                  ...prev.work_experiences,
                  { title: "", company: "", location: "", start_date: "", end_date: "Present", bullets: [""] },
                ],
              }))
            }
            className="inline-flex items-center gap-1 rounded-full border border-zinc-200 px-2.5 py-1 text-[11px] font-semibold text-indigo-600 hover:bg-indigo-50 dark:border-zinc-700"
          >
            <Plus className="h-3 w-3" /> Add Role
          </button>
        </div>
        {graph.work_experiences.map((w, idx) => (
          <div key={idx} className="space-y-2 rounded-xl border border-zinc-200 p-3 dark:border-zinc-800">
            <div className="flex items-center justify-between gap-2">
              <div className="grid flex-1 gap-2 sm:grid-cols-2 lg:grid-cols-4">
                <input
                  value={w.title}
                  onChange={(e) =>
                    setGraph((prev) => {
                      const next = [...prev.work_experiences];
                      next[idx] = { ...next[idx], title: e.target.value };
                      return { ...prev, work_experiences: next };
                    })
                  }
                  placeholder="Job Title"
                  className="rounded-lg border border-zinc-300 bg-transparent px-2.5 py-1 text-xs font-semibold dark:border-zinc-700"
                />
                <input
                  value={w.company}
                  onChange={(e) =>
                    setGraph((prev) => {
                      const next = [...prev.work_experiences];
                      next[idx] = { ...next[idx], company: e.target.value };
                      return { ...prev, work_experiences: next };
                    })
                  }
                  placeholder="Company"
                  className="rounded-lg border border-zinc-300 bg-transparent px-2.5 py-1 text-xs dark:border-zinc-700"
                />
                <input
                  value={w.start_date}
                  onChange={(e) =>
                    setGraph((prev) => {
                      const next = [...prev.work_experiences];
                      next[idx] = { ...next[idx], start_date: e.target.value };
                      return { ...prev, work_experiences: next };
                    })
                  }
                  placeholder="Start (e.g. May 2024)"
                  className="rounded-lg border border-zinc-300 bg-transparent px-2.5 py-1 text-xs dark:border-zinc-700"
                />
                <input
                  value={w.end_date}
                  onChange={(e) =>
                    setGraph((prev) => {
                      const next = [...prev.work_experiences];
                      next[idx] = { ...next[idx], end_date: e.target.value };
                      return { ...prev, work_experiences: next };
                    })
                  }
                  placeholder="End (e.g. Present)"
                  className="rounded-lg border border-zinc-300 bg-transparent px-2.5 py-1 text-xs dark:border-zinc-700"
                />
              </div>
              <div className="flex items-center gap-1">
                <button
                  type="button"
                  onClick={() => moveWork(idx, -1)}
                  disabled={idx === 0}
                  className="rounded p-1 text-zinc-400 hover:bg-zinc-100 disabled:opacity-30 dark:hover:bg-zinc-800"
                >
                  <ArrowUp className="h-3.5 w-3.5" />
                </button>
                <button
                  type="button"
                  onClick={() => moveWork(idx, 1)}
                  disabled={idx === graph.work_experiences.length - 1}
                  className="rounded p-1 text-zinc-400 hover:bg-zinc-100 disabled:opacity-30 dark:hover:bg-zinc-800"
                >
                  <ArrowDown className="h-3.5 w-3.5" />
                </button>
                <button
                  type="button"
                  onClick={() =>
                    setGraph((prev) => ({
                      ...prev,
                      work_experiences: prev.work_experiences.filter((_, i) => i !== idx),
                    }))
                  }
                  className="rounded p-1 text-rose-500 hover:bg-rose-50 dark:hover:bg-rose-950/40"
                >
                  <Trash2 className="h-3.5 w-3.5" />
                </button>
              </div>
            </div>
            <textarea
              rows={Math.max(2, w.bullets.length)}
              value={w.bullets.join("\n")}
              onChange={(e) =>
                setGraph((prev) => {
                  const next = [...prev.work_experiences];
                  next[idx] = { ...next[idx], bullets: e.target.value.split("\n") };
                  return { ...prev, work_experiences: next };
                })
              }
              placeholder="One bullet per line..."
              className="w-full rounded-lg border border-zinc-200 bg-zinc-50/50 p-2 text-xs dark:border-zinc-800 dark:bg-[#09090b]/40"
            />
          </div>
        ))}
      </div>

      {/* Projects */}
      <div className="space-y-2.5">
        <div className="flex items-center justify-between">
          <span className="text-xs font-bold uppercase tracking-wide text-zinc-500">
            Projects ({graph.projects.length})
          </span>
          <button
            type="button"
            onClick={() =>
              setGraph((prev) => ({
                ...prev,
                projects: [
                  ...prev.projects,
                  { name: "", date: "", url: "", tech_stack: [], github_verified_tech: [], bullets: [""] },
                ],
              }))
            }
            className="inline-flex items-center gap-1 rounded-full border border-zinc-200 px-2.5 py-1 text-[11px] font-semibold text-indigo-600 hover:bg-indigo-50 dark:border-zinc-700"
          >
            <Plus className="h-3 w-3" /> Add Project
          </button>
        </div>
        {graph.projects.map((p, idx) => (
          <div key={idx} className="space-y-2 rounded-xl border border-zinc-200 p-3 dark:border-zinc-800">
            <div className="flex items-center justify-between gap-2">
              <div className="grid flex-1 gap-2 sm:grid-cols-2 lg:grid-cols-4">
                <input
                  value={p.name}
                  onChange={(e) =>
                    setGraph((prev) => {
                      const next = [...prev.projects];
                      next[idx] = { ...next[idx], name: e.target.value };
                      return { ...prev, projects: next };
                    })
                  }
                  placeholder="Project Name"
                  className="rounded-lg border border-zinc-300 bg-transparent px-2.5 py-1 text-xs font-semibold dark:border-zinc-700"
                />
                <input
                  value={p.date}
                  onChange={(e) =>
                    setGraph((prev) => {
                      const next = [...prev.projects];
                      next[idx] = { ...next[idx], date: e.target.value };
                      return { ...prev, projects: next };
                    })
                  }
                  placeholder="Date"
                  className="rounded-lg border border-zinc-300 bg-transparent px-2.5 py-1 text-xs dark:border-zinc-700"
                />
                <input
                  value={p.url || ""}
                  onChange={(e) =>
                    setGraph((prev) => {
                      const next = [...prev.projects];
                      next[idx] = { ...next[idx], url: e.target.value };
                      return { ...prev, projects: next };
                    })
                  }
                  placeholder="URL (GitHub / Live)"
                  className="rounded-lg border border-zinc-300 bg-transparent px-2.5 py-1 text-xs dark:border-zinc-700"
                />
                <input
                  value={p.tech_stack.join(", ")}
                  onChange={(e) =>
                    setGraph((prev) => {
                      const next = [...prev.projects];
                      next[idx] = {
                        ...next[idx],
                        tech_stack: e.target.value
                          .split(",")
                          .map((s) => s.trim())
                          .filter(Boolean),
                      };
                      return { ...prev, projects: next };
                    })
                  }
                  placeholder="Tech (comma-separated)"
                  className="rounded-lg border border-zinc-300 bg-transparent px-2.5 py-1 text-xs dark:border-zinc-700"
                />
              </div>
              <button
                type="button"
                onClick={() =>
                  setGraph((prev) => ({
                    ...prev,
                    projects: prev.projects.filter((_, i) => i !== idx),
                  }))
                }
                className="rounded p-1 text-rose-500 hover:bg-rose-50 dark:hover:bg-rose-950/40"
              >
                <Trash2 className="h-3.5 w-3.5" />
              </button>
            </div>
            <textarea
              rows={Math.max(2, p.bullets.length)}
              value={p.bullets.join("\n")}
              onChange={(e) =>
                setGraph((prev) => {
                  const next = [...prev.projects];
                  next[idx] = { ...next[idx], bullets: e.target.value.split("\n") };
                  return { ...prev, projects: next };
                })
              }
              placeholder="One bullet per line..."
              className="w-full rounded-lg border border-zinc-200 bg-zinc-50/50 p-2 text-xs dark:border-zinc-800 dark:bg-[#09090b]/40"
            />
          </div>
        ))}
      </div>

      {/* Education */}
      <div className="space-y-2.5">
        <div className="flex items-center justify-between">
          <span className="text-xs font-bold uppercase tracking-wide text-zinc-500">
            Education ({graph.educations.length})
          </span>
          <button
            type="button"
            onClick={() =>
              setGraph((prev) => ({
                ...prev,
                educations: [
                  ...prev.educations,
                  { institution: "", degree: "", start_date: "", end_date: "", gpa: "", coursework: [] },
                ],
              }))
            }
            className="inline-flex items-center gap-1 rounded-full border border-zinc-200 px-2.5 py-1 text-[11px] font-semibold text-indigo-600 hover:bg-indigo-50 dark:border-zinc-700"
          >
            <Plus className="h-3 w-3" /> Add Education
          </button>
        </div>
        {graph.educations.map((ed, idx) => (
          <div key={idx} className="flex flex-wrap items-center gap-2 rounded-xl border border-zinc-200 p-3 dark:border-zinc-800">
            <input
              value={ed.institution}
              onChange={(e) =>
                setGraph((prev) => {
                  const next = [...prev.educations];
                  next[idx] = { ...next[idx], institution: e.target.value };
                  return { ...prev, educations: next };
                })
              }
              placeholder="Institution"
              className="min-w-[160px] flex-1 rounded-lg border border-zinc-300 bg-transparent px-2.5 py-1 text-xs font-semibold dark:border-zinc-700"
            />
            <input
              value={ed.degree}
              onChange={(e) =>
                setGraph((prev) => {
                  const next = [...prev.educations];
                  next[idx] = { ...next[idx], degree: e.target.value };
                  return { ...prev, educations: next };
                })
              }
              placeholder="Degree / Diploma"
              className="min-w-[160px] flex-1 rounded-lg border border-zinc-300 bg-transparent px-2.5 py-1 text-xs dark:border-zinc-700"
            />
            <input
              value={ed.start_date}
              onChange={(e) =>
                setGraph((prev) => {
                  const next = [...prev.educations];
                  next[idx] = { ...next[idx], start_date: e.target.value };
                  return { ...prev, educations: next };
                })
              }
              placeholder="Start"
              className="w-24 rounded-lg border border-zinc-300 bg-transparent px-2 py-1 text-xs dark:border-zinc-700"
            />
            <input
              value={ed.end_date}
              onChange={(e) =>
                setGraph((prev) => {
                  const next = [...prev.educations];
                  next[idx] = { ...next[idx], end_date: e.target.value };
                  return { ...prev, educations: next };
                })
              }
              placeholder="End"
              className="w-24 rounded-lg border border-zinc-300 bg-transparent px-2 py-1 text-xs dark:border-zinc-700"
            />
            <input
              value={ed.gpa || ""}
              onChange={(e) =>
                setGraph((prev) => {
                  const next = [...prev.educations];
                  next[idx] = { ...next[idx], gpa: e.target.value };
                  return { ...prev, educations: next };
                })
              }
              placeholder="GPA"
              className="w-20 rounded-lg border border-zinc-300 bg-transparent px-2 py-1 text-xs dark:border-zinc-700"
            />
            <button
              type="button"
              onClick={() =>
                setGraph((prev) => ({
                  ...prev,
                  educations: prev.educations.filter((_, i) => i !== idx),
                }))
              }
              className="rounded p-1 text-rose-500 hover:bg-rose-50 dark:hover:bg-rose-950/40"
            >
              <Trash2 className="h-3.5 w-3.5" />
            </button>
          </div>
        ))}
      </div>

      {/* Certifications & Licenses */}
      <div className="space-y-2">
        <label className="text-xs font-bold uppercase tracking-wide text-zinc-500">
          Certifications &amp; Licenses ({(graph.certifications || []).length})
        </label>
        <div className="flex flex-wrap gap-1.5">
          {(graph.certifications || []).map((cert) => (
            <span
              key={cert}
              className="inline-flex items-center gap-1 rounded-full bg-zinc-100 px-2.5 py-1 text-xs font-medium dark:bg-zinc-800"
            >
              {cert}
              <button
                type="button"
                onClick={() => removeCert(cert)}
                aria-label={`Remove ${cert}`}
                className="text-zinc-400 hover:text-rose-600"
              >
                <X className="h-3 w-3" />
              </button>
            </span>
          ))}
        </div>
        <div className="flex flex-wrap items-center gap-2">
          <input
            value={newCert}
            onChange={(e) => setNewCert(e.target.value)}
            onKeyDown={(e) => {
              if (e.key === "Enter") {
                e.preventDefault();
                addCert();
              }
            }}
            placeholder="Add a certification (e.g. AWS Solutions Architect, RN License, CPA)..."
            className="min-w-[220px] flex-1 rounded-xl border border-zinc-300 bg-transparent px-3 py-1.5 text-xs dark:border-zinc-700"
          />
          <button
            type="button"
            onClick={addCert}
            className="inline-flex items-center gap-1 rounded-full bg-zinc-950 px-3 py-1.5 text-xs font-medium text-white dark:bg-white dark:text-zinc-950"
          >
            <Plus className="h-3.5 w-3.5" /> Add
          </button>
        </div>
      </div>
    </div>
  );
}
