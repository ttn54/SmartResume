"use client";

import Link from "next/link";
import { useEffect, useRef, useState } from "react";
import {
  Archive,
  BookOpen,
  Check,
  CheckCircle2,
  Copy,
  Download,
  Edit3,
  Eye,
  GitCompare,
  Globe,
  Loader2,
  Maximize2,
  Minimize2,
  Pencil,
  Plus,
  Save,
  Sparkles,
  Trash2,
  Wand2,
} from "lucide-react";
import { apiFetch, apiFetchBlob } from "@/lib/api";

export type TemplateId = "latex_swe" | "harvard" | "modern" | "classic";

export const RESUME_TEMPLATES: Array<{
  id: TemplateId;
  name: string;
  tagline: string;
  accent: string;
  previewStyle: string;
}> = [
  {
    id: "latex_swe",
    name: "LaTeX SWE",
    tagline: "Centered serif · Jake's Resume",
    accent: "bg-slate-900",
    previewStyle: "border-t-2 border-slate-900 text-center font-serif",
  },
  {
    id: "harvard",
    name: "Harvard",
    tagline: "Double-rule · Classic academic",
    accent: "bg-neutral-900",
    previewStyle: "border-b-4 border-double border-neutral-800 text-center font-serif",
  },
  {
    id: "modern",
    name: "Modern Indigo",
    tagline: "Indigo banner · Clean sans",
    accent: "bg-indigo-600",
    previewStyle: "border-l-4 border-indigo-600 bg-indigo-50 text-left font-sans",
  },
  {
    id: "classic",
    name: "Classic Slate",
    tagline: "Top slate bar · Minimal sans",
    accent: "bg-slate-600",
    previewStyle: "border-t-4 border-slate-600 text-left font-sans",
  },
];

interface TailoredBullet {
  source_node_id: string;
  original_text: string;
  text: string;
  added_keywords: string[];
}

interface TailoredExp {
  source_node_id: string;
  title: string;
  company: string;
  location?: string;
  start_date: string;
  end_date: string;
  bullets: TailoredBullet[];
}

interface TailoredProj {
  source_node_id: string;
  name: string;
  date: string;
  url?: string;
  tech_stack: string[];
  bullets: TailoredBullet[];
}

export interface KitSummary {
  id: string;
  match_id?: string | null;
  template_name: TemplateId;
  role: string;
  company: string;
  job_description?: string;
  cover_letter_text?: string | null;
  model_used?: string;
  ai_powered?: boolean;
  style_options?: {
    accent_color?: string;
    show_summary?: boolean;
  };
  matched_skills?: string[];
  payload: {
    tailored_summary?: string;
    skills_by_category?: Record<string, string[]>;
    experiences?: TailoredExp[];
    projects?: TailoredProj[];
    educations?: Array<{
      institution: string;
      degree: string;
      location?: string;
      start_date: string;
      end_date: string;
      gpa?: string;
      coursework?: string[];
    }>;
    ats_score_before: number;
    ats_score_after: number;
    missing_skills: string[];
    tailor_mode?: "grounded" | "stretch";
    study_checklist?: Array<{
      skill: string;
      category: string;
      why_needed: string;
      study_focus: string;
      included_on_resume?: boolean;
    }>;
  };
  diff?: Array<{
    section: string;
    citation_label: string;
    original_text: string;
    tailored_text: string;
    added_keywords: string[];
    verified: boolean;
  }>;
  created_at: string;
}

interface HostedMeta {
  slug: string;
  is_public: boolean;
  allow_download: boolean;
  view_count: number;
  last_viewed_at: string | null;
  public_path: string;
}

interface ResumePreviewPaneProps {
  kit: KitSummary;
  onTemplateChanged?: (kitId: string, nextTemplate: TemplateId) => void;
  onKitUpdated?: (updated: KitSummary) => void;
  onDeleted?: (kitId: string) => void;
  compact?: boolean;
}

const ACCENT_PRESETS = [
  { label: "Slate", hex: "#0f172a" },
  { label: "Indigo", hex: "#4F46E5" },
  { label: "Emerald", hex: "#047857" },
  { label: "Navy", hex: "#1E3A8A" },
  { label: "Burgundy", hex: "#881337" },
];

const LETTER_W = 816;
const LETTER_H = 1056;

function ScaledLetterPreview({
  title,
  htmlDoc,
  compact,
  loading,
  templateName,
}: {
  title: string;
  htmlDoc: string;
  compact: boolean;
  loading: boolean;
  templateName: string;
}) {
  const containerRef = useRef<HTMLDivElement | null>(null);
  const [containerWidth, setContainerWidth] = useState<number>(0);
  const [fitMode, setFitMode] = useState<"fit" | "scroll">("fit");

  useEffect(() => {
    const el = containerRef.current;
    if (!el || typeof ResizeObserver === "undefined") return;
    const update = () => setContainerWidth(el.clientWidth);
    update();
    const ro = new ResizeObserver(() => update());
    ro.observe(el);
    return () => ro.disconnect();
  }, []);

  const isNarrow = containerWidth > 0 && containerWidth < 700;
  const scale = containerWidth > 0 ? Math.min(1, containerWidth / LETTER_W) : 1;
  const scaledH = Math.round(LETTER_H * scale);

  return (
    <div className="space-y-2">
      {isNarrow && (
        <div className="flex items-center justify-between rounded-xl bg-slate-100 px-3 py-1.5 text-[11px] dark:bg-slate-800/80">
          <span className="font-medium text-slate-600 dark:text-slate-300">
            {fitMode === "fit" ? "1-Page Fit View" : "Readable Scroll View"}
          </span>
          <button
            type="button"
            onClick={() => setFitMode((m) => (m === "fit" ? "scroll" : "fit"))}
            className="inline-flex items-center gap-1 rounded-full bg-white px-2.5 py-0.5 font-semibold text-indigo-600 shadow-2xs dark:bg-slate-900 dark:text-indigo-400"
          >
            {fitMode === "fit" ? (
              <>
                <Maximize2 className="h-3 w-3" /> Zoom Text
              </>
            ) : (
              <>
                <Minimize2 className="h-3 w-3" /> Fit Full Page
              </>
            )}
          </button>
        </div>
      )}
      <div
        ref={containerRef}
        className="relative overflow-hidden rounded-2xl border border-slate-200 bg-white shadow-sm dark:border-slate-700"
        style={isNarrow && fitMode === "fit" ? { height: `${scaledH}px` } : undefined}
      >
        {loading && (
          <div className="absolute inset-0 z-10 flex items-center justify-center bg-white/80 text-xs font-medium text-slate-600">
            <Loader2 className="mr-2 h-4 w-4 animate-spin text-indigo-600" /> Rendering {templateName} preview...
          </div>
        )}
        {isNarrow && fitMode === "fit" ? (
          <iframe
            title={title}
            srcDoc={htmlDoc}
            style={{
              width: `${LETTER_W}px`,
              height: `${LETTER_H}px`,
              transform: `scale(${scale})`,
              transformOrigin: "top left",
            }}
            className="block border-0 bg-white"
          />
        ) : (
          <iframe
            title={title}
            srcDoc={htmlDoc}
            className={`w-full bg-white ${compact ? "h-[62vh] min-h-[460px] lg:h-[640px]" : "h-[68vh] min-h-[500px] lg:h-[780px]"}`}
          />
        )}
      </div>
    </div>
  );
}

