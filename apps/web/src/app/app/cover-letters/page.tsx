"use client";

import { useEffect, useState } from "react";
import { apiFetch } from "@/lib/api";

interface KitItem {
  id: string;
  role: string;
  company: string;
  cover_letter_text: string | null;
}

export default function CoverLettersPage() {
  const [kits, setKits] = useState<KitItem[]>([]);
  const [selectedId, setSelectedId] = useState("");
  const [tone, setTone] = useState<"professional" | "friendly" | "confident">("confident");
  const [jd, setJd] = useState("Looking for a high-ownership engineer to scale distributed backend APIs.");
  const [letter, setLetter] = useState("");
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    apiFetch<KitItem[]>("/api/v1/kits")
      .then((list) => {
        setKits(list);
        if (list[0]) {
          setSelectedId(list[0].id);
          setLetter(list[0].cover_letter_text || "");
        }
      })
      .catch(() => undefined);
  }, []);

  const generate = async () => {
    if (!selectedId) return;
    setBusy(true);
    try {
      const res = await apiFetch<{ body: string }>(`/api/v1/kits/${selectedId}/cover-letter`, {
        method: "POST",
        body: JSON.stringify({ job_description: jd, tone }),
      });
      setLetter(res.body);
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="mx-auto max-w-4xl space-y-6">
      <div>
        <h1 className="text-2xl font-bold">Cover Letter Studio</h1>
        <p className="text-sm text-slate-500">Fact-grounded letters tied directly to your tailored application kits.</p>
      </div>

      <div className="rounded-2xl border border-slate-200 bg-white p-6 dark:border-slate-800 dark:bg-slate-900">
        <div className="grid gap-3 md:grid-cols-2">
          <select
            value={selectedId}
            onChange={(e) => setSelectedId(e.target.value)}
            className="rounded-xl border border-slate-300 bg-transparent px-3 py-2 text-sm dark:border-slate-700"
          >
            {kits.length === 0 && <option value="">Create a resume kit in Resume Studio first</option>}
            {kits.map((k) => (
              <option key={k.id} value={k.id}>
                {k.role} — {k.company}
              </option>
            ))}
          </select>
          <select
            value={tone}
            onChange={(e) => setTone(e.target.value as "professional" | "friendly" | "confident")}
            className="rounded-xl border border-slate-300 bg-transparent px-3 py-2 text-sm dark:border-slate-700"
          >
            <option value="professional">Professional Tone</option>
            <option value="confident">Confident Tone</option>
            <option value="friendly">Friendly Tone</option>
          </select>
        </div>

        <textarea
          rows={3}
          value={jd}
          onChange={(e) => setJd(e.target.value)}
          className="mt-3 w-full rounded-xl border border-slate-300 bg-transparent p-3 text-sm dark:border-slate-700"
        />

        <button
          onClick={generate}
          disabled={busy || !selectedId}
          className="btn-brand mt-3 rounded-full px-6 py-2 text-sm font-semibold text-white disabled:opacity-50"
        >
          {busy ? "Writing..." : "Generate Cover Letter"}
        </button>

        {letter && (
          <textarea
            rows={10}
            value={letter}
            onChange={(e) => setLetter(e.target.value)}
            className="mt-5 w-full rounded-2xl border border-slate-200 bg-slate-50 p-4 text-sm dark:border-slate-700 dark:bg-slate-950"
          />
        )}
      </div>
    </div>
  );
}
