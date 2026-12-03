import { useCallback } from "react";
import { Link, useParams, useSearchParams } from "react-router-dom";
import { EyeIcon, RefreshIcon } from "../components/icons";
import { CARD, ErrorNotice, PageHeader, Skeleton, useLoad } from "../components/ui/common";
import { dateTime } from "../lib/format";
import { getAgentCalls } from "./api";
import { agentLabel, callPath, ms, RANGES } from "./ObservabilityDashboard";
import type { CallStatus } from "./types";

const TONE: Record<CallStatus, { tone: string; dot: string }> = {
  ok: { tone: "bg-emerald-50 text-emerald-800 ring-emerald-200", dot: "bg-emerald-500" },
  error: { tone: "bg-red-50 text-red-700 ring-red-200", dot: "bg-red-500" },
  cancelled: { tone: "bg-surface text-charcoal/70 ring-line", dot: "bg-charcoal/40" },
};

/** The response's name and HTTP code, e.g. "OK · 200" or "BadRequestError · 400". */
export function OutcomePill({ status, name, code }: { status: CallStatus; name: string; code: number | null }) {
  const t = TONE[status] ?? TONE.cancelled;
  return (
    <span className={"inline-flex items-center gap-1.5 whitespace-nowrap rounded-full px-2.5 py-1 text-xs font-semibold ring-1 " + t.tone}>
      <span aria-hidden className={"h-1.5 w-1.5 rounded-full " + t.dot} />
      {name}
      {code !== null && <span className="font-mono font-medium opacity-80">· {code}</span>}
    </span>
  );
}

const BUTTON =
  "inline-flex items-center gap-2 rounded-xl border border-line bg-white px-4 py-2.5 text-sm font-semibold text-charcoal transition hover:border-primary hover:text-deep focus:outline-none focus-visible:ring-4 focus-visible:ring-primary/25";
const TH = "px-5 py-2.5 text-[11px] font-semibold uppercase tracking-[0.12em] text-charcoal/50";

/** One agent's LLM calls, newest first: time, the prompt and the response, latency, and a link to the details. */
export default function AgentCallsView() {
  const { agent = "" } = useParams();
  const [params] = useSearchParams();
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
        <span aria-hidden>←</span> Observability
      </Link>
      <PageHeader
        eyebrow="LLM calls"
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
        <div className={CARD + " overflow-x-auto"}>
          <table className="w-full min-w-[720px] table-fixed">
            <caption className="sr-only">{agentLabel(agent)} LLM calls, newest first</caption>
            <colgroup>
              <col className="w-44" />
              <col />
              <col className="w-28" />
              <col className="w-24" />
            </colgroup>
            <thead className="border-b border-line/60 bg-surface/60">
              <tr>
                <th scope="col" className={TH + " text-left"}>Time</th>
                <th scope="col" className={TH + " text-left"}>Prompt and response</th>
                <th scope="col" className={TH + " text-right"}>Latency</th>
                <th scope="col" className={TH + " text-right"}>
                  <span className="sr-only">Details</span>
                </th>
              </tr>
            </thead>
            <tbody className="divide-y divide-line/50">
              {load.data.calls.map((c) => (
                <tr key={c.id} className="align-top">
                  <td className="whitespace-nowrap px-5 py-3 text-sm text-charcoal">{dateTime(c.at)}</td>
                  <td className="min-w-0 px-5 py-3">
                    <Link
                      to={callPath(c.id, agent, days)}
                      title={c.prompt_preview ?? undefined}
                      className="block truncate rounded text-sm text-charcoal underline-offset-2 transition hover:text-deep hover:underline focus:outline-none focus-visible:ring-4 focus-visible:ring-primary/25"
                    >
                      {c.prompt_preview ?? <span className="text-charcoal/45">Prompt not recorded</span>}
                    </Link>
                    <div className="mt-1.5">
                      <OutcomePill status={c.status} name={c.response_name} code={c.status_code} />
                    </div>
                  </td>
                  <td className="whitespace-nowrap px-5 py-3 text-right text-sm tabular-nums text-charcoal">{ms(c.latency_ms)}</td>
                  <td className="px-5 py-3 text-right">
                    <Link
                      to={callPath(c.id, agent, days)}
                      aria-label={`View call of ${dateTime(c.at)}`}
                      className="inline-flex items-center gap-1 rounded-lg border border-line bg-white px-2.5 py-1 text-xs font-semibold text-charcoal transition hover:border-primary hover:text-deep focus:outline-none focus-visible:ring-4 focus-visible:ring-primary/25"
                    >
                      <EyeIcon width={14} height={14} aria-hidden /> View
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
