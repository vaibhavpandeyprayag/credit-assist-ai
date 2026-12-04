import { useCallback, useEffect, useState, type ComponentType, type ReactNode, type SVGProps } from "react";
import { Link } from "react-router-dom";
import { downloadReport } from "../../api";
import { useAuth } from "../../auth/AuthContext";
import { DownloadIcon, RefreshIcon } from "../icons";

// ---------- data loading ----------
export type Load<T> = { state: "loading" } | { state: "error"; message: string } | { state: "ready"; data: T };

/** Load data on mount (and on reload()), cancelling a request that is no longer needed. */
export function useLoad<T>(fetcher: (signal: AbortSignal) => Promise<T>) {
  const [load, setLoad] = useState<Load<T>>({ state: "loading" });
  const [run, setRun] = useState(0);
  useEffect(() => {
    const ctrl = new AbortController();
    setLoad((l) => (l.state === "ready" ? l : { state: "loading" }));
    fetcher(ctrl.signal)
      .then((data) => setLoad({ state: "ready", data }))
      .catch((err) => {
        if (!ctrl.signal.aborted) setLoad({ state: "error", message: err instanceof Error ? err.message : "Could not load." });
      });
    return () => ctrl.abort();
  }, [fetcher, run]);
  const reload = useCallback(() => setRun((n) => n + 1), []);
  return { load, reload };
}

// ---------- page furniture ----------
export function PageHeader({ eyebrow, title, subtitle, actions }: { eyebrow?: string; title: string; subtitle?: ReactNode; actions?: ReactNode }) {
  return (
    <div className="flex flex-col gap-4 sm:flex-row sm:items-end sm:justify-between">
      <div>
        {eyebrow && <p className="text-xs font-semibold uppercase tracking-[0.16em] text-primary">{eyebrow}</p>}
        <h1 className="mt-1 text-2xl font-semibold tracking-tight text-charcoal sm:text-[28px]">{title}</h1>
        {subtitle && <p className="mt-1.5 text-sm text-charcoal/60">{subtitle}</p>}
      </div>
      {actions && <div className="flex shrink-0 flex-wrap gap-2">{actions}</div>}
    </div>
  );
}

export const CARD = "rounded-2xl border border-line/60 bg-white shadow-[0_1px_2px_rgba(16,24,40,0.04),0_8px_24px_-12px_rgba(16,24,40,0.12)]";

export function StatCard({ label, value, hint, Icon, tone = "primary", compact = false }: {
  label: string;
  value: ReactNode;
  hint?: ReactNode;
  Icon: ComponentType<SVGProps<SVGSVGElement>>;
  tone?: "primary" | "emerald" | "amber" | "red";
  compact?: boolean; // a slightly smaller card (less padding, smaller icon and figure)
}) {
  const tones = {
    primary: "bg-primary/10 text-deep",
    emerald: "bg-emerald-50 text-emerald-700",
    amber: "bg-amber-50 text-amber-700",
    red: "bg-red-50 text-red-700",
  };
  return (
    <div className={CARD + (compact ? " px-4 py-3.5" : " p-5")}>
      <div className="flex items-start justify-between gap-3">
        <p className="text-sm font-medium text-charcoal/60">{label}</p>
        <span className={"flex items-center justify-center rounded-xl " + (compact ? "h-8 w-8 " : "h-9 w-9 ") + tones[tone]}>
          <Icon width={compact ? 16 : 18} height={compact ? 16 : 18} />
        </span>
      </div>
      <p className={"font-semibold tracking-tight text-charcoal tabular-nums " + (compact ? "mt-1.5 text-2xl" : "mt-3 text-3xl")}>{value}</p>
      {hint && <p className="mt-1 text-xs text-charcoal/55">{hint}</p>}
    </div>
  );
}

export function ErrorNotice({ message, onRetry }: { message: string; onRetry: () => void }) {
  return (
    <div role="alert" className="flex flex-wrap items-center justify-between gap-3 rounded-2xl border border-red-200 bg-red-50 px-5 py-4 text-sm text-red-700">
      <span>{message}</span>
      <button
        type="button"
        onClick={onRetry}
        className="inline-flex items-center gap-1.5 rounded-lg border border-red-200 bg-white px-3 py-1.5 font-semibold text-red-700 transition hover:border-red-300 focus:outline-none focus-visible:ring-4 focus-visible:ring-red-200"
      >
        <RefreshIcon width={15} height={15} /> Try again
      </button>
    </div>
  );
}

export function Skeleton({ className = "" }: { className?: string }) {
  return <span aria-hidden className={"block animate-pulse rounded-lg bg-line/40 " + className} />;
}

