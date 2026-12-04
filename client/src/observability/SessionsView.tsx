import { Link } from "react-router-dom";
import { RefreshIcon } from "../components/icons";
import { CARD, ErrorNotice, PageHeader, Skeleton, useLoad } from "../components/ui/common";
import { dateTime } from "../lib/format";
import { getSessions } from "./api";
import { CallSplit, CallTypeLegend } from "./callTypes";
import ViewIconLink from "./ViewIconLink";
import { tokens, usd } from "./ObservabilityDashboard";

const TH = "px-5 py-2.5 text-[11px] font-semibold uppercase tracking-[0.12em] text-charcoal/50";
const TD = "px-5 py-3.5 text-sm text-charcoal";

/** Admin: every conversation, most recently active first, with its model usage and a link to view it. */
export default function SessionsView() {
  const { load, reload } = useLoad(getSessions);
  const subtitle =
    load.state !== "ready"
      ? "Conversations, most recently active first."
      : load.data.sessions.length < load.data.total
        ? `Latest ${load.data.sessions.length} of ${load.data.total} sessions.`
        : `${load.data.total} session${load.data.total === 1 ? "" : "s"}, most recently active first.`;

  return (
    <div className="mx-auto max-w-6xl space-y-6 px-5 py-8 sm:px-8 sm:py-10">
      <PageHeader
        eyebrow="Conversations"
        title="Sessions"
        subtitle={subtitle}
        actions={
          <button
            type="button"
            onClick={reload}
            className="inline-flex items-center gap-2 rounded-xl border border-line bg-white px-4 py-2.5 text-sm font-semibold text-charcoal transition hover:border-primary hover:text-deep focus:outline-none focus-visible:ring-4 focus-visible:ring-primary/25"
          >
            <RefreshIcon width={16} height={16} /> Refresh
          </button>
        }
      />

      {load.state === "error" && <ErrorNotice message={load.message} onRetry={reload} />}
      {load.state === "loading" && <Skeleton className="h-72" />}
      {load.state === "ready" && load.data.sessions.length === 0 && (
        <p className={CARD + " px-5 py-10 text-center text-sm text-charcoal/60"}>No sessions yet.</p>
      )}
      {load.state === "ready" && load.data.sessions.length > 0 && <CallTypeLegend />}
      {load.state === "ready" && load.data.sessions.length > 0 && (
        <div className={CARD + " overflow-x-auto"}>
          <table className="w-full min-w-[900px]">
            <caption className="sr-only">Sessions with their model usage</caption>
            <thead className="border-b border-line/60 bg-surface/60">
              <tr>
                <th scope="col" className={TH + " text-left"}>Session</th>
                <th scope="col" className={TH + " text-left"}>User (Role)</th>
                <th scope="col" className={TH + " text-right"}>Messages</th>
                <th scope="col" className={TH + " text-right"}>Model calls</th>
                <th scope="col" className={TH + " text-right"}>Tokens in / out</th>
                <th scope="col" className={TH + " text-right"}>Cost</th>
                <th scope="col" className={TH + " text-right"}>Last activity</th>
                <th scope="col" className={TH}>
                  <span className="sr-only">View</span>
                </th>
              </tr>
            </thead>
            <tbody className="divide-y divide-line/50">
              {load.data.sessions.map((s) => (
                <tr key={s.session_id}>
                  <th scope="row" className={TD + " text-left font-medium"}>
                    <Link
                      to={`/admin/sessions/${encodeURIComponent(s.session_id)}`}
                      className="rounded underline-offset-2 hover:text-deep hover:underline focus:outline-none focus-visible:ring-4 focus-visible:ring-primary/25"
                    >
                      {s.title}
                    </Link>
                    <span className="block font-mono text-[11px] font-normal text-charcoal/45">{s.session_id.slice(0, 12)}</span>
                  </th>
                  <td className={TD + " whitespace-nowrap"}>
                    {s.owner ?? "-"}
                    {s.owner_role && <span className="text-charcoal/55"> ({s.owner_role.toUpperCase()})</span>}
                  </td>
                  <td className={TD + " text-right tabular-nums"}>{s.message_count}</td>
                  <td className={TD + " text-right tabular-nums"}>
                    {s.calls}
                    <CallSplit llm={s.llm_calls} embedding={s.embedding_calls} />
                    {s.errors > 0 && <span className="block text-[11px] font-semibold text-red-700">{s.errors} errors</span>}
                  </td>
                  <td className={TD + " whitespace-nowrap text-right tabular-nums"}>
                    {tokens(s.input_tokens)} / {tokens(s.output_tokens)}
                  </td>
                  <td className={TD + " text-right font-semibold tabular-nums"}>{usd(s.cost_usd)}</td>
                  <td className={TD + " whitespace-nowrap text-right text-xs text-charcoal/60"}>{dateTime(s.updated_at)}</td>
                  <td className="px-5 py-3.5 text-right">
                    <ViewIconLink
                      to={`/admin/sessions/${encodeURIComponent(s.session_id)}`}
                      label={`View session ${s.title}, ${dateTime(s.updated_at)}`}
                    />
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