export function ResumePreviewPane({
  kit,
  onTemplateChanged,
  onKitUpdated,
  onDeleted,
  compact = false,
}: ResumePreviewPaneProps) {
  const [activeTemplate, setActiveTemplate] = useState<TemplateId>(kit.template_name || "latex_swe");
  const [viewMode, setViewMode] = useState<"preview" | "edit" | "diff" | "cover_letter">("preview");
  const [htmlDoc, setHtmlDoc] = useState<string>("");
  const [previewRev, setPreviewRev] = useState(0);
  const [loadingPreview, setLoadingPreview] = useState(true);
  const [switchingTpl, setSwitchingTpl] = useState(false);
  const [downloading, setDownloading] = useState<string | null>(null);
  const [deleting, setDeleting] = useState(false);

  // Hosted live link state
  const [hosted, setHosted] = useState<HostedMeta | null>(null);
  const [showHostPanel, setShowHostPanel] = useState(false);
  const [showStudyChecklist, setShowStudyChecklist] = useState(true);
  const [customSlug, setCustomSlug] = useState("");
  const [hostBusy, setHostBusy] = useState(false);

  // Inline Tailored Resume Editor state
  const [editPayload, setEditPayload] = useState<KitSummary["payload"]>(kit.payload);
  const [showSummary, setShowSummary] = useState<boolean>(kit.style_options?.show_summary !== false);
  const [accentColor, setAccentColor] = useState<string>(kit.style_options?.accent_color || "");
  const [savingPayload, setSavingPayload] = useState(false);
  const [editMsg, setEditMsg] = useState("");
  const [rewritingKey, setRewritingKey] = useState<string | null>(null);
  const [rewriteVariants, setRewriteVariants] = useState<Record<string, string[]>>({});
  const [rewriteInstruction, setRewriteInstruction] = useState("");

  // Inline Cover Letter state
  const [clTone, setClTone] = useState<"confident" | "professional" | "friendly">("confident");
  const [coverLetter, setCoverLetter] = useState<string>(kit.cover_letter_text || "");
  const [clHtml, setClHtml] = useState<string>("");
  const [clEditing, setClEditing] = useState(false);
  const [writingCl, setWritingCl] = useState(false);
  const [savingCl, setSavingCl] = useState(false);
  const [copiedCl, setCopiedCl] = useState(false);
  const [clError, setClError] = useState("");

  const loadCoverLetterHtml = (kitId: string) => {
    apiFetchBlob(`/api/v1/kits/${kitId}/cover-letter/download?format=html`)
      .then((b) => b.text())
      .then((h) => setClHtml(h))
      .catch(() => setClHtml(""));
  };

  useEffect(() => {
    setActiveTemplate(kit.template_name || "latex_swe");
    setEditPayload(kit.payload);
    setShowSummary(kit.style_options?.show_summary !== false);
    setAccentColor(kit.style_options?.accent_color || "");
    setRewriteVariants({});
    setEditMsg("");
    setCoverLetter(kit.cover_letter_text || "");
    setClEditing(false);
    if (kit.cover_letter_text) {
      loadCoverLetterHtml(kit.id);
    } else {
      setClHtml("");
    }
    apiFetch<{ hosted: HostedMeta | null }>(`/api/v1/kits/${kit.id}/hosted`)
      .then((r) => {
        setHosted(r.hosted);
        setCustomSlug(r.hosted?.slug || "");
      })
      .catch(() => setHosted(null));
  }, [kit.id, kit.template_name, kit.cover_letter_text, kit.payload, kit.style_options]);

  useEffect(() => {
    let cancelled = false;
    setLoadingPreview(true);
    apiFetchBlob(`/api/v1/kits/${kit.id}/download?format=html&template=${activeTemplate}`)
      .then((blob) => blob.text())
      .then((html) => {
        if (!cancelled) setHtmlDoc(html);
      })
      .catch(() => {
        if (!cancelled) setHtmlDoc("<p style='padding:24px;font-family:sans-serif'>Unable to load preview.</p>");
      })
      .finally(() => {
        if (!cancelled) setLoadingPreview(false);
      });
    return () => {
      cancelled = true;
    };
  }, [kit.id, activeTemplate, previewRev]);

  const handleSelectTemplate = async (tpl: TemplateId) => {
    if (tpl === activeTemplate) return;
    setActiveTemplate(tpl);
    setSwitchingTpl(true);
    try {
      await apiFetch(`/api/v1/kits/${kit.id}/template`, {
        method: "PATCH",
        body: JSON.stringify({ template_name: tpl }),
      });
      onTemplateChanged?.(kit.id, tpl);
    } catch {
      // Preview still works via template query override
    } finally {
      setSwitchingTpl(false);
    }
  };

  const downloadFormat = async (fmt: "pdf" | "docx" | "txt" | "zip") => {
    setDownloading(fmt);
    try {
      const path =
        fmt === "zip"
          ? `/api/v1/kits/${kit.id}/packet.zip`
          : `/api/v1/kits/${kit.id}/download?format=${fmt}&template=${activeTemplate}`;
      const blob = await apiFetchBlob(path);
      const url = URL.createObjectURL(blob);
      const a = document.createElement("a");
      a.href = url;
      const slugName = `${kit.company}_${kit.role}`.toLowerCase().replace(/[^a-z0-9]+/g, "_").slice(0, 40);
      a.download = fmt === "zip" ? `application_packet_${slugName}.zip` : `smartresume_${slugName}.${fmt}`;
      a.click();
      URL.revokeObjectURL(url);
    } finally {
      setDownloading(null);
    }
  };

  const saveHostedSettings = async (updates: { is_public?: boolean; slug?: string; allow_download?: boolean }) => {
    setHostBusy(true);
    try {
      const res = await apiFetch<HostedMeta>(`/api/v1/kits/${kit.id}/hosted`, {
        method: "PATCH",
        body: JSON.stringify({
          is_public: updates.is_public ?? hosted?.is_public ?? true,
          slug: updates.slug ?? (customSlug.trim() || undefined),
          allow_download: updates.allow_download ?? hosted?.allow_download ?? true,
        }),
      });
      setHosted(res);
      setCustomSlug(res.slug);
    } finally {
      setHostBusy(false);
    }
  };

  const savePayloadEdits = async () => {
    setSavingPayload(true);
    setEditMsg("");
    try {
      const updated = await apiFetch<KitSummary>(`/api/v1/kits/${kit.id}/payload`, {
        method: "PATCH",
        body: JSON.stringify({
          payload: editPayload,
          style_options: {
            show_summary: showSummary,
            accent_color: accentColor,
          },
        }),
      });
      setEditPayload(updated.payload);
      onKitUpdated?.(updated);
      setPreviewRev((r) => r + 1);
      setEditMsg(`Saved! Updated PDF & live ATS score (${updated.payload.ats_score_after}).`);
    } catch (err) {
      setEditMsg(err instanceof Error ? err.message : "Failed to save resume edits");
    } finally {
      setSavingPayload(false);
    }
  };

  const toggleStudySkillOnResume = async (skillName: string, targetCategory: string) => {
    const currentCats: Record<string, string[]> = {};
    for (const [k, v] of Object.entries(editPayload.skills_by_category || {})) {
      currentCats[k] = [...v];
    }
    const low = skillName.toLowerCase();
    const existsAnywhere = Object.values(currentCats).some((list) =>
      list.some((s) => s.toLowerCase() === low)
    );
    if (existsAnywhere) {
      for (const k of Object.keys(currentCats)) {
        currentCats[k] = currentCats[k].filter((s) => s.toLowerCase() !== low);
        if (currentCats[k].length === 0) delete currentCats[k];
      }
    } else {
      const catKey = targetCategory || Object.keys(currentCats)[0] || "Technical Skills";
      currentCats[catKey] = [...(currentCats[catKey] || []), skillName];
    }
    const nextChecklist = (editPayload.study_checklist || []).map((it) =>
      it.skill.toLowerCase() === low ? { ...it, included_on_resume: !existsAnywhere } : it
    );
    const nextPayload: KitSummary["payload"] = {
      ...editPayload,
      skills_by_category: currentCats,
      study_checklist: nextChecklist,
    };
    setEditPayload(nextPayload);
    setSavingPayload(true);
    try {
      const updated = await apiFetch<KitSummary>(`/api/v1/kits/${kit.id}/payload`, {
        method: "PATCH",
        body: JSON.stringify({
          payload: nextPayload,
          style_options: { show_summary: showSummary, accent_color: accentColor },
        }),
      });
      setEditPayload(updated.payload);
      onKitUpdated?.(updated);
      setPreviewRev((r) => r + 1);
    } finally {
      setSavingPayload(false);
    }
  };

  const requestBulletRewrite = async (
    section: "experience" | "project",
    itemIndex: number,
    bulletIndex: number
  ) => {
    const key = `${section}-${itemIndex}-${bulletIndex}`;
    setRewritingKey(key);
    try {
      const res = await apiFetch<{ variants: string[] }>(`/api/v1/kits/${kit.id}/rewrite-bullet`, {
        method: "POST",
        body: JSON.stringify({
          section,
          item_index: itemIndex,
          bullet_index: bulletIndex,
          instruction: rewriteInstruction,
        }),
      });
      setRewriteVariants((prev) => ({ ...prev, [key]: res.variants }));
    } finally {
      setRewritingKey(null);
    }
  };

  const applyBulletText = (
    section: "experience" | "project",
    itemIndex: number,
    bulletIndex: number,
    nextText: string
  ) => {
    setEditPayload((prev) => {
      if (section === "experience") {
        const exps = (prev.experiences || []).map((e, i) =>
          i === itemIndex
            ? {
                ...e,
                bullets: e.bullets.map((b, j) => (j === bulletIndex ? { ...b, text: nextText } : b)),
              }
            : e
        );
        return { ...prev, experiences: exps };
      }
      const projs = (prev.projects || []).map((p, i) =>
        i === itemIndex
          ? {
              ...p,
              bullets: p.bullets.map((b, j) => (j === bulletIndex ? { ...b, text: nextText } : b)),
            }
          : p
      );
      return { ...prev, projects: projs };
    });
  };

  const handleDeleteKit = async () => {
    if (!window.confirm(`Delete tailored resume for ${kit.role} at ${kit.company}?`)) return;
    setDeleting(true);
    try {
      await apiFetch(`/api/v1/kits/${kit.id}`, { method: "DELETE" });
      onDeleted?.(kit.id);
    } finally {
      setDeleting(false);
    }
  };

  const generateCoverLetter = async () => {
    setWritingCl(true);
    setClError("");
    try {
      const res = await apiFetch<{ body: string }>(`/api/v1/kits/${kit.id}/cover-letter`, {
        method: "POST",
        body: JSON.stringify({
          job_description: kit.job_description || undefined,
          tone: clTone,
        }),
      });
      setCoverLetter(res.body);
      setClEditing(false);
      loadCoverLetterHtml(kit.id);
    } catch (err) {
      setClError(err instanceof Error ? err.message : "Failed to generate cover letter");
    } finally {
      setWritingCl(false);
    }
  };

  const saveCoverLetterEdits = async () => {
    if (!coverLetter.trim()) return;
    setSavingCl(true);
    setClError("");
    try {
      await apiFetch(`/api/v1/kits/${kit.id}/cover-letter`, {
        method: "PATCH",
        body: JSON.stringify({ body: coverLetter }),
      });
      setClEditing(false);
      loadCoverLetterHtml(kit.id);
    } catch (err) {
      setClError(err instanceof Error ? err.message : "Failed to save cover letter");
    } finally {
      setSavingCl(false);
    }
  };

  const copyCoverLetter = async () => {
    if (!coverLetter) return;
    await navigator.clipboard.writeText(coverLetter);
    setCopiedCl(true);
    setTimeout(() => setCopiedCl(false), 1800);
  };

  const downloadCoverLetter = async (fmt: "pdf" | "docx" | "txt") => {
    if (!coverLetter) return;
    const blob = await apiFetchBlob(`/api/v1/kits/${kit.id}/cover-letter/download?format=${fmt}`);
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    const slugName = `${kit.company}_${kit.role}`.toLowerCase().replace(/[^a-z0-9]+/g, "_").slice(0, 40);
    a.download = `cover_letter_${slugName}.${fmt}`;
    a.click();
    URL.revokeObjectURL(url);
  };

  return (
    <div className="space-y-3">
      {/* Header + ATS + Actions */}
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div>
          <div className="flex flex-wrap items-center gap-2">
            <h3 className="font-bold">
              {kit.role} — {kit.company}
            </h3>
            <span className="rounded-full bg-emerald-100 px-2.5 py-0.5 text-[11px] font-bold text-emerald-800 dark:bg-emerald-950 dark:text-emerald-300">
              ATS {editPayload?.ats_score_before ?? 0} → {editPayload?.ats_score_after ?? 0}
            </span>
          </div>
          {editPayload?.missing_skills?.length > 0 && (
            <div className="mt-0.5 text-[11px] text-slate-500">
              Unverified JD keywords (kept honest): {editPayload.missing_skills.slice(0, 5).join(", ")}
            </div>
          )}
        </div>

        <div className="flex flex-wrap items-center gap-1.5">
          {(["pdf", "docx", "txt"] as const).map((fmt) => (
            <button
              key={fmt}
              type="button"
              onClick={() => downloadFormat(fmt)}
              disabled={downloading === fmt}
              className={`inline-flex items-center gap-1 rounded-full px-3 py-1.5 text-xs font-semibold uppercase transition ${
                fmt === "pdf"
                  ? "bg-indigo-600 text-white hover:bg-indigo-500"
                  : "border border-slate-200 text-slate-700 hover:bg-slate-50 dark:border-slate-700 dark:text-slate-200 dark:hover:bg-slate-800"
              }`}
            >
              {downloading === fmt ? (
                <Loader2 className="h-3.5 w-3.5 animate-spin" />
              ) : (
                <Download className="h-3.5 w-3.5" />
              )}
              {fmt}
            </button>
          ))}
          <button
            type="button"
            onClick={() => downloadFormat("zip")}
            disabled={downloading === "zip"}
            title="Download Resume PDF + DOCX + Cover Letter PDF + Screening Answers"
            className="inline-flex items-center gap-1 rounded-full bg-slate-900 px-3 py-1.5 text-xs font-semibold text-white hover:bg-slate-800 dark:bg-emerald-600 dark:hover:bg-emerald-500"
          >
            {downloading === "zip" ? <Loader2 className="h-3.5 w-3.5 animate-spin" /> : <Archive className="h-3.5 w-3.5" />}
            Packet .zip
          </button>
          <button
            type="button"
            onClick={() => {
              if (!hosted) {
                saveHostedSettings({ is_public: true }).then(() => setShowHostPanel(true));
              } else {
                setShowHostPanel((v) => !v);
              }
            }}
            className={`inline-flex items-center gap-1 rounded-full px-3 py-1.5 text-xs font-semibold transition ${
              hosted?.is_public
                ? "bg-emerald-600 text-white hover:bg-emerald-500"
                : "border border-slate-200 text-slate-700 hover:bg-slate-50 dark:border-slate-700 dark:text-slate-200"
            }`}
          >
            <Globe className="h-3.5 w-3.5" />
            {hosted?.is_public ? `Live (${hosted.view_count} views)` : "Share Link"}
          </button>
          {onDeleted && (
            <button
              type="button"
              onClick={handleDeleteKit}
              disabled={deleting}
              title="Delete this resume"
              className="inline-flex items-center gap-1 rounded-full border border-rose-200 px-2.5 py-1.5 text-xs font-semibold text-rose-600 hover:bg-rose-50 dark:border-rose-900 dark:text-rose-400 dark:hover:bg-rose-950/40"
            >
              {deleting ? <Loader2 className="h-3.5 w-3.5 animate-spin" /> : <Trash2 className="h-3.5 w-3.5" />}
            </button>
          )}
        </div>
      </div>

      {/* Study Before Interview Checklist (Honest Familiar With + Study-Only Gaps) */}
      {editPayload?.study_checklist && editPayload.study_checklist.length > 0 && (
        <div className="rounded-2xl border border-amber-300 bg-amber-50/80 p-3.5 text-xs dark:border-amber-800/80 dark:bg-amber-950/30">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div className="flex items-center gap-2 font-bold text-amber-900 dark:text-amber-200">
              <BookOpen className="h-4 w-4 text-amber-600 dark:text-amber-400" />
              Study Before Interview ({editPayload.study_checklist.filter((i) => i.included_on_resume).length} on Resume ·{" "}
              {editPayload.study_checklist.filter((i) => !i.included_on_resume).length} Study Only)
            </div>
            <button
              type="button"
              onClick={() => setShowStudyChecklist((v) => !v)}
              className="rounded-full bg-white/80 px-2.5 py-0.5 text-[11px] font-semibold text-amber-800 hover:bg-white dark:bg-amber-900/50 dark:text-amber-200"
            >
              {showStudyChecklist ? "Hide Study Guide" : "Show Study Guide"}
            </button>
          </div>
          {showStudyChecklist && (
            <div className="mt-2.5 grid gap-2 sm:grid-cols-2">
              {editPayload.study_checklist.map((item) => {
                const onPdf = Boolean(item.included_on_resume);
                return (
                  <div
                    key={item.skill}
                    className="rounded-xl border border-amber-200/80 bg-white p-2.5 dark:border-amber-900/60 dark:bg-slate-900"
                  >
                    <div className="flex items-center justify-between gap-2">
                      <span className="font-bold text-slate-900 dark:text-slate-100">{item.skill}</span>
                      <button
                        type="button"
                        disabled={savingPayload}
                        onClick={() => toggleStudySkillOnResume(item.skill, item.category)}
                        className={`rounded-full px-2 py-0.5 text-[10px] font-semibold transition ${
                          onPdf
                            ? "bg-emerald-100 text-emerald-800 hover:bg-rose-100 hover:text-rose-700 dark:bg-emerald-950 dark:text-emerald-300"
                            : "border border-slate-300 bg-slate-50 text-slate-600 hover:border-indigo-400 hover:text-indigo-600 dark:border-slate-700 dark:bg-slate-800 dark:text-slate-300"
                        }`}
                      >
                        {onPdf ? "✓ On Resume" : "+ Add to Resume"}
                      </button>
                    </div>
                    {item.study_focus && (
                      <p className="mt-1 text-[11px] leading-relaxed text-slate-600 dark:text-slate-300">
                        {item.study_focus}
                      </p>
                    )}
                  </div>
                );
              })}
            </div>
          )}
        </div>
      )}

      {/* Hosted Link & Recruiter Analytics Bar */}
      {showHostPanel && hosted && (
        <div className="flex flex-wrap items-center justify-between gap-2 rounded-xl border border-emerald-200 bg-emerald-50/60 p-3 text-xs dark:border-emerald-900 dark:bg-emerald-950/30">
          <div className="flex flex-wrap items-center gap-2">
            <Link href={`/r/${hosted.slug}`} target="_blank" className="font-bold text-emerald-700 underline dark:text-emerald-300">
              /r/{hosted.slug}
            </Link>
            <span className="text-slate-500">
              · {hosted.view_count} recruiter views
              {hosted.last_viewed_at ? ` · Last viewed ${new Date(hosted.last_viewed_at).toLocaleDateString()}` : ""}
            </span>
          </div>
          <div className="flex flex-wrap items-center gap-2">
            <input
              value={customSlug}
              onChange={(e) => setCustomSlug(e.target.value)}
              placeholder="custom-slug"
              className="w-36 rounded-lg border border-slate-300 bg-white px-2 py-1 text-xs dark:border-slate-700 dark:bg-slate-900"
            />
            <label className="inline-flex items-center gap-1 text-[11px]">
              <input
                type="checkbox"
                checked={hosted.allow_download}
                onChange={(e) => saveHostedSettings({ allow_download: e.target.checked })}
              />
              Allow PDF
            </label>
            <button
              type="button"
              disabled={hostBusy}
              onClick={() => saveHostedSettings({ slug: customSlug, is_public: hosted.is_public })}
              className="rounded-full bg-slate-900 px-3 py-1 text-[11px] font-semibold text-white dark:bg-indigo-600"
            >
              Save Slug
            </button>
            <button
              type="button"
              disabled={hostBusy}
              onClick={() => saveHostedSettings({ is_public: !hosted.is_public })}
              className="rounded-full border border-slate-300 bg-white px-3 py-1 text-[11px] font-semibold dark:border-slate-700 dark:bg-slate-900"
            >
              {hosted.is_public ? "Make Private" : "Publish"}
            </button>
          </div>
        </div>
      )}

      {/* Live Template Switcher + View Mode Toggle */}
      <div className="flex flex-wrap items-center justify-between gap-2 rounded-xl border border-slate-200 bg-slate-50 p-2 dark:border-slate-800 dark:bg-slate-950/60">
        <div className="flex flex-wrap items-center gap-1.5">
          <span className="px-1.5 text-[11px] font-semibold uppercase text-slate-500">Template:</span>
          {RESUME_TEMPLATES.map((tpl) => (
            <button
              key={tpl.id}
              type="button"
              onClick={() => handleSelectTemplate(tpl.id)}
              disabled={switchingTpl}
              className={`inline-flex items-center gap-1.5 rounded-full px-3 py-1 text-xs font-semibold transition ${
                activeTemplate === tpl.id
                  ? "bg-slate-900 text-white shadow-xs dark:bg-indigo-600"
                  : "bg-white text-slate-600 hover:bg-slate-100 dark:bg-slate-900 dark:text-slate-300 dark:hover:bg-slate-800"
              }`}
            >
              <span className={`h-2 w-2 rounded-full ${tpl.accent}`} />
              {tpl.name}
            </button>
          ))}
        </div>

        <div className="flex flex-wrap items-center gap-1 rounded-full bg-white p-0.5 dark:bg-slate-900">
          <button
            type="button"
            onClick={() => setViewMode("preview")}
            className={`inline-flex items-center gap-1 rounded-full px-2.5 py-1 text-xs font-semibold ${
              viewMode === "preview"
                ? "bg-indigo-600 text-white"
                : "text-slate-500 hover:text-slate-800 dark:hover:text-slate-200"
            }`}
          >
            <Eye className="h-3 w-3" /> Preview
          </button>
          <button
            type="button"
            onClick={() => setViewMode("edit")}
            className={`inline-flex items-center gap-1 rounded-full px-2.5 py-1 text-xs font-semibold ${
              viewMode === "edit"
                ? "bg-indigo-600 text-white"
                : "text-slate-500 hover:text-slate-800 dark:hover:text-slate-200"
            }`}
          >
            <Edit3 className="h-3 w-3" /> Edit Resume
          </button>
          <button
            type="button"
            onClick={() => setViewMode("diff")}
            className={`inline-flex items-center gap-1 rounded-full px-2.5 py-1 text-xs font-semibold ${
              viewMode === "diff"
                ? "bg-indigo-600 text-white"
                : "text-slate-500 hover:text-slate-800 dark:hover:text-slate-200"
            }`}
          >
            <GitCompare className="h-3 w-3" /> Diff ({kit.diff?.length ?? 0})
          </button>
          <button
            type="button"
            onClick={() => setViewMode("cover_letter")}
            className={`inline-flex items-center gap-1 rounded-full px-2.5 py-1 text-xs font-semibold ${
              viewMode === "cover_letter"
                ? "bg-indigo-600 text-white"
                : "text-slate-500 hover:text-slate-800 dark:hover:text-slate-200"
            }`}
          >
            <Wand2 className="h-3 w-3" /> Cover Letter {coverLetter ? "✓" : ""}
          </button>
        </div>
      </div>

      {/* Body: Live 1-Page Preview / Inline Visual Editor / Grounded Diff / Inline Cover Letter */}
      {viewMode === "preview" ? (
        <ScaledLetterPreview
          title={`Resume Preview — ${kit.role} at ${kit.company}`}
          htmlDoc={htmlDoc}
          compact={compact}
          loading={loadingPreview}
          templateName={activeTemplate}
        />
      ) : viewMode === "edit" ? (
        <div className="space-y-4 rounded-2xl border border-slate-200 bg-slate-50 p-4 dark:border-slate-800 dark:bg-slate-950/60">
          {/* Style & ATS Checklist Bar */}
          <div className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-slate-200 bg-white p-3 dark:border-slate-800 dark:bg-slate-900">
            <div className="flex flex-wrap items-center gap-3 text-xs">
              <label className="inline-flex items-center gap-1.5 font-medium">
                <input
                  type="checkbox"
                  checked={showSummary}
                  onChange={(e) => setShowSummary(e.target.checked)}
                />
                Show Summary
              </label>
              <div className="flex items-center gap-1.5">
                <span className="text-slate-500">Accent:</span>
                {ACCENT_PRESETS.map((p) => (
                  <button
                    key={p.hex}
                    type="button"
                    title={p.label}
                    onClick={() => setAccentColor(p.hex)}
                    style={{ backgroundColor: p.hex }}
                    className={`h-4 w-4 rounded-full border-2 ${
                      accentColor === p.hex ? "border-indigo-400 scale-110" : "border-white"
                    }`}
                  />
                ))}
              </div>
              <input
                value={rewriteInstruction}
                onChange={(e) => setRewriteInstruction(e.target.value)}
                placeholder="Optional AI bullet rewrite instruction (e.g. more metrics)"
                className="w-60 rounded-lg border border-slate-300 bg-transparent px-2.5 py-1 text-xs dark:border-slate-700"
              />
            </div>
            <button
              type="button"
              onClick={savePayloadEdits}
              disabled={savingPayload}
              className="btn-brand inline-flex items-center gap-1.5 rounded-full px-4 py-1.5 text-xs font-semibold text-white"
            >
              {savingPayload ? <Loader2 className="h-3.5 w-3.5 animate-spin" /> : <Save className="h-3.5 w-3.5" />}
              {savingPayload ? "Saving & Rescoring..." : "Save & Update PDF"}
            </button>
          </div>

          {editMsg && (
            <div className="rounded-xl bg-emerald-50 px-3 py-2 text-xs font-medium text-emerald-800 dark:bg-emerald-950/50 dark:text-emerald-300">
              {editMsg}
            </div>
          )}

          {/* Live ATS Keyword Checklist */}
          <div className="grid gap-3 rounded-xl border border-slate-200 bg-white p-3 text-xs dark:border-slate-800 dark:bg-slate-900 md:grid-cols-2">
            <div>
              <div className="font-bold text-emerald-700 dark:text-emerald-400">
                Covered JD Keywords ({kit.matched_skills?.length || 0})
              </div>
              <div className="mt-1.5 flex flex-wrap gap-1">
                {(kit.matched_skills || []).map((kw) => (
                  <span
                    key={kw}
                    className="inline-flex items-center gap-1 rounded-full bg-emerald-100 px-2 py-0.5 text-[11px] font-medium text-emerald-800 dark:bg-emerald-950 dark:text-emerald-300"
                  >
                    <CheckCircle2 className="h-3 w-3" /> {kw}
                  </span>
                ))}
                {(!kit.matched_skills || kit.matched_skills.length === 0) && (
                  <span className="text-slate-400">Save edits to recalculate live ATS keyword coverage.</span>
                )}
              </div>
            </div>
            <div>
              <div className="font-bold text-amber-700 dark:text-amber-400">
                Missing JD Keywords (Only add if true)
              </div>
              <div className="mt-1.5 flex flex-wrap gap-1">
                {(editPayload.missing_skills || []).map((kw) => (
                  <span
                    key={kw}
                    className="rounded-full bg-amber-50 px-2 py-0.5 text-[11px] font-medium text-amber-800 dark:bg-amber-950/50 dark:text-amber-300"
                  >
                    {kw}
                  </span>
                ))}
              </div>
            </div>
          </div>

          {/* Summary Editor */}
          {showSummary && (
            <div className="rounded-xl border border-slate-200 bg-white p-3 dark:border-slate-800 dark:bg-slate-900">
              <div className="text-xs font-bold uppercase text-slate-500">Tailored Summary</div>
              <textarea
                rows={2}
                value={editPayload.tailored_summary || ""}
                onChange={(e) => setEditPayload((prev) => ({ ...prev, tailored_summary: e.target.value }))}
                className="mt-1.5 w-full rounded-lg border border-slate-300 bg-transparent p-2 text-xs dark:border-slate-700"
              />
            </div>
          )}

          {/* Work Experience Bullet Editors */}
          {(editPayload.experiences || []).map((exp, ei) => (
            <div key={ei} className="space-y-2 rounded-xl border border-slate-200 bg-white p-3 dark:border-slate-800 dark:bg-slate-900">
              <div className="flex items-center justify-between text-xs">
                <strong>
                  {exp.title} — {exp.company}
                </strong>
                <button
                  type="button"
                  onClick={() =>
                    setEditPayload((prev) => {
                      const exps = [...(prev.experiences || [])];
                      exps[ei] = {
                        ...exps[ei],
                        bullets: [
                          ...exps[ei].bullets,
                          { source_node_id: exp.source_node_id, original_text: "", text: "", added_keywords: [] },
                        ],
                      };
                      return { ...prev, experiences: exps };
                    })
                  }
                  className="inline-flex items-center gap-1 text-[11px] font-semibold text-indigo-600 hover:underline"
                >
                  <Plus className="h-3 w-3" /> Add Bullet
                </button>
              </div>
              {exp.bullets.map((b, bi) => {
                const key = `experience-${ei}-${bi}`;
                return (
                  <div key={bi} className="space-y-1.5">
                    <div className="flex items-start gap-2">
                      <textarea
                        rows={2}
                        value={b.text}
                        onChange={(e) => applyBulletText("experience", ei, bi, e.target.value)}
                        className="flex-1 rounded-lg border border-slate-300 bg-transparent p-2 text-xs dark:border-slate-700"
                      />
                      <button
                        type="button"
                        onClick={() => requestBulletRewrite("experience", ei, bi)}
                        disabled={rewritingKey === key}
                        title="AI Rewrite Bullet (3 grounded options)"
                        className="inline-flex shrink-0 items-center gap-1 rounded-lg border border-indigo-200 bg-indigo-50 px-2.5 py-1.5 text-[11px] font-semibold text-indigo-700 hover:bg-indigo-100 dark:border-indigo-900 dark:bg-indigo-950/60 dark:text-indigo-300"
                      >
                        {rewritingKey === key ? (
                          <Loader2 className="h-3 w-3 animate-spin" />
                        ) : (
                          <Sparkles className="h-3 w-3" />
                        )}
                        Rewrite
                      </button>
                    </div>
                    {rewriteVariants[key] && (
                      <div className="space-y-1 rounded-lg bg-indigo-50/60 p-2 text-[11px] dark:bg-indigo-950/30">
                        <div className="font-semibold text-indigo-700 dark:text-indigo-300">
                          Pick a grounded variant:
                        </div>
                        {rewriteVariants[key].map((v, vi) => (
                          <button
                            key={vi}
                            type="button"
                            onClick={() => {
                              applyBulletText("experience", ei, bi, v);
                              setRewriteVariants((prev) => {
                                const next = { ...prev };
                                delete next[key];
                                return next;
                              });
                            }}
                            className="block w-full rounded-md bg-white px-2.5 py-1.5 text-left hover:bg-indigo-100 dark:bg-slate-900 dark:hover:bg-indigo-900/50"
                          >
                            {v}
                          </button>
                        ))}
                      </div>
                    )}
                  </div>
                );
              })}
            </div>
          ))}

          {/* Project Bullet Editors */}
          {(editPayload.projects || []).map((proj, pi) => (
            <div key={pi} className="space-y-2 rounded-xl border border-slate-200 bg-white p-3 dark:border-slate-800 dark:bg-slate-900">
              <div className="flex items-center justify-between text-xs">
                <strong>{proj.name}</strong>
                <button
                  type="button"
                  onClick={() =>
                    setEditPayload((prev) => {
                      const projs = [...(prev.projects || [])];
                      projs[pi] = {
                        ...projs[pi],
                        bullets: [
                          ...projs[pi].bullets,
                          { source_node_id: proj.source_node_id, original_text: "", text: "", added_keywords: [] },
                        ],
                      };
                      return { ...prev, projects: projs };
                    })
                  }
                  className="inline-flex items-center gap-1 text-[11px] font-semibold text-indigo-600 hover:underline"
                >
                  <Plus className="h-3 w-3" /> Add Bullet
                </button>
              </div>
              {proj.bullets.map((b, bi) => {
                const key = `project-${pi}-${bi}`;
                return (
                  <div key={bi} className="space-y-1.5">
                    <div className="flex items-start gap-2">
                      <textarea
                        rows={2}
                        value={b.text}
                        onChange={(e) => applyBulletText("project", pi, bi, e.target.value)}
                        className="flex-1 rounded-lg border border-slate-300 bg-transparent p-2 text-xs dark:border-slate-700"
                      />
                      <button
                        type="button"
                        onClick={() => requestBulletRewrite("project", pi, bi)}
                        disabled={rewritingKey === key}
                        className="inline-flex shrink-0 items-center gap-1 rounded-lg border border-indigo-200 bg-indigo-50 px-2.5 py-1.5 text-[11px] font-semibold text-indigo-700 hover:bg-indigo-100 dark:border-indigo-900 dark:bg-indigo-950/60 dark:text-indigo-300"
                      >
                        {rewritingKey === key ? (
                          <Loader2 className="h-3 w-3 animate-spin" />
                        ) : (
                          <Sparkles className="h-3 w-3" />
                        )}
                        Rewrite
                      </button>
                    </div>
                    {rewriteVariants[key] && (
                      <div className="space-y-1 rounded-lg bg-indigo-50/60 p-2 text-[11px] dark:bg-indigo-950/30">
                        <div className="font-semibold text-indigo-700 dark:text-indigo-300">
                          Pick a grounded variant:
                        </div>
                        {rewriteVariants[key].map((v, vi) => (
                          <button
                            key={vi}
                            type="button"
                            onClick={() => {
                              applyBulletText("project", pi, bi, v);
                              setRewriteVariants((prev) => {
                                const next = { ...prev };
                                delete next[key];
                                return next;
                              });
                            }}
                            className="block w-full rounded-md bg-white px-2.5 py-1.5 text-left hover:bg-indigo-100 dark:bg-slate-900 dark:hover:bg-indigo-900/50"
                          >
                            {v}
                          </button>
                        ))}
                      </div>
                    )}
                  </div>
                );
              })}
            </div>
          ))}
        </div>
      ) : viewMode === "diff" ? (
        <div className="max-h-[680px] space-y-2.5 overflow-y-auto rounded-2xl border border-slate-200 bg-slate-50 p-4 dark:border-slate-800 dark:bg-slate-950/60">
          {(kit.diff ?? []).length === 0 ? (
            <div className="text-xs text-slate-500">No bullet diffs recorded for this kit.</div>
          ) : (
            (kit.diff ?? []).map((item, idx) => (
              <div
                key={idx}
                className="rounded-xl border border-slate-200 bg-white p-3 text-xs dark:border-slate-800 dark:bg-slate-900"
              >
                <div className="flex items-center justify-between gap-2">
                  <span className="font-semibold text-indigo-600 dark:text-indigo-400">{item.citation_label}</span>
                  {item.added_keywords.length > 0 && (
                    <span className="rounded-full bg-emerald-100 px-2 py-0.5 text-[10px] font-semibold text-emerald-800 dark:bg-emerald-950 dark:text-emerald-300">
                      Keywords: {item.added_keywords.join(", ")}
                    </span>
                  )}
                </div>
                {item.original_text && (
                  <p className="mt-1.5 text-slate-400 line-through">{item.original_text}</p>
                )}
                <p className="mt-1 font-medium text-slate-800 dark:text-slate-100">
                  {item.tailored_text.replace(/\*\*/g, "")}
                </p>
              </div>
            ))
          )}
        </div>
      ) : (
        <div className="space-y-3 rounded-2xl border border-slate-200 bg-slate-50 p-4 dark:border-slate-800 dark:bg-slate-950/60">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div className="text-xs text-slate-500">
              Grounded automatically on this job&apos;s <strong>full JD</strong> and your <strong>tailored resume</strong>.
            </div>
            <div className="flex flex-wrap items-center gap-2">
              <select
                value={clTone}
                onChange={(e) => setClTone(e.target.value as "confident" | "professional" | "friendly")}
                className="rounded-full border border-slate-300 bg-white px-3 py-1 text-xs font-medium dark:border-slate-700 dark:bg-slate-900"
              >
                <option value="confident">Confident</option>
                <option value="professional">Professional</option>
                <option value="friendly">Friendly</option>
              </select>
              <button
                type="button"
                onClick={generateCoverLetter}
                disabled={writingCl}
                className="btn-brand inline-flex items-center gap-1.5 rounded-full px-4 py-1.5 text-xs font-semibold text-white"
              >
                {writingCl ? <Loader2 className="h-3.5 w-3.5 animate-spin" /> : <Sparkles className="h-3.5 w-3.5" />}
                {writingCl ? "Writing..." : coverLetter ? "Regenerate" : "Write Cover Letter"}
              </button>
              {coverLetter && (
                <>
                  <button
                    type="button"
                    onClick={() => downloadCoverLetter("pdf")}
                    className="inline-flex items-center gap-1 rounded-full bg-indigo-600 px-3 py-1.5 text-xs font-semibold text-white hover:bg-indigo-500"
                  >
                    <Download className="h-3.5 w-3.5" /> PDF
                  </button>
                  <button
                    type="button"
                    onClick={() => downloadCoverLetter("docx")}
                    className="inline-flex items-center gap-1 rounded-full border border-slate-300 bg-white px-3 py-1.5 text-xs font-semibold hover:bg-slate-50 dark:border-slate-700 dark:bg-slate-900"
                  >
                    <Download className="h-3.5 w-3.5" /> DOCX
                  </button>
                  <button
                    type="button"
                    onClick={copyCoverLetter}
                    className="inline-flex items-center gap-1 rounded-full border border-slate-300 bg-white px-3 py-1.5 text-xs font-semibold hover:bg-slate-50 dark:border-slate-700 dark:bg-slate-900"
                  >
                    {copiedCl ? <Check className="h-3.5 w-3.5 text-emerald-600" /> : <Copy className="h-3.5 w-3.5" />}
                    {copiedCl ? "Copied" : "Copy"}
                  </button>
                  <button
                    type="button"
                    onClick={() => setClEditing((v) => !v)}
                    className="inline-flex items-center gap-1 rounded-full border border-slate-300 bg-white px-3 py-1.5 text-xs font-semibold hover:bg-slate-50 dark:border-slate-700 dark:bg-slate-900"
                  >
                    {clEditing ? <Eye className="h-3.5 w-3.5" /> : <Pencil className="h-3.5 w-3.5" />}
                    {clEditing ? "Preview" : "Edit"}
                  </button>
                </>
              )}
            </div>
          </div>

          {clError && (
            <div className="rounded-xl bg-rose-50 px-3.5 py-2 text-xs font-medium text-rose-700 dark:bg-rose-950/50 dark:text-rose-300">
              {clError}
            </div>
          )}

          {coverLetter ? (
            clEditing || !clHtml ? (
              <div className="space-y-2">
                <textarea
                  rows={16}
                  value={coverLetter}
                  onChange={(e) => setCoverLetter(e.target.value)}
                  className="w-full rounded-xl border border-slate-200 bg-white p-4 font-serif text-sm leading-relaxed text-slate-800 dark:border-slate-700 dark:bg-slate-900 dark:text-slate-100"
                />
                <div className="flex justify-end">
                  <button
                    type="button"
                    onClick={saveCoverLetterEdits}
                    disabled={savingCl}
                    className="inline-flex items-center gap-1.5 rounded-full bg-emerald-600 px-4 py-1.5 text-xs font-semibold text-white hover:bg-emerald-500"
                  >
                    {savingCl ? <Loader2 className="h-3.5 w-3.5 animate-spin" /> : <Save className="h-3.5 w-3.5" />}
                    {savingCl ? "Saving..." : "Save & Update PDF"}
                  </button>
                </div>
              </div>
            ) : (
              <div className="overflow-hidden rounded-xl border border-slate-200 bg-white shadow-xs dark:border-slate-700">
                <iframe
                  title={`Cover Letter — ${kit.role} at ${kit.company}`}
                  srcDoc={clHtml}
                  className={`w-full bg-white ${compact ? "h-[620px]" : "h-[760px]"}`}
                />
              </div>
            )
          ) : (
            <div className="rounded-xl border border-dashed border-slate-300 py-14 text-center text-xs text-slate-500 dark:border-slate-700">
              Click <strong>Write Cover Letter</strong> to generate a formal 1-page cover letter (Date · Hiring Manager
              · Re: Role · 4 paragraphs · Sincerely) ready for PDF/DOCX export.
            </div>
          )}
        </div>
      )}
    </div>
  );
}
