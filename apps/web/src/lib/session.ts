"use client";

import { useEffect, useState } from "react";
import { API_BASE, getStoredToken } from "@/lib/api";

let cachedAuthCheck: Promise<boolean> | null = null;
let cachedAuthResult: boolean | null = null;

async function checkSignedInOnce(): Promise<boolean> {
  if (cachedAuthResult !== null) return cachedAuthResult;
  if (!cachedAuthCheck) {
    cachedAuthCheck = (async () => {
      try {
        const token = getStoredToken();
        const res = await fetch(`${API_BASE}/api/v1/auth/me`, {
          credentials: "include",
          headers: token ? { Authorization: `Bearer ${token}` } : {},
        });
        cachedAuthResult = res.ok;
        return res.ok;
      } catch {
        cachedAuthResult = false;
        return false;
      } finally {
        // Re-check after 30s so sign-in / sign-out state stays fresh
        setTimeout(() => {
          cachedAuthCheck = null;
          cachedAuthResult = null;
        }, 30_000);
      }
    })();
  }
  return cachedAuthCheck;
}

export function resetSessionCache(): void {
  cachedAuthCheck = null;
  cachedAuthResult = null;
}

export function useIsSignedIn(): boolean {
  const [signedIn, setSignedIn] = useState<boolean>(false);

  useEffect(() => {
    let active = true;
    if (getStoredToken()) {
      setSignedIn(true);
    }
    checkSignedInOnce().then((ok) => {
      if (active) setSignedIn(ok);
    });
    return () => {
      active = false;
    };
  }, []);

  return signedIn;
}
