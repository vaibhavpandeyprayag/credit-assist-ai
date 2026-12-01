import { AUTH_EXPIRED_EVENT, getToken } from "./auth/session";
import type {
  Action,
  ApplicationReport,
  ApplicationRow,
  DecisionKind,
  RevertFollowUp,
  RmDashboard,
  Role,
  Session,
  UploadResult,
} from "./types";

const BASE = import.meta.env.VITE_API_BASE_URL ?? "/api";

export type ChatEvent = { event: string; data: Record<string, unknown> };

/** fetch with the bearer token; network failures become a readable error, aborts pass through. */
async function send(path: string, init: RequestInit = {}, offline = "I can't reach the server right now. Please try again."): Promise<Response> {
  const token = getToken();
  const headers = new Headers(init.headers);
  if (token) headers.set("Authorization", `Bearer ${token}`);
  try {
    return await fetch(`${BASE}${path}`, { ...init, headers });
  } catch (err) {
    if (err instanceof DOMException && err.name === "AbortError") throw err;
    throw new Error(offline);
  }
}

/** Throw the server's message; a rejected token also ends the session. */
async function readError(res: Response, fallback: string): Promise<never> {
  const body = await res.json().catch(() => null);
  const detail = typeof body?.detail === "string" ? body.detail : fallback;
  if (res.status === 401 && getToken()) window.dispatchEvent(new CustomEvent(AUTH_EXPIRED_EVENT, { detail }));
  throw new Error(detail);
}

async function getJson<T>(path: string, fallback: string, signal?: AbortSignal): Promise<T> {
  const res = await send(path, { signal });
  if (!res.ok) return readError(res, fallback);
  return res.json() as Promise<T>;
}

// ---------- sign-in ----------
interface LoginResponse {
  access_token: string;
  expires_at: string;
  user: Session["user"];
}

export async function login(username: string, password: string, role: Role): Promise<Session> {
  let res: Response;
  try {
    res = await fetch(`${BASE}/auth/login`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ username, password, role }),
    });
  } catch {
    throw new Error("I can't reach the server right now. Please try again.");
  }
  if (!res.ok) {
    const body = await res.json().catch(() => null);
    throw new Error(typeof body?.detail === "string" ? body.detail : "Sign-in failed. Please try again.");
  }
  const r = (await res.json()) as LoginResponse;
  return { token: r.access_token, expiresAt: r.expires_at, user: r.user };
}

// ---------- applications ----------
export const getRmDashboard = (signal?: AbortSignal) =>
  getJson<RmDashboard>("/rm/dashboard", "Could not load your dashboard.", signal);

export const getRmApplications = (signal?: AbortSignal) =>
  getJson<{ applications: ApplicationRow[]; count: number }>("/rm/applications", "Could not load your applications.", signal);

export const getUnderwriterQueue = (signal?: AbortSignal) =>
  getJson<{ applications: ApplicationRow[]; count: number }>("/underwriter/queue", "Could not load the queue.", signal);

export const getApplication = (number: string, signal?: AbortSignal) =>
  getJson<ApplicationReport>(`/applications/${encodeURIComponent(number)}`, "Could not open this application.", signal);

/** Download an application's report PDF (the request needs the bearer token, so not a plain link). */
export async function downloadReport(number: string): Promise<void> {
  const res = await send(`/applications/${encodeURIComponent(number)}/report`);
  if (!res.ok) return readError(res, "Could not download the report. Please try again.");
  const url = URL.createObjectURL(await res.blob());
  const a = document.createElement("a");
  a.href = url;
  a.download = `${number}.pdf`;
  document.body.appendChild(a);
  a.click();
  a.remove();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
}

// ---------- underwriter decision ----------
async function postJson<T>(path: string, body: unknown, fallback: string): Promise<T> {
  const res = await send(path, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) });
  if (!res.ok) return readError(res, fallback);
  return res.json() as Promise<T>;
}

/** Record approve / revert / reject with its reason; returns the updated report. */
export const decideApplication = (number: string, decision: DecisionKind, reason: string) =>
  postJson<ApplicationReport>(`/applications/${encodeURIComponent(number)}/decision`, { decision, reason }, "The decision could not be saved. Please try again.");

/** An open item of the application (status Unknown or Refer), as the underwriter reviews it. */
export interface ReviewItem {
  kind: "check" | "value" | "guide"; // a rule check, a value the applicant confirmed, an analysis-guide finding
  id: string;
  item: string;
  value: string;
  status: string;
  reason: string; // why it is open
  todo: string; // what the Relationship Manager must do to clear it
  waivable: boolean; // may the underwriter pass it on their own authority
  waiver: string; // why (or why not), in the policy's terms
}

/** The reason to show for a decision (nothing is recorded): generated from the open items for approve and revert
 *  (`items`: passed on authority / asked from the RM; `blocking`: items approve can't waive), AI-drafted for reject. */
export const draftDecisionReason = (number: string, decision: DecisionKind, note = "") =>
  postJson<{ reason: string; items: ReviewItem[]; blocking: ReviewItem[]; blocked_message: string }>(
    `/applications/${encodeURIComponent(number)}/decision/draft`, { decision, note }, "Could not draft a reason. Please write one.");

