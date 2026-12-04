import { useCallback, type ReactNode } from "react";
import { Link, useParams, useSearchParams } from "react-router-dom";
import { CARD, ErrorNotice, PageHeader, Skeleton, useLoad } from "../components/ui/common";
import { dateTime } from "../lib/format";
import { OutcomePill } from "./CallsTable";
import { getCall } from "./api";
import { typeOf } from "./callTypes";
import { agentLabel, backTarget, callsPath, ms, usd } from "./ObservabilityDashboard";
import type { CallDetail } from "./types";

const KIND: Record<CallDetail["kind"], string> = { chat: "Structured output", stream: "Streamed text", embedding: "Embedding" };
const num = (n: number | null | undefined) => (n === null || n === undefined ? "-" : n.toLocaleString("en-IN"));

/** An embedding call whose provider reported no token usage shows "No data" (nothing is estimated). */
const tokenCount = (c: CallDetail, n: number | null) =>
  n === null && c.kind === "embedding" ? <span className="text-charcoal/50">No data</span> : num(n);

/** Everything saved for one model call: overview, tokens and cost, error, prompt and response. */
export default function CallDetailView() {
  const { id = "" } = useParams();
  const [params] = useSearchParams();
  const fetcher = useCallback((signal: AbortSignal) => getCall(id, signal), [id]);
  const { load, reload } = useLoad(fetcher);
  // Back to the page that opened this call (agent call list, session, ...); without one, the call's agent list.
  const fallback = load.state === "ready" ? callsPath(load.data.agent, 7) : "/admin";
  const back = backTarget(params.get("from"), fallback);

  return (
    <div className="mx-auto max-w-5xl space-y-6 px-5 py-8 sm:px-8 sm:py-10">
      <Link
        to={back}
        className="inline-flex items-center gap-1.5 rounded text-sm font-semibold text-deep hover:underline focus:outline-none focus-visible:ring-4 focus-visible:ring-primary/25"
      >
        <span aria-hidden>←</span> Back
      </Link>

      {load.state === "error" && <ErrorNotice message={load.message} onRetry={reload} />}
      {load.state === "loading" && <Skeleton className="h-96" />}
      {load.state === "ready" && <Detail c={load.data} />}
    </div>
  );
}

