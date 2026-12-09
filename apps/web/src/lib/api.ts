export const API_BASE =
  process.env.NEXT_PUBLIC_API_BASE_URL ?? "http://localhost:8000";

const TOKEN_KEY = "sr_access_token";
const DEFAULT_TIMEOUT_MS = 90_000;

export type ApiRequestInit = RequestInit & {
  timeoutMs?: number;
};

export function getStoredToken(): string | null {
  if (typeof window === "undefined") return null;
  return window.localStorage.getItem(TOKEN_KEY);
}

export function setStoredToken(token: string | null): void {
  if (typeof window === "undefined") return;
  if (token) {
    window.localStorage.setItem(TOKEN_KEY, token);
  } else {
    window.localStorage.removeItem(TOKEN_KEY);
  }
}

async function fetchWithTimeout(
  url: string,
  options: RequestInit,
  timeoutMs: number
): Promise<Response> {
  const controller = new AbortController();
  const externalSignal = options.signal;
  const onExternalAbort = () => controller.abort();
  if (externalSignal) {
    if (externalSignal.aborted) {
      controller.abort();
    } else {
      externalSignal.addEventListener("abort", onExternalAbort, { once: true });
    }
  }
  const timer = setTimeout(() => controller.abort(), timeoutMs);
  try {
    return await fetch(url, { ...options, signal: controller.signal });
  } catch (err) {
    if (err instanceof Error && err.name === "AbortError") {
      throw new Error("Request timed out. Please try again.");
    }
    throw err;
  } finally {
    clearTimeout(timer);
    if (externalSignal) {
      externalSignal.removeEventListener("abort", onExternalAbort);
    }
  }
}

// Deduplicate concurrent refresh calls so rotating refresh tokens never race
let inFlightRefresh: Promise<string | null> | null = null;

export async function refreshAccessToken(): Promise<string | null> {
  if (!inFlightRefresh) {
    inFlightRefresh = (async () => {
      try {
        const res = await fetchWithTimeout(
          `${API_BASE}/api/v1/auth/refresh`,
          { method: "POST", credentials: "include" },
          15_000
        );
        if (!res.ok) {
          setStoredToken(null);
          return null;
        }
        const data = (await res.json()) as { access_token?: string };
        const nextToken = data.access_token || null;
        setStoredToken(nextToken);
        return nextToken;
      } catch {
        return null;
      } finally {
        inFlightRefresh = null;
      }
    })();
  }
  return inFlightRefresh;
}

function buildHeaders(options: RequestInit, token: string | null): Headers {
  const headers = new Headers(options.headers || {});
  if (token) {
    headers.set("Authorization", `Bearer ${token}`);
  } else {
    headers.delete("Authorization");
  }
  if (!(options.body instanceof FormData) && !headers.has("Content-Type")) {
    headers.set("Content-Type", "application/json");
  }
  return headers;
}

const NO_REFRESH_PATHS = new Set([
  "/api/v1/auth/login",
  "/api/v1/auth/register",
  "/api/v1/auth/refresh",
  "/api/v1/auth/logout",
]);

export async function apiFetch<T>(
  path: string,
  options: ApiRequestInit = {}
): Promise<T> {
  const { timeoutMs = DEFAULT_TIMEOUT_MS, ...fetchOpts } = options;
  const attempt = async (token: string | null) =>
    fetchWithTimeout(
      `${API_BASE}${path}`,
      {
        ...fetchOpts,
        headers: buildHeaders(fetchOpts, token),
        credentials: "include",
      },
      timeoutMs
    );

  let res = await attempt(getStoredToken());

  // Silently rotate refresh cookie & retry once on 401
  if (res.status === 401 && !NO_REFRESH_PATHS.has(path)) {
    const newToken = await refreshAccessToken();
    if (newToken) {
      res = await attempt(newToken);
    }
  }

  if (!res.ok) {
    let detail = `Request failed (${res.status})`;
    try {
      const errBody = await res.json();
      if (errBody?.detail && typeof errBody.detail === "object") {
        detail = errBody.detail.message || JSON.stringify(errBody.detail);
        if (
          res.status === 402 &&
          (errBody.detail.code === "QUOTA_EXCEEDED" || errBody.detail.code === "PRO_REQUIRED") &&
          typeof window !== "undefined"
        ) {
          window.dispatchEvent(new CustomEvent("smartresume:quota-exceeded", { detail: errBody.detail }));
        }
      } else if (errBody?.detail) {
        detail = String(errBody.detail);
      }
    } catch {
      // keep default message
    }
    throw new Error(detail);
  }

  if (res.status === 204) {
    return undefined as T;
  }
  return (await res.json()) as T;
}

export async function apiFetchBlob(path: string, timeoutMs = DEFAULT_TIMEOUT_MS): Promise<Blob> {
  const attempt = async (token: string | null) =>
    fetchWithTimeout(
      `${API_BASE}${path}`,
      {
        headers: token ? { Authorization: `Bearer ${token}` } : {},
        credentials: "include",
      },
      timeoutMs
    );

  let res = await attempt(getStoredToken());
  if (res.status === 401) {
    const newToken = await refreshAccessToken();
    if (newToken) {
      res = await attempt(newToken);
    }
  }
  if (!res.ok) {
    let detail = `Download failed (${res.status})`;
    try {
      const errBody = await res.json();
      if (errBody?.detail && typeof errBody.detail === "object") {
        detail = errBody.detail.message || detail;
        if (
          res.status === 402 &&
          (errBody.detail.code === "QUOTA_EXCEEDED" || errBody.detail.code === "PRO_REQUIRED") &&
          typeof window !== "undefined"
        ) {
          window.dispatchEvent(new CustomEvent("smartresume:quota-exceeded", { detail: errBody.detail }));
        }
      } else if (errBody?.detail) {
        detail = String(errBody.detail);
      }
    } catch {
      // keep default message
    }
    throw new Error(detail);
  }
  return res.blob();
}
