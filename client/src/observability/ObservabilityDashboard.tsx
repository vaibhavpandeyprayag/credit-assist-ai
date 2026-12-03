import { useCallback, type ReactNode } from "react";
import { Link, useSearchParams } from "react-router-dom";
import { useAuth } from "../auth/AuthContext";
import { AlertCircleIcon, BoltIcon, ChartIcon, ClockIcon, EyeIcon, RefreshIcon, SparklesIcon } from "../components/icons";
import { CARD, ErrorNotice, PageHeader, Skeleton, StatCard, useLoad } from "../components/ui/common";
import { dateTime } from "../lib/format";
import { getObservabilitySummary } from "./api";
import type { AgentUsage, ApplicationUsage, ObservabilitySummary, UsageTotals } from "./types";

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

/** One call's details; the agent and range are kept for the way back. */
export const callPath = (id: string, agent: string, days: number) =>
  `/admin/calls/${encodeURIComponent(id)}?agent=${encodeURIComponent(agent)}&days=${days}`;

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

/** Admin home: LLM usage (calls, latency, errors) and token usage and cost, by agent and by application. */
export default function ObservabilityDashboard() {
  const { user } = useAuth();
  // The range is in the URL, so coming back from an agent's calls keeps it.
  const [params, setParams] = useSearchParams();
  const days = RANGES.find((r) => String(r.days) === params.get("days"))?.days ?? 7;
  const setDays = (d: number) => setParams(d === 7 ? {} : { days: String(d) }, { replace: true });
  const fetcher = useCallback((signal: AbortSignal) => getObservabilitySummary(days, signal), [days]);
  const { load, reload } = useLoad(fetcher);

  return (
    <div className="mx-auto max-w-6xl space-y-6 px-5 py-8 sm:px-8 sm:py-10">
      <PageHeader
        eyebrow={`Welcome, ${user?.name.split(" ")[0] ?? ""}`}
        title="Observability"
        subtitle="LLM calls, latency and errors, and token usage and cost, by agent and by application."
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
      {load.state === "ready" && <SummaryView data={load.data} days={days} />}
    </div>
  );
}

function RangePicker({ days, onChange }: { days: number; onChange: (d: number) => void }) {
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
          <Skeleton key={i} className="h-32" />
        ))}
      </div>
      <Skeleton className="h-64" />
      <Skeleton className="h-64" />
    </div>
  );
}

