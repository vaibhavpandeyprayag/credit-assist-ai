export type Role = "RM" | "Underwriter" | "Admin";
export type Portal = "rm" | "staff";

export interface Session {
  username: string;
  name: string;
  role: Role;
  token: string; // signed bearer token sent with every API call
  expiresAt: string; // ISO time; the session ends here (3 hours after login)
}

// ---------- Chat ----------
export interface Citation {
  ref: number; // the [n] used in the answer text
  chunk_id: string;
  source: string; // document title
  section: string | null;
  page: number | null;
  /** Chunk text (markdown). Browser-only cache: fetched by chunk_id when a preview first
   *  opens, kept in the chat's messages, and never sent to the API when saving. */
  text?: string;
}

/** One chunk as returned by GET /rag/chunks/{id}. */
export interface ChunkPreview {
  id: string;
  text: string;
  source: string;
  section: string | null;
  page: number | null;
}

export interface RagAnswer {
  answer: string;
  found: boolean; // false = "Not found in policy."
  citations: Citation[];
}

/** One earlier question/answer pair sent as conversation memory. */
export interface Turn {
  question: string;
  answer: string;
}

/** A message as stored in a saved chat. */
export interface StoredMessage {
  role: "user" | "assistant";
  text: string;
  found?: boolean | null;
  citations?: Citation[];
}

/** A message on screen. */
export interface Message extends StoredMessage {
  id: number;
  error?: boolean; // failed request: shown, but never saved or sent as memory
}

export interface ChatSummary {
  id: string;
  title: string;
  updated_at: string;
}

export interface ChatDetail extends ChatSummary {
  messages: StoredMessage[];
}

// ---------- Product master ----------
/** Which form control a product document uses. */
export type DocumentType = "text" | "number" | "date" | "select" | "boolean" | "file";

export interface ProductDocument {
  key: string;
  label: string;
  type: DocumentType;
  group: string; // section on the form
  required: boolean;
  help?: string;
  placeholder?: string;
  pattern?: string; // text: the whole value must match
  pattern_message?: string;
  uppercase?: boolean;
  max_length?: number;
  min?: number; // number
  max?: number;
  integer?: boolean; // whole numbers only
  unit?: string; // shown next to the input, e.g. "INR", "years"
  options?: { value: string; label: string }[]; // select
  accept?: string[]; // file: extensions, e.g. ".pdf"
  max_files?: number;
  max_size_mb?: number;
}

export interface ProductSummary {
  code: string;
  name: string;
  description?: string;
  loan_field_count: number;
  document_count: number;
}

export interface Product {
  code: string;
  name: string;
  description?: string;
  source?: string; // policy clause the checklist comes from
  note?: string;
  applicant_fields?: ProductDocument[]; // applicant name and phone, the same for every product
  loan_fields?: ProductDocument[]; // asked before the documents
  documents: ProductDocument[];
}

/** A form value: text/number/date/select as string, checkbox as boolean, uploads as files. */
export type FieldValue = string | boolean | File[];

// ---------- Document extraction (A1 Orchestrator + A2 Document Agent) ----------
export interface ExtractedField {
  key: string;
  label: string;
  type: string;
  value: unknown;
  confidence: number | null;
  page: number | null;
  snippet: string | null;
  min_confidence: number;
  applicable: boolean; // false when it belongs to another kind of document in the slot
  flags: string[]; // problems for human review
}

export interface QualityCheck {
  key: string;
  label: string;
  passed: boolean;
  detail: string;
}

export interface FileExtraction {
  name: string;
  pages: number;
  ocr_pages: number[];
  image_pages: number[]; // read from the text layer, but also hold images
  fields: ExtractedField[];
  checks: QualityCheck[];
  error: string | null;
}

export type DocumentStatus = "extracted" | "needs_review" | "missing" | "skipped" | "not_configured" | "error";

export interface DocumentExtraction {
  key: string;
  label: string;
  mode: string | null;
  status: DocumentStatus;
  message: string | null;
  files: FileExtraction[];
  attempt: number;
}

export interface TraceStep {
  agent: string;
  action: string;
  document: string | null;
  detail: string;
}

export type ExtractionEvent =
  | { type: "queued" | "retry"; keys: string[] }
  | { type: "result"; key: string; result: DocumentExtraction }
  | { type: "done"; trace: TraceStep[] }
  | { type: "error"; message: string };

