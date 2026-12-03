import { getJson } from "../api";
import type { AgentCalls, CallDetail, ObservabilitySummary } from "./types";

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
