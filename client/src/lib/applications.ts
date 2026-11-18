import { downloadApplicationPdf } from "../api";
import type { ApplicationStatus, EligibilityDecision } from "../types";

export const DECISION_PILL: Record<EligibilityDecision, { label: string; tone: string }> = {
  eligible: { label: "Eligible", tone: "bg-emerald-100 text-emerald-900" },
  refer: { label: "Refer", tone: "bg-amber-100 text-amber-900" },
  not_eligible: { label: "Not eligible", tone: "bg-red-100 text-red-800" },
};

const STATUS_LABEL: Record<string, string> = {
  submitted: "Awaiting review",
  under_review: "Under review",
  approved: "Approved",
  rejected: "Rejected",
  referred_back: "Referred back",
};

export const statusLabel = (s: ApplicationStatus) => STATUS_LABEL[s] ?? s.replace(/_/g, " ");

/** INR with Indian digit grouping, e.g. "INR 30,00,000". */
export const inr = (n: number | null | undefined) => (n == null ? "-" : `INR ${n.toLocaleString("en-IN")}`);

export const when = (iso: string) =>
  new Date(iso).toLocaleString("en-IN", { day: "2-digit", month: "short", year: "numeric", hour: "2-digit", minute: "2-digit" });

/** Download the application summary PDF and save it with a readable name. */
export async function saveApplicationPdf(applicationNo: string): Promise<void> {
  const blob = await downloadApplicationPdf(applicationNo);
  const url = URL.createObjectURL(blob);
  const a = document.createElement("a");
  a.href = url;
  a.download = `Credit-Assist-Application-${applicationNo}.pdf`;
  document.body.appendChild(a);
  a.click();
  a.remove();
  window.setTimeout(() => URL.revokeObjectURL(url), 1000);
}
