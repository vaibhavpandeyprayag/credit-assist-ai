import { useCallback, type ReactNode } from "react";
import { Link, useLocation, useParams, useSearchParams } from "react-router-dom";
import { CARD, ErrorNotice, PageHeader, Skeleton, useLoad } from "../components/ui/common";
import { dateTime } from "../lib/format";
import { getTrafficRequest } from "./api";
import CallsTable from "./CallsTable";
import { CallTypeLegend } from "./callTypes";
import { backTarget, callPath, ms } from "./ObservabilityDashboard";
import { StatusPill } from "./TrafficView";
import type { TrafficRequestDetail } from "./types";
import { bytes } from "./UploadsView";

const KIND: Record<TrafficRequestDetail["kind"], string> = {
  ok: "Succeeded",
  client_error: "Rejected (client error)",
  server_error: "Failed (server error)",
  no_response: "No response (the client left first)",
};
const LEVEL_TONE: Record<string, string> = {
  CRITICAL: "bg-red-100 text-red-800 ring-red-300",
  ERROR: "bg-red-50 text-red-700 ring-red-200",
  WARNING: "bg-amber-50 text-amber-800 ring-amber-200",
  INFO: "bg-primary/10 text-deep ring-primary/25",
};

/** Admin: one API request: its details, the model calls it made and the log entries written for it. */
export default function TrafficRequestDetailView() {
  const { id = "" } = useParams();
  const [params] = useSearchParams();
  const fetcher = useCallback((signal: AbortSignal) => getTrafficRequest(id, signal), [id]);
  const { load, reload } = useLoad(fetcher);
  const back = backTarget(params.get("from"), "/admin/traffic/requests");

  return (
    <div className="mx-auto max-w-6xl space-y-6 px-5 py-8 sm:px-8 sm:py-10">
      <Link
        to={back}
        className="inline-flex items-center gap-1.5 rounded text-sm font-semibold text-deep hover:underline focus:outline-none focus-visible:ring-4 focus-visible:ring-primary/25"
      >
        <span aria-hidden>←</span> Back
      </Link>
      {load.state === "error" && <ErrorNotice message={load.message} onRetry={reload} />}
      {load.state === "loading" && <Skeleton className="h-96" />}
      {load.state === "ready" && <Detail r={load.data} />}
    </div>
  );
}

