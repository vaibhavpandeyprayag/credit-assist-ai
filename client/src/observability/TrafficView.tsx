import { useCallback } from "react";
import { Link, useSearchParams } from "react-router-dom";
import { AlertCircleIcon, ArrowRightIcon, BoltIcon, ClockIcon, RefreshIcon } from "../components/icons";
import { CARD, ErrorNotice, PageHeader, Skeleton, StatCard, useLoad } from "../components/ui/common";
import { dateTime } from "../lib/format";
import { getTraffic } from "./api";
import { ms, RangePicker, RANGES } from "./ObservabilityDashboard";
import type { TrafficSummary } from "./types";

const TH = "px-5 py-2.5 text-[11px] font-semibold uppercase tracking-[0.12em] text-charcoal/50";
const TD = "px-5 py-3 text-sm text-charcoal";
const int = (n: number) => n.toLocaleString("en-IN");

export function StatusPill({ status }: { status: number | null }) {
  const tone =
    status === null
      ? "bg-surface text-charcoal/70 ring-line"
      : status >= 500
        ? "bg-red-50 text-red-700 ring-red-200"
        : status >= 400
          ? "bg-amber-50 text-amber-800 ring-amber-200"
          : "bg-emerald-50 text-emerald-800 ring-emerald-200";
  return (
    <span className={"inline-flex rounded-full px-2.5 py-0.5 font-mono text-xs font-semibold ring-1 " + tone}>
      {status ?? "No response"}
    </span>
  );
}

/** Admin: requests to the API (every endpoint, not only those that call a model). */
export default function TrafficView() {
  const [params, setParams] = useSearchParams();
  const days = RANGES.find((r) => String(r.days) === params.get("days"))?.days ?? 7;
  const setDays = (d: number) => setParams(d === 7 ? {} : { days: String(d) }, { replace: true });
  const fetcher = useCallback((signal: AbortSignal) => getTraffic(days, signal), [days]);
  const { load, reload } = useLoad(fetcher);

  return (
    <div className="mx-auto max-w-6xl space-y-6 px-5 py-8 sm:px-8 sm:py-10">
      <PageHeader
        eyebrow="System"
        title="API traffic"
        subtitle="Requests to the API by endpoint: how many, how fast, and which failed."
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
      {load.state === "ready" && load.data.totals.requests === 0 && (
        <p className={CARD + " px-5 py-10 text-center text-sm text-charcoal/60"}>No API requests in this period.</p>
      )}
      {load.state === "ready" && load.data.totals.requests > 0 && <Summary data={load.data} days={days} />}
    </div>
  );
}

