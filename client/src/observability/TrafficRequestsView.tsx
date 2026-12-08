import { useCallback } from "react";
import { Link, useLocation, useSearchParams } from "react-router-dom";
import { ArrowRightIcon, RefreshIcon } from "../components/icons";
import { CARD, ErrorNotice, PageHeader, Skeleton, useLoad } from "../components/ui/common";
import { dateTime } from "../lib/format";
import { getTrafficRequests } from "./api";
import { ms, RangePicker, RANGES } from "./ObservabilityDashboard";
import { StatusPill } from "./TrafficView";

const TH = "px-5 py-2.5 text-[11px] font-semibold uppercase tracking-[0.12em] text-charcoal/50";
const TD = "px-5 py-3 text-sm text-charcoal";

/** Admin: every API request, newest first: time, endpoint, status and time taken. */
export default function TrafficRequestsView() {
  const [params, setParams] = useSearchParams();
  const location = useLocation();
  const here = location.pathname + location.search; // where a request's Back link returns
  const days = RANGES.find((r) => String(r.days) === params.get("days"))?.days ?? 7;
  const method = params.get("method");
  const route = params.get("route");
  const endpoint = method && route ? { method, route } : null; // set: only this API's calls
  const setDays = (d: number) => {
    const next: Record<string, string> = {};
    if (d !== 7) next.days = String(d);
    if (endpoint) Object.assign(next, endpoint);
    setParams(next, { replace: true });
  };
  const fetcher = useCallback(
    (signal: AbortSignal) => getTrafficRequests(days, method && route ? { method, route } : null, signal),
    [days, method, route],
  );
  const { load, reload } = useLoad(fetcher);

  const subtitle =
    load.state !== "ready"
      ? "Every request to the API, newest first."
      : load.data.requests.length < load.data.total
        ? `Newest ${load.data.requests.length} of ${load.data.total.toLocaleString("en-IN")} requests.`
        : `${load.data.total.toLocaleString("en-IN")} request${load.data.total === 1 ? "" : "s"}, newest first.`;

  return (
    <div className="mx-auto max-w-5xl space-y-6 px-5 py-8 sm:px-8 sm:py-10">
      <Link
        to={days === 7 ? "/admin/traffic" : `/admin/traffic?days=${days}`}
        className="inline-flex items-center gap-1.5 rounded text-sm font-semibold text-deep hover:underline focus:outline-none focus-visible:ring-4 focus-visible:ring-primary/25"
      >
        <span aria-hidden>←</span> API traffic
      </Link>
      <PageHeader
        eyebrow={endpoint ? "API calls" : "System"}
        title={endpoint ? `${endpoint.method} ${endpoint.route}` : "API requests"}
        subtitle={
          <>
            {subtitle}
            {endpoint && (
              <>
                {" "}
                <Link to={`/admin/traffic/requests${days === 7 ? "" : `?days=${days}`}`} className="font-semibold text-deep hover:underline">
                  Show all APIs
                </Link>
              </>
            )}
          </>
        }
        actions={
          <>
            <RangePicker days={days} onChange={setDays} />
            <button
              type="button"
              onClick={reload}
              className="inline-flex items-center gap-2 rounded-xl border border-line bg-white px-4 py-2.5 text-sm font-semibold text-charcoal transition hover:border-primary hover:text-deep focus:outline-none focus-visible:ring-4 focus-visible:ring-primary/25"
            >
              <RefreshIcon width={16} height={16} /> Refresh
            </button>
          </>
        }
      />

      {load.state === "error" && <ErrorNotice message={load.message} onRetry={reload} />}
      {load.state === "loading" && <Skeleton className="h-72" />}
      {load.state === "ready" && load.data.requests.length === 0 && (
        <p className={CARD + " px-5 py-10 text-center text-sm text-charcoal/60"}>No API requests in this period.</p>
      )}
      {load.state === "ready" && load.data.requests.length > 0 && (
        <div className={CARD + " overflow-x-auto"}>
          <table className="w-full min-w-[700px]">
            <caption className="sr-only">API requests, newest first</caption>
            <thead className="border-b border-line/60 bg-surface/60">
              <tr>
                <th scope="col" className={TH + " text-left"}>Time</th>
                <th scope="col" className={TH + " text-left"}>Endpoint</th>
                <th scope="col" className={TH + " text-left"}>Status</th>
                <th scope="col" className={TH + " text-right"}>Time taken</th>
                <th scope="col" className={TH}>
                  <span className="sr-only">Details</span>
                </th>
              </tr>
            </thead>
            <tbody className="divide-y divide-line/50">
              {load.data.requests.map((r) => (
                <tr key={r.id}>
                  <td className={TD + " whitespace-nowrap"}>{dateTime(r.at)}</td>
                  <td className={TD}>
                    <span className="mr-2 inline-block w-14 font-mono text-xs font-semibold text-deep">{r.method}</span>
                    <span className="font-mono text-[13px]">{r.route}</span>
                  </td>
                  <td className={TD}>
                    <StatusPill status={r.status} />
                  </td>
                  <td className={TD + " whitespace-nowrap text-right tabular-nums"}>{ms(r.duration_ms)}</td>
                  <td className="px-5 py-2 text-right">
                    <Link
                      to={`/admin/traffic/requests/${encodeURIComponent(r.id)}?from=${encodeURIComponent(here)}`}
                      aria-label={`View details of ${r.method} ${r.route}, ${dateTime(r.at)}`}
                      title="View details"
                      className="inline-flex items-center justify-center rounded-lg p-2 text-charcoal/60 transition hover:bg-surface hover:text-deep focus:outline-none focus-visible:ring-4 focus-visible:ring-primary/25"
                    >
                      <ArrowRightIcon width={18} height={18} aria-hidden />
                    </Link>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </div>
  );
}
