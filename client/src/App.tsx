import { useCallback, useEffect, useRef, useState, type ReactElement } from "react";
import { BrowserRouter, Navigate, Route, Routes, useNavigate } from "react-router-dom";
import { clearSession, loadSession, msUntilExpiry, saveSession } from "./auth";
import SavedChats from "./components/chat/SavedChats";
import AppShell from "./components/layout/AppShell";
import ReindexButton from "./components/layout/ReindexButton";
import { RM_CHAT_PATH } from "./config/chat";
import { RM_NAV } from "./config/rmNav";
import { STAFF_HOME, STAFF_NAV } from "./config/staffNav";
import { AUTH_EXPIRED_EVENT } from "./events";
import RmChat from "./screens/rm/Chat";
import RmDashboard from "./screens/rm/Dashboard";
import RmNewApplication from "./screens/rm/NewApplication";
import RmLogin from "./screens/RmLogin";
import StaffLogin from "./screens/StaffLogin";
import StaffApplicationView from "./screens/staff/ApplicationView";
import StaffDashboard from "./screens/staff/Dashboard";
import type { Role, Session } from "./types";

type Area = "rm" | "staff";

const areaOf = (role: Role): Area => (role === "RM" ? "rm" : "staff");
const homeOf = (role: Role) => (role === "RM" ? "/rm/dashboard" : STAFF_HOME);

const EXPIRED_NOTICE = "Your session has expired. Please sign in again.";

function AppRoutes() {
  const [session, setSession] = useState<Session | null>(loadSession);
  const sessionRef = useRef(session);
  sessionRef.current = session;
  const navigate = useNavigate();

  function handleLogin(s: Session) {
    saveSession(s);
    setSession(s);
    navigate(homeOf(s.role), { replace: true });
  }

  /** End the session and go to the right login page, optionally with a message. */
  const signOut = useCallback(
    (notice?: string) => {
      const current = sessionRef.current;
      if (!current) return; // already signed out (several requests may fail at once)
      sessionRef.current = null;
      clearSession();
      setSession(null);
      navigate(`/${areaOf(current.role)}/login`, { replace: true, state: notice ? { notice } : null });
    },
    [navigate],
  );

  // Sign out automatically when the 3-hour session runs out...
  useEffect(() => {
    if (!session) return;
    const timer = window.setTimeout(() => signOut(EXPIRED_NOTICE), msUntilExpiry(session));
    return () => window.clearTimeout(timer);
  }, [session, signOut]);

  // ...or as soon as the API rejects the token (expired, invalid, account disabled).
  useEffect(() => {
    const onRejected = (e: Event) => signOut((e as CustomEvent<string>).detail || EXPIRED_NOTICE);
    window.addEventListener(AUTH_EXPIRED_EVENT, onRejected);
    return () => window.removeEventListener(AUTH_EXPIRED_EVENT, onRejected);
  }, [signOut]);

  /** Login page: bounce already signed-in users to their own home. */
  const loginRoute = (page: ReactElement) =>
    session ? <Navigate to={homeOf(session.role)} replace /> : page;

  /** Protected page: only the matching area's roles may view it. */
  const protectedRoute = (area: Area, page: (s: Session) => ReactElement) => {
    if (!session) return <Navigate to={`/${area}/login`} replace />;
    if (areaOf(session.role) !== area) return <Navigate to={homeOf(session.role)} replace />;
    return page(session);
  };

  return (
    <Routes>
      <Route path="/" element={<Navigate to="/rm/login" replace />} />

      {/* RM */}
      <Route path="/rm/login" element={loginRoute(<RmLogin onLogin={handleLogin} />)} />
      <Route
        path="/rm"
        element={protectedRoute("rm", (s) => (
          <AppShell
            session={s}
            navItems={RM_NAV}
            sidebarContent={<SavedChats basePath={RM_CHAT_PATH} />}
            sidebarFooter={<ReindexButton />}
            onSignOut={() => signOut()}
          />
        ))}
      >
        <Route path="dashboard" element={<RmDashboard />} />
        <Route path="applications/new" element={<RmNewApplication />} />
        <Route path="applications/:applicationNo" element={<StaffApplicationView backTo="/rm/dashboard" />} />
        {/* One route for new and saved chats, so the page stays mounted when a new chat is first saved. */}
        <Route path="chat/:chatId?" element={<RmChat />} />
        <Route path="*" element={<Navigate to="/rm/dashboard" replace />} />
      </Route>

      {/* Staff */}
      <Route path="/staff/login" element={loginRoute(<StaffLogin onLogin={handleLogin} />)} />
      <Route
        path="/staff"
        element={protectedRoute("staff", (s) => <AppShell session={s} navItems={STAFF_NAV} onSignOut={() => signOut()} />)}
      >
        <Route path="dashboard" element={<StaffDashboard />} />
        <Route path="applications/:applicationNo" element={<StaffApplicationView />} />
        <Route path="*" element={<Navigate to={STAFF_HOME} replace />} />
      </Route>

      <Route path="*" element={<Navigate to="/rm/login" replace />} />
    </Routes>
  );
}

export default function App() {
  return (
    <BrowserRouter>
      <AppRoutes />
    </BrowserRouter>
  );
}
