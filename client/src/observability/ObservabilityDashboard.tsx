import { useCallback, type ReactNode } from "react";
import { Link, useSearchParams } from "react-router-dom";
import { useAuth } from "../auth/AuthContext";
import { BoltIcon, ChartIcon, ChatIcon, ClipboardIcon, ClockIcon, CoinIcon, RefreshIcon } from "../components/icons";
import { CARD, ErrorNotice, PageHeader, Skeleton, StatCard, useLoad } from "../components/ui/common";
import { dateTime } from "../lib/format";
import { getObservabilitySummary, getTraffic, getUploads } from "./api";
import { UploadStatCards } from "./UploadsView";
import { CALL_TYPES, CallSplit, CallTypeLegend } from "./callTypes";
import ViewIconLink from "./ViewIconLink";
import type { AgentUsage, ObservabilitySummary } from "./types";

export const RANGES = [
  { days: 1, label: "24 hours" },
  { days: 7, label: "7 days" },
  { days: 30, label: "30 days" },
  { days: 0, label: "All time" },
];

const AGENT_LABEL: Record<string, string> = {
  orchestrator: "Orchestrator",
  qna: "Q&A",
  intake: "Intake",
  classification: "Classification",
  extraction: "Extraction",
  eligibility: "Eligibility",
  compiler: "Spec compiler",
  ingest: "Policy indexing",
  other: "Other",
};
export const agentLabel = (a: string) => AGENT_LABEL[a] ?? a;

/** One agent's list of calls, for the same time range. */
export const callsPath = (agent: string, days: number) => `/admin/agents/${encodeURIComponent(agent)}?days=${days}`;

/** One call's details. `from` is the page that links to it (path and query), so its Back link returns there. */
export const callPath = (id: string, from: string) =>
  `/admin/calls/${encodeURIComponent(id)}?from=${encodeURIComponent(from)}`;

/** A `from` value that is safe to go back to: an admin page of this app (never another site). */
export function backTarget(from: string | null, fallback = "/admin"): string {
  if (!from || from.startsWith("//") || !(from === "/admin" || from.startsWith("/admin/") || from.startsWith("/admin?"))) return fallback;
  return from;
}

// ---------- formatting ----------
const int = (n: number) => n.toLocaleString("en-IN");

/** 950 -> "950", 12_300 -> "12.3K", 4_560_000 -> "4.56M". */
export function tokens(n: number): string {
  if (n >= 1e6) return `${+(n / 1e6).toFixed(2)}M`;
  if (n >= 1e4) return `${+(n / 1e3).toFixed(1)}K`;
  return int(n);
}

export function usd(n: number | null | undefined): string {
  if (n === null || n === undefined) return "-";
  if (n === 0) return "$0.00";
  if (n < 0.01) return `$${n.toFixed(4)}`;
  return `$${n.toFixed(n < 10 ? 3 : 2)}`;
}

export function ms(n: number | null): string {
  if (n === null) return "-";
  return n < 1000 ? `${Math.round(n)} ms` : `${(n / 1000).toFixed(n < 10_000 ? 2 : 1)} s`;
}

const pctText = (r: number) => `${(r * 100).toFixed(r > 0 && r < 0.1 ? 1 : 0)}%`;

/** Admin home: model usage (calls, latency, errors) and token usage and cost, by agent. */
export default function ObservabilityDashboard() {
  const { user } = useAuth();
  // The range is in the URL, so coming back from an agent's calls keeps it.
  const [params, setParams] = useSearchParams();
  const days = RANGES.find((r) => String(r.days) === params.get("days"))?.days ?? 7;
  const setDays = (d: number) => setParams(d === 7 ? {} : { days: String(d) }, { replace: true });
  const fetcher = useCallback((signal: AbortSignal) => getObservabilitySummary(days, signal), [days]);
  const { load, reload: reloadSummary } = useLoad(fetcher);
  const uploadsFetcher = useCallback((signal: AbortSignal) => getUploads(days, signal), [days]);
  const { load: uploads, reload: reloadUploads } = useLoad(uploadsFetcher);
  // The total of API calls, the same figure as the API traffic page's Requests card.
  const trafficFetcher = useCallback((signal: AbortSignal) => getTraffic(days, signal), [days]);
  const { load: traffic, reload: reloadTraffic } = useLoad(trafficFetcher);
  const reload = () => {
    reloadSummary();
    reloadUploads();
    reloadTraffic();
  };

  return (
    <div className="mx-auto max-w-6xl space-y-6 px-5 py-8 sm:px-8 sm:py-10">
      <PageHeader
        eyebrow={`Welcome, ${user?.name.split(" ")[0] ?? ""}`}
        title="Dashboard"
        subtitle="Model calls, latency and errors, and token usage and cost, by agent."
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
      {load.state === "loading" && <LoadingView />}
      {load.state === "ready" && (
        <SummaryView
          data={load.data}
          days={days}
          uploads={uploads.state === "ready" ? <UploadStatCards t={uploads.data.totals} /> : null}
          apiRequests={traffic.state === "ready" ? traffic.data.totals.requests : null}
        />
      )}
    </div>
  );
}

