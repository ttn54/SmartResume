"use client";

import Link from "next/link";
import { useEffect, useMemo, useRef, useState } from "react";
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
  RotateCcw,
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
    certifications?: string[];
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
  download_count?: number;
  last_viewed_at: string | null;
  public_path: string;
  analytics?: {
    download_count?: number;
    daily_views?: Record<string, number>;
    referrers?: Record<string, number>;
    devices?: Record<string, number>;
    recent_events?: Array<{
      ts: string;
      type: "view" | "pdf_download";
      source: string;
      device: string;
    }>;
  };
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

export function ScaledLetterPreview({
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
        <div className="flex items-center justify-between rounded-xl bg-zinc-100 px-3 py-1.5 text-[11px] dark:bg-zinc-800/80">
          <span className="font-medium text-zinc-600 dark:text-zinc-300">
            {fitMode === "fit" ? "1-Page Fit View" : "Readable Scroll View"}
          </span>
          <button
            type="button"
            onClick={() => setFitMode((m) => (m === "fit" ? "scroll" : "fit"))}
            className="inline-flex items-center gap-1 rounded-full bg-white px-2.5 py-0.5 font-semibold text-indigo-600 shadow-2xs dark:bg-[#111114] dark:text-indigo-400"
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
        className="relative overflow-hidden rounded-xl border border-zinc-200 bg-zinc-100/80 p-2 sm:p-3 dark:border-zinc-800 dark:bg-[#09090b]"
        style={isNarrow && fitMode === "fit" ? { height: `${scaledH + 16}px` } : undefined}
      >
        {loading && (
          <div className="absolute inset-0 z-10 flex items-center justify-center bg-white/85 text-xs font-medium text-zinc-600 dark:bg-zinc-950/85 dark:text-zinc-300">
            <Loader2 className="mr-2 h-4 w-4 animate-spin text-zinc-900 dark:text-white" /> Rendering {templateName} preview...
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
            className="block rounded-md border border-zinc-200/80 bg-white shadow-sm"
          />
        ) : (
          <iframe
            title={title}
            srcDoc={htmlDoc}
            className={`mx-auto block w-full max-w-[832px] rounded-md border border-zinc-200/80 bg-white shadow-md dark:border-zinc-700/60 ${compact ? "h-[64vh] min-h-[480px] lg:h-[680px]" : "h-[74vh] min-h-[560px] lg:h-[860px]"}`}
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
  const [showStudyChecklist, setShowStudyChecklist] = useState(
    kit.payload?.tailor_mode === "stretch" && Boolean(kit.payload?.study_checklist?.length)
  );
  const [retailoringMode, setRetailoringMode] = useState(false);
  const [customSlug, setCustomSlug] = useState("");
  const [hostBusy, setHostBusy] = useState(false);
  const [hostError, setHostError] = useState("");
  const [copiedHostLink, setCopiedHostLink] = useState(false);
  const [actionError, setActionError] = useState("");

  // Inline Tailored Resume Editor state
  const [editPayload, setEditPayload] = useState<KitSummary["payload"]>(kit.payload);
  const [localMatchedSkills, setLocalMatchedSkills] = useState<string[]>(kit.matched_skills || []);
  const [showSummary, setShowSummary] = useState<boolean>(kit.style_options?.show_summary !== false);
  const [accentColor, setAccentColor] = useState<string>(kit.style_options?.accent_color || "");
  const [savingPayload, setSavingPayload] = useState(false);
  const [editMsg, setEditMsg] = useState("");
  const [editIsError, setEditIsError] = useState(false);
  const [rewritingKey, setRewritingKey] = useState<string | null>(null);
  const [rewriteVariants, setRewriteVariants] = useState<Record<string, string[]>>({});
  const [rewriteInstruction, setRewriteInstruction] = useState("");

  const savedEditSnapshot = useMemo(
    () =>
      JSON.stringify({
        payload: kit.payload,
        showSummary: kit.style_options?.show_summary !== false,
        accentColor: kit.style_options?.accent_color || "",
      }),
    [kit.payload, kit.style_options]
  );

  const isEditDirty = useMemo(
    () =>
      JSON.stringify({
        payload: editPayload,
        showSummary,
        accentColor,
      }) !== savedEditSnapshot,
    [editPayload, showSummary, accentColor, savedEditSnapshot]
  );

  useEffect(() => {
    if (!isEditDirty || typeof window === "undefined") return;
    const onBeforeUnload = (e: BeforeUnloadEvent) => {
      e.preventDefault();
      e.returnValue = "";
    };
    window.addEventListener("beforeunload", onBeforeUnload);
    return () => window.removeEventListener("beforeunload", onBeforeUnload);
  }, [isEditDirty]);

  const revertPayloadEdits = () => {
    setEditPayload(kit.payload);
    setShowSummary(kit.style_options?.show_summary !== false);
    setAccentColor(kit.style_options?.accent_color || "");
    setRewriteVariants({});
    setEditMsg("");
    setEditIsError(false);
  };

  const switchViewMode = (nextMode: "preview" | "edit" | "diff" | "cover_letter") => {
    if (
      viewMode === "edit" &&
      nextMode !== "edit" &&
      isEditDirty &&
      !window.confirm("You have unsaved resume edits. Switch tabs anyway? (Your draft stays until you switch resumes.)")
    ) {
      return;
    }
    setViewMode(nextMode);
  };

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
    setLocalMatchedSkills(kit.matched_skills || []);
    setShowSummary(kit.style_options?.show_summary !== false);
    setAccentColor(kit.style_options?.accent_color || "");
    setShowStudyChecklist(
      kit.payload?.tailor_mode === "stretch" && Boolean(kit.payload?.study_checklist?.length)
    );
    setRewriteVariants({});
    setEditMsg("");
    setEditIsError(false);
    setHostError("");
    setActionError("");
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
  }, [kit.id, kit.template_name, kit.cover_letter_text, kit.payload, kit.style_options, kit.matched_skills]);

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

  const handleToggleTailorMode = async () => {
    const currentMode = editPayload?.tailor_mode || "grounded";
    const nextMode: "grounded" | "stretch" = currentMode === "stretch" ? "grounded" : "stretch";
    setRetailoringMode(true);
    setActionError("");
    try {
      const updated = await apiFetch<KitSummary>(`/api/v1/kits/${kit.id}/retailor`, {
        method: "POST",
        body: JSON.stringify({ tailor_mode: nextMode }),
      });
      setEditPayload(updated.payload);
      setLocalMatchedSkills(updated.matched_skills || []);
      setShowStudyChecklist(
        nextMode === "stretch" && Boolean(updated.payload?.study_checklist?.length)
      );
      setPreviewRev((r) => r + 1);
      onKitUpdated?.(updated);
    } catch (err) {
      setActionError(err instanceof Error ? err.message : "Failed to switch tailoring mode");
    } finally {
      setRetailoringMode(false);
    }
  };

  const downloadFormat = async (fmt: "pdf" | "docx" | "txt" | "zip") => {
    setDownloading(fmt);
    setActionError("");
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
      if (fmt === "zip" && !coverLetter) {
        apiFetch<KitSummary>(`/api/v1/kits/${kit.id}`)
          .then((fresh) => {
            if (fresh.cover_letter_text) {
              setCoverLetter(fresh.cover_letter_text);
              loadCoverLetterHtml(kit.id);
              onKitUpdated?.(fresh);
            }
          })
          .catch(() => undefined);
      }
    } catch (err) {
      setActionError(err instanceof Error ? err.message : `Failed to download ${fmt.toUpperCase()}.`);
    } finally {
      setDownloading(null);
    }
  };

  const saveHostedSettings = async (updates: { is_public?: boolean; slug?: string; allow_download?: boolean }) => {
    setHostBusy(true);
    setHostError("");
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
    } catch (err) {
      setHostError(err instanceof Error ? err.message : "Failed to update hosted link settings.");
    } finally {
      setHostBusy(false);
    }
  };

  const copyHostedUrl = async () => {
    if (!hosted || typeof window === "undefined") return;
    const fullUrl = `${window.location.origin}/r/${hosted.slug}`;
    await navigator.clipboard.writeText(fullUrl);
    setCopiedHostLink(true);
    setTimeout(() => setCopiedHostLink(false), 1800);
  };

  const savePayloadEdits = async () => {
    setSavingPayload(true);
    setEditMsg("");
    setEditIsError(false);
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
      setLocalMatchedSkills(updated.matched_skills || []);
      onKitUpdated?.(updated);
      setPreviewRev((r) => r + 1);
      setEditMsg(`Saved! Updated PDF, DOCX & live ATS score (${updated.payload.ats_score_after}).`);
    } catch (err) {
      setEditIsError(true);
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
    setActionError("");
    try {
      const updated = await apiFetch<KitSummary>(`/api/v1/kits/${kit.id}/payload`, {
        method: "PATCH",
        body: JSON.stringify({
          payload: nextPayload,
          style_options: { show_summary: showSummary, accent_color: accentColor },
        }),
      });
      setEditPayload(updated.payload);
      setLocalMatchedSkills(updated.matched_skills || []);
      onKitUpdated?.(updated);
      setPreviewRev((r) => r + 1);
    } catch (err) {
      setActionError(err instanceof Error ? err.message : "Could not update skill on resume.");
      setEditPayload(editPayload);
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
    const currentBullet =
      section === "experience"
        ? editPayload.experiences?.[itemIndex]?.bullets?.[bulletIndex]?.text || ""
        : editPayload.projects?.[itemIndex]?.bullets?.[bulletIndex]?.text || "";
    setRewritingKey(key);
    setEditIsError(false);
    try {
      const res = await apiFetch<{ variants: string[] }>(`/api/v1/kits/${kit.id}/rewrite-bullet`, {
        method: "POST",
        body: JSON.stringify({
          section,
          item_index: itemIndex,
          bullet_index: bulletIndex,
          instruction: rewriteInstruction,
          bullet_text: currentBullet.trim() || undefined,
        }),
      });
      setRewriteVariants((prev) => ({ ...prev, [key]: res.variants }));
    } catch (err) {
      setEditIsError(true);
      setEditMsg(err instanceof Error ? err.message : "Could not rewrite bullet.");
    } finally {
      setRewritingKey(null);
    }
  };

  const removeBullet = (
    section: "experience" | "project",
    itemIndex: number,
    bulletIndex: number
  ) => {
    setEditPayload((prev) => {
      if (section === "experience") {
        const exps = (prev.experiences || []).map((e, i) =>
          i === itemIndex ? { ...e, bullets: e.bullets.filter((_, j) => j !== bulletIndex) } : e
        );
        return { ...prev, experiences: exps };
      }
      const projs = (prev.projects || []).map((p, i) =>
        i === itemIndex ? { ...p, bullets: p.bullets.filter((_, j) => j !== bulletIndex) } : p
      );
      return { ...prev, projects: projs };
    });
  };

  const updateSkillCategory = (category: string, rawCsv: string) => {
    const items = rawCsv
      .split(",")
      .map((s) => s.trim())
      .filter(Boolean);
    setEditPayload((prev) => ({
      ...prev,
      skills_by_category: {
        ...(prev.skills_by_category || {}),
        [category]: items,
      },
    }));
  };

  const addKeywordToSkills = (keyword: string) => {
    setEditPayload((prev) => {
      const cats = { ...(prev.skills_by_category || {}) };
      const existingAll = Object.values(cats).flat().map((s) => s.toLowerCase());
      if (existingAll.includes(keyword.toLowerCase())) return prev;
      const firstKey = Object.keys(cats)[0] || "Technical Skills";
      cats[firstKey] = [...(cats[firstKey] || []), keyword];
      return {
        ...prev,
        skills_by_category: cats,
        missing_skills: (prev.missing_skills || []).filter((k) => k.toLowerCase() !== keyword.toLowerCase()),
      };
    });
    setEditIsError(false);
    setEditMsg(`Added "${keyword}" to Skills - click "Save & Update PDF" to re-score ATS.`);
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
      <div className="flex flex-wrap items-start justify-between gap-3 border-b border-zinc-200/80 pb-3 dark:border-zinc-800">
        <div className="min-w-0">
          <div className="flex flex-wrap items-center gap-2">
            <h3 className="text-[15px] font-semibold tracking-tight text-zinc-950 dark:text-white">
              {kit.role} <span className="font-normal text-zinc-400">at</span> {kit.company}
            </h3>
            <span className="rounded-md border border-emerald-500/30 bg-emerald-500/10 px-2 py-0.5 font-mono-code text-[11px] font-semibold tabular-nums text-emerald-700 dark:text-emerald-400">
              ATS {editPayload?.ats_score_before ?? 0} → {editPayload?.ats_score_after ?? 0}
            </span>
            <button
              type="button"
              onClick={handleToggleTailorMode}
              disabled={retailoringMode}
              title="Click to re-tailor this resume between 100% Grounded and Stretch + Study Guide mode"
              className={`inline-flex items-center gap-1 rounded-md border px-2 py-0.5 text-[11px] font-medium transition disabled:opacity-60 ${
                editPayload?.tailor_mode === "stretch"
                  ? "border-amber-500/40 bg-amber-500/15 text-amber-700 hover:bg-amber-500/25 dark:text-amber-300"
                  : "border-zinc-200 bg-zinc-50 text-zinc-600 hover:border-amber-400/50 hover:text-amber-700 dark:border-zinc-700 dark:bg-zinc-900 dark:text-zinc-300 dark:hover:text-amber-300"
              }`}
            >
              {retailoringMode && <Loader2 className="h-3 w-3 animate-spin" />}
              {retailoringMode
                ? "Re-tailoring..."
                : editPayload?.tailor_mode === "stretch"
                  ? "Stretch + Study"
                  : "Grounded (Enable Stretch)"}
            </button>
            {kit.ai_powered === false && (
              <span
                title="AI provider was unavailable or rate-limited; deterministic fallback was used."
                className="rounded-md border border-rose-500/30 bg-rose-500/10 px-2 py-0.5 text-[10px] font-medium text-rose-700 dark:text-rose-300"
              >
                Offline fallback
              </span>
            )}
          </div>
          {editPayload?.missing_skills?.length > 0 && (
            <div className="mt-1 truncate text-[11px] text-zinc-500 dark:text-zinc-400">
              Unverified JD keywords kept off resume: {editPayload.missing_skills.slice(0, 5).join(", ")}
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
              className={`inline-flex items-center gap-1 rounded-lg px-2.5 py-1.5 text-xs font-medium uppercase transition ${
                fmt === "pdf"
                  ? "bg-zinc-950 text-white hover:bg-zinc-800 dark:bg-white dark:text-zinc-950 dark:hover:bg-zinc-200"
                  : "border border-zinc-300 bg-white text-zinc-700 hover:bg-zinc-50 dark:border-zinc-700 dark:bg-zinc-900 dark:text-zinc-200 dark:hover:bg-zinc-800"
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
            title="Download Resume PDF + DOCX + Cover Letter PDF + DOCX + Screening Answers"
            className="inline-flex items-center gap-1 rounded-lg border border-zinc-300 bg-white px-2.5 py-1.5 text-xs font-medium text-zinc-800 transition hover:bg-zinc-50 dark:border-zinc-700 dark:bg-zinc-900 dark:text-zinc-200 dark:hover:bg-zinc-800"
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
            className={`inline-flex items-center gap-1 rounded-lg px-2.5 py-1.5 text-xs font-medium transition ${
              hosted?.is_public
                ? "border border-emerald-300 bg-emerald-50 text-emerald-800 hover:bg-emerald-100 dark:border-emerald-800 dark:bg-emerald-950/60 dark:text-emerald-300"
                : "border border-zinc-300 bg-white text-zinc-700 hover:bg-zinc-50 dark:border-zinc-700 dark:bg-zinc-900 dark:text-zinc-200 dark:hover:bg-zinc-800"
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
              className="inline-flex items-center gap-1 rounded-lg border border-zinc-200 bg-white px-2 py-1.5 text-xs font-medium text-zinc-500 hover:border-rose-300 hover:bg-rose-50 hover:text-rose-600 dark:border-zinc-800 dark:bg-zinc-900 dark:text-zinc-400 dark:hover:border-rose-900 dark:hover:bg-rose-950/40"
            >
              {deleting ? <Loader2 className="h-3.5 w-3.5 animate-spin" /> : <Trash2 className="h-3.5 w-3.5" />}
            </button>
          )}
        </div>
      </div>

      {/* Study Before Interview Checklist - Auto-expanded in Stretch Mode! */}
      {editPayload?.study_checklist && editPayload.study_checklist.length > 0 ? (
        <div className="rounded-xl border border-amber-500/30 bg-amber-500/5 px-3.5 py-2.5 text-xs dark:border-amber-500/20 dark:bg-amber-950/15">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div className="flex items-center gap-2 font-medium text-zinc-800 dark:text-zinc-200">
              <BookOpen className="h-3.5 w-3.5 text-amber-600 dark:text-amber-400" />
              <span>Study Before Interview</span>
              <span className="font-mono-code text-[11px] text-zinc-500">
                {editPayload.study_checklist.filter((i) => i.included_on_resume).length} on resume ·{" "}
                {editPayload.study_checklist.filter((i) => !i.included_on_resume).length} study only
              </span>
            </div>
            <button
              type="button"
              onClick={() => setShowStudyChecklist((v) => !v)}
              className="rounded-md border border-zinc-200 bg-white px-2.5 py-1 text-[11px] font-medium text-zinc-700 hover:bg-zinc-100 dark:border-zinc-700 dark:bg-zinc-900 dark:text-zinc-300 dark:hover:bg-zinc-800"
            >
              {showStudyChecklist ? "Collapse" : "Expand Guide"}
            </button>
          </div>
          {showStudyChecklist && (
            <div className="mt-3 grid gap-2 sm:grid-cols-2">
              {editPayload.study_checklist.map((item) => {
                const onPdf = Boolean(item.included_on_resume);
                return (
                  <div
                    key={item.skill}
                    className="rounded-lg border border-zinc-200 bg-white p-2.5 dark:border-zinc-800 dark:bg-[#111114]"
                  >
                    <div className="flex items-center justify-between gap-2">
                      <span className="font-semibold text-zinc-900 dark:text-zinc-100">{item.skill}</span>
                      <button
                        type="button"
                        disabled={savingPayload}
                        onClick={() => toggleStudySkillOnResume(item.skill, item.category)}
                        className={`rounded-md px-2 py-0.5 text-[10px] font-medium transition ${
                          onPdf
                            ? "border border-emerald-500/30 bg-emerald-500/10 text-emerald-700 hover:border-rose-500/30 hover:bg-rose-500/10 hover:text-rose-600 dark:text-emerald-400"
                            : "border border-zinc-300 bg-zinc-50 text-zinc-700 hover:border-zinc-500 dark:border-zinc-700 dark:bg-zinc-900 dark:text-zinc-300"
                        }`}
                      >
                        {onPdf ? "✓ On Resume" : "+ Add to Resume"}
                      </button>
                    </div>
                    {item.study_focus && (
                      <p className="mt-1 text-[11px] leading-relaxed text-zinc-500 dark:text-zinc-400">
                        {item.study_focus}
                      </p>
                    )}
                  </div>
                );
              })}
            </div>
          )}
        </div>
      ) : editPayload?.tailor_mode === "stretch" ? (
        <div className="flex items-center gap-2 rounded-xl border border-amber-500/25 bg-amber-500/5 px-3.5 py-2 text-xs text-amber-800 dark:text-amber-300">
          <BookOpen className="h-3.5 w-3.5 shrink-0" />
          <span>Stretch + Study mode active - your verified profile already covers all detected JD keywords for this role.</span>
        </div>
      ) : null}

      {actionError && (
        <div className="rounded-xl bg-rose-50 px-3.5 py-2 text-xs font-medium text-rose-700 dark:bg-rose-950/50 dark:text-rose-300">
          {actionError}
        </div>
      )}

      {/* Hosted Link & Recruiter Analytics Bar */}
      {showHostPanel && hosted && (
        <div className="space-y-3 rounded-xl border border-emerald-200 bg-emerald-50/60 p-3.5 text-xs dark:border-emerald-900 dark:bg-emerald-950/30">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div className="flex flex-wrap items-center gap-2">
              <Link
                href={`/r/${hosted.slug}`}
                target="_blank"
                className="font-bold text-emerald-700 underline dark:text-emerald-300"
              >
                /r/{hosted.slug}
              </Link>
              <button
                type="button"
                onClick={copyHostedUrl}
                className="inline-flex items-center gap-1 rounded-full border border-emerald-300 bg-white px-2.5 py-0.5 text-[11px] font-semibold text-emerald-700 hover:bg-emerald-50 dark:border-emerald-800 dark:bg-[#111114] dark:text-emerald-300"
              >
                {copiedHostLink ? <Check className="h-3 w-3" /> : <Copy className="h-3 w-3" />}
                {copiedHostLink ? "Copied Link!" : "Copy Link"}
              </button>
              <span
                className={`rounded-full px-2 py-0.5 text-[10px] font-bold uppercase ${
                  hosted.is_public
                    ? "bg-emerald-600 text-white"
                    : "bg-slate-200 text-zinc-600 dark:bg-zinc-800 dark:text-zinc-300"
                }`}
              >
                {hosted.is_public ? "Public" : "Private"}
              </span>
            </div>
            <div className="flex flex-wrap items-center gap-2">
              <input
                value={customSlug}
                onChange={(e) => setCustomSlug(e.target.value)}
                placeholder="custom-slug"
                className="w-36 rounded-lg border border-zinc-300 bg-white px-2 py-1 text-xs dark:border-zinc-700 dark:bg-[#111114]"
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
                className="rounded-full bg-zinc-950 px-3 py-1 text-[11px] font-medium text-white disabled:opacity-50 dark:bg-white dark:text-zinc-950"
              >
                Save Slug
              </button>
              <button
                type="button"
                disabled={hostBusy}
                onClick={() => saveHostedSettings({ is_public: !hosted.is_public })}
                className="rounded-full border border-zinc-300 bg-white px-3 py-1 text-[11px] font-semibold disabled:opacity-50 dark:border-zinc-700 dark:bg-[#111114]"
              >
                {hosted.is_public ? "Make Private" : "Publish"}
              </button>
            </div>
          </div>

          {hostError && (
            <div className="rounded-lg bg-rose-50 px-2.5 py-1.5 text-[11px] font-medium text-rose-700 dark:bg-rose-950/60 dark:text-rose-300">
              {hostError}
            </div>
          )}

          {/* Recruiter Analytics Breakdown */}
          {(() => {
            const analytics = hosted.analytics || {};
            const downloads = hosted.download_count ?? analytics.download_count ?? 0;
            const dailyEntries = Object.entries(analytics.daily_views || {}).slice(-7);
            const maxDay = Math.max(1, ...dailyEntries.map(([, c]) => Number(c) || 0));
            const referrerEntries = Object.entries(analytics.referrers || {}).sort((a, b) => b[1] - a[1]);
            const deviceEntries = Object.entries(analytics.devices || {}).sort((a, b) => b[1] - a[1]);
            const recentEvents = (analytics.recent_events || []).slice(0, 5);

            return (
              <div className="grid gap-2.5 border-t border-emerald-200/70 pt-2.5 dark:border-emerald-900/60 sm:grid-cols-3">
                <div className="rounded-lg bg-white/90 p-2.5 dark:bg-[#111114]/90">
                  <div className="text-[10px] font-bold uppercase tracking-wide text-zinc-500">Engagement</div>
                  <div className="mt-1 flex items-baseline gap-3">
                    <div>
                      <span className="text-lg font-extrabold text-zinc-950 dark:text-white">{hosted.view_count}</span>
                      <span className="ml-1 text-[11px] text-zinc-500">views</span>
                    </div>
                    <div>
                      <span className="text-lg font-extrabold text-indigo-600 dark:text-indigo-400">{downloads}</span>
                      <span className="ml-1 text-[11px] text-zinc-500">PDFs</span>
                    </div>
                  </div>
                  <div className="mt-1 text-[10px] text-zinc-500">
                    {hosted.last_viewed_at
                      ? `Last viewed ${new Date(hosted.last_viewed_at).toLocaleString()}`
                      : "Share this link on LinkedIn or emails to track recruiter views."}
                  </div>
                  {dailyEntries.length > 0 && (
                    <div className="mt-2 flex h-7 items-end gap-1" title="Daily views (last 7 active days)">
                      {dailyEntries.map(([day, cnt]) => (
                        <div key={day} className="flex flex-1 flex-col items-center gap-0.5">
                          <div
                            className="w-full rounded-t bg-emerald-500/80"
                            style={{ height: `${Math.max(4, Math.round((Number(cnt) / maxDay) * 24))}px` }}
                            title={`${day}: ${cnt} views`}
                          />
                        </div>
                      ))}
                    </div>
                  )}
                </div>

                <div className="rounded-lg bg-white/90 p-2.5 dark:bg-[#111114]/90">
                  <div className="text-[10px] font-bold uppercase tracking-wide text-zinc-500">
                    Traffic Sources &amp; Devices
                  </div>
                  {referrerEntries.length > 0 ? (
                    <div className="mt-1.5 flex flex-wrap gap-1">
                      {referrerEntries.slice(0, 5).map(([src, cnt]) => (
                        <span
                          key={src}
                          className="rounded-full bg-emerald-50 px-2 py-0.5 text-[10px] font-semibold text-emerald-800 dark:bg-emerald-950/60 dark:text-emerald-300"
                        >
                          {src}: {cnt}
                        </span>
                      ))}
                    </div>
                  ) : (
                    <p className="mt-1 text-[10px] text-zinc-400">No referrer traffic recorded yet.</p>
                  )}
                  {deviceEntries.length > 0 && (
                    <div className="mt-1.5 flex flex-wrap gap-1">
                      {deviceEntries.map(([dev, cnt]) => (
                        <span
                          key={dev}
                          className="rounded-full bg-zinc-100 px-2 py-0.5 text-[10px] font-medium text-zinc-600 dark:bg-zinc-800 dark:text-zinc-300"
                        >
                          {dev}: {cnt}
                        </span>
                      ))}
                    </div>
                  )}
                </div>

                <div className="rounded-lg bg-white/90 p-2.5 dark:bg-[#111114]/90">
                  <div className="text-[10px] font-bold uppercase tracking-wide text-zinc-500">Recent Activity</div>
                  {recentEvents.length > 0 ? (
                    <ul className="mt-1 space-y-1 text-[10px] text-zinc-600 dark:text-zinc-300">
                      {recentEvents.map((ev, idx) => (
                        <li key={idx} className="flex items-center justify-between gap-1">
                          <span className="truncate font-medium">
                            {ev.type === "pdf_download" ? "⬇ PDF" : "👁 View"} · {ev.source} ({ev.device})
                          </span>
                          <span className="shrink-0 text-zinc-400">
                            {new Date(ev.ts).toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" })}
                          </span>
                        </li>
                      ))}
                    </ul>
                  ) : (
                    <p className="mt-1 text-[10px] text-zinc-400">Visits and PDF downloads appear here in real time.</p>
                  )}
                </div>
              </div>
            );
          })()}
        </div>
      )}

      {/* Live Template Switcher + View Mode Toggle */}
      <div className="flex flex-wrap items-center justify-between gap-2 rounded-xl border border-zinc-200 bg-zinc-50 p-2 dark:border-zinc-800 dark:bg-zinc-950/60">
        <div className="flex flex-wrap items-center gap-1">
          <span className="px-1.5 text-[11px] font-medium uppercase tracking-wider text-zinc-500">Layout:</span>
          {RESUME_TEMPLATES.map((tpl) => (
            <button
              key={tpl.id}
              type="button"
              onClick={() => handleSelectTemplate(tpl.id)}
              disabled={switchingTpl}
              className={`inline-flex items-center gap-1.5 rounded-md px-2.5 py-1 text-xs font-medium transition ${
                activeTemplate === tpl.id
                  ? "bg-zinc-950 text-white dark:bg-white dark:text-zinc-950"
                  : "bg-white text-zinc-600 hover:bg-zinc-100 dark:bg-zinc-900 dark:text-zinc-300 dark:hover:bg-zinc-800"
              }`}
            >
              <span className={`h-1.5 w-1.5 rounded-full ${tpl.accent}`} />
              {tpl.name}
            </button>
          ))}
        </div>

        <div className="flex flex-wrap items-center gap-0.5 rounded-lg border border-zinc-200 bg-white p-0.5 dark:border-zinc-800 dark:bg-zinc-900">
          <button
            type="button"
            onClick={() => switchViewMode("preview")}
            className={`inline-flex items-center gap-1 rounded-md px-2.5 py-1 text-xs font-medium ${
              viewMode === "preview"
                ? "bg-zinc-950 text-white dark:bg-white dark:text-zinc-950"
                : "text-zinc-500 hover:text-zinc-900 dark:hover:text-zinc-200"
            }`}
          >
            <Eye className="h-3 w-3" /> Preview
          </button>
          <button
            type="button"
            onClick={() => switchViewMode("edit")}
            className={`inline-flex items-center gap-1 rounded-md px-2.5 py-1 text-xs font-medium ${
              viewMode === "edit"
                ? "bg-zinc-950 text-white dark:bg-white dark:text-zinc-950"
                : "text-zinc-500 hover:text-zinc-900 dark:hover:text-zinc-200"
            }`}
          >
            <Edit3 className="h-3 w-3" /> Edit {isEditDirty ? "•" : ""}
          </button>
          <button
            type="button"
            onClick={() => switchViewMode("diff")}
            className={`inline-flex items-center gap-1 rounded-md px-2.5 py-1 text-xs font-medium ${
              viewMode === "diff"
                ? "bg-zinc-950 text-white dark:bg-white dark:text-zinc-950"
                : "text-zinc-500 hover:text-zinc-900 dark:hover:text-zinc-200"
            }`}
          >
            <GitCompare className="h-3 w-3" /> Diff ({kit.diff?.length ?? 0})
          </button>
          <button
            type="button"
            onClick={() => switchViewMode("cover_letter")}
            className={`inline-flex items-center gap-1 rounded-md px-2.5 py-1 text-xs font-medium ${
              viewMode === "cover_letter"
                ? "bg-zinc-950 text-white dark:bg-white dark:text-zinc-950"
                : "text-zinc-500 hover:text-zinc-900 dark:hover:text-zinc-200"
            }`}
          >
            <Wand2 className="h-3 w-3" /> Cover Letter {coverLetter ? "✓" : ""}
          </button>
        </div>
      </div>

      {/* Body: Live 1-Page Preview / Inline Visual Editor / Grounded Diff / Inline Cover Letter */}
      {viewMode === "preview" ? (
        <ScaledLetterPreview
          title={`Resume Preview - ${kit.role} at ${kit.company}`}
          htmlDoc={htmlDoc}
          compact={compact}
          loading={loadingPreview}
          templateName={activeTemplate}
        />
      ) : viewMode === "edit" ? (
        <div className="space-y-4 rounded-xl border border-zinc-200 bg-zinc-50 p-4 dark:border-zinc-800 dark:bg-[#09090b]/70">
          {/* Style & ATS Checklist Bar */}
          <div className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-zinc-200 bg-white p-3 dark:border-zinc-800 dark:bg-[#111114]">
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
                <span className="text-zinc-500">Accent:</span>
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
                className="w-60 rounded-lg border border-zinc-300 bg-transparent px-2.5 py-1 text-xs dark:border-zinc-700"
              />
            </div>
            <div className="flex flex-wrap items-center gap-2">
              {isEditDirty && (
                <>
                  <span className="rounded-full bg-amber-100 px-2.5 py-0.5 text-[11px] font-semibold text-amber-800 dark:bg-amber-950/70 dark:text-amber-300">
                    Unsaved edits
                  </span>
                  <button
                    type="button"
                    onClick={revertPayloadEdits}
                    className="inline-flex items-center gap-1 rounded-lg border border-zinc-200 px-2.5 py-1.5 text-xs font-medium text-zinc-600 hover:bg-zinc-50 dark:border-zinc-700 dark:text-zinc-300 dark:hover:bg-zinc-800"
                  >
                    <RotateCcw className="h-3.5 w-3.5" /> Revert
                  </button>
                </>
              )}
              <button
                type="button"
                onClick={savePayloadEdits}
                disabled={savingPayload}
                className="btn-brand inline-flex items-center gap-1.5 rounded-lg px-4 py-1.5 text-xs font-semibold text-white"
              >
                {savingPayload ? <Loader2 className="h-3.5 w-3.5 animate-spin" /> : <Save className="h-3.5 w-3.5" />}
                {savingPayload ? "Saving & Rescoring..." : "Save & Update PDF"}
              </button>
            </div>
          </div>

          {editMsg && (
            <div
              className={`rounded-xl px-3 py-2 text-xs font-medium ${
                editIsError
                  ? "bg-rose-50 text-rose-700 dark:bg-rose-950/50 dark:text-rose-300"
                  : "bg-emerald-50 text-emerald-800 dark:bg-emerald-950/50 dark:text-emerald-300"
              }`}
            >
              {editMsg}
            </div>
          )}

          {/* Live ATS Keyword Checklist */}
          <div className="grid gap-3 rounded-xl border border-zinc-200 bg-white p-3 text-xs dark:border-zinc-800 dark:bg-[#111114] md:grid-cols-2">
            <div>
              <div className="font-bold text-emerald-700 dark:text-emerald-400">
                Covered JD Keywords ({localMatchedSkills.length})
              </div>
              <div className="mt-1.5 flex flex-wrap gap-1">
                {localMatchedSkills.map((kw) => (
                  <span
                    key={kw}
                    className="inline-flex items-center gap-1 rounded-full bg-emerald-100 px-2 py-0.5 text-[11px] font-medium text-emerald-800 dark:bg-emerald-950 dark:text-emerald-300"
                  >
                    <CheckCircle2 className="h-3 w-3" /> {kw}
                  </span>
                ))}
                {localMatchedSkills.length === 0 && (
                  <span className="text-zinc-400">Save edits to recalculate live ATS keyword coverage.</span>
                )}
              </div>
            </div>
            <div>
              <div className="font-bold text-amber-700 dark:text-amber-400">
                Missing JD Keywords (Click to add only if true)
              </div>
              <div className="mt-1.5 flex flex-wrap gap-1">
                {(editPayload.missing_skills || []).map((kw) => (
                  <button
                    key={kw}
                    type="button"
                    onClick={() => addKeywordToSkills(kw)}
                    title={`Add "${kw}" to your Skills section (only if you genuinely know it)`}
                    className="inline-flex items-center gap-0.5 rounded-full bg-amber-50 px-2 py-0.5 text-[11px] font-medium text-amber-800 transition hover:bg-amber-200 dark:bg-amber-950/50 dark:text-amber-300 dark:hover:bg-amber-900/70"
                  >
                    <Plus className="h-2.5 w-2.5" /> {kw}
                  </button>
                ))}
                {(editPayload.missing_skills || []).length === 0 && (
                  <span className="text-emerald-600 dark:text-emerald-400">All major JD keywords covered!</span>
                )}
              </div>
            </div>
          </div>

          {/* Skills Category Editor */}
          {Object.keys(editPayload.skills_by_category || {}).length > 0 && (
            <div className="space-y-2 rounded-xl border border-zinc-200 bg-white p-3 dark:border-zinc-800 dark:bg-[#111114]">
              <div className="text-xs font-bold uppercase text-zinc-500">Skills (comma-separated per category)</div>
              <div className="grid gap-2 md:grid-cols-2">
                {Object.entries(editPayload.skills_by_category || {}).map(([cat, sks]) => (
                  <div key={cat}>
                    <label className="text-[11px] font-semibold text-zinc-600 dark:text-zinc-300">{cat}</label>
                    <input
                      value={sks.join(", ")}
                      onChange={(e) => updateSkillCategory(cat, e.target.value)}
                      className="mt-0.5 w-full rounded-lg border border-zinc-300 bg-transparent px-2.5 py-1.5 text-xs dark:border-zinc-700"
                    />
                  </div>
                ))}
              </div>
            </div>
          )}

          {/* Summary Editor */}
          {showSummary && (
            <div className="rounded-xl border border-zinc-200 bg-white p-3 dark:border-zinc-800 dark:bg-[#111114]">
              <div className="text-xs font-bold uppercase text-zinc-500">Tailored Summary</div>
              <textarea
                rows={2}
                value={editPayload.tailored_summary || ""}
                onChange={(e) => setEditPayload((prev) => ({ ...prev, tailored_summary: e.target.value }))}
                className="mt-1.5 w-full rounded-lg border border-zinc-300 bg-transparent p-2 text-xs dark:border-zinc-700"
              />
            </div>
          )}

          {/* Work Experience Bullet Editors */}
          {(editPayload.experiences || []).map((exp, ei) => (
            <div key={ei} className="space-y-2 rounded-xl border border-zinc-200 bg-white p-3 dark:border-zinc-800 dark:bg-[#111114]">
              <div className="flex items-center justify-between text-xs">
                <strong>
                  {exp.title} - {exp.company}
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
                        className="flex-1 rounded-lg border border-zinc-300 bg-transparent p-2 text-xs dark:border-zinc-700"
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
                      <button
                        type="button"
                        onClick={() => removeBullet("experience", ei, bi)}
                        title="Remove bullet"
                        className="inline-flex shrink-0 items-center rounded-lg border border-zinc-200 p-1.5 text-zinc-400 hover:border-rose-200 hover:bg-rose-50 hover:text-rose-600 dark:border-zinc-700 dark:hover:border-rose-900 dark:hover:bg-rose-950/40"
                      >
                        <Trash2 className="h-3 w-3" />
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
                            className="block w-full rounded-md bg-white px-2.5 py-1.5 text-left hover:bg-indigo-100 dark:bg-[#111114] dark:hover:bg-indigo-900/50"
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
            <div key={pi} className="space-y-2 rounded-xl border border-zinc-200 bg-white p-3 dark:border-zinc-800 dark:bg-[#111114]">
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
                        className="flex-1 rounded-lg border border-zinc-300 bg-transparent p-2 text-xs dark:border-zinc-700"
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
                      <button
                        type="button"
                        onClick={() => removeBullet("project", pi, bi)}
                        title="Remove bullet"
                        className="inline-flex shrink-0 items-center rounded-lg border border-zinc-200 p-1.5 text-zinc-400 hover:border-rose-200 hover:bg-rose-50 hover:text-rose-600 dark:border-zinc-700 dark:hover:border-rose-900 dark:hover:bg-rose-950/40"
                      >
                        <Trash2 className="h-3 w-3" />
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
                            className="block w-full rounded-md bg-white px-2.5 py-1.5 text-left hover:bg-indigo-100 dark:bg-[#111114] dark:hover:bg-indigo-900/50"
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

          {/* Certifications Inline Editor */}
          <div className="space-y-2 rounded-xl border border-zinc-200 bg-white p-3 dark:border-zinc-800 dark:bg-[#111114]">
            <div className="flex items-center justify-between text-xs">
              <strong className="uppercase text-zinc-500">Certifications (one per line)</strong>
            </div>
            <textarea
              rows={Math.max(2, (editPayload.certifications || []).length)}
              value={(editPayload.certifications || []).join("\n")}
              onChange={(e) =>
                setEditPayload((prev) => ({
                  ...prev,
                  certifications: e.target.value.split("\n"),
                }))
              }
              placeholder="Optional: AWS Solutions Architect, CPA, BLS/CPR..."
              className="w-full rounded-lg border border-zinc-300 bg-transparent p-2 text-xs dark:border-zinc-700"
            />
          </div>
        </div>
      ) : viewMode === "diff" ? (
        <div className="max-h-[680px] space-y-2.5 overflow-y-auto rounded-xl border border-zinc-200 bg-zinc-50 p-4 dark:border-zinc-800 dark:bg-[#09090b]/70">
          {(kit.diff ?? []).length === 0 ? (
            <div className="text-xs text-zinc-500">No bullet diffs recorded for this kit.</div>
          ) : (
            (kit.diff ?? []).map((item, idx) => (
              <div
                key={idx}
                className="rounded-xl border border-zinc-200 bg-white p-3 text-xs dark:border-zinc-800 dark:bg-[#111114]"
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
                  <p className="mt-1.5 text-zinc-400 line-through">{item.original_text}</p>
                )}
                <p className="mt-1 font-medium text-zinc-900 dark:text-zinc-100">
                  {item.tailored_text.replace(/\*\*/g, "")}
                </p>
              </div>
            ))
          )}
        </div>
      ) : (
        <div className="space-y-3 rounded-xl border border-zinc-200 bg-zinc-50 p-4 dark:border-zinc-800 dark:bg-[#09090b]/70">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div className="text-xs text-zinc-500">
              Grounded automatically on this job&apos;s <strong>full JD</strong> and your <strong>tailored resume</strong>.
            </div>
            <div className="flex flex-wrap items-center gap-2">
              <select
                value={clTone}
                onChange={(e) => setClTone(e.target.value as "confident" | "professional" | "friendly")}
                className="rounded-full border border-zinc-300 bg-white px-3 py-1 text-xs font-medium dark:border-zinc-700 dark:bg-[#111114]"
              >
                <option value="confident">Confident</option>
                <option value="professional">Professional</option>
                <option value="friendly">Friendly</option>
              </select>
              <button
                type="button"
                onClick={generateCoverLetter}
                disabled={writingCl}
                className="btn-brand inline-flex items-center gap-1.5 rounded-lg px-4 py-1.5 text-xs font-semibold text-white"
              >
                {writingCl ? <Loader2 className="h-3.5 w-3.5 animate-spin" /> : <Sparkles className="h-3.5 w-3.5" />}
                {writingCl ? "Writing..." : coverLetter ? "Regenerate" : "Write Cover Letter"}
              </button>
              {coverLetter && (
                <>
                  <button
                    type="button"
                    onClick={() => downloadCoverLetter("pdf")}
                    className="inline-flex items-center gap-1 rounded-full bg-zinc-950 px-3 py-1.5 text-xs font-medium text-white hover:bg-zinc-800 dark:bg-white dark:text-zinc-950 dark:hover:bg-zinc-200"
                  >
                    <Download className="h-3.5 w-3.5" /> PDF
                  </button>
                  <button
                    type="button"
                    onClick={() => downloadCoverLetter("docx")}
                    className="inline-flex items-center gap-1 rounded-full border border-zinc-300 bg-white px-3 py-1.5 text-xs font-semibold hover:bg-zinc-50 dark:border-zinc-700 dark:bg-[#111114]"
                  >
                    <Download className="h-3.5 w-3.5" /> DOCX
                  </button>
                  <button
                    type="button"
                    onClick={() => downloadCoverLetter("txt")}
                    className="inline-flex items-center gap-1 rounded-full border border-zinc-300 bg-white px-3 py-1.5 text-xs font-semibold hover:bg-zinc-50 dark:border-zinc-700 dark:bg-[#111114]"
                  >
                    <Download className="h-3.5 w-3.5" /> TXT
                  </button>
                  <button
                    type="button"
                    onClick={copyCoverLetter}
                    className="inline-flex items-center gap-1 rounded-full border border-zinc-300 bg-white px-3 py-1.5 text-xs font-semibold hover:bg-zinc-50 dark:border-zinc-700 dark:bg-[#111114]"
                  >
                    {copiedCl ? <Check className="h-3.5 w-3.5 text-emerald-600" /> : <Copy className="h-3.5 w-3.5" />}
                    {copiedCl ? "Copied" : "Copy"}
                  </button>
                  <button
                    type="button"
                    onClick={() => setClEditing((v) => !v)}
                    className="inline-flex items-center gap-1 rounded-full border border-zinc-300 bg-white px-3 py-1.5 text-xs font-semibold hover:bg-zinc-50 dark:border-zinc-700 dark:bg-[#111114]"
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
                  className="w-full rounded-xl border border-zinc-200 bg-white p-4 font-serif text-sm leading-relaxed text-zinc-900 dark:border-zinc-700 dark:bg-[#111114] dark:text-zinc-100"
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
              <ScaledLetterPreview
                title={`Cover Letter - ${kit.role} at ${kit.company}`}
                htmlDoc={clHtml}
                compact={compact}
                loading={false}
                templateName="Cover Letter"
              />
            )
          ) : (
            <div className="rounded-xl border border-dashed border-zinc-300 py-14 text-center text-xs text-zinc-500 dark:border-zinc-700">
              Click <strong>Write Cover Letter</strong> to generate a formal 1-page cover letter (Date · Hiring Manager
              · Re: Role · 4 paragraphs · Sincerely) ready for PDF/DOCX export.
            </div>
          )}
        </div>
      )}
    </div>
  );
}