function Summary({ data, days }: { data: TrafficSummary; days: number }) {
  const t = data.totals;
  const failed = t.client_errors + t.server_errors;
  const requestsPath = `/admin/traffic/requests${days === 7 ? "" : `?days=${days}`}`;
  const endpointPath = (method: string, route: string) =>
    `/admin/traffic/requests?days=${days}&method=${encodeURIComponent(method)}&route=${encodeURIComponent(route)}`;
  return (
    <>
      <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
        <StatCard
          compact
          label="Requests"
          value={int(t.requests)}
          hint="API calls made in this period"
          Icon={BoltIcon}
        />
        <StatCard
          compact
          label="Server errors (5xx)"
          value={int(t.server_errors)}
          hint={t.requests ? `${((t.server_errors / t.requests) * 100).toFixed(1)}% of requests` : "-"}
          Icon={AlertCircleIcon}
          tone={t.server_errors ? "red" : "emerald"}
        />
        <StatCard
          compact
          label="Client errors (4xx)"
          value={int(t.client_errors)}
          hint="Rejected requests: not found, not signed in, invalid input"
          Icon={AlertCircleIcon}
          tone={t.client_errors ? "amber" : "emerald"}
        />
        <StatCard compact label="Avg response time" value={ms(t.avg_ms)} hint={`Slowest ${ms(t.max_ms)}`} Icon={ClockIcon} />
      </div>

      {data.truncated && (
        <p role="note" className="rounded-xl border border-amber-200 bg-amber-50 px-4 py-2.5 text-sm text-amber-800">
          Only the newest requests in this period are counted. Choose a shorter range for exact figures.
        </p>
      )}

      <Link
        to={requestsPath}
        className={
          CARD +
          " group flex items-center justify-between gap-4 px-5 py-4 transition hover:bg-surface/60 focus:outline-none focus-visible:ring-4 focus-visible:ring-primary/25"
        }
      >
        <span>
          <span className="block text-base font-semibold text-charcoal">View all APIs here</span>
          <span className="block text-xs text-charcoal/55">Every API call in this period, newest first.</span>
        </span>
        <ArrowRightIcon width={20} height={20} aria-hidden className="shrink-0 text-charcoal/50 transition group-hover:translate-x-0.5 group-hover:text-deep" />
      </Link>

      <section aria-label="By endpoint" className={CARD + " overflow-hidden"}>
        <header className="border-b border-line/60 px-5 py-3">
          <h2 className="text-base font-semibold text-charcoal">By endpoint</h2>
          <p className="mt-0.5 text-xs text-charcoal/55">
            Response time runs until the last byte, so a streamed chat reply counts its whole answer. Admin observability requests are not counted.
          </p>
        </header>
        <div className="overflow-x-auto">
          <table className="w-full min-w-[860px]">
            <caption className="sr-only">API requests by endpoint</caption>
            <thead className="border-b border-line/60 bg-surface/60">
              <tr>
                <th scope="col" className={TH + " text-left"}>Endpoint</th>
                <th scope="col" className={TH + " text-right"}>Requests</th>
                <th scope="col" className={TH + " text-right"}>4xx</th>
                <th scope="col" className={TH + " text-right"}>5xx</th>
                <th scope="col" className={TH + " text-right"}>Avg time</th>
                <th scope="col" className={TH + " text-right"}>Slowest</th>
                <th scope="col" className={TH}>
                  <span className="sr-only">Calls</span>
                </th>
              </tr>
            </thead>
            <tbody className="divide-y divide-line/50">
              {data.endpoints.map((e) => (
                <tr key={e.method + e.route} className={e.requests ? "" : "text-charcoal/45"}>
                  <th scope="row" className={TD + " text-left font-normal"}>
                    <span className="mr-2 inline-block w-14 font-mono text-xs font-semibold text-deep">{e.method}</span>
                    <span className="font-mono text-[13px]">{e.route}</span>
                  </th>
                  <td className={TD + " text-right tabular-nums"}>{int(e.requests)}</td>
                  <td className={TD + " text-right tabular-nums"}>
                    {e.client_errors ? <span className="font-semibold text-amber-700">{int(e.client_errors)}</span> : <span className="text-charcoal/40">0</span>}
                  </td>
                  <td className={TD + " text-right tabular-nums"}>
                    {e.server_errors ? <span className="font-semibold text-red-700">{int(e.server_errors)}</span> : <span className="text-charcoal/40">0</span>}
                  </td>
                  <td className={TD + " whitespace-nowrap text-right tabular-nums"}>{ms(e.avg_ms)}</td>
                  <td className={TD + " whitespace-nowrap text-right tabular-nums"}>{ms(e.max_ms)}</td>
                  <td className="px-5 py-2 text-right">
                    {e.requests > 0 && (
                      <Link
                        to={endpointPath(e.method, e.route)}
                        aria-label={`List the calls of ${e.method} ${e.route}`}
                        title="List the calls of this API"
                        className="inline-flex items-center justify-center rounded-lg p-2 text-charcoal/60 transition hover:bg-surface hover:text-deep focus:outline-none focus-visible:ring-4 focus-visible:ring-primary/25"
                      >
                        <ArrowRightIcon width={18} height={18} aria-hidden />
                      </Link>
                    )}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </section>

      <section aria-label="Failed requests" className={CARD + " overflow-hidden"}>
        <header className="border-b border-line/60 px-5 py-3">
          <h2 className="text-base font-semibold text-charcoal">Failed requests</h2>
          <p className="mt-0.5 text-xs text-charcoal/55">
            {failed ? `Latest ${Math.min(data.recent_failures.length, failed)} of ${int(failed)}, newest first. See Logs for server error details.` : "None in this period."}
          </p>
        </header>
        {data.recent_failures.length > 0 && (
          <div className="max-h-[420px] overflow-auto">
            <table className="w-full min-w-[640px]">
              <caption className="sr-only">Failed API requests, newest first</caption>
              <thead className="sticky top-0 border-b border-line/60 bg-surface">
                <tr>
                  <th scope="col" className={TH + " text-left"}>Time</th>
                  <th scope="col" className={TH + " text-left"}>Endpoint</th>
                  <th scope="col" className={TH + " text-left"}>Status</th>
                  <th scope="col" className={TH + " text-right"}>Time taken</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-line/50">
                {data.recent_failures.map((f, i) => (
                  <tr key={i}>
                    <td className={TD + " whitespace-nowrap"}>{dateTime(f.at)}</td>
                    <td className={TD}>
                      <span className="mr-2 font-mono text-xs font-semibold text-deep">{f.method}</span>
                      <span className="font-mono text-[13px]">{f.route}</span>
                    </td>
                    <td className={TD}>
                      <StatusPill status={f.status} />
                    </td>
                    <td className={TD + " whitespace-nowrap text-right tabular-nums"}>{ms(f.duration_ms)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </section>
    </>
  );
}