export function RangePicker({ days, onChange }: { days: number; onChange: (d: number) => void }) {
  return (
    <div role="radiogroup" aria-label="Time range" className="inline-flex rounded-xl bg-white p-1 ring-1 ring-line/70">
      {RANGES.map((r) => {
        const on = r.days === days;
        return (
          <button
            key={r.days}
            type="button"
            role="radio"
            aria-checked={on}
            onClick={() => onChange(r.days)}
            className={
              "rounded-lg px-3 py-1.5 text-sm font-semibold transition focus:outline-none focus-visible:ring-4 focus-visible:ring-primary/30 " +
              (on ? "bg-charcoal text-white" : "text-charcoal/70 hover:bg-surface hover:text-charcoal")
            }
          >
            {r.label}
          </button>
        );
      })}
    </div>
  );
}

function LoadingView() {
  return (
    <div aria-busy="true" aria-label="Loading observability data" className="space-y-6">
      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
        {[0, 1, 2, 3].map((i) => (
          <Skeleton key={i} className="h-24" />
        ))}
      </div>
      <Skeleton className="h-64" />
      <Skeleton className="h-64" />
    </div>
  );
}

function SummaryView({ data, days, uploads, apiRequests }: {
  data: ObservabilitySummary;
  days: number;
  uploads: ReactNode;
  apiRequests: number | null; // null while the traffic figures load
}) {
  const t = data.totals;
  if (t.calls === 0) {
    return (
      <div className={CARD + " flex flex-col items-center px-6 py-16 text-center"}>
        <span className="flex h-12 w-12 items-center justify-center rounded-2xl bg-primary/10 text-deep">
          <ChartIcon width={22} height={22} aria-hidden />
        </span>
        <h2 className="mt-4 text-base font-semibold text-charcoal">No model calls in this period</h2>
        <p className="mt-1 max-w-sm text-sm text-charcoal/60">Calls are recorded as Relationship Managers use the assistant.</p>
      </div>
    );
  }

  return (
    <>
      <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
        <StatCard
          compact
          label="API Requests"
          value={apiRequests === null ? "-" : int(apiRequests)}
          hint="API calls made in this period"
          Icon={BoltIcon}
        />
        <StatCard
          compact
          label="Model calls"
          value={int(t.calls)}
          hint={
            <span className="flex flex-wrap items-center gap-x-3 gap-y-1">
              <span className="inline-flex items-center gap-1.5">
                <span aria-hidden className={"h-1.5 w-1.5 rounded-full " + CALL_TYPES[0].swatch} />
                {int(t.llm_calls)} LLM
              </span>
              <span className="inline-flex items-center gap-1.5">
                <span aria-hidden className={"h-1.5 w-1.5 rounded-full " + CALL_TYPES[1].swatch} />
                {int(t.embedding_calls)} embedding
              </span>
              <span>{int(t.errors)} errors</span>
            </span>
          }
          Icon={BoltIcon}
        />
        <StatCard
          compact
          label="LLM avg latency"
          value={ms(t.llm_avg_latency_ms)}
          hint="Successful LLM calls (streamed: to first chunk; embedding excluded)"
          Icon={ClockIcon}
        />
        <StatCard
          compact
          label="LLM Cost (USD)"
          value={usd(t.cost_usd)}
          hint={`${tokens(t.input_tokens)} in · ${tokens(t.output_tokens)} out tokens`}
          Icon={CoinIcon}
        />
      </div>

      {data.truncated && (
        <p role="note" className="rounded-xl border border-amber-200 bg-amber-50 px-4 py-2.5 text-sm text-amber-800">
          Only the newest calls in this period are counted. Choose a shorter range for exact figures.
        </p>
      )}

      {uploads}

      <div className="grid gap-3 sm:grid-cols-2">
        <StatCard compact label="Sessions" value={int(data.counts.sessions)} hint="Conversations that called a model in this period" Icon={ChatIcon} />
        <StatCard
          compact
          label="Applications"
          value={int(data.counts.applications)}
          hint="Applications submitted in this period"
          Icon={ClipboardIcon}
          tone="emerald"
        />
      </div>

      <Section
        title="Model usage, tokens and cost by agent"
        subtitle="Every attempt counts as a call, so a retried call counts twice. Latency is the average of successful LLM calls, counting a streamed reply until its first chunk (embedding calls excluded). Cost is computed from each model's list price when the call is made."
      >
        <CallTypeLegend className="px-5 pb-3" />
        <AgentTable rows={data.by_agent} days={days} totalCost={t.cost_usd} />
        {data.recent_errors.length > 0 && <RecentErrors errors={data.recent_errors} />}
      </Section>
    </>
  );
}

