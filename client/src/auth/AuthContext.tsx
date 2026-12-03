import { createContext, useCallback, useContext, useEffect, useMemo, useState, type ReactNode } from "react";
import { login as apiLogin } from "../api";
import { startNewChat } from "../hooks/useAssistant";
import type { Role, Session, User } from "../types";
import { AUTH_EXPIRED_EVENT, clearSession, loadSession, saveSession } from "./session";

interface AuthValue {
  user: User | null;
  notice: string | null; // why the user was signed out (shown on the sign-in screen)
  login: (username: string, password: string, role: Role) => Promise<User>;
  logout: (notice?: string) => void;
}

const AuthContext = createContext<AuthValue | null>(null);

export function AuthProvider({ children }: { children: ReactNode }) {
  const [session, setSession] = useState<Session | null>(() => loadSession());
  const [notice, setNotice] = useState<string | null>(null);

  const logout = useCallback((why?: string) => {
    clearSession();
    startNewChat(); // a conversation belongs to the user who had it
    setSession(null);
    setNotice(why ?? null);
  }, []);

  const login = useCallback(async (username: string, password: string, role: Role) => {
    const s = await apiLogin(username, password, role);
    saveSession(s);
    setSession(s);
    setNotice(null);
    return s.user;
  }, []);

  // A rejected token anywhere in the app ends the session.
  useEffect(() => {
    const onExpired = (e: Event) => logout((e as CustomEvent<string>).detail || "Please sign in again.");
    window.addEventListener(AUTH_EXPIRED_EVENT, onExpired);
    return () => window.removeEventListener(AUTH_EXPIRED_EVENT, onExpired);
  }, [logout]);

  // Sign out when the token's own expiry time is reached.
  useEffect(() => {
    if (!session) return;
    const ms = new Date(session.expiresAt).getTime() - Date.now();
    const t = window.setTimeout(() => logout("Your session has expired. Please sign in again."), Math.max(ms, 0));
    return () => window.clearTimeout(t);
  }, [session, logout]);

  const value = useMemo(() => ({ user: session?.user ?? null, notice, login, logout }), [session, notice, login, logout]);
  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}

export function useAuth(): AuthValue {
  const ctx = useContext(AuthContext);
  if (!ctx) throw new Error("useAuth must be used inside AuthProvider");
  return ctx;
}

const HOME: Record<Role, string> = { rm: "/rm", uw: "/uw", admin: "/admin" };
export const homeFor = (role: Role) => HOME[role];