/** What the form shows under a document while the agents work. */
export type ExtractionState =
  | { status: "processing" | "retrying"; result?: DocumentExtraction }
  | { status: "result"; result: DocumentExtraction };

// ---------- Eligibility (A4 Policy Agent) ----------
export type EligibilityStatus = "pass" | "fail" | "refer";
export type EligibilityDecision = "eligible" | "refer" | "not_eligible";

/** An input a check used: an extracted document field or a form value. */
export interface EligibilitySource {
  document: string;
  field: string;
  file: string | null;
  page: number | null;
  confidence: number | null;
  needs_review: boolean;
}

/** The policy text a rule was read from. */
export interface PolicyCitation {
  chunk_id: string;
  source: string; // policy document title
  section: string | null;
  page: number | null;
  clause: string | null; // e.g. "P01-4.1"
  quote: string; // exact policy wording the limit was taken from
}

export interface EligibilityCheck {
  key: string;
  label: string;
  status: EligibilityStatus;
  applicant: string | null;
  requirement: string; // "Not found in policy" when no rule was found
  detail: string;
  citations: PolicyCitation[];
  sources: EligibilitySource[];
}

export interface EligibilityFigure {
  key: string;
  label: string;
  value: string;
  detail: string;
}

export interface EligibilityResult {
  product_code: string;
  product_name: string;
  decision: EligibilityDecision;
  summary: string;
  employment: "salaried" | "self_employed" | null;
  checks: EligibilityCheck[];
  figures: EligibilityFigure[];
  rules: {
    queries: string[];
    passages: string[];
    found: number;
    missing: string[];
    rejected: string[];
    cached: boolean;
  };
  trace: TraceStep[];
  checked_on: string;
}

/** One step the Policy Agent reports while it works. */
export interface AgentStep {
  id: string;
  label: string;
  status: "running" | "done" | "error";
  detail: string | null;
  ms: number | null; // duration, once finished
}

export type EligibilityEvent =
  | ({ type: "step" } & AgentStep)
  | { type: "result"; result: EligibilityResult }
  | { type: "error"; message: string };

/** What is sent on submit. The server recomputes the eligibility result and checks it matches. */
export interface SubmitApplicationBody {
  product_code: string;
  values: Record<string, unknown>; // typed form values
  files: Record<string, { name: string; size: number; type: string }[]>; // uploads per slot (names only)
  documents: DocumentExtraction[];
  extraction_trace: TraceStep[];
  eligibility: EligibilityResult; // the report the RM saw
  eligibility_steps: AgentStep[];
}

export interface SubmittedApplication {
  id: string;
  application_no: string; // e.g. HL-2026-000001
  status: string;
  decision: EligibilityDecision;
  created_at: string;
}

// ---------- Submitted applications (Underwriter side) ----------
export type ApplicationStatus = "submitted" | string; // later: under_review, approved, rejected, referred_back

export interface ApplicationRow {
  application_no: string;
  applicant_name: string;
  product_name: string;
  loan_amount: number | null;
  loan_tenure_years: number | null;
  decision: EligibilityDecision;
  status: ApplicationStatus;
  created_at: string;
  created_by: string; // RM's name
}

export interface ApplicationList {
  counts: { total: number; awaiting_review: number; approved: number; eligible: number; refer: number; today: number };
  items: ApplicationRow[]; // newest first
  limit: number;
}

export interface ApplicationInput {
  key: string;
  label: string;
  group: string;
  type: string;
  unit: string | null;
  value: unknown;
  display: string;
}

export interface ApplicationDocument {
  key: string;
  label: string;
  group: string;
  type: string;
  required: boolean;
  provided: boolean;
  files: { name: string; size: number; type: string }[];
  value: unknown;
  extraction: DocumentExtraction | null; // exactly as the RM saw it
}

export interface ApplicationEvent {
  at: string;
  by: { username: string; name: string; role: string };
  action: string;
  detail: string;
}

/** The full record of one application (application_lifecycle), as the RM saw it on submission. */
export interface ApplicationRecord {
  application_no: string;
  product: { code: string; name: string };
  applicant: { name?: string; phone?: string };
  status: ApplicationStatus;
  decision: EligibilityDecision;
  created_at: string;
  created_by: { username: string; name: string; role: string };
  inputs: ApplicationInput[];
  documents: ApplicationDocument[];
  extraction_trace: TraceStep[];
  eligibility: EligibilityResult;
  eligibility_steps: AgentStep[];
  events: ApplicationEvent[];
}
