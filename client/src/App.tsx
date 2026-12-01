import type { ReactNode } from "react";
import { Navigate, Route, Routes, useLocation } from "react-router-dom";
import { homeFor, useAuth } from "./auth/AuthContext";
import { startNewChat } from "./hooks/useAssistant";
import { reindexAnalysisPolicy, reindexCorpus } from "./api";
import { ChatPlusIcon, ClipboardIcon, GridIcon, InboxIcon, RefreshIcon } from "./components/icons";
import AppShell, { type AccountAction, type NavItem } from "./components/layout/AppShell";
import ApplicationReportView from "./screens/ApplicationReportView";
import LoginScreen from "./screens/LoginScreen";
import ChatScreen from "./screens/rm/ChatScreen";
import MyApplications from "./screens/rm/MyApplications";
import RmDashboard from "./screens/rm/RmDashboard";
import { CHAT_PATH } from "./screens/rm/useNewChat";
import UnderwriterQueue from "./screens/uw/UnderwriterQueue";
import type { Role } from "./types";

const RM_NAV: NavItem[] = [
  { to: "/rm", label: "Dashboard", Icon: GridIcon, end: true },
  { to: CHAT_PATH, label: "New chat", Icon: ChatPlusIcon, onClick: startNewChat },
  { to: "/rm/applications", label: "My applications", Icon: ClipboardIcon },
];

const UW_NAV: NavItem[] = [{ to: "/uw", label: "Application queue", Icon: InboxIcon }];

// In the menu that opens from the Relationship Manager's name.
const RM_ACCOUNT_ACTIONS: AccountAction[] = [
  {
    label: "Re-index policies",
    busyLabel: "Re-indexing...",
    Icon: RefreshIcon,
    confirm:
      "Re-index the policy documents?\n\nThis deletes ALL indexed policy chunks, then reads and indexes every PDF in the policy folder again. It takes a minute or two.",
    run: async () => {
      const r = await reindexCorpus();
      return `${r.files.length} PDFs, ${r.chunks_ingested} chunks indexed.`;
    },
  },
];

// In the menu that opens from the Underwriter's name.
const UW_ACCOUNT_ACTIONS: AccountAction[] = [
  {
    label: "Re-index analysis policy",
    busyLabel: "Re-indexing...",
    Icon: RefreshIcon,
    confirm:
      "Re-index the analysis policy?\n\nThis deletes ALL indexed analysis-policy chunks, then reads and indexes every PDF in the analysis policy folder again. The bank policy index is not touched. It takes a minute.",
    run: async () => {
      const r = await reindexAnalysisPolicy();
      return `${r.files.length} PDFs, ${r.chunks_ingested} chunks indexed.`;
    },
  },
];

/** Only a signed-in user with this role; anyone else goes to sign-in (or their own home). */
function RequireRole({ role, children }: { role: Role; children: ReactNode }) {
  const { user } = useAuth();
  const location = useLocation();
  if (!user) return <Navigate to={role === "uw" ? "/login?as=uw" : "/login"} replace state={{ from: location.pathname }} />;
  if (user.role !== role) return <Navigate to={homeFor(user.role)} replace />;
  return <>{children}</>;
}

/** A fresh chat each time "New chat" is chosen (the location state carries a new key). */
function ChatRoute() {
  const location = useLocation();
  const fresh = (location.state as { fresh?: number } | null)?.fresh;
  return <ChatScreen key={fresh ?? "chat"} />;
}

function Home() {
  const { user } = useAuth();
  return <Navigate to={user ? homeFor(user.role) : "/login"} replace />;
}

export default function App() {
  return (
    <Routes>
      <Route path="/login" element={<LoginScreen />} />
      <Route
        path="/rm"
        element={
          <RequireRole role="rm">
            <AppShell nav={RM_NAV} accountActions={RM_ACCOUNT_ACTIONS} />
          </RequireRole>
        }
      >
        <Route index element={<RmDashboard />} />
        <Route path="chat" element={<ChatRoute />} />
        <Route path="applications" element={<MyApplications />} />
        <Route path="applications/:number" element={<ApplicationReportView />} />
      </Route>
      <Route
        path="/uw"
        element={
          <RequireRole role="uw">
            <AppShell nav={UW_NAV} accountActions={UW_ACCOUNT_ACTIONS} />
          </RequireRole>
        }
      >
        <Route index element={<UnderwriterQueue />} />
        <Route path="applications/:number" element={<ApplicationReportView />} />
      </Route>
      <Route path="*" element={<Home />} />
    </Routes>
  );
}