// ---------- chat ----------
/** POST /api/chat and read the server-sent events as they arrive. */
export async function streamChat(
  sessionId: string,
  input: { message?: string; action?: Action },
  onEvent: (e: ChatEvent) => void,
  signal?: AbortSignal,
): Promise<void> {
  const res = await send(
    "/chat",
    {
      method: "POST",
      headers: { "Content-Type": "application/json", Accept: "text/event-stream" },
      body: JSON.stringify({ session_id: sessionId, ...input }),
      signal,
    },
    "I can't reach the server right now. Please check your connection and try again.",
  );
  if (!res.ok) return readError(res, "Your message could not be sent. Please try again.");
  return readEvents(res, onEvent);
}

/** Read a server-sent event stream, calling onEvent for each event as it arrives. */
async function readEvents(res: Response, onEvent: (e: ChatEvent) => void): Promise<void> {
  if (!res.body) throw new Error("The server sent no reply. Please try again.");
  const reader = res.body.getReader();
  const decoder = new TextDecoder();
  let buffer = "";
  for (;;) {
    const { value, done } = await reader.read();
    buffer += decoder.decode(value, { stream: !done });
    let cut: number;
    while ((cut = buffer.indexOf("\n\n")) >= 0) {
      const raw = buffer.slice(0, cut);
      buffer = buffer.slice(cut + 2);
      let event = "message";
      const data: string[] = [];
      for (const line of raw.split("\n")) {
        if (line.startsWith("event: ")) event = line.slice(7);
        else if (line.startsWith("data: ")) data.push(line.slice(6));
      }
      if (data.length) onEvent({ event, data: JSON.parse(data.join("\n")) });
    }
    if (done) break;
  }
}

/** POST /api/upload: several files at once. */
export async function uploadFiles(sessionId: string, files: File[]): Promise<UploadResult> {
  const body = new FormData();
  body.append("session_id", sessionId);
  for (const f of files) body.append("files", f, f.name);
  const res = await send("/upload", { method: "POST", body }, "The upload didn't reach the server. Please check your connection and try again.");
  if (!res.ok) return readError(res, "The upload failed. Please try again.");
  return res.json() as Promise<UploadResult>;
}

export interface ReindexResult {
  folder: string;
  files: string[];
  chunks_deleted: number;
  chunks_ingested: number;
}

/** POST /api/corpus/reindex: delete every policy chunk and index all policy PDFs again. */
export async function reindexCorpus(): Promise<ReindexResult> {
  const res = await send("/corpus/reindex", { method: "POST" });
  if (!res.ok) return readError(res, "Re-index failed. Please try again.");
  return res.json() as Promise<ReindexResult>;
}

/** POST /api/corpus/analysis/reindex (Underwriters): delete the analysis-policy index and index its PDFs again. */
export async function reindexAnalysisPolicy(): Promise<ReindexResult> {
  const res = await send("/corpus/analysis/reindex", { method: "POST" });
  if (!res.ok) return readError(res, "Re-index failed. Please try again.");
  return res.json() as Promise<ReindexResult>;
}

// ---------- revert follow-up (Relationship Managers) ----------
/** The follow-up on a reverted application: its conversation so far and its upload session. */
export const getRevertFollowUp = (number: string, signal?: AbortSignal) =>
  getJson<RevertFollowUp>(`/applications/${encodeURIComponent(number)}/revert`, "Could not load the follow-up.", signal);

/** POST /api/applications/{number}/revert/chat: one turn of the follow-up, as server-sent events. */
export async function streamRevert(
  number: string,
  input: { message?: string; action?: Action },
  onEvent: (e: ChatEvent) => void,
  signal?: AbortSignal,
): Promise<void> {
  const res = await send(
    `/applications/${encodeURIComponent(number)}/revert/chat`,
    {
      method: "POST",
      headers: { "Content-Type": "application/json", Accept: "text/event-stream" },
      body: JSON.stringify(input),
      signal,
    },
    "I can't reach the server right now. Please check your connection and try again.",
  );
  if (!res.ok) return readError(res, "Your message could not be sent. Please try again.");
  return readEvents(res, onEvent);
}

// ---------- analytics chat (Underwriters) ----------
export interface AnalyticsTurn {
  role: "user" | "assistant";
  text: string;
}

/** A confirmation card awaiting an answer, sent with a typed reply (a "yes" confirms it). */
export type PendingCard =
  | { type: "decision"; decision: DecisionKind; reason: string }
  | { type: "allowance"; rule_id: string; note: string };

/** POST /api/applications/{number}/analytics/chat; the conversation so far is sent with each question. */
export async function streamAnalytics(
  number: string,
  input: { message?: string; action?: Action; history: AnalyticsTurn[]; pending?: PendingCard },
  onEvent: (e: ChatEvent) => void,
  signal?: AbortSignal,
): Promise<void> {
  const res = await send(
    `/applications/${encodeURIComponent(number)}/analytics/chat`,
    {
      method: "POST",
      headers: { "Content-Type": "application/json", Accept: "text/event-stream" },
      body: JSON.stringify(input),
      signal,
    },
    "I can't reach the server right now. Please check your connection and try again.",
  );
  if (!res.ok) return readError(res, "Your question could not be sent. Please try again.");
  return readEvents(res, onEvent);
}
