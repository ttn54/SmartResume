"use client";

import Link from "next/link";
import { useEffect, useState } from "react";
import { Check, CheckCircle2, Copy, Download, Eye, Loader2, Pencil, Save, Sparkles } from "lucide-react";
import { ScaledLetterPreview } from "@/components/ResumePreviewPane";
import { apiFetch, apiFetchBlob } from "@/lib/api";

interface KitItem {
  id: string;
  role: string;
  company: string;
  job_description?: string;
  cover_letter_text: string | null;
}

export default function CoverLettersPage() {
  const [kits, setKits] = useState<KitItem[]>([]);
  const [selectedId, setSelectedId] = useState("");
  const [tone, setTone] = useState<"professional" | "friendly" | "confident">("confident");
  const [jd, setJd] = useState("");
  const [letter, setLetter] = useState("");
  const [htmlPreview, setHtmlPreview] = useState("");
  const [editing, setEditing] = useState(false);
  const [busy, setBusy] = useState(false);
  const [saving, setSaving] = useState(false);
  const [downloadingFmt, setDownloadingFmt] = useState<string | null>(null);
  const [copied, setCopied] = useState(false);
  const [statusMsg, setStatusMsg] = useState("");
  const [isError, setIsError] = useState(false);

  const loadHtmlPreview = (kitId: string) => {
    apiFetchBlob(`/api/v1/kits/${kitId}/cover-letter/download?format=html`)
      .then((b) => b.text())
      .then((h) => setHtmlPreview(h))
      .catch(() => setHtmlPreview(""));
  };

  const selectKit = (kit: KitItem) => {
    setSelectedId(kit.id);
    setJd(kit.job_description || "");
    setLetter(kit.cover_letter_text || "");
    setEditing(false);
    setStatusMsg("");
    setIsError(false);
    if (kit.cover_letter_text) {
      loadHtmlPreview(kit.id);
    } else {
      setHtmlPreview("");
    }
  };

  useEffect(() => {
    apiFetch<KitItem[]>("/api/v1/kits")
      .then((list) => {
        setKits(list);
        if (list[0]) {
          selectKit(list[0]);
        }
      })
      .catch(() => undefined);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  const handleSelectChange = (nextId: string) => {
    const found = kits.find((k) => k.id === nextId);
    if (found) selectKit(found);
  };

  const generate = async () => {
    if (!selectedId) return;
    setBusy(true);
    setStatusMsg("");
    setIsError(false);
    try {
      const res = await apiFetch<{ body: string }>(`/api/v1/kits/${selectedId}/cover-letter`, {
        method: "POST",
        body: JSON.stringify({
          job_description: jd.trim() || undefined,
          tone,
        }),
      });
      setLetter(res.body);
      setEditing(false);
      loadHtmlPreview(selectedId);
      setKits((prev) =>
        prev.map((k) => (k.id === selectedId ? { ...k, cover_letter_text: res.body, job_description: jd } : k))
      );
      setStatusMsg("Generated 1-page cover letter ready for PDF & DOCX export.");
    } catch (err) {
      setIsError(true);
      setStatusMsg(err instanceof Error ? err.message : "Failed to generate cover letter.");
    } finally {
      setBusy(false);
    }
  };

  const saveEdits = async () => {
    if (!selectedId || !letter.trim()) return;
    setSaving(true);
    setStatusMsg("");
    setIsError(false);
    try {
      await apiFetch(`/api/v1/kits/${selectedId}/cover-letter`, {
        method: "PATCH",
        body: JSON.stringify({ body: letter }),
      });
      setEditing(false);
      loadHtmlPreview(selectedId);
      setKits((prev) => prev.map((k) => (k.id === selectedId ? { ...k, cover_letter_text: letter } : k)));
      setStatusMsg("Saved edits — PDF & DOCX downloads updated.");
    } catch (err) {
      setIsError(true);
      setStatusMsg(err instanceof Error ? err.message : "Failed to save cover letter edits.");
    } finally {
      setSaving(false);
    }
  };

  const copyLetter = async () => {
    if (!letter) return;
    await navigator.clipboard.writeText(letter);
    setCopied(true);
    setTimeout(() => setCopied(false), 1800);
  };

  const downloadFormat = async (fmt: "pdf" | "docx" | "txt") => {
    if (!selectedId || !letter) return;
    setDownloadingFmt(fmt);
    setIsError(false);
    try {
      const current = kits.find((k) => k.id === selectedId);
      const slug = current
        ? `${current.company}_${current.role}`.toLowerCase().replace(/[^a-z0-9]+/g, "_").slice(0, 40)
        : "smartresume";
      const blob = await apiFetchBlob(`/api/v1/kits/${selectedId}/cover-letter/download?format=${fmt}`);
      const url = URL.createObjectURL(blob);
      const a = document.createElement("a");
      a.href = url;
      a.download = `cover_letter_${slug}.${fmt}`;
      a.click();
      URL.revokeObjectURL(url);
    } catch (err) {
      setIsError(true);
      setStatusMsg(err instanceof Error ? err.message : `Failed to download ${fmt.toUpperCase()}.`);
    } finally {
      setDownloadingFmt(null);
    }
  };

  return (
    <div className="mx-auto max-w-5xl space-y-6">
      <div>
        <h1 className="text-2xl font-bold">Cover Letter Studio</h1>
        <p className="text-sm text-zinc-500">
          Formal 1-page serif business letters grounded in both the saved job description and your tailored resume.
        </p>
      </div>

      {kits.length === 0 ? (
        <div className="rounded-xl border border-dashed border-zinc-300 p-12 text-center text-sm text-zinc-500 dark:border-zinc-700">
          Tailor a resume in{" "}
          <Link href="/app/jobs" className="font-semibold text-indigo-600 underline">
            Job Search
          </Link>{" "}
          or{" "}
          <Link href="/app/resumes" className="font-semibold text-indigo-600 underline">
            Resume Studio
          </Link>{" "}
          first — its job description and tailored resume will automatically appear here.
        </div>
      ) : (
        <div className="space-y-4 rounded-xl border border-zinc-200 bg-white p-6 dark:border-zinc-800 dark:bg-[#111114]">
          <div className="grid gap-3 md:grid-cols-2">
            <div>
              <label className="text-xs font-semibold uppercase text-zinc-500">Tailored Application Kit</label>
              <select
                value={selectedId}
                onChange={(e) => handleSelectChange(e.target.value)}
                className="mt-1 w-full rounded-xl border border-zinc-300 bg-white px-3 py-2 text-sm dark:border-zinc-700 dark:bg-[#111114]"
              >
                {kits.map((k) => (
                  <option key={k.id} value={k.id}>
                    {k.role} — {k.company}
                  </option>
                ))}
              </select>
            </div>
            <div>
              <label className="text-xs font-semibold uppercase text-zinc-500">Writing Tone</label>
              <select
                value={tone}
                onChange={(e) => setTone(e.target.value as "professional" | "friendly" | "confident")}
                className="mt-1 w-full rounded-xl border border-zinc-300 bg-white px-3 py-2 text-sm dark:border-zinc-700 dark:bg-[#111114]"
              >
                <option value="confident">Confident &amp; Direct</option>
                <option value="professional">Professional</option>
                <option value="friendly">Friendly &amp; Collaborative</option>
              </select>
            </div>
          </div>

          <div>
            <div className="flex items-center justify-between">
              <label className="text-xs font-semibold uppercase text-zinc-500">
                Linked Job Description (auto-loaded from kit)
              </label>
              {jd.trim() && (
                <span className="inline-flex items-center gap-1 text-[11px] font-semibold text-emerald-600 dark:text-emerald-400">
                  <CheckCircle2 className="h-3 w-3" /> Synced with tailored resume
                </span>
              )}
            </div>
            <textarea
              rows={3}
              value={jd}
              onChange={(e) => setJd(e.target.value)}
              placeholder="Job description auto-loads from your tailored kit..."
              className="mt-1 w-full rounded-xl border border-zinc-300 bg-transparent p-3 text-xs leading-relaxed dark:border-zinc-700"
            />
          </div>

          {statusMsg && (
            <div
              className={`rounded-xl px-4 py-2 text-xs font-medium ${
                isError
                  ? "bg-rose-50 text-rose-700 dark:bg-rose-950/50 dark:text-rose-300"
                  : "bg-emerald-50 text-emerald-800 dark:bg-emerald-950/40 dark:text-emerald-300"
              }`}
            >
              {statusMsg}
            </div>
          )}

          <div className="flex flex-wrap items-center gap-2">
            <button
              onClick={generate}
              disabled={busy || !selectedId}
              className="btn-brand inline-flex items-center gap-1.5 rounded-lg px-6 py-2 text-sm font-semibold text-white disabled:opacity-50"
            >
              {busy ? <Loader2 className="h-4 w-4 animate-spin" /> : <Sparkles className="h-4 w-4" />}
              {busy ? "Writing..." : letter ? "Regenerate Cover Letter" : "Generate Cover Letter"}
            </button>
            {letter && (
              <>
                <button
                  type="button"
                  disabled={downloadingFmt !== null}
                  onClick={() => downloadFormat("pdf")}
                  className="inline-flex items-center gap-1.5 rounded-full bg-zinc-950 px-3.5 py-2 text-xs font-medium text-white hover:bg-zinc-800 dark:bg-white dark:text-zinc-950 dark:hover:bg-zinc-200 disabled:opacity-50"
                >
                  {downloadingFmt === "pdf" ? <Loader2 className="h-3.5 w-3.5 animate-spin" /> : <Download className="h-3.5 w-3.5" />} PDF
                </button>
                <button
                  type="button"
                  disabled={downloadingFmt !== null}
                  onClick={() => downloadFormat("docx")}
                  className="inline-flex items-center gap-1.5 rounded-full border border-zinc-300 px-4 py-2 text-xs font-semibold hover:bg-zinc-50 disabled:opacity-50 dark:border-zinc-700 dark:hover:bg-zinc-800"
                >
                  {downloadingFmt === "docx" ? <Loader2 className="h-3.5 w-3.5 animate-spin" /> : <Download className="h-3.5 w-3.5" />} DOCX
                </button>
                <button
                  type="button"
                  disabled={downloadingFmt !== null}
                  onClick={() => downloadFormat("txt")}
                  className="inline-flex items-center gap-1.5 rounded-full border border-zinc-300 px-4 py-2 text-xs font-semibold hover:bg-zinc-50 disabled:opacity-50 dark:border-zinc-700 dark:hover:bg-zinc-800"
                >
                  {downloadingFmt === "txt" ? <Loader2 className="h-3.5 w-3.5 animate-spin" /> : <Download className="h-3.5 w-3.5" />} TXT
                </button>
                <button
                  type="button"
                  onClick={copyLetter}
                  className="inline-flex items-center gap-1.5 rounded-full border border-zinc-300 px-4 py-2 text-xs font-semibold hover:bg-zinc-50 dark:border-zinc-700 dark:hover:bg-zinc-800"
                >
                  {copied ? <Check className="h-3.5 w-3.5 text-emerald-600" /> : <Copy className="h-3.5 w-3.5" />}
                  {copied ? "Copied!" : "Copy"}
                </button>
                <button
                  type="button"
                  onClick={() => setEditing((v) => !v)}
                  className="inline-flex items-center gap-1.5 rounded-full border border-zinc-300 px-4 py-2 text-xs font-semibold hover:bg-zinc-50 dark:border-zinc-700 dark:hover:bg-zinc-800"
                >
                  {editing ? <Eye className="h-3.5 w-3.5" /> : <Pencil className="h-3.5 w-3.5" />}
                  {editing ? "1-Page Preview" : "Edit Text"}
                </button>
              </>
            )}
          </div>

          {letter &&
            (editing || !htmlPreview ? (
              <div className="space-y-2">
                <textarea
                  rows={18}
                  value={letter}
                  onChange={(e) => setLetter(e.target.value)}
                  className="w-full rounded-xl border border-zinc-200 bg-zinc-50 p-5 font-serif text-sm leading-relaxed dark:border-zinc-700 dark:bg-[#09090b]"
                />
                <div className="flex justify-end">
                  <button
                    type="button"
                    onClick={saveEdits}
                    disabled={saving}
                    className="inline-flex items-center gap-1.5 rounded-full bg-emerald-600 px-5 py-2 text-xs font-semibold text-white hover:bg-emerald-500 disabled:opacity-50"
                  >
                    {saving ? <Loader2 className="h-3.5 w-3.5 animate-spin" /> : <Save className="h-3.5 w-3.5" />}
                    {saving ? "Saving..." : "Save & Update PDF"}
                  </button>
                </div>
              </div>
            ) : (
              <ScaledLetterPreview
                title="Cover Letter 1-Page Preview"
                htmlDoc={htmlPreview}
                compact={false}
                loading={false}
                templateName="Cover Letter"
              />
            ))}
        </div>
      )}
    </div>
  );
}