// ---------- applications ----------
// Eligibility outcome (the rule engine's result at submission). Eligible is blue so it is not read as the
// underwriter's decision, whose Approved status is green.
const OUTCOME_TONE: Record<string, string> = {
  Eligible: "bg-primary/10 text-deep ring-primary/30",
  "Refer to underwriter": "bg-amber-50 text-amber-800 ring-amber-200",
  "Not eligible": "bg-red-50 text-red-700 ring-red-200",
};

// Once the underwriter has approved or rejected an application, lists show only that decision: the eligibility
// outcome stays saved with the application (and in its report) but is no longer shown next to the status.
export const DECIDED_STATUSES = ["Approved", "Rejected"];
export const isDecided = (status: string | null | undefined) => !!status && DECIDED_STATUSES.includes(status);

export function OutcomePill({ outcome, status }: { outcome: string | null; status?: string | null }) {
  if (isDecided(status)) return null;
  if (!outcome) return <span className="text-xs text-charcoal/40">-</span>;
  const tone = OUTCOME_TONE[outcome] ?? "bg-surface text-charcoal/70 ring-line";
  const dot = outcome === "Eligible" ? "bg-primary" : outcome === "Not eligible" ? "bg-red-500" : "bg-amber-500";
  return (
    <span className={"inline-flex items-center gap-1.5 whitespace-nowrap rounded-full px-2.5 py-1 text-xs font-semibold ring-1 " + tone}>
      <span aria-hidden className={"h-1.5 w-1.5 rounded-full " + dot} />
      {outcome === "Refer to underwriter" ? "Referred" : outcome}
      {outcome === "Refer to underwriter" && <span className="sr-only"> to underwriter</span>}
    </span>
  );
}

// Application status (the underwriter's decision), as shown in lists, the report and its banner.
export const STATUS_VIEW: Record<string, { label: string; tone: string; dot: string }> = {
  "Submitted to underwriter": { label: "Awaiting review", tone: "bg-primary/10 text-deep ring-primary/25", dot: "bg-primary" },
  Approved: { label: "Approved", tone: "bg-emerald-50 text-emerald-800 ring-emerald-200", dot: "bg-emerald-500" },
  "Reverted to Relationship Manager": { label: "Reverted", tone: "bg-amber-50 text-amber-800 ring-amber-200", dot: "bg-amber-500" },
  Rejected: { label: "Rejected", tone: "bg-red-50 text-red-700 ring-red-200", dot: "bg-red-500" },
};

export function StatusPill({ status }: { status: string | null }) {
  if (!status) return <span className="text-xs text-charcoal/40">-</span>;
  const v = STATUS_VIEW[status] ?? { label: status, tone: "bg-surface text-charcoal/70 ring-line", dot: "bg-charcoal/40" };
  return (
    <span title={status} className={"inline-flex items-center gap-1.5 whitespace-nowrap rounded-full px-2.5 py-1 text-xs font-semibold ring-1 " + v.tone}>
      <span aria-hidden className={"h-1.5 w-1.5 rounded-full " + v.dot} />
      {v.label}
      {v.label !== status && <span className="sr-only"> ({status})</span>}
    </span>
  );
}

/** Download an application's report PDF, with its own busy and error state. */
export function ReportButton({ number, compact = false }: { number: string; compact?: boolean }) {
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  async function go() {
    setBusy(true);
    setError("");
    try {
      await downloadReport(number);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not download the report.");
    } finally {
      setBusy(false);
    }
  }
  return (
    <span className="inline-flex flex-col items-end">
      <button
        type="button"
        onClick={go}
        disabled={busy}
        aria-busy={busy || undefined}
        title={`Download report for ${number}`}
        className="inline-flex items-center gap-1.5 rounded-lg border border-line bg-white px-2.5 py-1.5 text-xs font-semibold text-charcoal transition hover:border-primary hover:text-deep focus:outline-none focus-visible:ring-4 focus-visible:ring-primary/25 disabled:cursor-wait disabled:opacity-60"
      >
        <DownloadIcon width={14} height={14} className={busy ? "animate-pulse" : ""} />
        {compact ? <span className="sr-only">Download report for {number}</span> : busy ? "Preparing..." : "Report"}
        {!compact && <span className="sr-only"> for {number}</span>}
      </button>
      {error && (
        <span role="alert" className="mt-1 max-w-48 text-right text-[11px] text-red-700">
          {error}
        </span>
      )}
    </span>
  );
}

/** The application number as a link to its full report (on the signed-in user's side of the app). */
export function ApplicationLink({ number, className = "" }: { number: string; className?: string }) {
  const { user } = useAuth();
  const base = user?.role === "uw" ? "/uw/applications" : "/rm/applications";
  return (
    <Link
      to={`${base}/${encodeURIComponent(number)}`}
      title={`Open application ${number}`}
      className={
        "rounded font-mono tracking-wide text-primary underline-offset-2 transition hover:text-deep hover:underline focus:outline-none focus-visible:ring-4 focus-visible:ring-primary/25 " +
        className
      }
    >
      {number}
    </Link>
  );
}
