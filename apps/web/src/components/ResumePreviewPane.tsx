"use client";

import Link from "next/link";
import { useEffect, useState } from "react";
import { Download, Eye, GitCompare, Globe, Loader2 } from "lucide-react";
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

export interface KitSummary {
  id: string;
  match_id?: string | null;
  template_name: TemplateId;
  role: string;
  company: string;
  model_used?: string;
  ai_powered?: boolean;
  payload: {
    ats_score_before: number;
    ats_score_after: number;
    missing_skills: string[];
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

interface ResumePreviewPaneProps {
  kit: KitSummary;
  onTemplateChanged?: (kitId: string, nextTemplate: TemplateId) => void;
  compact?: boolean;
}

export function ResumePreviewPane({ kit, onTemplateChanged, compact = false }: ResumePreviewPaneProps) {
  const [activeTemplate, setActiveTemplate] = useState<TemplateId>(kit.template_name || "latex_swe");
  const [viewMode, setViewMode] = useState<"preview" | "diff">("preview");
  const [htmlDoc, setHtmlDoc] = useState<string>("");
  const [loadingPreview, setLoadingPreview] = useState(true);
  const [switchingTpl, setSwitchingTpl] = useState(false);
  const [hostedSlug, setHostedSlug] = useState<string | null>(null);
  const [downloading, setDownloading] = useState<string | null>(null);

  useEffect(() => {
    setActiveTemplate(kit.template_name || "latex_swe");
    setHostedSlug(null);
  }, [kit.id, kit.template_name]);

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
  }, [kit.id, activeTemplate]);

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

  const downloadFormat = async (fmt: "pdf" | "docx" | "txt") => {
    setDownloading(fmt);
    try {
      const blob = await apiFetchBlob(
        `/api/v1/kits/${kit.id}/download?format=${fmt}&template=${activeTemplate}`
      );
      const url = URL.createObjectURL(blob);
      const a = document.createElement("a");
      a.href = url;
      const slugName = `${kit.company}_${kit.role}`.toLowerCase().replace(/[^a-z0-9]+/g, "_").slice(0, 40);
      a.download = `smartresume_${slugName}.${fmt}`;
      a.click();
      URL.revokeObjectURL(url);
    } finally {
      setDownloading(null);
    }
  };

  const shareHosted = async () => {
    const res = await apiFetch<{ slug: string }>(`/api/v1/kits/${kit.id}/host`, {
      method: "POST",
      body: JSON.stringify({ is_public: true }),
    });
    setHostedSlug(res.slug);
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
              ATS {kit.payload?.ats_score_before ?? 0} → {kit.payload?.ats_score_after ?? 0}
            </span>
          </div>
          {kit.payload?.missing_skills?.length > 0 && (
            <div className="mt-0.5 text-[11px] text-slate-500">
              Unverified JD keywords (kept honest): {kit.payload.missing_skills.slice(0, 5).join(", ")}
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
          {hostedSlug ? (
            <Link
              href={`/r/${hostedSlug}`}
              target="_blank"
              className="inline-flex items-center gap-1 rounded-full bg-emerald-600 px-3 py-1.5 text-xs font-semibold text-white hover:bg-emerald-500"
            >
              <Globe className="h-3.5 w-3.5" /> /r/{hostedSlug}
            </Link>
          ) : (
            <button
              type="button"
              onClick={shareHosted}
              className="inline-flex items-center gap-1 rounded-full border border-slate-200 px-3 py-1.5 text-xs font-semibold text-slate-700 hover:bg-slate-50 dark:border-slate-700 dark:text-slate-200 dark:hover:bg-slate-800"
            >
              <Globe className="h-3.5 w-3.5" /> Share Link
            </button>
          )}
        </div>
      </div>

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

        <div className="flex items-center gap-1 rounded-full bg-white p-0.5 dark:bg-slate-900">
          <button
            type="button"
            onClick={() => setViewMode("preview")}
            className={`inline-flex items-center gap-1 rounded-full px-2.5 py-1 text-xs font-semibold ${
              viewMode === "preview"
                ? "bg-indigo-600 text-white"
                : "text-slate-500 hover:text-slate-800 dark:hover:text-slate-200"
            }`}
          >
            <Eye className="h-3 w-3" /> 1-Page Preview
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
            <GitCompare className="h-3 w-3" /> Grounded Diff ({kit.diff?.length ?? 0})
          </button>
        </div>
      </div>

      {/* Body: Live White-Paper 1-Page Resume iframe OR Grounded Diff */}
      {viewMode === "preview" ? (
        <div className="relative overflow-hidden rounded-2xl border border-slate-200 bg-white shadow-sm dark:border-slate-700">
          {loadingPreview && (
            <div className="absolute inset-0 z-10 flex items-center justify-center bg-white/80 text-xs font-medium text-slate-600">
              <Loader2 className="mr-2 h-4 w-4 animate-spin text-indigo-600" /> Rendering {activeTemplate} preview...
            </div>
          )}
          <iframe
            title={`Resume Preview — ${kit.role} at ${kit.company}`}
            srcDoc={htmlDoc}
            className={`w-full bg-white ${compact ? "h-[640px]" : "h-[780px]"}`}
          />
        </div>
      ) : (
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
      )}
    </div>
  );
}