function Detail({ c }: { c: CallDetail }) {
  const prompt = c.prompt ?? [];
  return (
    <>
      <PageHeader
        eyebrow={`${agentLabel(c.agent)} · Model call`}
        title={dateTime(c.at)}
        subtitle={<OutcomePill status={c.status} name={c.response_name} code={c.status_code} />}
      />

      <section
        aria-label="Overview"
        className={CARD + " grid gap-x-8 gap-y-4 border-l-4 p-5 sm:grid-cols-2 lg:grid-cols-3 " + typeOf(c.kind).border}
      >
        <Field label="Agent" value={agentLabel(c.agent)} />
        <Field label="Model" value={<span className="font-mono text-[13px]">{c.model}</span>} />
        <Field
          label="Type"
          value={
            <span className="inline-flex items-center gap-2">
              <span aria-hidden className={"h-4 w-1 rounded-full " + typeOf(c.kind).swatch} />
              <span className={"font-semibold " + typeOf(c.kind).text}>{typeOf(c.kind).label}</span>
              <span className="text-charcoal/55">· {KIND[c.kind] ?? c.kind}</span>
            </span>
          }
        />
        <Field label="Output schema" value={c.name ? <span className="font-mono text-[13px]">{c.name}</span> : "-"} />
        {c.first_chunk_ms != null ? (
          <Field
            label="Latency (time to first chunk)"
            value={
              <>
                {ms(c.first_chunk_ms)}
                <span className="block text-xs text-charcoal/55">{ms(c.total_latency_ms ?? null)} until the last chunk</span>
              </>
            }
          />
        ) : (
          <Field
            label="Latency"
            value={c.kind === "embedding" ? <span className="text-charcoal/50">No data</span> : ms(c.latency_ms)}
          />
        )}
        <Field
          label="Application"
          value={
            c.application_numbers.length
              ? c.application_numbers.join(", ")
              : c.session_id
                ? <span className="text-charcoal/60">Not submitted</span>
                : <span className="text-charcoal/60">Not tied to an application</span>
          }
        />
        <Field label="Conversation" value={c.session_id ? <span className="break-all font-mono text-[13px]">{c.session_id}</span> : "-"} />
      </section>

      <section aria-label="Tokens and cost" className={CARD + " grid grid-cols-2 gap-x-8 gap-y-4 p-5 sm:grid-cols-3 lg:grid-cols-5"}>
        <Field label="Input tokens" value={tokenCount(c, c.input_tokens)} />
        <Field label="Cached" value={num(c.cached_tokens)} />
        <Field label="Output tokens" value={tokenCount(c, c.output_tokens)} />
        <Field label="Reasoning (in output)" value={num(c.reasoning_tokens)} />
        <Field label="Cost" value={usd(c.cost_usd)} />
      </section>

      {c.error && (
        <Block title="Error" tone="error">
          {c.error}
        </Block>
      )}

      <section aria-label="Prompt" className={CARD + " overflow-hidden"}>
        <header className="border-b border-line/60 px-5 py-3">
          <h2 className="text-base font-semibold text-charcoal">Prompt</h2>
          <p className="mt-0.5 text-xs text-charcoal/55">Images are shown as [image]; very long messages are cut.</p>
        </header>
        {prompt.length === 0 ? (
          <p className="px-5 py-4 text-sm text-charcoal/60">
            {c.prompt === null ? "Not recorded for this call (recorded before prompts were saved)." : "Cleared: the conversation was deleted."}
          </p>
        ) : (
          <ol className="divide-y divide-line/50">
            {prompt.map((m, i) => (
              <li key={i} className="px-5 py-4">
                <p className="text-[11px] font-semibold uppercase tracking-[0.12em] text-primary">
                  {i + 1}. {m.role}
                  <span className="ml-2 font-normal normal-case tracking-normal text-charcoal/45">{num(m.content.length)} characters</span>
                </p>
                <pre className="mt-2 max-h-96 overflow-auto whitespace-pre-wrap break-words rounded-xl bg-surface/70 p-3 font-mono text-xs leading-relaxed text-charcoal">
                  {m.content || "(empty)"}
                </pre>
              </li>
            ))}
          </ol>
        )}
      </section>

      <Block title="Response">
        {c.response ?? (c.status === "ok" ? "Not recorded for this call." : "No response (the call did not complete).")}
      </Block>

      <Block
        title="Entire API response"
        subtitle={
          c.kind === "stream"
            ? "The streamed chunks merged into one response, as JSON (stream_chunks: how many chunks it came in)."
            : c.status === "error"
              ? "The API's error response, as JSON."
              : "The whole response body, as JSON."
        }
      >
        {c.raw_response ??
          (c.raw_response === undefined
            ? "Not recorded for this call (recorded before full responses were saved)."
            : c.prompt?.length === 0
              ? "Cleared: the conversation was deleted."
              : "No response (the call did not complete).")}
      </Block>
    </>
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

function Block({ title, subtitle, tone, children }: { title: string; subtitle?: string; tone?: "error"; children: ReactNode }) {
  return (
    <section aria-label={title} className={CARD + " overflow-hidden"}>
      <header className="border-b border-line/60 px-5 py-3">
        <h2 className="text-base font-semibold text-charcoal">{title}</h2>
        {subtitle && <p className="mt-0.5 text-xs text-charcoal/55">{subtitle}</p>}
      </header>
      <pre
        className={
          "max-h-[32rem] overflow-auto whitespace-pre-wrap break-words p-5 font-mono text-xs leading-relaxed " +
          (tone === "error" ? "bg-red-50/60 text-red-800" : "text-charcoal")
        }
      >
        {children}
      </pre>
    </section>
  );
}
