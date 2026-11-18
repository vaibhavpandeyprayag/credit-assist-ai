import { lazy, Suspense, useState } from "react";
import { getChunk } from "../../api";
import type {
  EligibilityCheck,
  EligibilityDecision,
  EligibilityResult,
  EligibilitySource,
  EligibilityStatus,
  PolicyCitation,
} from "../../types";
import HoverCard from "../ui/HoverCard";

const Markdown = lazy(() => import("../ui/Markdown"));

const DECISION: Record<EligibilityDecision, { label: string; tone: string; glyph: string }> = {
  eligible: { label: "Eligible", tone: "border-emerald-200 bg-emerald-50 text-emerald-900", glyph: "✓" },
  refer: { label: "Refer", tone: "border-amber-200 bg-amber-50 text-amber-900", glyph: "!" },
  not_eligible: { label: "Not eligible", tone: "border-red-200 bg-red-50 text-red-800", glyph: "✗" },
};

const STATUS: Record<EligibilityStatus, { label: string; tone: string; glyph: string }> = {
  pass: { label: "Pass", tone: "bg-emerald-100 text-emerald-900", glyph: "✓" },
  refer: { label: "Refer", tone: "bg-amber-100 text-amber-900", glyph: "!" },
  fail: { label: "Fail", tone: "bg-red-100 text-red-800", glyph: "✗" },
};

const NOT_IN_POLICY = "Not found in policy";

/** The Policy Agent's eligibility result: overall decision, key figures and one row per policy rule. */
export default function EligibilityPanel({ result }: { result: EligibilityResult }) {
  const decision = DECISION[result.decision];
  const count = (s: EligibilityStatus) => result.checks.filter((c) => c.status === s).length;
  const employment =
    result.employment === "salaried" ? "Salaried" : result.employment === "self_employed" ? "Self-employed" : "Not identified";

  return (
    <section aria-labelledby="eligibility-title" className="rounded-2xl border border-line bg-white p-5 shadow-sm">
      <div className="flex flex-col gap-3 sm:flex-row sm:items-start sm:justify-between">
        <div>
          <h3 id="eligibility-title" className="text-lg font-semibold text-charcoal">
            {result.product_name} eligibility
          </h3>
          <p className="mt-1 text-sm text-charcoal/70">
            Checked on {result.checked_on} · Employment: {employment}
          </p>
        </div>
        <p
          role="status"
          className={"inline-flex shrink-0 items-center gap-2 rounded-xl border px-4 py-2 text-base font-semibold " + decision.tone}
        >
          <span aria-hidden>{decision.glyph}</span>
          {decision.label}
        </p>
      </div>

      <p className="mt-3 text-sm text-charcoal/80">{result.summary}</p>
      <ul className="mt-2 flex flex-wrap gap-2 text-xs" aria-label="Checks by status">
        {(["pass", "refer", "fail"] as const).map((s) => (
          <li key={s} className={"rounded-full px-2.5 py-0.5 font-semibold " + STATUS[s].tone}>
            {count(s)} {STATUS[s].label.toLowerCase()}
          </li>
        ))}
      </ul>

      {result.figures.length > 0 && (
        <dl className="mt-4 grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
          {result.figures.map((f) => (
            <div key={f.key} className="rounded-xl border border-line bg-surface/60 p-3">
              <dt className="text-xs font-semibold uppercase tracking-wide text-charcoal/60">{f.label}</dt>
              <dd className="mt-1 text-lg font-semibold tabular-nums text-charcoal">{f.value}</dd>
              <dd className="mt-0.5 text-xs text-charcoal/60">{f.detail}</dd>
            </div>
          ))}
        </dl>
      )}

      <div className="mt-4 overflow-x-auto rounded-xl border border-line">
        <table className="w-full min-w-[44rem] text-left text-sm">
          <caption className="sr-only">Eligibility checklist: each policy rule, the applicant's value and the result</caption>
          <thead className="bg-surface text-xs uppercase tracking-wide text-charcoal/60">
            <tr>
              <th scope="col" className="px-3 py-2 font-semibold">Criterion</th>
              <th scope="col" className="px-3 py-2 font-semibold">Applicant</th>
              <th scope="col" className="px-3 py-2 font-semibold">Policy limit</th>
              <th scope="col" className="px-3 py-2 font-semibold">Status</th>
              <th scope="col" className="px-3 py-2 font-semibold">Policy clause</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-line">
            {result.checks.map((c) => (
              <CheckRow key={c.key} check={c} />
            ))}
          </tbody>
        </table>
      </div>

      <RulesSource rules={result.rules} />
      <p className="mt-3 text-xs text-charcoal/60">
        Decision support only: limits are read from the policy passages, every figure is computed by the rule engine, and
        a credit officer must review the result before any sanction.
      </p>
    </section>
  );
}

function CheckRow({ check: c }: { check: EligibilityCheck }) {
  const s = STATUS[c.status];
  const missingRule = c.requirement === NOT_IN_POLICY;
  return (
    <tr className="align-top">
      <th scope="row" className="px-3 py-2.5 font-medium text-charcoal">
        {c.label}
        <p className="mt-0.5 max-w-sm text-xs font-normal text-charcoal/60">{c.detail}</p>
        <Sources sources={c.sources} />
      </th>
      <td className="px-3 py-2.5 tabular-nums">
        {c.applicant ?? <span className="italic text-charcoal/40">Not found</span>}
      </td>
      <td className="px-3 py-2.5">
        {missingRule ? <span className="font-medium text-amber-800">{NOT_IN_POLICY}</span> : c.requirement}
      </td>
      <td className="px-3 py-2.5">
        <span className={"inline-flex items-center gap-1 whitespace-nowrap rounded-full px-2 py-0.5 text-xs font-semibold " + s.tone}>
          <span aria-hidden>{s.glyph}</span>
          {s.label}
        </span>
      </td>
      <td className="px-3 py-2.5">
        {c.citations.length ? (
          <ul className="flex flex-wrap gap-1.5">
            {c.citations.map((cite) => (
              <li key={`${cite.chunk_id}-${cite.clause}`}>
                <ClauseChip citation={cite} />
              </li>
            ))}
          </ul>
        ) : (
          <span className="text-xs text-charcoal/50">—</span>
        )}
      </td>
    </tr>
  );
}