function Section({ title, subtitle, children }: { title: string; subtitle: string; children: ReactNode }) {
  return (
    <section className={CARD + " overflow-hidden"} aria-label={title}>
      <header className="px-5 pb-3 pt-5">
        <h2 className="text-base font-semibold text-charcoal">{title}</h2>
        <p className="mt-0.5 text-xs text-charcoal/55">{subtitle}</p>
      </header>
      {children}
    </section>
  );
}

// ---------- tables ----------
const TH = "px-5 py-2.5 text-left text-[11px] font-semibold uppercase tracking-[0.12em] text-charcoal/50";
const THR = TH + " text-right";
const TD = "px-5 py-3 text-sm text-charcoal";
const TDR = TD + " text-right tabular-nums";

function Bar({ share, tone = "bg-primary" }: { share: number; tone?: string }) {
  return (
    <span aria-hidden className="mt-1.5 block h-1.5 w-full max-w-40 overflow-hidden rounded-full bg-surface">
      <span className={"block h-full rounded-full " + tone} style={{ width: `${Math.max(2, Math.min(100, share * 100))}%` }} />
    </span>
  );
}

/** Per agent: usage (calls, errors, latency) and tokens and cost, in one table. */
function AgentTable({ rows, days, totalCost }: { rows: AgentUsage[]; days: number; totalCost: number }) {
  const max = Math.max(...rows.map((r) => r.calls), 1);
  const sub = "block text-[11px] font-normal text-charcoal/50";
  return (
    <div className="overflow-x-auto">
      <table className="w-full min-w-[900px]">
        <caption className="sr-only">Model calls, errors, latency, tokens and cost by agent</caption>
        <thead className="border-y border-line/60 bg-surface/60">
          <tr>
            <th scope="col" className={TH}>Agent</th>
            <th scope="col" className={THR}>Calls</th>
            <th scope="col" className={THR}>Errors</th>
            <th scope="col" className={THR}>Latency</th>
            <th scope="col" className={THR}>Input tokens</th>
            <th scope="col" className={THR}>Output tokens</th>
            <th scope="col" className={THR}>Cost</th>
            <th scope="col" className={THR}>
              <span className="sr-only">Calls list</span>
            </th>
          </tr>
        </thead>
        <tbody className="divide-y divide-line/50">
          {rows.map((r) => (
            <tr key={r.agent}>
              <th scope="row" className={TD + " text-left font-medium"}>
                <Link
                  to={callsPath(r.agent, days)}
                  className="rounded text-charcoal underline-offset-2 transition hover:text-deep hover:underline focus:outline-none focus-visible:ring-4 focus-visible:ring-primary/25"
                >
                  {agentLabel(r.agent)}
                </Link>
                <Bar share={r.calls / max} />
              </th>
              <td className={TDR}>
                {int(r.calls)}
                <CallSplit llm={r.llm_calls} embedding={r.embedding_calls} />
              </td>
              <td className={TDR}>
                {r.errors > 0 ? <span className="font-semibold text-red-700">{int(r.errors)}</span> : <span className="text-charcoal/40">0</span>}
                <span className={sub}>{pctText(r.error_rate)} rate</span>
              </td>
              <td className={TDR}>
                {ms(r.llm_avg_latency_ms)}
              </td>
              <td className={TDR}>
                {tokens(r.input_tokens)}
                <span className={sub}>{tokens(r.cached_tokens)} cached</span>
              </td>
              <td className={TDR}>
                {tokens(r.output_tokens)}
                {r.reasoning_tokens > 0 && <span className={sub}>{tokens(r.reasoning_tokens)} reasoning</span>}
              </td>
              <td className={TDR}>
                <span className="font-semibold">{usd(r.cost_usd)}</span>
                <span className={sub}>{pctText(totalCost > 0 ? r.cost_usd / totalCost : 0)} of total</span>
              </td>
              <td className={TD + " text-right"}>
                <ViewIconLink to={callsPath(r.agent, days)} label={`View ${agentLabel(r.agent)} calls`} />
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

function RecentErrors({ errors }: { errors: ObservabilitySummary["recent_errors"] }) {
  return (
    <div className="border-t border-line/60 px-5 py-4">
      <h3 className="text-sm font-semibold text-charcoal">Recent errors</h3>
      <ul className="mt-2 space-y-2">
        {errors.map((e, i) => (
          <li key={i} className="rounded-xl border border-red-100 bg-red-50/60 px-3.5 py-2.5 text-sm">
            <span className="flex flex-wrap items-center gap-x-3 gap-y-1 text-xs text-charcoal/60">
              <span className="font-semibold text-red-700">{agentLabel(e.agent ?? "other")}</span>
              <span>{dateTime(e.at)}</span>
              {e.model && <span>{e.model}</span>}
            </span>
            <span className="mt-1 block break-words font-mono text-xs text-charcoal/80">{e.error ?? "Unknown error"}</span>
          </li>
        ))}
      </ul>
    </div>
  );
}

