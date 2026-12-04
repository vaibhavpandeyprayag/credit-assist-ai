import { Link } from "react-router-dom";
import { dateTime } from "../lib/format";
import { typeOf } from "./callTypes";
import { agentLabel, ms, tokens, usd } from "./ObservabilityDashboard";
import type { CallRow, CallStatus } from "./types";
import ViewIconLink from "./ViewIconLink";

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

const TH = "px-5 py-2.5 text-[11px] font-semibold uppercase tracking-[0.12em] text-charcoal/50";
const TD = "whitespace-nowrap px-5 py-3 text-sm tabular-nums text-charcoal";

export type CallsTableRow = CallRow & { agent?: string };

interface Props {
  calls: CallsTableRow[];
  /** Where a row's prompt and view icon lead (the call's details page). */
  linkTo: (call: CallsTableRow) => string;
  caption: string;
  /** Add an Agent column (for lists that mix agents, such as a session). */
  showAgent?: boolean;
}

/** The list of model calls used on every observability page: time, prompt and response, latency, tokens,
 *  cost and a view link. Each row's left border shows the call's type (see callTypes; show CallTypeLegend
 *  above it). Wrap it in a card; it scrolls sideways on narrow screens. */
export default function CallsTable({ calls, linkTo, caption, showAgent = false }: Props) {
  return (
    <div className="overflow-x-auto">
      <table className={"w-full table-fixed " + (showAgent ? "min-w-[1020px]" : "min-w-[900px]")}>
        <caption className="sr-only">{caption}</caption>
        <colgroup>
          <col className="w-44" />
          {showAgent && <col className="w-32" />}
          <col />
          <col className="w-28" />
          <col className="w-32" />
          <col className="w-28" />
          <col className="w-20" />
        </colgroup>
        <thead className="border-b border-line/60 bg-surface/60">
          <tr>
            <th scope="col" className={TH + " text-left"}>Time</th>
            {showAgent && <th scope="col" className={TH + " text-left"}>Agent</th>}
            <th scope="col" className={TH + " text-left"}>Prompt and response</th>
            <th scope="col" className={TH + " text-right"}>Latency</th>
            <th scope="col" className={TH + " text-right"}>Tokens in / out</th>
            <th scope="col" className={TH + " text-right"}>Cost</th>
            <th scope="col" className={TH + " text-right"}>
              <span className="sr-only">Details</span>
            </th>
          </tr>
        </thead>
        <tbody className="divide-y divide-line/50">
          {calls.map((c) => {
            const t = typeOf(c.kind);
            const to = linkTo(c);
            return (
              <tr key={c.id} className="align-top">
                <td className={TD + " border-l-4 " + t.border}>
                  {dateTime(c.at)}
                  <span className="sr-only">, {t.label}</span>
                </td>
                {showAgent && <td className={TD + " font-medium"}>{agentLabel(c.agent ?? "other")}</td>}
                <td className="min-w-0 px-5 py-3">
                  <Link
                    to={to}
                    title={c.prompt_preview ?? undefined}
                    className="block truncate rounded text-sm text-charcoal underline-offset-2 transition hover:text-deep hover:underline focus:outline-none focus-visible:ring-4 focus-visible:ring-primary/25"
                  >
                    {c.prompt_preview ?? <span className="text-charcoal/45">Prompt not recorded</span>}
                  </Link>
                  <div className="mt-1.5">
                    <OutcomePill status={c.status} name={c.response_name} code={c.status_code} />
                  </div>
                </td>
                <td className={TD + " text-right"}>
                  {c.kind === "embedding" ? <span className="text-charcoal/40">No data</span> : ms(c.latency_ms)}
                  {c.first_chunk_ms != null && c.total_latency_ms != null && (
                    <span className="block text-[11px] text-charcoal/50" title="Time to the first chunk; below it, the whole streamed reply">
                      first chunk · {ms(c.total_latency_ms)} total
                    </span>
                  )}
                </td>
                <td className={TD + " text-right"}>
                  {c.input_tokens === null && c.output_tokens === null ? (
                    <span className="text-charcoal/40">{c.kind === "embedding" ? "No data" : "-"}</span>
                  ) : (
                    `${tokens(c.input_tokens ?? 0)} / ${tokens(c.output_tokens ?? 0)}`
                  )}
                  {!!c.cached_tokens && <span className="block text-[11px] text-charcoal/50">{tokens(c.cached_tokens)} cached</span>}
                </td>
                <td className={TD + " text-right font-semibold"}>{usd(c.cost_usd)}</td>
                <td className="px-5 py-3 text-right">
                  <ViewIconLink to={to} label={`View call of ${dateTime(c.at)}`} />
                </td>
              </tr>
            );
          })}
        </tbody>
      </table>
    </div>
  );
}
