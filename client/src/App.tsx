import type { ReactNode } from "react";
import { Navigate, Route, Routes, useLocation, useParams } from "react-router-dom";
import { homeFor, useAuth } from "./auth/AuthContext";
import { startNewChat } from "./hooks/useAssistant";
import { reindexCorpus } from "./api";
import {
  BoltIcon,
  ChartIcon,
  ChatIcon,
  ChatPlusIcon,
  CheckCircleIcon,
  ClipboardIcon,
  ClockIcon,
  FileIcon,
  GridIcon,
  InboxIcon,
  RefreshIcon,
  UploadIcon,
} from "./components/icons";
import AppShell, { type AccountAction, type NavItem } from "./components/layout/AppShell";
import AgentCallsView from "./observability/AgentCallsView";
import EvalsView from "./observability/EvalsView";
import LogsView from "./observability/LogsView";
import TrafficRequestDetailView from "./observability/TrafficRequestDetailView";
import TrafficRequestsView from "./observability/TrafficRequestsView";
import TrafficView from "./observability/TrafficView";
import CallDetailView from "./observability/CallDetailView";
import ObservabilityDashboard from "./observability/ObservabilityDashboard";
import ModelsView from "./observability/ModelsView";
import SessionDetailView from "./observability/SessionDetailView";
import SessionsView from "./observability/SessionsView";
import UploadDetailView from "./observability/UploadDetailView";
import UploadsView from "./observability/UploadsView";
import ApplicationReportView from "./screens/ApplicationReportView";
import LoginScreen from "./screens/LoginScreen";
import ChatHistory from "./screens/rm/ChatHistory";
import ChatScreen from "./screens/rm/ChatScreen";
import MyApplications from "./screens/rm/MyApplications";
import RmDashboard from "./screens/rm/RmDashboard";
import { CHAT_PATH, CHATS_PATH } from "./screens/rm/useNewChat";
import UnderwriterQueue from "./screens/uw/UnderwriterQueue";
import type { Role } from "./types";

const RM_NAV: NavItem[] = [
  { to: "/rm", label: "Dashboard", Icon: GridIcon, end: true },
  { to: CHAT_PATH, label: "New chat", Icon: ChatPlusIcon, onClick: startNewChat },
  { to: CHATS_PATH, label: "Chat history", Icon: ChatIcon },
  { to: "/rm/applications", label: "My applications", Icon: ClipboardIcon },
];

const UW_NAV: NavItem[] = [{ to: "/uw", label: "Application queue", Icon: InboxIcon }];

const ADMIN_NAV: NavItem[] = [
  { to: "/admin", label: "Dashboard", Icon: ChartIcon, end: true },
  { to: "/admin/sessions", label: "Sessions", Icon: ChatIcon },
  { to: "/admin/models", label: "Models", Icon: BoltIcon },
  { to: "/admin/uploads", label: "Uploads", Icon: UploadIcon },
  { to: "/admin/traffic", label: "API Traffic", Icon: ClockIcon },
  { to: "/admin/logs", label: "Logs", Icon: FileIcon },
  { to: "/admin/evals", label: "Evals", Icon: CheckCircleIcon },
];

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

/** Only a signed-in user with this role; anyone else goes to sign-in (or their own home). */
function RequireRole({ role, children }: { role: Role; children: ReactNode }) {
  const { user } = useAuth();
  const location = useLocation();
  if (!user) return <Navigate to={role === "rm" ? "/login" : `/login?as=${role}`} replace state={{ from: location.pathname }} />;
  if (user.role !== role) return <Navigate to={homeFor(user.role)} replace />;
  return <>{children}</>;
}

/** A fresh chat each time "New chat" is chosen (the location state carries a new key). */
function ChatRoute() {
  const location = useLocation();
  const fresh = (location.state as { fresh?: number } | null)?.fresh;
  return <ChatScreen key={fresh ?? "chat"} />;
}

/** A saved conversation, opened from the chat history to continue it. */
function ResumeChatRoute() {
  const { sessionId = "" } = useParams();
  return <ChatScreen key={sessionId} resume={sessionId} />;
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
        <Route path="chats" element={<ChatHistory />} />
        <Route path="chats/:sessionId" element={<ResumeChatRoute />} />
        <Route path="applications" element={<MyApplications />} />
        <Route path="applications/:number" element={<ApplicationReportView />} />
      </Route>
      <Route
        path="/uw"
        element={
          <RequireRole role="uw">
            <AppShell nav={UW_NAV} />
          </RequireRole>
        }
      >
        <Route index element={<UnderwriterQueue />} />
        <Route path="applications/:number" element={<ApplicationReportView />} />
      </Route>
      <Route
        path="/admin"
        element={
          <RequireRole role="admin">
            <AppShell nav={ADMIN_NAV} />
          </RequireRole>
        }
      >
        <Route index element={<ObservabilityDashboard />} />
        <Route path="agents/:agent" element={<AgentCallsView />} />
        <Route path="calls/:id" element={<CallDetailView />} />
        <Route path="sessions" element={<SessionsView />} />
        <Route path="models" element={<ModelsView />} />
        <Route path="uploads" element={<UploadsView />} />
        <Route path="uploads/:id" element={<UploadDetailView />} />
        <Route path="traffic" element={<TrafficView />} />
        <Route path="traffic/requests" element={<TrafficRequestsView />} />
        <Route path="traffic/requests/:id" element={<TrafficRequestDetailView />} />
        <Route path="logs" element={<LogsView />} />
        <Route path="evals" element={<EvalsView />} />
        <Route path="sessions/:id" element={<SessionDetailView />} />
      </Route>
      <Route path="*" element={<Home />} />
    </Routes>
  );
}
