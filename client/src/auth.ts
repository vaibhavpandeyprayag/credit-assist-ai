import type { Session } from "./types";

/** The login session lives in sessionStorage: one per tab, gone when the tab closes. */
const STORAGE_KEY = "credit-assist-session";

const isExpired = (s: Session) => !(Date.parse(s.expiresAt) > Date.now());

/** The stored session, or null if there is none, it is malformed, or it has expired. */
export function loadSession(): Session | null {
  try {
    const raw = sessionStorage.getItem(STORAGE_KEY);
    const s = raw ? (JSON.parse(raw) as Partial<Session>) : null;
    if (!s?.token || !s.expiresAt || !s.username || !s.role) return clearSession();
    if (isExpired(s as Session)) return clearSession();
    return s as Session;
  } catch {
    return clearSession();
  }
}

export function saveSession(s: Session): void {
  sessionStorage.setItem(STORAGE_KEY, JSON.stringify(s));
}

export function clearSession(): null {
  sessionStorage.removeItem(STORAGE_KEY);
  return null;
}

/** Token for API calls, or null when signed out or expired. */
export const getToken = (): string | null => loadSession()?.token ?? null;

/** Milliseconds until the session ends (0 if already over). */
export const msUntilExpiry = (s: Session): number => Math.max(0, Date.parse(s.expiresAt) - Date.now());
