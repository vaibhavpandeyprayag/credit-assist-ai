import { getBlob, getJson, postJson } from "../api";
import type {
  AgentCalls,
  CallDetail,
  EvalJob,
  EvalRunDetail,
  EvalRuns,
  LogLevelFilter,
  LogsResult,
  ModelUsage,
  ObservabilitySummary,
  SessionDetail,
  SessionRow,
  TrafficRequestDetail,
  TrafficRequests,
  TrafficSummary,
  UploadDetail,
  UploadsSummary,
} from "./types";

/** GET /api/observability/traffic: API requests in the last `days` days (0: all time). */
export const getTraffic = (days: number, signal?: AbortSignal) =>
  getJson<TrafficSummary>(`/observability/traffic?days=${days}`, "Could not load the API traffic.", signal);

/** GET /api/observability/traffic/requests: the newest API requests in the last `days` days (0: all time). */
export const getTrafficRequests = (days: number, endpoint: { method: string; route: string } | null, signal?: AbortSignal) =>
  getJson<TrafficRequests>(
    `/observability/traffic/requests?days=${days}` +
      (endpoint ? `&method=${encodeURIComponent(endpoint.method)}&route=${encodeURIComponent(endpoint.route)}` : ""),
    "Could not load the requests.",
    signal,
  );

/** GET /api/observability/traffic/requests/{id}: one API request, its model calls and log entries. */
export const getTrafficRequest = (id: string, signal?: AbortSignal) =>
  getJson<TrafficRequestDetail>(`/observability/traffic/requests/${encodeURIComponent(id)}`, "Could not load this request.", signal);

/** GET /api/observability/logs: application logs at `level` or above in the last `days` days (0: all time). */
export const getLogs = (days: number, level: LogLevelFilter, signal?: AbortSignal) =>
  getJson<LogsResult>(`/observability/logs?days=${days}&level=${level}`, "Could not load the logs.", signal);

/** GET /api/observability/uploads/{file_id}: one uploaded file, its classification and model calls. */
export const getUpload = (fileId: string, signal?: AbortSignal) =>
  getJson<UploadDetail>(`/observability/uploads/${encodeURIComponent(fileId)}`, "Could not load this file.", signal);

/** GET /api/observability/uploads/{file_id}/content: the uploaded file itself, to view it. */
export const getUploadContent = (fileId: string, signal?: AbortSignal) =>
  getBlob(`/observability/uploads/${encodeURIComponent(fileId)}/content`, "Could not open this file.", signal);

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

/** GET /api/observability/evals/{eval}/runs: the eval's saved runs and the run started from the page. */
export const getEvalRuns = (evalId: string, signal?: AbortSignal) =>
  getJson<EvalRuns>(`/observability/evals/${encodeURIComponent(evalId)}/runs`, "Could not load the runs.", signal);

/** POST /api/observability/evals/{eval}/run: run the eval in the background (409 while it runs). */
export const startEval = (evalId: string) =>
  postJson<{ job: EvalJob }>(`/observability/evals/${encodeURIComponent(evalId)}/run`, "Could not start the eval.");

/** GET /api/observability/evals/{eval}/job: progress of the run started from the page. */
export const getEvalJob = (evalId: string, signal?: AbortSignal) =>
  getJson<{ job: EvalJob | null }>(`/observability/evals/${encodeURIComponent(evalId)}/job`, "Could not load the progress.", signal);

/** GET /api/observability/evals/{eval}/runs/{run_id}: one saved run with every case. */
export const getEvalRun = (evalId: string, runId: string, signal?: AbortSignal) =>
  getJson<EvalRunDetail>(
    `/observability/evals/${encodeURIComponent(evalId)}/runs/${encodeURIComponent(runId)}`,
    "Could not load this run.",
    signal,
  );
