import { useCallback } from "react";
import { Link, useLocation, useParams } from "react-router-dom";
import { BoltIcon, ChatIcon, SparklesIcon } from "../components/icons";
import { type ComponentType, type ReactNode, type SVGProps } from "react";
import { CARD, ErrorNotice, PageHeader, Skeleton, useLoad } from "../components/ui/common";
import { dateTime } from "../lib/format";
import { getSession } from "./api";
import CallsTable from "./CallsTable";
import { CallSplit, CallTypeLegend } from "./callTypes";
import { callPath, tokens, usd } from "./ObservabilityDashboard";
import type { SessionDetail } from "./types";

/** Admin: one session's model calls, in the order of the conversation (oldest first). */
export default function SessionDetailView() {
  const { id = "" } = useParams();
  const fetcher = useCallback((signal: AbortSignal) => getSession(id, signal), [id]);
  const { load, reload } = useLoad(fetcher);

  return (
    <div className="mx-auto max-w-6xl space-y-6 px-5 py-8 sm:px-8 sm:py-10">
      <Link
        to="/admin/sessions"
        className="inline-flex items-center gap-1.5 rounded text-sm font-semibold text-deep hover:underline focus:outline-none focus-visible:ring-4 focus-visible:ring-primary/25"
      >
        <span aria-hidden>←</span> Sessions
      </Link>
      {load.state === "error" && <ErrorNotice message={load.message} onRetry={reload} />}
      {load.state === "loading" && <Skeleton className="h-96" />}
      {load.state === "ready" && <Detail s={load.data} />}
    </div>
  );
}

function Detail({ s }: { s: SessionDetail }) {
  const location = useLocation();
  const here = location.pathname + location.search; // where a call's Back link returns
  const meta = [s.owner && `RM ${s.owner}`, s.product, s.application_numbers.length ? s.application_numbers.join(", ") : "Not submitted"]
    .filter(Boolean)
    .join(" · ");

  return (
    <>
      <PageHeader eyebrow="Session" title={s.title} subtitle={`${meta} · last activity ${dateTime(s.updated_at)}`} />

      <div className="grid gap-3 sm:grid-cols-3">
        <MiniStat label="Messages" value={s.messages.length} Icon={ChatIcon} />
        <MiniStat
          label="Model calls"
          value={s.usage.calls}
          hint={
            <span className="flex flex-wrap items-center gap-x-3">
              <CallSplit llm={s.usage.llm_calls} embedding={s.usage.embedding_calls} />
              <span className={s.usage.errors ? "font-semibold text-red-700" : ""}>
                {s.usage.errors ? `${s.usage.errors} errors` : "No errors"}
              </span>
            </span>
          }
          Icon={BoltIcon}
        />
        <MiniStat
          label="Cost (USD)"
          value={usd(s.usage.cost_usd)}
          hint={`${tokens(s.usage.input_tokens)} in · ${tokens(s.usage.output_tokens)} out tokens`}
          Icon={SparklesIcon}
        />
      </div>

      {s.calls.length === 0 ? (
        <p className={CARD + " px-5 py-10 text-center text-sm text-charcoal/60"}>This session made no model calls.</p>
      ) : (
        <>
          <CallTypeLegend />
          <section aria-label="Model calls in conversation order" className={CARD + " overflow-hidden"}>
            <header className="border-b border-line/60 px-5 py-3">
              <h2 className="text-base font-semibold text-charcoal">Model calls</h2>
              <p className="mt-0.5 text-xs text-charcoal/55">In the order of the conversation, oldest first.</p>
            </header>
            <CallsTable
              calls={s.calls}
              showAgent
              linkTo={(c) => callPath(c.id, here)}
              caption="Model calls of this session, oldest first"
            />
          </section>
        </>
      )}
    </>
  );
}

/** A compact figure for the session header: label and icon on one line, the value beside its hint. */
function MiniStat({ label, value, hint, Icon }: {
  label: string;
  value: ReactNode;
  hint?: ReactNode;
  Icon: ComponentType<SVGProps<SVGSVGElement>>;
}) {
  return (
    <div className={CARD + " px-4 py-3"}>
      <div className="flex items-center justify-between gap-2">
        <p className="text-xs font-medium text-charcoal/60">{label}</p>
        <Icon width={14} height={14} aria-hidden className="text-deep" />
      </div>
      <div className="mt-1 flex flex-wrap items-baseline gap-x-3 gap-y-0.5">
        <p className="text-xl font-semibold tracking-tight text-charcoal tabular-nums">{value}</p>
        {hint && <div className="text-[11px] text-charcoal/55">{hint}</div>}
      </div>
    </div>
  );
}
