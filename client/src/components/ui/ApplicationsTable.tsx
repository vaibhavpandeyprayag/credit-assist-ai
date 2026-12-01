import { useMemo, useState, type ReactNode } from "react";
import { compactInr, dateTime, shortDate, tenure } from "../../lib/format";
import type { ApplicationRow } from "../../types";
import { ClipboardIcon, SearchIcon } from "../icons";
import { ApplicationLink, CARD, OutcomePill, ReportButton, Skeleton, StatusPill, isDecided, type Load } from "./common";

const FILTERS: { id: string; label: string; test: (r: ApplicationRow) => boolean }[] = [
  { id: "all", label: "All", test: () => true },
  { id: "awaiting", label: "Awaiting review", test: (r) => r.status === "Submitted to underwriter" },
  { id: "approved", label: "Approved", test: (r) => r.status === "Approved" },
  { id: "reverted", label: "Reverted", test: (r) => r.status === "Reverted to Relationship Manager" },
  { id: "rejected", label: "Rejected", test: (r) => r.status === "Rejected" },
  // Outcome filters match the pills shown: approved and rejected applications show only their decision.
  { id: "eligible", label: "Eligible", test: (r) => r.outcome === "Eligible" && !isDecided(r.status) },
  { id: "referred", label: "Referred", test: (r) => r.outcome === "Refer to underwriter" && !isDecided(r.status) },
];

interface Props {
  load: Load<{ applications: ApplicationRow[] }>;
  showSubmitter?: boolean; // the underwriter queue shows who submitted each application
  defaultFilter?: string; // a FILTERS id
  empty: { title: string; text: string; action?: ReactNode };
}

/** The underwriter's status, with the reason of a revert or rejection under it. */
function StatusCell({ r }: { r: ApplicationRow }) {
  return (
    <div className="max-w-56">
      <StatusPill status={r.status} />
      {r.decision_reason && r.status !== "Approved" && (
        <p className="mt-1 line-clamp-2 text-xs text-charcoal/65" title={r.decision_reason}>
          <span className="sr-only">Reason: </span>
          {r.decision_reason}
        </p>
      )}
    </div>
  );
}

