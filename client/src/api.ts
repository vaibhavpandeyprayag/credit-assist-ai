import { getToken } from "./auth";
import { AUTH_EXPIRED_EVENT } from "./events";
import type {
  ApplicationList,
  ApplicationRecord,
  ChatDetail,
  ChatSummary,
  ChunkPreview,
  DocumentExtraction,
  EligibilityEvent,
  ExtractionEvent,
  Portal,
  Product,
  ProductSummary,
  RagAnswer,
  Role,
  SubmitApplicationBody,
  SubmittedApplication,
  Session,
  StoredMessage,
  Turn,
} from "./types";

const BASE = import.meta.env.VITE_API_BASE_URL ?? "/api";

/** fetch with the bearer token; network failures become a readable error, aborts pass through. */
async function send(path: string, init: RequestInit, json: boolean): Promise<{ res: Response; token: string | null }> {
  const token = getToken();
  const headers: Record<string, string> = {};
  if (json && init.body) headers["Content-Type"] = "application/json";
  if (token) headers.Authorization = `Bearer ${token}`;
  try {
    return { res: await fetch(`${BASE}${path}`, { ...init, headers }), token };
  } catch (err) {
    if (err instanceof DOMException && err.name === "AbortError") throw err;
    throw new Error("Cannot reach the server. Please try again.");
  }
}

/** Turn an error response into a thrown Error; a rejected token also ends the session. */
async function fail(res: Response, token: string | null, fallbackError: string): Promise<never> {
  const body = await res.json().catch(() => null);
  const detail = typeof body?.detail === "string" ? body.detail : fallbackError;
  // (A 401 without a token is just a failed login.)
  if (res.status === 401 && token) window.dispatchEvent(new CustomEvent(AUTH_EXPIRED_EVENT, { detail }));
  throw new Error(detail);
}

/** JSON request with readable errors. */
async function request<T>(path: string, init: RequestInit, fallbackError: string): Promise<T> {
  const { res, token } = await send(path, init, true);
  if (!res.ok) return fail(res, token, fallbackError);
  if (res.status === 204) return undefined as T; // e.g. DELETE: no body
  return res.json() as Promise<T>;
}

const json = (method: string, body: unknown): RequestInit => ({
  method,
  body: JSON.stringify(body),
});

// ---------- Auth ----------
interface LoginResponse {
  username: string;
  name: string;
  role: Role;
  access_token: string;
  token_type: "bearer";
  expires_at: string;
}

export async function login(username: string, password: string, portal: Portal): Promise<Session> {
  const r = await request<LoginResponse>(
    "/auth/login",
    json("POST", { username, password, portal }),
    "Sign in failed. Please try again.",
  );
  return { username: r.username, name: r.name, role: r.role, token: r.access_token, expiresAt: r.expires_at };
}

// ---------- Corpus ----------
export interface ReindexResult {
  files: string[];
  chunks_deleted: number;
  chats_deleted: number;
  chunks_ingested: number;
}

export const reindexCorpus = () =>
  request<ReindexResult>("/corpus/reindex", { method: "POST" }, "Re-index failed. Please try again.");

// ---------- Chat (the owner comes from the token) ----------
export const askQuestion = (query: string, history: Turn[], signal?: AbortSignal) =>
  request<RagAnswer>(
    "/rag/answer",
    { ...json("POST", { query, history }), signal },
    "The assistant could not answer. Please try again.",
  );

export const getChunk = (chunkId: string) =>
  request<ChunkPreview>(
    `/rag/chunks/${encodeURIComponent(chunkId)}`,
    {},
    "Could not load this passage.",
  );

export const listChats = () => request<ChatSummary[]>("/chats", {}, "Could not load saved chats.");

export const getChat = (id: string, signal?: AbortSignal) =>
  request<ChatDetail>(`/chats/${encodeURIComponent(id)}`, { signal }, "Could not open this chat.");

export const createChat = (messages: StoredMessage[]) =>
  request<ChatSummary>("/chats", json("POST", { messages }), "Could not save the chat.");

