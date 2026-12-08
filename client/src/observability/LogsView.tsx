import { useCallback } from "react";
import { useSearchParams } from "react-router-dom";
import { RefreshIcon } from "../components/icons";
import { CARD, ErrorNotice, PageHeader, Skeleton, useLoad } from "../components/ui/common";
import { dateTime } from "../lib/format";
import { getLogs } from "./api";
import { RangePicker, RANGES } from "./ObservabilityDashboard";
import type { LogLevelFilter, LogsResult } from "./types";

const LEVELS: { id: LogLevelFilter; label: string }[] = [
  { id: "info", label: "All" },
  { id: "warning", label: "Warnings" },
  { id: "error", label: "Errors" },
];

const TONE: Record<string, string> = {
  CRITICAL: "bg-red-100 text-red-800 ring-red-300",
  ERROR: "bg-red-50 text-red-700 ring-red-200",
  WARNING: "bg-amber-50 text-amber-800 ring-amber-200",
  INFO: "bg-primary/10 text-deep ring-primary/25",
};

/** Admin: application and server logs (INFO and above), newest first. */
export default function LogsView() {
  const [params, setParams] = useSearchParams();
  const days = RANGES.find((r) => String(r.days) === params.get("days"))?.days ?? 7;
  const level = LEVELS.find((l) => l.id === params.get("level"))?.id ?? "info";
  const update = (d: number, l: LogLevelFilter) => {
    const next: Record<string, string> = {};
    if (d !== 7) next.days = String(d);
    if (l !== "info") next.level = l;
    setParams(next, { replace: true });
  };
  const fetcher = useCallback((signal: AbortSignal) => getLogs(days, level, signal), [days, level]);
  const { load, reload } = useLoad(fetcher);

  return (
    <div className="mx-auto max-w-6xl space-y-6 px-5 py-8 sm:px-8 sm:py-10">
      <PageHeader
        eyebrow="System"
        title="Logs"
        subtitle="Messages the API and the server wrote: information, warnings and errors (with tracebacks)."
        actions={
          <>
            <RangePicker days={days} onChange={(d) => update(d, level)} />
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

      <div role="radiogroup" aria-label="Log level" className="inline-flex rounded-xl bg-white p-1 ring-1 ring-line/70">
        {LEVELS.map((l) => {
          const on = l.id === level;
          return (
            <button
              key={l.id}
              type="button"
              role="radio"
              aria-checked={on}
              onClick={() => update(days, l.id)}
              className={
                "rounded-lg px-3 py-1.5 text-sm font-semibold transition focus:outline-none focus-visible:ring-4 focus-visible:ring-primary/30 " +
                (on ? "bg-charcoal text-white" : "text-charcoal/70 hover:bg-surface hover:text-charcoal")
              }
            >
              {l.label}
            </button>
          );
        })}
      </div>

      {load.state === "error" && <ErrorNotice message={load.message} onRetry={reload} />}
      {load.state === "loading" && <Skeleton className="h-72" />}
      {load.state === "ready" && <LogList data={load.data} />}
    </div>
  );
}

function LogList({ data }: { data: LogsResult }) {
  const counts = ["ERROR", "WARNING", "INFO"].map((l) => `${(data.counts[l] ?? 0) + (l === "ERROR" ? data.counts.CRITICAL ?? 0 : 0)} ${l.toLowerCase()}`);
  return (
    <section aria-label="Log entries" className={CARD + " overflow-hidden"}>
      <header className="border-b border-line/60 px-5 py-3">
        <h2 className="text-base font-semibold text-charcoal">Entries</h2>
        <p className="mt-0.5 text-xs text-charcoal/55">
          In this period: {counts.join(" · ")}.{" "}
          {data.logs.length < data.total ? `Showing the newest ${data.logs.length} of ${data.total}.` : "Newest first."} Open an entry to see its traceback.
        </p>
      </header>
      {data.logs.length === 0 ? (
        <p className="px-5 py-10 text-center text-sm text-charcoal/60">No log entries match.</p>
      ) : (
        <ul className="divide-y divide-line/50">
          {data.logs.map((l) => (
            <li key={l.id}>
              <details className="group">
                <summary className="flex cursor-pointer list-none flex-wrap items-baseline gap-x-4 gap-y-1 px-5 py-3 hover:bg-surface/60 focus:outline-none focus-visible:ring-4 focus-visible:ring-inset focus-visible:ring-primary/25 [&::-webkit-details-marker]:hidden">
                  <span className="w-40 shrink-0 whitespace-nowrap text-xs text-charcoal/60">{dateTime(l.at)}</span>
                  <span className={"inline-flex w-20 shrink-0 justify-center rounded-full px-2 py-0.5 text-[11px] font-semibold ring-1 " + (TONE[l.level] ?? TONE.INFO)}>
                    {l.level}
                  </span>
                  <span className="w-48 shrink-0 truncate font-mono text-xs text-charcoal/60" title={l.logger}>{l.logger}</span>
                  <span className="min-w-0 flex-1 truncate text-sm text-charcoal" title={l.message}>{l.message}</span>
                  {l.trace && <span className="text-[11px] font-semibold text-red-700">Traceback</span>}
                </summary>
                <div className="space-y-2 border-t border-line/50 bg-surface/40 px-5 py-3">
                  <p className="text-xs text-charcoal/60">
                    {l.logger}
                    {l.where && <> · {l.where}</>}
                  </p>
                  <pre className="max-h-96 overflow-auto whitespace-pre-wrap break-words rounded-xl bg-white p-3 font-mono text-xs leading-relaxed text-charcoal ring-1 ring-line/60">
                    {l.message}
                    {l.trace && `\n\n${l.trace}`}
                  </pre>
                </div>
              </details>
            </li>
          ))}
        </ul>
      )}
    </section>
  );
}
