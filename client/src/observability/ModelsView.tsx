import { useCallback } from "react";
import { useSearchParams } from "react-router-dom";
import { RefreshIcon } from "../components/icons";
import { CARD, ErrorNotice, PageHeader, Skeleton, useLoad } from "../components/ui/common";
import { dateTime } from "../lib/format";
import { getModels } from "./api";
import { CallTypeLegend, typeOf } from "./callTypes";
import { agentLabel, ms, RangePicker, RANGES, tokens, usd } from "./ObservabilityDashboard";
import type { ModelUsage } from "./types";

const TH = "px-5 py-2.5 text-[11px] font-semibold uppercase tracking-[0.12em] text-charcoal/50";
const TD = "px-5 py-3.5 text-sm text-charcoal";
const SUB = "block text-[11px] font-normal text-charcoal/50";

/** Admin: each model in use (the LLM and the embedding model), with its usage, cost and price. */
export default function ModelsView() {
  const [params, setParams] = useSearchParams();
  const days = RANGES.find((r) => String(r.days) === params.get("days"))?.days ?? 7;
  const setDays = (d: number) => setParams(d === 7 ? {} : { days: String(d) }, { replace: true });
  const fetcher = useCallback((signal: AbortSignal) => getModels(days, signal), [days]);
  const { load, reload } = useLoad(fetcher);

  return (
    <div className="mx-auto max-w-6xl space-y-6 px-5 py-8 sm:px-8 sm:py-10">
      <PageHeader
        eyebrow="Model calls"
        title="Models"
        subtitle="Every model the assistant called, with its usage, cost and list price."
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
      {load.state === "loading" && <Skeleton className="h-64" />}
      {load.state === "ready" && load.data.models.length === 0 && (
        <p className={CARD + " px-5 py-10 text-center text-sm text-charcoal/60"}>No model calls in this period.</p>
      )}
      {load.state === "ready" && load.data.models.length > 0 && (
        <>
          <CallTypeLegend />
          <div className={CARD + " overflow-x-auto"}>
            <table className="w-full min-w-[1000px]">
              <caption className="sr-only">Models with their usage, cost and price</caption>
              <thead className="border-b border-line/60 bg-surface/60">
                <tr>
                  <th scope="col" className={TH + " text-left"}>Model</th>
                  <th scope="col" className={TH + " text-left"}>Used by</th>
                  <th scope="col" className={TH + " text-right"}>Model calls</th>
                  <th scope="col" className={TH + " text-right"}>Latency</th>
                  <th scope="col" className={TH + " text-right"}>Tokens in / out</th>
                  <th scope="col" className={TH + " text-right"}>Cost</th>
                  <th scope="col" className={TH + " text-right"}>Price per 1M tokens</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-line/50">
                {load.data.models.map((m) => (
                  <ModelRow key={m.model} m={m} />
                ))}
              </tbody>
            </table>
          </div>
        </>
      )}
    </div>
  );
}

function ModelRow({ m }: { m: ModelUsage }) {
  const t = typeOf(m.type);
  return (
    <tr className="align-top">
      <th scope="row" className={TD + " border-l-4 text-left font-medium " + t.border}>
        <span className="font-mono text-[13px]">{m.model}</span>
        <span className={"block text-[11px] font-semibold " + t.text}>{t.label}</span>
      </th>
      <td className={TD + " text-charcoal/80"}>{m.agents.map(agentLabel).join(", ")}</td>
      <td className={TD + " text-right tabular-nums"}>
        {m.calls.toLocaleString("en-IN")}
        <span className={SUB + (m.errors ? " font-semibold text-red-700" : "")}>
          {m.errors ? `${m.errors} errors` : "No errors"}
        </span>
      </td>
      <td className={TD + " whitespace-nowrap text-right tabular-nums"}>
        {m.type === "embedding" ? <span className="text-charcoal/50">No data</span> : ms(m.llm_avg_latency_ms)}
      </td>
      <td className={TD + " whitespace-nowrap text-right tabular-nums"}>
        {m.type === "embedding" && !m.input_tokens && !m.output_tokens ? (
          <span className="text-charcoal/50">No data</span>
        ) : (
          `${tokens(m.input_tokens)} / ${tokens(m.output_tokens)}`
        )}
        {m.cached_tokens > 0 && <span className={SUB}>{tokens(m.cached_tokens)} cached</span>}
      </td>
      <td className={TD + " text-right font-semibold tabular-nums"}>
        {usd(m.cost_usd)}
        <span className={SUB}>last call {dateTime(m.last_at)}</span>
      </td>
      <td className={TD + " whitespace-nowrap text-right text-xs tabular-nums text-charcoal/70"}>
        {m.price ? (
          <>
            {usd(m.price.input)} in · {usd(m.price.output)} out
            {m.price.cached_input !== m.price.input && <span className={SUB}>{usd(m.price.cached_input)} cached</span>}
          </>
        ) : (
          <span className="text-charcoal/45">{m.type === "embedding" ? "No data" : "Not priced"}</span>
        )}
      </td>
    </tr>
  );
}
