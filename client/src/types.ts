export interface Citation {
  source: string | null;
  section?: string | null;
  page?: number | null;
  chunk_id?: string | null;
}

export interface Why {
  citations?: Citation[];
  rules?: string[];
  error?: boolean;
}

/** A widget click, sent to the server as an action; `label` is shown as the user's message. */
export interface Action {
  type: string;
  label: string;
  [key: string]: unknown;
}

export interface Block {
  type: string;
  why?: Why | null;
  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  [key: string]: any;
}

export interface ChatMessage {
  id: number;
  role: "user" | "assistant";
  text: string;
  blocks: Block[];
  why?: Why | null;
  error?: boolean;
}

export interface UploadedFile {
  file_id: string;
  name: string;
  size: number;
  pages: number;
}

export interface UploadResult {
  files: UploadedFile[];
  errors: { name: string; message: string }[];
}

// ---------- sign-in ----------
export type Role = "rm" | "uw";

export interface User {
  username: string;
  name: string;
  role: Role;
  role_label: string;
}

export interface Session {
  token: string; // signed bearer token sent with every API call
  expiresAt: string; // ISO time the token stops working
  user: User;
}

// ---------- applications ----------
export interface ApplicationRow {
  number: string;
  status: string | null;
  submitted_at: string | null;
  product: string | null;
  category: string | null;
  applicant_name: string | null;
  outcome: string | null; // "Eligible" | "Refer to underwriter" | ...
  loan_amount: number | null;
  loan_amount_display: string | null;
  tenure_months: number | null;
  submitted_by?: string | null; // underwriter queue only
  decision_reason?: string | null; // the underwriter's reason, once decided
}

export type DecisionKind = "approve" | "revert" | "reject";

/** The underwriter's decision; null while the application awaits review. */
export interface ApplicationDecision {
  decision: DecisionKind;
  label: string; // "Approved" | "Reverted to Relationship Manager" | "Rejected"
  reason: string;
  by: string;
  at: string | null;
}

/** Status of an application that is waiting for the underwriter. */
export const STATUS_AWAITING = "Submitted to underwriter";

export interface RmDashboard {
  counts: {
    submitted: number;
    this_month: number;
    eligible: number;
    referred: number;
    total_amount: number;
    approved: number;
    reverted: number;
    rejected: number;
  };
  recent: ApplicationRow[];
}

/** GET /api/applications/{number}: the application report's content (the same as the PDF), masked. */
export interface ApplicationReport {
  number: string;
  submitted_at: string | null;
  status: string;
  outcome: string | null;
  product: string;
  category: string;
  applicant_name: string;
  file_count: number;
  submitted_by: string | null;
  applicant: { label: string; value: string; document: string }[];
  details: { question: string; answer: string }[];
  documents: { name: string; reason: string; files: string[] }[];
  facts: { field: string; value: string; confirmed: boolean; confidence: number | null; document: string; page: number | null }[];
  external: { field: string; value: string; source: string }[];
  /** Bank statement transactions; null when the application was submitted before they were saved. */
  statements: StatementView[] | null;
  /** The application's trail, oldest first: submission and later status changes. */
  history: { at: string | null; event: string; status: string; by: string; note: string }[];
  eligibility: {
    explanation: string;
    rules: {
      rule_id: string;
      text: string;
      value: string;
      limit: string;
      status: string; // Pass | Fail | Refer | Unknown
      waivable_fail: boolean;
      citation: { source: string; section: string; page: number | null } | null;
    }[];
  };
  attention: { item: string; status: string; why: string }[];
  decision: ApplicationDecision | null;
  note: [string, string];
}

export interface StatementView {
  file_name: string;
  document: string;
  pages: string; // "pages 1-3"
  period: string; // "01 Aug 2025 to 31 Oct 2025"
  opening: string; // formatted amount, "" when not printed
  reliable: boolean; // every running balance agrees
  problems: string[];
  rows: { date: string; narration: string; debit: string; credit: string; balance: string; label: string; note: string }[];
}