/** Searchable, filterable list of applications (a table on wide screens, cards on narrow ones). */
export default function ApplicationsTable({ load, showSubmitter = false, defaultFilter = "all", empty }: Props) {
  const [query, setQuery] = useState("");
  const [filter, setFilter] = useState(defaultFilter);
  const rows = useMemo(() => (load.state === "ready" ? load.data.applications : []), [load]);
  const active = FILTERS.find((f) => f.id === filter) ?? FILTERS[0];
  const shown = useMemo(() => {
    const q = query.trim().toLowerCase();
    return rows.filter(
      (r) => active.test(r) && (!q || [r.number, r.applicant_name, r.product, r.category, r.submitted_by].some((v) => v?.toLowerCase().includes(q))),
    );
  }, [rows, query, active]);
  const count = (f: (typeof FILTERS)[number]) => rows.filter(f.test).length;

  return (
    <section className={CARD}>
      <div className="flex flex-col gap-3 border-b border-line/60 px-5 py-4 sm:flex-row sm:items-center sm:justify-between sm:px-6">
        <div role="group" aria-label="Filter by status or outcome" className="flex flex-wrap gap-1.5">
          {FILTERS.map((f) => {
            const on = filter === f.id;
            return (
              <button
                key={f.id}
                type="button"
                aria-pressed={on}
                onClick={() => setFilter(f.id)}
                className={
                  "rounded-full px-3 py-1.5 text-xs font-semibold transition focus:outline-none focus-visible:ring-4 focus-visible:ring-primary/25 " +
                  (on ? "bg-charcoal text-white" : "bg-surface text-charcoal/70 hover:text-charcoal")
                }
              >
                {f.label}
                <span className={"ml-1.5 tabular-nums " + (on ? "text-white/60" : "text-charcoal/40")}>{count(f)}</span>
              </button>
            );
          })}
        </div>
        <label className="relative block sm:w-72">
          <span className="sr-only">Search applications</span>
          <SearchIcon width={16} height={16} className="pointer-events-none absolute left-3 top-1/2 -translate-y-1/2 text-charcoal/40" />
          <input
            type="search"
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            placeholder="Search name, number or product"
            className="w-full rounded-xl border border-line bg-white py-2 pl-9 pr-3 text-sm text-charcoal placeholder:text-charcoal/40 focus:border-primary focus:outline-none focus:ring-4 focus:ring-primary/15"
          />
        </label>
      </div>

      {load.state === "loading" && (
        <div aria-hidden className="space-y-3 px-6 py-5">
          {[0, 1, 2, 3].map((i) => (
            <Skeleton key={i} className="h-10 w-full" />
          ))}
        </div>
      )}

      {load.state === "ready" && !rows.length && (
        <div className="flex flex-col items-center px-6 py-16 text-center">
          <span className="flex h-12 w-12 items-center justify-center rounded-2xl bg-surface text-charcoal/50">
            <ClipboardIcon width={22} height={22} />
          </span>
          <p className="mt-4 font-semibold text-charcoal">{empty.title}</p>
          <p className="mt-1 max-w-sm text-sm text-charcoal/60">{empty.text}</p>
          {empty.action && <div className="mt-5">{empty.action}</div>}
        </div>
      )}

      {load.state === "ready" && rows.length > 0 && (
        <>
          <p className="sr-only" aria-live="polite">
            {shown.length} of {rows.length} applications shown
          </p>
          {/* wide screens */}
          <div className="hidden overflow-x-auto md:block">
            <table className="w-full text-left text-sm">
              <thead>
                <tr className="text-[11px] uppercase tracking-[0.12em] text-charcoal/50">
                  <th scope="col" className="px-6 py-3 font-semibold">Applicant</th>
                  <th scope="col" className="px-4 py-3 font-semibold">Product</th>
                  <th scope="col" className="px-4 py-3 text-right font-semibold">Amount</th>
                  <th scope="col" className="px-4 py-3 font-semibold">Tenure</th>
                  {showSubmitter && <th scope="col" className="px-4 py-3 font-semibold">Submitted by</th>}
                  <th scope="col" className="px-4 py-3 font-semibold">Submitted</th>
                  <th scope="col" className="px-4 py-3 font-semibold">Outcome</th>
                  <th scope="col" className="px-4 py-3 font-semibold">Status</th>
                  <th scope="col" className="px-6 py-3 text-right font-semibold">
                    <span className="sr-only">Report</span>
                  </th>
                </tr>
              </thead>
              <tbody className="divide-y divide-line/50 border-t border-line/50">
                {shown.map((r) => (
                  <tr key={r.number} className="transition hover:bg-surface/50">
                    <td className="px-6 py-3.5">
                      <p className="font-semibold text-charcoal">{r.applicant_name || "Applicant"}</p>
                      <p className="text-[11px]">
                        <ApplicationLink number={r.number} />
                      </p>
                    </td>
                    <td className="px-4 py-3.5">
                      <p className="text-charcoal">{r.product ?? "-"}</p>
                      {r.category && <p className="text-xs text-charcoal/50">{r.category}</p>}
                    </td>
                    <td className="px-4 py-3.5 text-right font-medium tabular-nums text-charcoal" title={r.loan_amount_display ?? undefined}>
                      {r.loan_amount != null ? compactInr(r.loan_amount) : "-"}
                    </td>
                    <td className="px-4 py-3.5 text-charcoal/70">{tenure(r.tenure_months) ?? "-"}</td>
                    {showSubmitter && <td className="px-4 py-3.5 text-charcoal/70">{r.submitted_by ?? "-"}</td>}
                    <td className="px-4 py-3.5 text-charcoal/70" title={dateTime(r.submitted_at)}>
                      {shortDate(r.submitted_at)}
                    </td>
                    <td className="px-4 py-3.5">
                      <OutcomePill outcome={r.outcome} status={r.status} />
                    </td>
                    <td className="px-4 py-3.5">
                      <StatusCell r={r} />
                    </td>
                    <td className="px-6 py-3.5 text-right">
                      <ReportButton number={r.number} />
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          {/* narrow screens */}
          <ul className="divide-y divide-line/50 md:hidden">
            {shown.map((r) => (
              <li key={r.number} className="space-y-2 px-5 py-4">
                <div className="flex items-start justify-between gap-3">
                  <div className="min-w-0">
                    <p className="truncate font-semibold text-charcoal">{r.applicant_name || "Applicant"}</p>
                    <p className="text-[11px]">
                      <ApplicationLink number={r.number} />
                    </p>
                  </div>
                  <OutcomePill outcome={r.outcome} status={r.status} />
                </div>
                <StatusCell r={r} />
                <p className="text-sm text-charcoal/60">
                  {[r.product, r.loan_amount != null ? compactInr(r.loan_amount) : null, tenure(r.tenure_months), shortDate(r.submitted_at)]
                    .filter(Boolean)
                    .join(" · ")}
                  {showSubmitter && r.submitted_by ? ` · by ${r.submitted_by}` : ""}
                </p>
                <ReportButton number={r.number} />
              </li>
            ))}
          </ul>
          {!shown.length && <p className="px-6 py-10 text-center text-sm text-charcoal/60">No applications match this search.</p>}
        </>
      )}
    </section>
  );
}
