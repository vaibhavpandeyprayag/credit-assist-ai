import type { Session } from "../types";

const KEY = "credit-assist-auth";
export const AUTH_EXPIRED_EVENT = "credit-assist:auth-expired";

/** The signed-in session for this browser tab (sessionStorage: it ends when the tab closes). */
export function loadSession(): Session | null {
  try {
    const raw = sessionStorage.getItem(KEY);
    if (!raw) return null;
    const s = JSON.parse(raw) as Session;
    if (!s?.token || new Date(s.expiresAt).getTime() <= Date.now()) {
      sessionStorage.removeItem(KEY);
      return null;
    }
    return s;
  } catch {
    sessionStorage.removeItem(KEY);
    return null;
  }
}

export function saveSession(s: Session): void {
  sessionStorage.setItem(KEY, JSON.stringify(s));
}

export function clearSession(): void {
  sessionStorage.removeItem(KEY);
}

export const getToken = () => loadSession()?.token ?? null;
