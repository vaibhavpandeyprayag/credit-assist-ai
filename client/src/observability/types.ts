/** Usage, latency, tokens and cost for a group of LLM call attempts. */
export interface UsageTotals {
  calls: number;
  errors: number;
  cancelled: number;
  error_rate: number; // 0..1
  avg_latency_ms: number | null; // successful calls only
  p95_latency_ms: number | null;
  input_tokens: number;
  cached_tokens: number;
  output_tokens: number;
  reasoning_tokens: number;
  cost_usd: number;
  unpriced_calls: number; // calls without a price or token usage
  last_at: string | null;
}

export interface AgentUsage extends UsageTotals {
  agent: string;
}

export interface ApplicationUsage extends UsageTotals {
  session_id: string;
  deleted: boolean; // the conversation was deleted
  owner: string | null;
  product: string | null;
  application_numbers: string[];
}

export interface ObservabilitySummary {
  days: number;
  since: string | null;
  truncated: boolean;
  totals: UsageTotals;
  by_agent: AgentUsage[];
  by_application: ApplicationUsage[];
  unattributed: UsageTotals;
  recent_errors: { at: string; agent: string | null; model: string | null; error: string | null; session_id: string | null }[];
  prices: Record<string, { input: number; cached_input: number; output: number }>;
}

/** GET /api/observability/agents/{agent}/calls: one agent's calls, newest first. */
export interface AgentCalls {
  agent: string;
  days: number;
  total: number; // calls in the period (the list may be shorter)
  calls: CallRow[];
}

export type CallStatus = "ok" | "error" | "cancelled";

export interface CallRow {
  id: string;
  at: string;
  status: CallStatus;
  prompt_preview: string | null; // the instructions, on one line and short (null for calls recorded earlier)
  response_name: string; // "OK", the error type (e.g. "BadRequestError") or "Cancelled"
  status_code: number | null; // HTTP status, when there is one
  latency_ms: number | null;
}

/** GET /api/observability/calls/{id}: everything saved for one call. */
export interface CallDetail extends CallRow {
  kind: "chat" | "stream" | "embedding";
  model: string;
  name: string | null; // the structured-output schema name
  agent: string;
  session_id: string | null;
  application_numbers: string[];
  error: string | null;
  input_tokens: number | null;
  cached_tokens: number | null;
  output_tokens: number | null;
  reasoning_tokens: number | null;
  tokens_estimated?: boolean;
  cost_usd: number | null;
  prompt: { role: string; content: string }[] | null; // empty once the conversation is deleted
  response: string | null;
}
