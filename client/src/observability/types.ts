import type { SavedMessage } from "../types";

/** Usage, latency, tokens and cost for a group of model call attempts. */
export interface UsageTotals {
  calls: number;
  llm_calls: number; // chat model (structured and streamed)
  embedding_calls: number; // embedding model
  errors: number;
  cancelled: number;
  error_rate: number; // 0..1
  llm_avg_latency_ms: number | null; // successful LLM calls only (a Q&A streamed reply: to first chunk); embedding calls have none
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
  counts: {
    sessions: number; // conversations that made a model call in the period
    applications: number; // applications submitted in the period
  };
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
  kind: "chat" | "stream" | "embedding"; // chat and stream: LLM call; embedding: embedding model call
  model: string;
  status: CallStatus;
  prompt_preview: string | null; // the instructions, on one line and short (null for calls recorded earlier)
  response_name: string; // "OK", the error type (e.g. "BadRequestError") or "Cancelled"
  status_code: number | null; // HTTP status, when there is one
  latency_ms: number | null; // LLM latency (a Q&A streamed reply: time to first chunk); null for an embedding call
  total_latency_ms?: number | null; // Q&A streamed reply only: the whole reply, until its last chunk
  first_chunk_ms?: number | null; // Q&A streamed reply only: time to the first chunk
  input_tokens: number | null;
  cached_tokens: number | null;
  output_tokens: number | null;
  cost_usd: number | null;
}

/** GET /api/observability/calls/{id}: everything saved for one call. */
export interface CallDetail extends CallRow {
  name: string | null; // the structured-output schema name
  agent: string;
  session_id: string | null;
  application_numbers: string[];
  error: string | null;
  reasoning_tokens: number | null;
  prompt: { role: string; content: string }[] | null; // empty once the conversation is deleted
  response: string | null;
  raw_response?: string | null; // the whole API response body as JSON text (absent for calls recorded earlier)
}

/** GET /api/observability/models: each model used in the period. */
export interface ModelUsage extends UsageTotals {
  model: string;
  type: "llm" | "embedding";
  agents: string[];
  price: { input: number; cached_input: number; output: number } | null; // USD per 1M tokens
}

/** GET /api/observability/sessions: conversations with their model usage, most recently active first. */
export interface SessionUsage {
  calls: number;
  llm_calls: number;
  embedding_calls: number;
  errors: number;
  input_tokens: number;
  output_tokens: number;
  cost_usd: number;
}

export interface SessionRow extends SessionUsage {
  session_id: string;
  title: string;
  owner: string | null;
  owner_role: string | null; // "rm", "uw", "admin"
  product: string | null;
  application_numbers: string[];
  message_count: number;
  created_at: string | null;
  updated_at: string | null;
}

export interface SessionCall extends CallRow {
  agent: string;
  name: string | null;
  error: string | null;
  turn: number | null; // index of the transcript message the turn starts at (null: recorded before turns)
}

/** GET /api/observability/sessions/{id}: the conversation's messages and its calls, oldest first. */
export interface SessionDetail {
  session_id: string;
  title: string;
  owner: string | null;
  product: string | null;
  application_numbers: string[];
  created_at: string | null;
  updated_at: string | null;
  messages: SavedMessage[];
  calls: SessionCall[];
  usage: SessionUsage;
}

/** GET /api/observability/uploads: files uploaded across sessions. */
export interface UploadedFileRow {
  file_id: string;
  name: string;
  type: string; // "PDF" | "Image"
  content_type: string | null;
  size: number; // bytes
  pages_read: number;
  page_count: number;
  text_pages: number; // pages with a text layer
  image_pages: number; // pages read as images (scans, photos)
  uploaded_at: string | null;
  session_id: string | null;
  owner: string | null;
  owner_role: string | null;
  documents: string[]; // what the classification assigned the file to
  ai_classified: boolean; // the AI set the document type of at least one part
  duplicate: boolean; // the same file (same SHA-256) was uploaded more than once
}

export interface UploadsSummary {
  days: number;
  truncated: boolean;
  totals: {
    files: number;
    sessions: number;
    bytes: number;
    average_bytes: number | null;
    pages: number;
    text_pages: number;
    image_pages: number;
    duplicates: number;
    ai_classified_files: number; // at least one part classified by the AI
    not_ai_classified_files: number; // the AI classified none of the file
    set_by_hand_files: number; // of those, the RM then chose the document type by hand
    largest: { name: string; bytes: number } | null;
  };
  by_type: { type: string; files: number; bytes: number; pages: number }[];
  by_document: { document: string; parts: number }[];
  files: UploadedFileRow[];
}

/** GET /api/observability/uploads/{file_id}: one uploaded file. */
export interface UploadDetail {
  file_id: string;
  name: string;
  type: string;
  content_type: string | null;
  size: number;
  sha256: string | null;
  page_count: number;
  pages_read: number;
  pages: { page: number; source: string }[]; // source: "text" (text layer) or "image"
  uploaded_at: string | null;
  session_id: string | null;
  owner: string | null;
  owner_role: string | null;
  copies: number; // other uploads of the same file (same SHA-256)
  segments: {
    segment: number | null;
    pages: number[];
    suggested: string | null; // the AI's best guess, even below the confidence threshold
    confidence: number | null;
    document: string | null; // the document type the pages were assigned to
    by: "ai" | "user" | null;
  }[];
  ai_classified: boolean;
  calls: SessionCall[]; // the classification and extraction calls that read the file
}

