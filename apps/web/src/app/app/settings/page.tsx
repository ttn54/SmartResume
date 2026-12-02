"use client";

import { useRouter } from "next/navigation";
import { useEffect, useState } from "react";
import {
  CheckCircle2,
  Copy,
  Download,
  KeyRound,
  Loader2,
  LogOut,
  MailCheck,
  Puzzle,
  ShieldCheck,
  Trash2,
  User,
} from "lucide-react";
import { apiFetch, apiFetchBlob, setStoredToken } from "@/lib/api";

interface MeResponse {
  id: string;
  email: string;
  full_name: string;
  inbox_alias: string;
  created_at: string;
}

interface ProfileResponse {
  full_name: string;
  phone: string;
  location: string;
  github_url: string;
  linkedin_url: string;
  portfolio_url: string;
  headline: string;
  plan_code: string;
  credit_balance: number;
}

export default function AccountSettingsPage() {
  const router = useRouter();

  const [me, setMe] = useState<MeResponse | null>(null);
  const [planCode, setPlanCode] = useState("free");

  // Profile & Name form
  const [fullName, setFullName] = useState("");
  const [headline, setHeadline] = useState("");
  const [phone, setPhone] = useState("");
  const [location, setLocation] = useState("");
  const [linkedinUrl, setLinkedinUrl] = useState("");
  const [githubUrl, setGithubUrl] = useState("");
  const [portfolioUrl, setPortfolioUrl] = useState("");
  const [savingProfile, setSavingProfile] = useState(false);
  const [profileMsg, setProfileMsg] = useState("");
  const [profileErr, setProfileErr] = useState("");

  // Password form
  const [currentPassword, setCurrentPassword] = useState("");
  const [newPassword, setNewPassword] = useState("");
  const [confirmPassword, setConfirmPassword] = useState("");
  const [savingPw, setSavingPw] = useState(false);
  const [pwMsg, setPwMsg] = useState("");
  const [pwErr, setPwErr] = useState("");

  const [loggingOutAll, setLoggingOutAll] = useState(false);

  // Extension & MCP tokens, Email verification & GDPR
  const [extTokens, setExtTokens] = useState<Array<{ id: string; label: string; created_at: string }>>([]);
  const [newExtToken, setNewExtToken] = useState<string | null>(null);
  const [extBusy, setExtBusy] = useState(false);
  const [mcpTestBusy, setMcpTestBusy] = useState(false);
  const [mcpTestResult, setMcpTestResult] = useState<{
    ok: boolean;
    message: string;
    toolsCount?: number;
    latencyMs?: number;
  } | null>(null);
  const [copiedMcpCfg, setCopiedMcpCfg] = useState(false);
  const [originUrl, setOriginUrl] = useState("https://smartresume.dev");
  const [verifyMsg, setVerifyMsg] = useState("");
  const [exporting, setExporting] = useState(false);
  const [deleteConfirm, setDeleteConfirm] = useState("");
  const [deletingAcct, setDeletingAcct] = useState(false);
  const [deleteErr, setDeleteErr] = useState("");

  useEffect(() => {
    Promise.all([
      apiFetch<MeResponse>("/api/v1/auth/me"),
      apiFetch<ProfileResponse>("/api/v1/profile"),
      apiFetch<Array<{ id: string; label: string; created_at: string }>>("/api/v1/auth/extension-tokens").catch(() => []),
    ])
      .then(([u, p, toks]) => {
        setMe(u);
        setPlanCode(p.plan_code || "free");
        setFullName(p.full_name || u.full_name || "");
        setHeadline(p.headline || "");
        setPhone(p.phone || "");
        setLocation(p.location || "");
        setLinkedinUrl(p.linkedin_url || "");
        setGithubUrl(p.github_url || "");
        setPortfolioUrl(p.portfolio_url || "");
        setExtTokens(toks);
      })
      .catch(() => undefined);

    if (typeof window !== "undefined") {
      setOriginUrl(window.location.origin);
      const vt = new URLSearchParams(window.location.search).get("verify_token");
      if (vt) {
        apiFetch("/api/v1/auth/verify-email", { method: "POST", body: JSON.stringify({ token: vt }) })
          .then(() => setVerifyMsg("Email verified!"))
          .catch(() => undefined);
      }
    }
  }, []);

  const generateExtToken = async (label = "Chrome Extension") => {
    setExtBusy(true);
    try {
      const created = await apiFetch<{ id: string; label: string; token: string; created_at: string }>(
        "/api/v1/auth/extension-token",
        { method: "POST", body: JSON.stringify({ label }) }
      );
      setNewExtToken(created.token);
      setExtTokens((prev) => [{ id: created.id, label: created.label, created_at: created.created_at }, ...prev]);
    } finally {
      setExtBusy(false);
    }
  };

  const testMcpConnection = async () => {
    setMcpTestBusy(true);
    setMcpTestResult(null);
    const t0 = performance.now();
    try {
      const headers: Record<string, string> = { "Content-Type": "application/json" };
      if (newExtToken) {
        headers.Authorization = `Bearer ${newExtToken}`;
      }
      const listResp = await fetch("/mcp", {
        method: "POST",
        credentials: "include",
        headers,
        body: JSON.stringify({ jsonrpc: "2.0", id: 1, method: "tools/list" }),
      });
      const listJson = await listResp.json();
      const toolsCount = Array.isArray(listJson?.result?.tools) ? listJson.result.tools.length : 0;

      const balResp = await fetch("/mcp", {
        method: "POST",
        credentials: "include",
        headers,
        body: JSON.stringify({
          jsonrpc: "2.0",
          id: 2,
          method: "tools/call",
          params: { name: "get_credit_balance", arguments: {} },
        }),
      });
      const balJson = await balResp.json();
      const latencyMs = Math.round(performance.now() - t0);
      if (balJson?.error) {
        setMcpTestResult({ ok: false, message: balJson.error.message || "MCP auth check failed" });
      } else {
        const balance = balJson?.result?.structuredContent?.credit_balance ?? balJson?.result?.content?.[0]?.json?.credit_balance;
        setMcpTestResult({
          ok: true,
          toolsCount,
          latencyMs,
          message: `Connected to /mcp (${toolsCount} tools, ${balance ?? 0} credits, ${latencyMs}ms)`,
        });
      }
    } catch (err) {
      setMcpTestResult({
        ok: false,
        message: err instanceof Error ? err.message : "Unable to reach /mcp",
      });
    } finally {
      setMcpTestBusy(false);
    }
  };

  const revokeExtToken = async (id: string) => {
    await apiFetch(`/api/v1/auth/extension-tokens/${id}`, { method: "DELETE" });
    setExtTokens((prev) => prev.filter((t) => t.id !== id));
  };

  const sendVerifyEmail = async () => {
    await apiFetch("/api/v1/auth/send-verification", { method: "POST" });
    setVerifyMsg("Verification email sent - check your inbox.");
  };

  const exportData = async () => {
    setExporting(true);
    try {
      const blob = await apiFetchBlob("/api/v1/account/export");
      const url = URL.createObjectURL(blob);
      const a = document.createElement("a");
      a.href = url;
      a.download = "smartresume_data_export.json";
      a.click();
      URL.revokeObjectURL(url);
    } finally {
      setExporting(false);
    }
  };

  const deleteMyAccount = async () => {
    if (deleteConfirm.trim().toUpperCase() !== "DELETE") {
      setDeleteErr('Type "DELETE" to permanently delete your account.');
      return;
    }
    setDeletingAcct(true);
    setDeleteErr("");
    try {
      await apiFetch("/api/v1/account", {
        method: "DELETE",
        body: JSON.stringify({ confirm_text: "DELETE" }),
      });
      setStoredToken(null);
      router.push("/");
    } catch (err) {
      setDeleteErr(err instanceof Error ? err.message : "Account deletion failed");
    } finally {
      setDeletingAcct(false);
    }
  };

  const saveProfile = async (e: React.FormEvent) => {
    e.preventDefault();
    setSavingProfile(true);
    setProfileMsg("");
    setProfileErr("");
    try {
      const updated = await apiFetch<ProfileResponse>("/api/v1/profile", {
        method: "PATCH",
        body: JSON.stringify({
          full_name: fullName.trim(),
          headline: headline.trim(),
          phone: phone.trim(),
          location: location.trim(),
          linkedin_url: linkedinUrl.trim(),
          github_url: githubUrl.trim(),
          portfolio_url: portfolioUrl.trim(),
        }),
      });
      setFullName(updated.full_name);
      setMe((prev) => (prev ? { ...prev, full_name: updated.full_name } : prev));
      setProfileMsg("Profile & resume contact info updated.");
    } catch (err) {
      setProfileErr(err instanceof Error ? err.message : "Failed to save profile");
    } finally {
      setSavingProfile(false);
    }
  };

  const changePassword = async (e: React.FormEvent) => {
    e.preventDefault();
    setPwMsg("");
    setPwErr("");
    if (newPassword.length < 8) {
      setPwErr("New password must be at least 8 characters.");
      return;
    }
    if (newPassword !== confirmPassword) {
      setPwErr("New password and confirmation do not match.");
      return;
    }
    setSavingPw(true);
    try {
      const res = await apiFetch<{ access_token: string }>("/api/v1/auth/change-password", {
        method: "POST",
        body: JSON.stringify({
          current_password: currentPassword,
          new_password: newPassword,
        }),
      });
      if (res.access_token) {
        setStoredToken(res.access_token);
      }
      setCurrentPassword("");
      setNewPassword("");
      setConfirmPassword("");
      setPwMsg("Password updated! All other devices were signed out for security.");
    } catch (err) {
      setPwErr(err instanceof Error ? err.message : "Failed to change password");
    } finally {
      setSavingPw(false);
    }
  };

  const signOutAllDevices = async () => {
    setLoggingOutAll(true);
    try {
      await apiFetch("/api/v1/auth/logout-all", { method: "POST" });
      setStoredToken(null);
      router.push("/login");
    } finally {
      setLoggingOutAll(false);
    }
  };

  return (
    <div className="mx-auto max-w-4xl space-y-6">
      <div>
        <h1 className="text-2xl font-bold">Account Settings</h1>
        <p className="text-sm text-zinc-500">
          Update your display name, resume contact details, password, and active sessions.
        </p>
      </div>

      {/* Section 1: Name & Resume Contact Details */}
      <form
        onSubmit={saveProfile}
        className="space-y-4 rounded-xl border border-zinc-200 bg-white p-6 dark:border-zinc-800 dark:bg-[#111114]"
      >
        <div className="flex items-center gap-2">
          <User className="h-4 w-4 text-indigo-600" />
          <h2 className="font-bold">Name &amp; Resume Contact Info</h2>
        </div>
        <p className="text-xs text-zinc-500">
          Used on your account and automatically placed in the header of every tailored resume &amp; cover letter.
        </p>

        {profileMsg && (
          <div className="flex items-center gap-1.5 rounded-xl bg-emerald-50 px-4 py-2.5 text-xs font-medium text-emerald-800 dark:bg-emerald-950/40 dark:text-emerald-300">
            <CheckCircle2 className="h-4 w-4" /> {profileMsg}
          </div>
        )}
        {profileErr && (
          <div className="rounded-xl bg-rose-50 px-4 py-2.5 text-xs font-medium text-rose-700 dark:bg-rose-950/50 dark:text-rose-300">
            {profileErr}
          </div>
        )}

        <div className="grid gap-4 md:grid-cols-2">
          <div>
            <label className="text-xs font-semibold uppercase text-zinc-500">Full Name</label>
            <input
              value={fullName}
              onChange={(e) => setFullName(e.target.value)}
              placeholder="e.g. John Doe"
              required
              className="mt-1 w-full rounded-xl border border-zinc-300 bg-transparent px-3 py-2 text-sm dark:border-zinc-700"
            />
          </div>
          <div>
            <label className="text-xs font-semibold uppercase text-zinc-500">Headline (Optional)</label>
            <input
              value={headline}
              onChange={(e) => setHeadline(e.target.value)}
              placeholder="e.g. CS Student · Backend & AI Systems"
              className="mt-1 w-full rounded-xl border border-zinc-300 bg-transparent px-3 py-2 text-sm dark:border-zinc-700"
            />
          </div>
          <div>
            <label className="text-xs font-semibold uppercase text-zinc-500">Phone</label>
            <input
              value={phone}
              onChange={(e) => setPhone(e.target.value)}
              placeholder="(672) 555-0123"
              className="mt-1 w-full rounded-xl border border-zinc-300 bg-transparent px-3 py-2 text-sm dark:border-zinc-700"
            />
          </div>
          <div>
            <label className="text-xs font-semibold uppercase text-zinc-500">Location</label>
            <input
              value={location}
              onChange={(e) => setLocation(e.target.value)}
              placeholder="e.g. Burnaby, BC"
              className="mt-1 w-full rounded-xl border border-zinc-300 bg-transparent px-3 py-2 text-sm dark:border-zinc-700"
            />
          </div>
          <div>
            <label className="text-xs font-semibold uppercase text-zinc-500">GitHub URL</label>
            <input
              value={githubUrl}
              onChange={(e) => setGithubUrl(e.target.value)}
              placeholder="github.com/username"
              className="mt-1 w-full rounded-xl border border-zinc-300 bg-transparent px-3 py-2 text-sm dark:border-zinc-700"
            />
          </div>
          <div>
            <label className="text-xs font-semibold uppercase text-zinc-500">LinkedIn URL</label>
            <input
              value={linkedinUrl}
              onChange={(e) => setLinkedinUrl(e.target.value)}
              placeholder="linkedin.com/in/username"
              className="mt-1 w-full rounded-xl border border-zinc-300 bg-transparent px-3 py-2 text-sm dark:border-zinc-700"
            />
          </div>
        </div>

        <div>
          <label className="text-xs font-semibold uppercase text-zinc-500">Portfolio / Website URL</label>
          <input
            value={portfolioUrl}
            onChange={(e) => setPortfolioUrl(e.target.value)}
            placeholder="yourdomain.me"
            className="mt-1 w-full rounded-xl border border-zinc-300 bg-transparent px-3 py-2 text-sm dark:border-zinc-700"
          />
        </div>

        <button
          type="submit"
          disabled={savingProfile}
          className="btn-brand inline-flex items-center gap-1.5 rounded-lg px-6 py-2 text-sm font-semibold text-white"
        >
          {savingProfile && <Loader2 className="h-4 w-4 animate-spin" />}
          {savingProfile ? "Saving..." : "Save Profile"}
        </button>
      </form>

      {/* Section 2: Change Password */}
      <form
        onSubmit={changePassword}
        className="space-y-4 rounded-xl border border-zinc-200 bg-white p-6 dark:border-zinc-800 dark:bg-[#111114]"
      >
        <div className="flex items-center gap-2">
          <KeyRound className="h-4 w-4 text-indigo-600" />
          <h2 className="font-bold">Change Password</h2>
        </div>

        {pwMsg && (
          <div className="flex items-center gap-1.5 rounded-xl bg-emerald-50 px-4 py-2.5 text-xs font-medium text-emerald-800 dark:bg-emerald-950/40 dark:text-emerald-300">
            <CheckCircle2 className="h-4 w-4" /> {pwMsg}
          </div>
        )}
        {pwErr && (
          <div className="rounded-xl bg-rose-50 px-4 py-2.5 text-xs font-medium text-rose-700 dark:bg-rose-950/50 dark:text-rose-300">
            {pwErr}
          </div>
        )}

        <div className="grid gap-4 md:grid-cols-3">
          <div>
            <label className="text-xs font-semibold uppercase text-zinc-500">Current Password</label>
            <input
              type="password"
              value={currentPassword}
              onChange={(e) => setCurrentPassword(e.target.value)}
              required
              className="mt-1 w-full rounded-xl border border-zinc-300 bg-transparent px-3 py-2 text-sm dark:border-zinc-700"
            />
          </div>
          <div>
            <label className="text-xs font-semibold uppercase text-zinc-500">New Password</label>
            <input
              type="password"
              value={newPassword}
              onChange={(e) => setNewPassword(e.target.value)}
              minLength={8}
              required
              placeholder="Min 8 characters"
              className="mt-1 w-full rounded-xl border border-zinc-300 bg-transparent px-3 py-2 text-sm dark:border-zinc-700"
            />
          </div>
          <div>
            <label className="text-xs font-semibold uppercase text-zinc-500">Confirm New Password</label>
            <input
              type="password"
              value={confirmPassword}
              onChange={(e) => setConfirmPassword(e.target.value)}
              minLength={8}
              required
              className="mt-1 w-full rounded-xl border border-zinc-300 bg-transparent px-3 py-2 text-sm dark:border-zinc-700"
            />
          </div>
        </div>

        <button
          type="submit"
          disabled={savingPw}
          className="inline-flex items-center gap-1.5 rounded-full bg-zinc-950 px-5 py-2 text-xs font-medium text-white hover:bg-zinc-800 dark:bg-white dark:text-zinc-950 dark:hover:bg-zinc-200"
        >
          {savingPw && <Loader2 className="h-4 w-4 animate-spin" />}
          {savingPw ? "Updating..." : "Update Password"}
        </button>
      </form>

      {/* Section 3: Account Identity & Sessions */}
      <div className="rounded-xl border border-zinc-200 bg-white p-6 dark:border-zinc-800 dark:bg-[#111114]">
        <div className="flex items-center gap-2">
          <ShieldCheck className="h-4 w-4 text-indigo-600" />
          <h2 className="font-bold">Account &amp; Sessions</h2>
        </div>

        <div className="mt-4 grid gap-3 text-sm sm:grid-cols-3">
          <div className="rounded-xl bg-zinc-50 p-3 dark:bg-[#09090b]/70">
            <div className="text-[11px] font-semibold uppercase text-zinc-500">Email</div>
            <div className="mt-0.5 truncate font-medium">{me?.email || "-"}</div>
          </div>
          <div className="rounded-xl bg-zinc-50 p-3 dark:bg-[#09090b]/70">
            <div className="text-[11px] font-semibold uppercase text-zinc-500">Smart Inbox Alias</div>
            <div className="mt-0.5 truncate font-mono-code text-xs">{me?.inbox_alias || "-"}</div>
          </div>
          <div className="rounded-xl bg-zinc-50 p-3 dark:bg-[#09090b]/70">
            <div className="text-[11px] font-semibold uppercase text-zinc-500">Current Plan</div>
            <div className="mt-0.5 font-semibold uppercase text-indigo-600 dark:text-indigo-400">{planCode}</div>
          </div>
        </div>

        <div className="mt-4 flex flex-wrap items-center justify-between gap-3 border-t border-zinc-100 pt-4 dark:border-zinc-800">
          <div className="text-xs text-zinc-500">
            Revoke all refresh tokens across every browser and device immediately.
          </div>
          <button
            type="button"
            onClick={signOutAllDevices}
            disabled={loggingOutAll}
            className="inline-flex items-center gap-1.5 rounded-full border border-rose-300 px-4 py-1.5 text-xs font-semibold text-rose-600 hover:bg-rose-50 dark:border-rose-900 dark:text-rose-400 dark:hover:bg-rose-950/40"
          >
            <LogOut className="h-3.5 w-3.5" />
            {loggingOutAll ? "Signing out..." : "Sign Out All Devices"}
          </button>
        </div>

        <div className="mt-4 flex flex-wrap items-center justify-between gap-3 border-t border-zinc-100 pt-4 dark:border-zinc-800">
          <div className="text-xs text-zinc-500">
            {verifyMsg ? (
              <span className="font-semibold text-emerald-600">{verifyMsg}</span>
            ) : (
              "Verify your email address to enable Smart Inbox forwarding and daily job alerts."
            )}
          </div>
          <button
            type="button"
            onClick={sendVerifyEmail}
            className="inline-flex items-center gap-1.5 rounded-full border border-zinc-300 px-4 py-1.5 text-xs font-semibold hover:bg-zinc-50 dark:border-zinc-700 dark:hover:bg-zinc-800"
          >
            <MailCheck className="h-3.5 w-3.5" /> Send Verification Email
          </button>
        </div>
      </div>

      {/* Section 4: Remote MCP Server (/mcp) + Personal API Tokens */}
      <div className="space-y-4 rounded-xl border border-zinc-200 bg-white p-6 dark:border-zinc-800 dark:bg-[#111114]">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div>
            <div className="flex flex-wrap items-center gap-2">
              <Puzzle className="h-4 w-4 text-indigo-600" />
              <h2 className="font-bold">Remote MCP Server (/mcp) &amp; API Tokens</h2>
              <span
                className={`rounded-md px-2 py-0.5 text-[10px] font-semibold uppercase ${
                  planCode.startsWith("power")
                    ? "border border-emerald-500/30 bg-emerald-500/10 text-emerald-700 dark:text-emerald-400"
                    : "border border-amber-500/30 bg-amber-500/10 text-amber-700 dark:text-amber-300"
                }`}
              >
                {planCode.startsWith("power") ? "Ultra Read + Write Active" : "Read-Only (Ultra unlocks Write)"}
              </span>
            </div>
            <p className="mt-1 text-xs text-zinc-500">
              Connect Claude Desktop, Cursor, Antigravity, or the Chrome Extension using a personal Bearer token (<code>sr_ext_...</code>).
            </p>
          </div>
          <div className="flex flex-wrap items-center gap-2">
            <button
              type="button"
              onClick={testMcpConnection}
              disabled={mcpTestBusy}
              className="inline-flex items-center gap-1.5 rounded-lg border border-zinc-300 bg-white px-3 py-1.5 text-xs font-medium text-zinc-800 hover:bg-zinc-50 disabled:opacity-50 dark:border-zinc-700 dark:bg-zinc-900 dark:text-zinc-200 dark:hover:bg-zinc-800"
            >
              {mcpTestBusy ? <Loader2 className="h-3.5 w-3.5 animate-spin" /> : <CheckCircle2 className="h-3.5 w-3.5" />}
              Test /mcp Connection
            </button>
            <button
              type="button"
              onClick={() => generateExtToken("MCP / Extension Token")}
              disabled={extBusy}
              className="btn-brand inline-flex items-center gap-1.5 rounded-lg px-4 py-1.5 text-xs font-semibold text-white"
            >
              {extBusy ? <Loader2 className="h-3.5 w-3.5 animate-spin" /> : <KeyRound className="h-3.5 w-3.5" />}
              Generate API / MCP Token
            </button>
          </div>
        </div>

        {mcpTestResult && (
          <div
            className={`rounded-lg border px-3.5 py-2 text-xs font-medium ${
              mcpTestResult.ok
                ? "border-emerald-200 bg-emerald-50 text-emerald-800 dark:border-emerald-900 dark:bg-emerald-950/40 dark:text-emerald-300"
                : "border-rose-200 bg-rose-50 text-rose-700 dark:border-rose-900 dark:bg-rose-950/40 dark:text-rose-300"
            }`}
          >
            {mcpTestResult.message}
          </div>
        )}

        <div className="rounded-xl border border-zinc-200 bg-zinc-50/70 p-3.5 text-xs dark:border-zinc-800 dark:bg-[#09090b]/70">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <span className="font-semibold text-zinc-700 dark:text-zinc-300">
              MCP Client Config (Claude Desktop / Cursor / Antigravity)
            </span>
            <button
              type="button"
              onClick={() => {
                const cfgJson = JSON.stringify(
                  {
                    mcpServers: {
                      smartresume: {
                        url: `${originUrl}/mcp`,
                        headers: {
                          Authorization: `Bearer ${newExtToken || "<PASTE_YOUR_SR_EXT_TOKEN>"}`,
                        },
                      },
                    },
                  },
                  null,
                  2
                );
                navigator.clipboard.writeText(cfgJson);
                setCopiedMcpCfg(true);
                setTimeout(() => setCopiedMcpCfg(false), 1800);
              }}
              className="inline-flex items-center gap-1 rounded-md border border-zinc-300 bg-white px-2.5 py-1 text-[11px] font-medium text-zinc-700 hover:bg-zinc-100 dark:border-zinc-700 dark:bg-zinc-900 dark:text-zinc-200"
            >
              <Copy className="h-3 w-3" />
              {copiedMcpCfg ? "Copied Config!" : "Copy MCP JSON"}
            </button>
          </div>
          <pre className="mt-2 overflow-x-auto rounded-lg bg-zinc-950 p-3 font-mono-code text-[11px] text-zinc-200">
{JSON.stringify(
  {
    mcpServers: {
      smartresume: {
        url: `${originUrl}/mcp`,
        headers: {
          Authorization: `Bearer ${newExtToken || "<PASTE_YOUR_SR_EXT_TOKEN>"}`,
        },
      },
    },
  },
  null,
  2
)}
          </pre>
          <p className="mt-2 text-[11px] text-zinc-500">
            Endpoint: <code>{originUrl}/mcp</code> · 13 tools: <code>get_experience_graph</code>,{" "}
            <code>list_tailored_resumes</code>, <code>tailor_resume</code>, <code>generate_cover_letter</code>,{" "}
            <code>search_jobs</code>, <code>list_inbox_replies</code>, <code>list_answers</code>,{" "}
            <code>upsert_answer</code>, <code>ats_scan</code>, and more.
          </p>
        </div>

        {newExtToken && (
          <div className="flex flex-wrap items-center justify-between gap-2 rounded-xl border border-emerald-200 bg-emerald-50 p-3 text-xs dark:border-emerald-900 dark:bg-emerald-950/40">
            <code className="break-all font-mono font-bold text-emerald-800 dark:text-emerald-300">{newExtToken}</code>
            <button
              type="button"
              onClick={() => navigator.clipboard.writeText(newExtToken)}
              className="inline-flex items-center gap-1 rounded-full bg-emerald-600 px-3 py-1 font-semibold text-white"
            >
              <Copy className="h-3 w-3" /> Copy Token Once
            </button>
          </div>
        )}

        {extTokens.length > 0 && (
          <div className="space-y-1.5">
            {extTokens.map((t) => (
              <div
                key={t.id}
                className="flex items-center justify-between rounded-xl bg-zinc-50 px-3 py-2 text-xs dark:bg-[#09090b]/70"
              >
                <span>
                  <strong>{t.label}</strong> · Created {new Date(t.created_at).toLocaleDateString()}
                </span>
                <button
                  type="button"
                  onClick={() => revokeExtToken(t.id)}
                  className="text-rose-600 hover:underline"
                >
                  Revoke
                </button>
              </div>
            ))}
          </div>
        )}
      </div>

      {/* Section 5: Data Ownership (GDPR Export & Delete Account) */}
      <div className="space-y-4 rounded-xl border border-rose-200 bg-white p-6 dark:border-rose-900/60 dark:bg-[#111114]">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div>
            <h2 className="font-bold">Data Export &amp; Privacy</h2>
            <p className="text-xs text-zinc-500">
              Download a full JSON archive of your profile, ExperienceGraph, tailored kits, applications, and credit ledger.
            </p>
          </div>
          <button
            type="button"
            onClick={exportData}
            disabled={exporting}
            className="inline-flex items-center gap-1.5 rounded-full border border-zinc-300 px-4 py-1.5 text-xs font-semibold hover:bg-zinc-50 dark:border-zinc-700 dark:hover:bg-zinc-800"
          >
            {exporting ? <Loader2 className="h-3.5 w-3.5 animate-spin" /> : <Download className="h-3.5 w-3.5" />}
            Export My Data (.json)
          </button>
        </div>

        <div className="border-t border-rose-100 pt-4 dark:border-rose-950">
          <div className="text-xs font-bold text-rose-600">Danger Zone: Permanently Delete Account</div>
          <p className="mt-0.5 text-xs text-zinc-500">
            Type <code>DELETE</code> below to permanently erase your account, resumes, S3 files, and cancel any active subscription.
          </p>
          {deleteErr && <p className="mt-2 text-xs font-medium text-rose-600">{deleteErr}</p>}
          <div className="mt-2.5 flex flex-wrap items-center gap-2">
            <input
              value={deleteConfirm}
              onChange={(e) => setDeleteConfirm(e.target.value)}
              placeholder='Type "DELETE" to confirm'
              className="w-56 rounded-xl border border-rose-300 bg-transparent px-3 py-1.5 text-xs dark:border-rose-900"
            />
            <button
              type="button"
              onClick={deleteMyAccount}
              disabled={deletingAcct}
              className="inline-flex items-center gap-1.5 rounded-full bg-rose-600 px-4 py-1.5 text-xs font-semibold text-white hover:bg-rose-500 disabled:opacity-50"
            >
              {deletingAcct ? <Loader2 className="h-3.5 w-3.5 animate-spin" /> : <Trash2 className="h-3.5 w-3.5" />}
              Delete Account Forever
            </button>
          </div>
        </div>
      </div>
    </div>
  );
}
