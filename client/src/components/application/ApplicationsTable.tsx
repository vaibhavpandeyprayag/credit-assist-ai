import { useMemo, useState } from "react";
import { Link } from "react-router-dom";
import type { ApplicationsLoad } from "../../hooks/useApplications";
import { DECISION_PILL, inr, statusLabel, when } from "../../lib/applications";
import type { EligibilityDecision } from "../../types";
import { RefreshIcon } from "../icons";

type DecisionFilter = "all" | EligibilityDecision;

interface ApplicationsTableProps {
  title: string;
  load: ApplicationsLoad;
  onRefresh: () => void;
  linkTo: (applicationNo: string) => string;
  showSubmittedBy?: boolean; // the underwriter sees which RM submitted each one
  emptyText: string;
}

const INPUT =
  "rounded-xl border border-line bg-white px-3 py-2 text-sm text-charcoal placeholder:text-charcoal/40 focus:border-primary focus:outline-none focus:ring-4 focus:ring-primary/20";

/** Submitted applications, newest first, with search and an eligibility filter. */
export default function ApplicationsTable({ title, load, onRefresh, linkTo, showSubmittedBy, emptyText }: ApplicationsTableProps) {
  const [query, setQuery] = useState("");
  const [decision, setDecision] = useState<DecisionFilter>("all");
  const data = load.state === "ready" ? load.data : null;

  const rows = useMemo(() => {
    const q = query.trim().toLowerCase();
    return (data?.items ?? []).filter(
      (r) =>
        (decision === "all" || r.decision === decision) &&
        (!q || r.application_no.toLowerCase().includes(q) || r.applicant_name.toLowerCase().includes(q)),
    );
  }, [data, query, decision]);

  return (
    <section aria-labelledby="applications-title" className="mt-6 rounded-2xl border border-line bg-white shadow-sm">
      <div className="flex flex-col gap-3 border-b border-line p-4 sm:flex-row sm:items-center sm:justify-between">
        <h2 id="applications-title" className="text-lg font-semibold text-charcoal">
          {title}
        </h2>
        <div className="flex flex-col gap-2 sm:flex-row sm:items-center">
          <label className="sr-only" htmlFor="app-search">
            Search by application no. or applicant
          </label>
          <input
            id="app-search"
            type="search"
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            placeholder="Search application no. or applicant"
            className={INPUT + " sm:w-72"}
          />
          <label className="sr-only" htmlFor="app-decision">
            Eligibility
          </label>
          <select id="app-decision" value={decision} onChange={(e) => setDecision(e.target.value as DecisionFilter)} className={INPUT}>
            <option value="all">All results</option>
            <option value="eligible">Eligible</option>
            <option value="refer">Refer</option>
          </select>
          <button
            type="button"
            onClick={onRefresh}
            className="inline-flex items-center justify-center gap-1.5 rounded-xl border border-line bg-white px-3 py-2 text-sm font-semibold text-charcoal transition hover:border-primary focus:outline-none focus:ring-4 focus:ring-primary/30"
          >
            <RefreshIcon className="h-4 w-4" /> Refresh
          </button>
        </div>
      </div>

      {load.state === "loading" && (
        <p role="status" className="flex items-center gap-2 p-6 text-sm text-charcoal/70">
          <span aria-hidden className="h-4 w-4 animate-spin rounded-full border-2 border-primary border-t-transparent" />
          Loading applications...
        </p>
      )}
      {load.state === "error" && (
        <p role="alert" className="p-6 text-sm text-red-700">
          {load.message}{" "}
          <button type="button" onClick={onRefresh} className="font-semibold underline">
            Retry
          </button>
        </p>
      )}
      {data && !rows.length && (
        <p className="p-6 text-sm text-charcoal/60">{data.items.length ? "No applications match the search." : emptyText}</p>
      )}
      {data && rows.length > 0 && (
        <div className="overflow-x-auto">
          <table className="w-full min-w-[46rem] text-left text-sm">
            <caption className="sr-only">{title}, newest first</caption>
            <thead className="bg-surface/70 text-xs uppercase tracking-wide text-charcoal/60">
              <tr>
                <th scope="col" className="px-4 py-2.5 font-semibold">Application no.</th>
                <th scope="col" className="px-4 py-2.5 font-semibold">Applicant</th>
                <th scope="col" className="px-4 py-2.5 font-semibold">Product and amount</th>
                <th scope="col" className="px-4 py-2.5 font-semibold">Eligibility</th>
                <th scope="col" className="px-4 py-2.5 font-semibold">Status</th>
                <th scope="col" className="px-4 py-2.5 font-semibold">Submitted</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-line">
              {rows.map((r) => {
                const pill = DECISION_PILL[r.decision];
                return (
                  <tr key={r.application_no} className="align-top transition hover:bg-primary/5">
                    <th scope="row" className="px-4 py-3">
                      <Link
                        to={linkTo(r.application_no)}
                        className="font-mono font-semibold text-primary underline-offset-2 hover:text-deep hover:underline focus:outline-none focus-visible:ring-2 focus-visible:ring-primary/40"
                      >
                        {r.application_no}
                      </Link>
                    </th>
                    <td className="px-4 py-3 font-medium text-charcoal">{r.applicant_name || "-"}</td>
                    <td className="px-4 py-3">
                      <p className="text-charcoal">{r.product_name}</p>
                      <p className="text-xs tabular-nums text-charcoal/60">
                        {inr(r.loan_amount)}
                        {r.loan_tenure_years != null && ` · ${r.loan_tenure_years} years`}
                      </p>
                    </td>
                    <td className="px-4 py-3">
                      <span className={"rounded-full px-2.5 py-0.5 text-xs font-semibold " + (pill?.tone ?? "bg-surface")}>
                        {pill?.label ?? r.decision}
                      </span>
                    </td>
                    <td className="px-4 py-3 text-charcoal/80">{statusLabel(r.status)}</td>
                    <td className="px-4 py-3">
                      <p className="whitespace-nowrap text-charcoal">{when(r.created_at)}</p>
                      {showSubmittedBy && <p className="text-xs text-charcoal/60">by {r.created_by}</p>}
                    </td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
      )}
      {data && data.items.length >= data.limit && (
        <p className="border-t border-line px-4 py-2 text-xs text-charcoal/50">Showing the latest {data.limit} applications.</p>
      )}
    </section>
  );
}