/** Totals for a group of API requests. */
export interface TrafficTotals {
  requests: number;
  client_errors: number; // 4xx
  server_errors: number; // 5xx
  no_response: number; // the client left before the response started
  avg_ms: number | null; // null when there are no requests yet
  max_ms: number | null;
  last_at: string | null;
}

/** GET /api/observability/traffic: API requests in the period. */
export interface TrafficSummary {
  days: number;
  truncated: boolean;
  totals: TrafficTotals;
  endpoints: (TrafficTotals & { method: string; route: string })[];
  recent_failures: { at: string; method: string; route: string; status: number | null; duration_ms: number | null }[];
}

export type LogLevelFilter = "info" | "warning" | "error";

/** GET /api/observability/logs: application logs, newest first. */
export interface LogsResult {
  days: number;
  level: LogLevelFilter;
  counts: Record<string, number>; // by level name, in the period
  total: number; // logs matching the filter
  logs: { id: string; at: string; level: string; logger: string; message: string; trace: string | null; where: string | null }[];
}

/** GET /api/observability/traffic/requests: the newest API requests. */
export interface TrafficRequests {
  days: number;
  method: string | null; // set when the list is one endpoint's
  route: string | null;
  total: number; // requests in the period (the list may be shorter)
  requests: { id: string; at: string; method: string; route: string; status: number | null; duration_ms: number | null }[];
}

/** GET /api/observability/traffic/requests/{id}: one API request. Fields after `duration_ms` are absent for
 *  requests recorded before they were saved. */
export interface TrafficRequestDetail {
  id: string;
  at: string;
  method: string;
  route: string;
  matched: boolean; // a route of the app matched the address
  status: number | null;
  duration_ms: number | null;
  kind: "ok" | "client_error" | "server_error" | "no_response";
  request_id?: string;
  path?: string;
  query?: string | null;
  user?: string | null;
  role?: string | null;
  request_bytes?: number | null;
  response_bytes?: number;
  user_agent?: string | null;
  // Headers (secrets masked) and body as text (JSON secrets masked; files and binary only described; long bodies cut).
  request?: { headers: Record<string, string>; body: string | null };
  response?: { headers: Record<string, string>; body: string | null };
  calls: SessionCall[]; // model calls made while handling the request
  logs: LogsResult["logs"]; // log entries written while handling it
}

/** One score of an eval run, with its threshold (`at_most`: a count that must not exceed it). */
export interface EvalScore {
  name: string;
  value: number;
  threshold: number | null;
  at_most: boolean;
  ok: boolean | null;
}

/** One eval in one saved run (from the Evals page or `python -m evals.run`). */
export interface EvalRun {
  run_id: string; // e.g. "router_intents-20261209T070505Z"
  eval_id: string;
  eval_name: string;
  source: "page" | "cli"; // started from the Evals page or `python -m evals.run`
  started_by: string | null; // the admin who started it from the page
  started_at: string;
  finished_at: string;
  duration_ms: number;
  fresh: boolean; // the specs were compiled again (false: the cached specs were graded)
  passed: boolean;
  scores: EvalScore[];
}

/** A run started from the Evals page, while it runs and after it ends. */
export interface EvalJob {
  eval: string;
  status: "running" | "done" | "error";
  started_at: string;
  finished_at: string | null;
  done: number;
  total: number | null; // known after the first case
  steps: { label: string; ok: boolean; detail: string }[]; // one per case, in order
  run_id: string | null; // the saved run, once done
  passed: boolean | null;
  error: string | null;
}

/** GET /api/observability/evals/{eval}/runs: one eval's saved runs (newest first) and its page run. */
export interface EvalRuns {
  runs: EvalRun[];
  job: EvalJob | null;
}

/** A router eval case with the router's answer. */
export interface RouterEvalCase {
  message: string;
  step: string | null;
  expected: string;
  got: string;
  ok: boolean;
  key?: string; // typed commands: the expected detail key
  got_key?: string | null;
}

/** One rule of a compiler eval case: the compiled rule against the policy, and its threshold checks. */
export interface CompilerRuleResult {
  rule_id: string;
  status: "ok" | "wrong" | "missing" | "unexpected"; // unexpected: compiled although not expected
  text: string | null;
  condition: string | null; // null when the rule was not compiled
  outcome: string | null;
  expected_outcome: string | null;
  waivable: boolean | null;
  expected_waivable: boolean | null;
  probes: { inputs: Record<string, unknown>; expected: boolean; got: boolean | string; ok: boolean }[];
}

/** One case of a saved run: a compiler case has the counts (and, in newer runs, every rule); the router's one
 *  case has every message. */
export interface EvalCase {
  case?: string | null;
  error?: string | null;
  failures: string[];
  expected?: number;
  present?: number;
  outcome_ok?: number;
  waivable_ok?: number;
  probes?: number;
  probes_ok?: number;
  unexpected?: string[];
  rules?: CompilerRuleResult[];
  intents?: RouterEvalCase[];
  typed?: RouterEvalCase[];
}

/** GET /api/observability/evals/{eval}/runs/{file}: one saved run with every case. */
export interface EvalRunDetail extends EvalRun {
  cases: EvalCase[];
}