function Sources({ sources }: { sources: EligibilitySource[] }) {
  if (!sources.length) return null;
  const seen = new Set<string>();
  const items = sources.filter((s) => {
    const k = `${s.document}|${s.field}|${s.file}`;
    return !seen.has(k) && !!seen.add(k);
  });
  return (
    <p className="mt-1 text-[11px] font-normal text-charcoal/50">
      From:{" "}
      {items.map((s, i) => (
        <span key={i} className={s.needs_review ? "font-medium text-amber-800" : undefined}>
          {i > 0 && "; "}
          {s.document} · {s.field}
          {s.page != null && ` (p. ${s.page})`}
          {s.needs_review && " – needs review"}
        </span>
      ))}
    </p>
  );
}

const clauseLabel = (c: PolicyCitation) => c.clause ?? c.section ?? c.chunk_id;

/** A clause chip. Hover, focus or tap shows the policy wording; the full passage loads on request. */
function ClauseChip({ citation: c }: { citation: PolicyCitation }) {
  return (
    <HoverCard
      label={`Policy clause ${clauseLabel(c)}`}
      trigger={(props) => (
        <button
          type="button"
          {...props}
          className="inline-flex max-w-[12rem] items-center rounded-full border border-line bg-white px-2.5 py-0.5 text-xs font-semibold text-deep transition hover:border-primary hover:bg-primary/5 focus:outline-none focus-visible:ring-2 focus-visible:ring-primary/40 aria-expanded:border-primary aria-expanded:bg-primary/5"
        >
          <span className="truncate">{clauseLabel(c)}</span>
        </button>
      )}
    >
      {() => <ClauseCard citation={c} />}
    </HoverCard>
  );
}

function ClauseCard({ citation: c }: { citation: PolicyCitation }) {
  const [passage, setPassage] = useState<string | null>(null);
  const [state, setState] = useState<"idle" | "loading" | "error">("idle");

  async function load() {
    setState("loading");
    try {
      const chunk = await getChunk(c.chunk_id);
      setPassage(chunk.text.replace(/^\[[^\]\n]+\]\s*\n/, ""));
      setState("idle");
    } catch {
      setState("error");
    }
  }

  const where = [c.section, c.page != null ? `p. ${c.page}` : null].filter(Boolean).join(" · ");
  return (
    <>
      <div className="mb-2 border-b border-line pb-2">
        <p className="font-semibold text-charcoal">
          {c.clause ? `${c.clause} · ` : ""}
          {c.source}
        </p>
        {where && <p className="text-xs text-charcoal/60">{where}</p>}
      </div>
      <blockquote className="border-l-2 border-primary/50 pl-2 italic text-charcoal/80">{c.quote}</blockquote>
      {passage !== null ? (
        <div className="mt-2 border-t border-line pt-2">
          <Suspense fallback={<p className="text-xs text-charcoal/60">Loading preview...</p>}>
            <Markdown>{passage}</Markdown>
          </Suspense>
        </div>
      ) : (
        <button
          type="button"
          onClick={load}
          disabled={state === "loading"}
          className="mt-2 text-xs font-semibold text-primary underline hover:text-deep disabled:opacity-60"
        >
          {state === "loading" ? "Loading passage..." : state === "error" ? "Could not load. Retry" : "Show full passage"}
        </button>
      )}
    </>
  );
}

function RulesSource({ rules }: { rules: EligibilityResult["rules"] }) {
  return (
    <details className="mt-4 rounded-xl border border-line bg-surface/60 p-3 text-sm">
      <summary className="cursor-pointer font-semibold text-charcoal">
        How the rules were fetched
        <span className="font-normal text-charcoal/60">
          {" "}
          · {rules.found} rules from {rules.passages.length} policy passages{rules.cached ? " (cached)" : ""}
        </span>
      </summary>
      <div className="mt-2 space-y-2 text-xs text-charcoal/70">
        <div>
          <p className="font-semibold text-charcoal/80">Search queries (hybrid vector + keyword, per policy document)</p>
          <ul className="mt-1 list-disc space-y-0.5 pl-5">
            {rules.queries.map((q) => (
              <li key={q}>{q}</li>
            ))}
          </ul>
        </div>
        <p>
          <span className="font-semibold text-charcoal/80">Passages read: </span>
          {rules.passages.join(", ")}
        </p>
        <p>
          The LLM only copied limits from these passages. A limit is kept only if its quote appears in the passage and
          contains every number used.
        </p>
        {rules.missing.length > 0 && (
          <p className="text-amber-800">
            <span className="font-semibold">Not found in policy: </span>
            {rules.missing.join(", ")}
          </p>
        )}
        {rules.rejected.length > 0 && (
          <p className="text-amber-800">
            <span className="font-semibold">Rejected (not backed by the text): </span>
            {rules.rejected.join("; ")}
          </p>
        )}
      </div>
    </details>
  );
}
