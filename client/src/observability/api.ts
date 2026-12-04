import { getJson } from "../api";
import type { AgentCalls, CallDetail, ModelUsage, ObservabilitySummary, SessionDetail, SessionRow, UploadDetail, UploadsSummary } from "./types";

/** GET /api/observability/uploads/{file_id}: one uploaded file, its classification and model calls. */
export const getUpload = (fileId: string, signal?: AbortSignal) =>
  getJson<UploadDetail>(`/observability/uploads/${encodeURIComponent(fileId)}`, "Could not load this file.", signal);

/** GET /api/observability/uploads: uploaded files across sessions in the last `days` days (0: all time). */
export const getUploads = (days: number, signal?: AbortSignal) =>
  getJson<UploadsSummary>(`/observability/uploads?days=${days}`, "Could not load the uploads.", signal);

/** GET /api/observability/models: each model's usage, cost and price in the last `days` days (0: all time). */
export const getModels = (days: number, signal?: AbortSignal) =>
  getJson<{ days: number; truncated: boolean; models: ModelUsage[] }>(
    `/observability/models?days=${days}`,
    "Could not load the models.",
    signal,
  );

/** GET /api/observability/sessions: conversations with their model usage. */
export const getSessions = (signal?: AbortSignal) =>
  getJson<{ sessions: SessionRow[]; total: number }>("/observability/sessions", "Could not load the sessions.", signal);

/** GET /api/observability/sessions/{id}: one conversation with its model calls. */
export const getSession = (id: string, signal?: AbortSignal) =>
  getJson<SessionDetail>(`/observability/sessions/${encodeURIComponent(id)}`, "Could not load this session.", signal);

/** GET /api/observability/calls/{id}: everything saved for one call. */
export const getCall = (id: string, signal?: AbortSignal) =>
  getJson<CallDetail>(`/observability/calls/${encodeURIComponent(id)}`, "Could not load this call.", signal);

/** GET /api/observability/summary: the last `days` days (0: all time). Admin only. */
export const getObservabilitySummary = (days: number, signal?: AbortSignal) =>
  getJson<ObservabilitySummary>(`/observability/summary?days=${days}`, "Could not load the observability data.", signal);

/** GET /api/observability/agents/{agent}/calls: the agent's latest calls in the last `days` days (0: all time). */
export const getAgentCalls = (agent: string, days: number, signal?: AbortSignal) =>
  getJson<AgentCalls>(
    `/observability/agents/${encodeURIComponent(agent)}/calls?days=${days}`,
    "Could not load the calls.",
    signal,
  );