export const updateChat = (id: string, messages: StoredMessage[]) =>
  request<ChatSummary>(
    `/chats/${encodeURIComponent(id)}`,
    json("PUT", { messages }),
    "Could not update the chat.",
  );

export const renameChat = (id: string, title: string) =>
  request<ChatSummary>(
    `/chats/${encodeURIComponent(id)}`,
    json("PATCH", { title }),
    "Could not rename the chat.",
  );

export const deleteChat = (id: string) =>
  request<void>(`/chats/${encodeURIComponent(id)}`, { method: "DELETE" }, "Could not delete the chat.");

// ---------- Products ----------
export const listProducts = () =>
  request<ProductSummary[]>("/products", {}, "Could not load products.");

export const getProduct = (code: string) =>
  request<Product>(`/products/${encodeURIComponent(code)}`, {}, "Could not load this product.");

// ---------- Document extraction ----------
/** Upload the documents and stream the Document Agent's results as they arrive. */
export async function runExtraction(
  productCode: string,
  files: Record<string, File[]>,
  values: Record<string, unknown>,
  onEvent: (event: ExtractionEvent) => void,
  signal?: AbortSignal,
): Promise<void> {
  const body = new FormData();
  for (const [key, list] of Object.entries(files)) {
    for (const file of list) body.append(`file:${key}`, file, file.name);
  }
  body.append("values", JSON.stringify(values));

  const { res, token } = await send(`/extraction/${encodeURIComponent(productCode)}`, { method: "POST", body, signal }, false);
  if (!res.ok) return fail(res, token, "Could not start the document check.");
  await readEvents(res, onEvent);
}

/** Read a newline-delimited JSON response, one event per line, as the lines arrive. */
async function readEvents<E>(res: Response, onEvent: (event: E) => void): Promise<void> {
  if (!res.body) throw new Error("The server sent no results.");
  const reader = res.body.getReader();
  const decoder = new TextDecoder();
  let buffer = "";
  for (;;) {
    const { value, done } = await reader.read();
    buffer += decoder.decode(value, { stream: !done });
    const lines = buffer.split("\n");
    buffer = lines.pop() ?? "";
    for (const line of lines) if (line.trim()) onEvent(JSON.parse(line) as E);
    if (done) break;
  }
  if (buffer.trim()) onEvent(JSON.parse(buffer) as E);
}

// ---------- Eligibility ----------
/** Check the application against the policy rules and stream the Policy Agent's steps. */
export async function checkEligibility(
  productCode: string,
  values: Record<string, unknown>,
  documents: DocumentExtraction[],
  onEvent: (event: EligibilityEvent) => void,
  signal?: AbortSignal,
): Promise<void> {
  const { res, token } = await send(
    `/eligibility/${encodeURIComponent(productCode)}`,
    { ...json("POST", { values, documents }), signal },
    true,
  );
  if (!res.ok) return fail(res, token, "Could not check eligibility. Please try again.");
  await readEvents(res, onEvent);
}

// ---------- Applications ----------
/** Submit an Eligible or Refer application. The server re-checks eligibility before saving it. */
export const submitApplication = (body: SubmitApplicationBody) =>
  request<SubmittedApplication>("/applications", json("POST", body), "Could not submit the application. Please try again.");

export const listApplications = (signal?: AbortSignal) =>
  request<ApplicationList>("/applications", { signal }, "Could not load the applications.");

export const getApplication = (applicationNo: string, signal?: AbortSignal) =>
  request<ApplicationRecord>(`/applications/${encodeURIComponent(applicationNo)}`, { signal }, "Could not open this application.");

/** The submitted application as a PDF file. */
export async function downloadApplicationPdf(applicationNo: string): Promise<Blob> {
  const { res, token } = await send(`/applications/${encodeURIComponent(applicationNo)}/pdf`, {}, false);
  if (!res.ok) return fail(res, token, "Could not download the application. Please try again.");
  return res.blob();
}