function Detail({ r }: { r: TrafficRequestDetail }) {
  const location = useLocation();
  const here = location.pathname + location.search; // where a model call's Back link returns
  const recordedEarlier = r.request_id === undefined; // recorded before the extra details were saved

  return (
    <>
      <PageHeader
        eyebrow="API call"
        title={`${r.method} ${r.route}`}
        subtitle={
          <span className="inline-flex flex-wrap items-center gap-2">
            <StatusPill status={r.status} />
            <span>{KIND[r.kind]}</span>
          </span>
        }
      />

      <section aria-label="Request details" className={CARD + " grid gap-x-8 gap-y-4 p-5 sm:grid-cols-2 lg:grid-cols-4"}>
        <Field label="Time" value={dateTime(r.at)} />
        <Field label="Time taken" value={ms(r.duration_ms)} />
        <Field label="User (Role)" value={r.user ? `${r.user}${r.role ? ` (${r.role.toUpperCase()})` : ""}` : recordedEarlier ? "-" : "Not signed in"} />
        <Field label="Route matched" value={r.matched ? "Yes" : "No (unknown address)"} />
        <Field label="Path" value={<span className="break-all font-mono text-[13px]">{r.path ?? "-"}</span>} />
        <Field label="Query" value={<span className="break-all font-mono text-[13px]">{r.query ?? "-"}</span>} />
        <Field label="Request size" value={r.request_bytes != null ? bytes(r.request_bytes) : "-"} />
        <Field label="Response size" value={r.response_bytes != null ? bytes(r.response_bytes) : "-"} />
        <Field label="User agent" value={<span className="break-words text-xs text-charcoal/70">{r.user_agent ?? "-"}</span>} />
        <Field label="Request id" value={<span className="break-all font-mono text-[11px] text-charcoal/70">{r.request_id ?? "-"}</span>} />
      </section>

      {recordedEarlier && (
        <p role="note" className="rounded-xl border border-line bg-white px-4 py-2.5 text-sm text-charcoal/70">
          This request was recorded before full details were saved, so its user, sizes, model calls and log entries are not available.
        </p>
      )}

      <Exchange
        title="API request"
        note="What the browser sent. Passwords, tokens and the sign-in header are masked; uploaded files are not shown."
        part={r.request}
      />
      <Exchange
        title="API response"
        note={
          r.route === "/api/chat"
            ? "What the API sent back: for a chat turn, the streamed events in order. Tokens are masked."
            : "What the API sent back. Tokens are masked; files such as PDF reports are not shown."
        }
        part={r.response}
      />

      <section aria-label="Model calls" className={CARD + " overflow-hidden"}>
        <header className="border-b border-line/60 px-5 py-3">
          <h2 className="text-base font-semibold text-charcoal">Model calls</h2>
          <p className="mt-0.5 text-xs text-charcoal/55">The model calls made while handling this request, oldest first.</p>
        </header>
        {r.calls.length === 0 ? (
          <p className="px-5 py-4 text-sm text-charcoal/60">This request made no model calls.</p>
        ) : (
          <>
            <CallTypeLegend className="px-5 py-3" />
            <CallsTable calls={r.calls} showAgent linkTo={(c) => callPath(c.id, here)} caption="Model calls made for this request" />
          </>
        )}
      </section>

      <section aria-label="Log entries" className={CARD + " overflow-hidden"}>
        <header className="border-b border-line/60 px-5 py-3">
          <h2 className="text-base font-semibold text-charcoal">Log entries</h2>
          <p className="mt-0.5 text-xs text-charcoal/55">Messages the app wrote while handling this request. Open one to see its traceback.</p>
        </header>
        {r.logs.length === 0 ? (
          <p className="px-5 py-4 text-sm text-charcoal/60">No log entries for this request.</p>
        ) : (
          <ul className="divide-y divide-line/50">
            {r.logs.map((l) => (
              <li key={l.id}>
                <details>
                  <summary className="flex cursor-pointer list-none flex-wrap items-baseline gap-x-4 gap-y-1 px-5 py-3 hover:bg-surface/60 focus:outline-none focus-visible:ring-4 focus-visible:ring-inset focus-visible:ring-primary/25 [&::-webkit-details-marker]:hidden">
                    <span className="w-40 shrink-0 whitespace-nowrap text-xs text-charcoal/60">{dateTime(l.at)}</span>
                    <span className={"inline-flex w-20 shrink-0 justify-center rounded-full px-2 py-0.5 text-[11px] font-semibold ring-1 " + (LEVEL_TONE[l.level] ?? LEVEL_TONE.INFO)}>
                      {l.level}
                    </span>
                    <span className="min-w-0 flex-1 truncate text-sm text-charcoal" title={l.message}>{l.message}</span>
                    {l.trace && <span className="text-[11px] font-semibold text-red-700">Traceback</span>}
                  </summary>
                  <pre className="mx-5 mb-3 max-h-96 overflow-auto whitespace-pre-wrap break-words rounded-xl bg-surface/60 p-3 font-mono text-xs leading-relaxed text-charcoal">
                    {l.logger}
                    {l.where && ` · ${l.where}`}
                    {"\n\n"}
                    {l.message}
                    {l.trace && `\n\n${l.trace}`}
                  </pre>
                </details>
              </li>
            ))}
          </ul>
        )}
      </section>
    </>
  );
}

/** One side of the exchange: its headers (folded) and its body. */
function Exchange({ title, note, part }: { title: string; note: string; part: TrafficRequestDetail["request"] }) {
  const headers = Object.entries(part?.headers ?? {});
  return (
    <section aria-label={title} className={CARD + " overflow-hidden"}>
      <header className="border-b border-line/60 px-5 py-3">
        <h2 className="text-base font-semibold text-charcoal">{title}</h2>
        <p className="mt-0.5 text-xs text-charcoal/55">{note}</p>
      </header>
      {!part ? (
        <p className="px-5 py-4 text-sm text-charcoal/60">Not recorded for this request (recorded before contents were saved).</p>
      ) : (
        <div className="space-y-3 px-5 py-4">
          {headers.length > 0 && (
            <details>
              <summary className="cursor-pointer text-xs font-semibold uppercase tracking-[0.12em] text-charcoal/55 hover:text-deep">
                Headers ({headers.length})
              </summary>
              <dl className="mt-2 grid grid-cols-[minmax(0,12rem)_1fr] gap-x-4 gap-y-1 rounded-xl bg-surface/60 p-3 font-mono text-xs">
                {headers.map(([k, v]) => (
                  <div key={k} className="contents">
                    <dt className="truncate text-charcoal/60" title={k}>{k}</dt>
                    <dd className="break-all text-charcoal">{v}</dd>
                  </div>
                ))}
              </dl>
            </details>
          )}
          <div>
            <p className="text-xs font-semibold uppercase tracking-[0.12em] text-charcoal/55">Body</p>
            <pre className="mt-2 max-h-[28rem] overflow-auto whitespace-pre-wrap break-words rounded-xl bg-surface/60 p-3 font-mono text-xs leading-relaxed text-charcoal">
              {part.body ?? "(empty)"}
            </pre>
          </div>
        </div>
      )}
    </section>
  );
}

function Field({ label, value }: { label: string; value: ReactNode }) {
  return (
    <div className="min-w-0">
      <p className="text-[11px] font-semibold uppercase tracking-[0.12em] text-charcoal/50">{label}</p>
      <div className="mt-1 text-sm text-charcoal">{value}</div>
    </div>
  );
}