function SummaryView({ data, days }: { data: ObservabilitySummary; days: number }) {
  const t = data.totals;
  if (t.calls === 0) {
    return (
      <div className={CARD + " flex flex-col items-center px-6 py-16 text-center"}>
        <span className="flex h-12 w-12 items-center justify-center rounded-2xl bg-primary/10 text-deep">
          <ChartIcon width={22} height={22} aria-hidden />
        </span>
        <h2 className="mt-4 text-base font-semibold text-charcoal">No LLM calls in this period</h2>
        <p className="mt-1 max-w-sm text-sm text-charcoal/60">Calls are recorded as Relationship Managers use the assistant.</p>
      </div>
    );
  }

  return (
    <>
      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
        <StatCard label="LLM calls" value={int(t.calls)} hint={`${int(t.errors)} errors · ${int(t.cancelled)} cancelled`} Icon={BoltIcon} />
        <StatCard
          label="Error rate"
          value={pctText(t.error_rate)}
          hint={`${int(t.errors)} of ${int(t.calls)} calls failed`}
          Icon={AlertCircleIcon}
          tone={t.error_rate >= 0.05 ? "red" : t.error_rate > 0 ? "amber" : "emerald"}
        />
        <StatCard label="Avg latency" value={ms(t.avg_latency_ms)} hint={`p95 ${ms(t.p95_latency_ms)}`} Icon={ClockIcon} />
        <StatCard
          label="Cost (USD)"
          value={usd(t.cost_usd)}
          hint={`${tokens(t.input_tokens)} in · ${tokens(t.output_tokens)} out tokens`}
          Icon={SparklesIcon}
        />
      </div>

      {data.truncated && (
        <p role="note" className="rounded-xl border border-amber-200 bg-amber-50 px-4 py-2.5 text-sm text-amber-800">
          Only the newest calls in this period are counted. Choose a shorter range for exact figures.
        </p>
      )}

      <Section title="LLM usage by agent" subtitle="Every attempt counts as a call, so a retried call counts twice. Latency is for successful calls.">
        <UsageTable rows={data.by_agent} days={days} />
        {data.recent_errors.length > 0 && <RecentErrors errors={data.recent_errors} />}
      </Section>

      <Section title="Token usage and cost" subtitle="Cost is computed from each model's list price when the call is made.">
        <h3 className="px-5 pt-1 text-sm font-semibold text-charcoal">By agent</h3>
        <CostByAgentTable rows={data.by_agent} total={t.cost_usd} />
        <h3 className="border-t border-line/60 px-5 pt-5 text-sm font-semibold text-charcoal">By application</h3>
        <CostByApplicationTable rows={data.by_application} unattributed={data.unattributed} />
        <Prices prices={data.prices} />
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

function UsageTable({ rows, days }: { rows: AgentUsage[]; days: number }) {
  const max = Math.max(...rows.map((r) => r.calls), 1);
  return (
    <div className="overflow-x-auto">
      <table className="w-full min-w-[720px]">
        <caption className="sr-only">LLM calls, errors and latency by agent</caption>
        <thead className="border-y border-line/60 bg-surface/60">
          <tr>
            <th scope="col" className={TH}>Agent</th>
            <th scope="col" className={THR}>Calls</th>
            <th scope="col" className={THR}>Errors</th>
            <th scope="col" className={THR}>Error rate</th>
            <th scope="col" className={THR}>Avg latency</th>
            <th scope="col" className={THR}>p95 latency</th>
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
              <td className={TDR}>{int(r.calls)}</td>
              <td className={TDR}>
                {r.errors > 0 ? <span className="font-semibold text-red-700">{int(r.errors)}</span> : <span className="text-charcoal/40">0</span>}
              </td>
              <td className={TDR}>{pctText(r.error_rate)}</td>
              <td className={TDR}>{ms(r.avg_latency_ms)}</td>
              <td className={TDR}>{ms(r.p95_latency_ms)}</td>
              <td className={TD + " text-right"}>
                <Link
                  to={callsPath(r.agent, days)}
                  aria-label={`View ${agentLabel(r.agent)} calls`}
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

function CostByAgentTable({ rows, total }: { rows: AgentUsage[]; total: number }) {
  const sorted = [...rows].sort((a, b) => b.cost_usd - a.cost_usd);
  return (
    <div className="overflow-x-auto pb-4">
      <table className="mt-2 w-full min-w-[640px]">
        <caption className="sr-only">Token usage and cost by agent</caption>
        <thead className="border-y border-line/60 bg-surface/60">
          <tr>
            <th scope="col" className={TH}>Agent</th>
            <th scope="col" className={THR}>Input tokens</th>
            <th scope="col" className={THR}>Cached</th>
            <th scope="col" className={THR}>Output tokens</th>
            <th scope="col" className={THR}>Cost</th>
            <th scope="col" className={THR}>Share</th>
          </tr>
        </thead>
        <tbody className="divide-y divide-line/50">
          {sorted.map((r) => {
            const share = total > 0 ? r.cost_usd / total : 0;
            return (
              <tr key={r.agent}>
                <th scope="row" className={TD + " text-left font-medium"}>
                  {agentLabel(r.agent)}
                  <Bar share={share} tone="bg-deep" />
                </th>
                <td className={TDR}>{tokens(r.input_tokens)}</td>
                <td className={TDR + " text-charcoal/60"}>{tokens(r.cached_tokens)}</td>
                <td className={TDR}>{tokens(r.output_tokens)}</td>
                <td className={TDR + " font-semibold"}>{usd(r.cost_usd)}</td>
                <td className={TDR}>{pctText(share)}</td>
              </tr>
            );
          })}
        </tbody>
      </table>
    </div>
  );
}

function applicationName(r: ApplicationUsage): ReactNode {
  if (r.application_numbers.length) return r.application_numbers.join(", ");
  return <span className="text-charcoal/60">{r.deleted ? "Deleted conversation" : "Not submitted"}</span>;
}

function CostByApplicationTable({ rows, unattributed }: { rows: ApplicationUsage[]; unattributed: UsageTotals }) {
  if (!rows.length && !unattributed.calls) return <p className="px-5 py-4 text-sm text-charcoal/60">No application has used the LLM in this period.</p>;
  return (
    <div className="overflow-x-auto">
      <table className="mt-2 w-full min-w-[760px]">
        <caption className="sr-only">Token usage and cost by application</caption>
        <thead className="border-y border-line/60 bg-surface/60">
          <tr>
            <th scope="col" className={TH}>Application</th>
            <th scope="col" className={TH}>Product</th>
            <th scope="col" className={TH}>RM</th>
            <th scope="col" className={THR}>Calls</th>
            <th scope="col" className={THR}>Input</th>
            <th scope="col" className={THR}>Output</th>
            <th scope="col" className={THR}>Cost</th>
            <th scope="col" className={THR}>Last call</th>
          </tr>
        </thead>
        <tbody className="divide-y divide-line/50">
          {rows.map((r) => (
            <tr key={r.session_id}>
              <th scope="row" className={TD + " text-left font-medium"}>
                {applicationName(r)}
                <span className="block font-mono text-[11px] font-normal text-charcoal/45" title="Conversation id">
                  {r.session_id.slice(0, 12)}
                </span>
              </th>
              <td className={TD}>{r.product ?? <span className="text-charcoal/40">-</span>}</td>
              <td className={TD}>{r.owner ?? <span className="text-charcoal/40">-</span>}</td>
              <td className={TDR}>{int(r.calls)}</td>
              <td className={TDR}>{tokens(r.input_tokens)}</td>
              <td className={TDR}>{tokens(r.output_tokens)}</td>
              <td className={TDR + " font-semibold"}>{usd(r.cost_usd)}</td>
              <td className={TDR + " text-xs text-charcoal/60"}>{dateTime(r.last_at)}</td>
            </tr>
          ))}
        </tbody>
        {unattributed.calls > 0 && (
          <tfoot className="border-t border-line/60 bg-surface/40">
            <tr>
              <th scope="row" colSpan={3} className={TD + " text-left font-medium text-charcoal/70"}>
                Not tied to an application
                <span className="block text-[11px] font-normal text-charcoal/50">Policy indexing and other background work</span>
              </th>
              <td className={TDR}>{int(unattributed.calls)}</td>
              <td className={TDR}>{tokens(unattributed.input_tokens)}</td>
              <td className={TDR}>{tokens(unattributed.output_tokens)}</td>
              <td className={TDR + " font-semibold"}>{usd(unattributed.cost_usd)}</td>
              <td className={TDR + " text-xs text-charcoal/60"}>{dateTime(unattributed.last_at)}</td>
            </tr>
          </tfoot>
        )}
      </table>
    </div>
  );
}

function Prices({ prices }: { prices: ObservabilitySummary["prices"] }) {
  return (
    <p className="border-t border-line/60 px-5 py-3 text-xs text-charcoal/55">
      Prices (USD per 1M tokens):{" "}
      {Object.entries(prices)
        .map(([m, p]) => `${m} ${usd(p.input)} in, ${usd(p.cached_input)} cached, ${usd(p.output)} out`)
        .join(" · ")}
      . Calls with no price or no reported token usage have no cost.
    </p>
  );
}
