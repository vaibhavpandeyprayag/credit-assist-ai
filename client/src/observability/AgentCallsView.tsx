import { useCallback } from "react";
import { Link, useLocation, useParams, useSearchParams } from "react-router-dom";
import { RefreshIcon } from "../components/icons";
import { CARD, ErrorNotice, PageHeader, Skeleton, useLoad } from "../components/ui/common";
import { getAgentCalls } from "./api";
import CallsTable from "./CallsTable";
import { CallTypeLegend } from "./callTypes";
import { agentLabel, callPath, RANGES } from "./ObservabilityDashboard";

const BUTTON =
  "inline-flex items-center gap-2 rounded-xl border border-line bg-white px-4 py-2.5 text-sm font-semibold text-charcoal transition hover:border-primary hover:text-deep focus:outline-none focus-visible:ring-4 focus-visible:ring-primary/25";

/** One agent's model calls, newest first (listed with CallsTable). */
export default function AgentCallsView() {
  const { agent = "" } = useParams();
  const [params] = useSearchParams();
  const location = useLocation();
  const here = location.pathname + location.search; // where a call's Back link returns
  const days = RANGES.find((r) => String(r.days) === params.get("days"))?.days ?? 7;
  const range = days === 0 ? "all time" : `last ${RANGES.find((r) => r.days === days)!.label}`;
  const fetcher = useCallback((signal: AbortSignal) => getAgentCalls(agent, days, signal), [agent, days]);
  const { load, reload } = useLoad(fetcher);

  const subtitle =
    load.state !== "ready"
      ? `Calls, newest first (${range}).`
      : load.data.calls.length < load.data.total
        ? `Latest ${load.data.calls.length} of ${load.data.total} calls (${range}).`
        : `${load.data.total} call${load.data.total === 1 ? "" : "s"}, newest first (${range}).`;

  return (
    <div className="mx-auto max-w-5xl space-y-6 px-5 py-8 sm:px-8 sm:py-10">
      <Link
        to={days === 7 ? "/admin" : `/admin?days=${days}`}
        className="inline-flex items-center gap-1.5 rounded text-sm font-semibold text-deep hover:underline focus:outline-none focus-visible:ring-4 focus-visible:ring-primary/25"
      >
        <span aria-hidden>←</span> Dashboard
      </Link>
      <PageHeader
        eyebrow="Model calls"
        title={agentLabel(agent)}
        subtitle={subtitle}
        actions={
          <button type="button" onClick={reload} className={BUTTON}>
            <RefreshIcon width={16} height={16} /> Refresh
          </button>
        }
      />

      {load.state === "error" && <ErrorNotice message={load.message} onRetry={reload} />}
      {load.state === "loading" && <Skeleton className="h-72" />}
      {load.state === "ready" && load.data.calls.length === 0 && (
        <p className={CARD + " px-5 py-10 text-center text-sm text-charcoal/60"}>No calls in this period.</p>
      )}
      {load.state === "ready" && load.data.calls.length > 0 && (
        <>
          <CallTypeLegend />
          <div className={CARD + " overflow-hidden"}>
            <CallsTable
              calls={load.data.calls}
              linkTo={(c) => callPath(c.id, here)}
              caption={`${agentLabel(agent)} model calls, newest first`}
            />
          </div>
        </>
      )}
    </div>
  );
}
