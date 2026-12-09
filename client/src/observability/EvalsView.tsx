import { useCallback, useEffect, useRef, useState, type KeyboardEvent } from "react";
import { useSearchParams } from "react-router-dom";
import { BoltIcon, ChatIcon, CloseIcon, EyeIcon, RefreshIcon, ScaleIcon } from "../components/icons";
import { CARD, ErrorNotice, PageHeader, Skeleton, useLoad } from "../components/ui/common";
import { dateTime } from "../lib/format";
import { getEvalJob, getEvalRun, getEvalRuns, startEval } from "./api";
import type { CompilerRuleResult, EvalJob, EvalRun, EvalScore, RouterEvalCase } from "./types";

const TH = "px-5 py-2.5 text-[11px] font-semibold uppercase tracking-[0.12em] text-charcoal/50";
const TD = "px-5 py-3 text-sm text-charcoal";
const BUTTON =
  "inline-flex items-center gap-2 rounded-xl border border-line bg-white px-4 py-2.5 text-sm font-semibold text-charcoal transition hover:border-primary hover:text-deep focus:outline-none focus-visible:ring-4 focus-visible:ring-primary/25 disabled:cursor-not-allowed disabled:opacity-60";
const POLL_MS = 1500;

// The evals, in tab order. `id` is the eval's name in api/evals (and in the API paths).
const EVALS = [
  {
    id: "router_intents",
    title: "Router",
    Icon: ChatIcon,
    description:
      'Typed messages at each step are checked for where the router sends them, and typed commands ("submit it", "looks right") for the button action they stand for. Makes one model call per case, paced for the provider\'s rate limit (about 4 minutes).',
  },
  {
    id: "compiler_rules",
    title: "Spec compiler",
    Icon: ScaleIcon,
    description:
      "The rules compiled from the indexed policies (IndexedPolicyDocs P01, P02) are checked against the policy rule tables: every rule present, its outcome and waivable flag, and its pass or fail on inputs at each threshold. Grades the cached specs; no model calls.",
  },
] as const;

type Eval = (typeof EVALS)[number];
const titleOf = (id: string) => EVALS.find((e) => e.id === id)?.title ?? id;

// Readable names for the scores saved by evals/compiler_rules.py and evals/router_intents.py.
const SCORE_LABEL: Record<string, string> = {
  rule_recall: "Rules found",
  outcome_accuracy: "Outcome (Fail / Refer) correct",
  waivable_accuracy: "Waivable flag correct",
  probe_accuracy: "Threshold checks correct",
  unexpected_rules: "Rules that should not be there",
  intent_accuracy: "Messages routed correctly",
  typed_accuracy: "Typed commands understood",
  false_submits: "Unrequested submits",
  llm_failures: "Failed model calls", // older runs
  errors: "Total errors",
};

const scoreLabel = (name: string) => SCORE_LABEL[name] ?? name.replace(/_/g, " ");
const scoreValue = (s: Pick<EvalScore, "value" | "at_most">, v = s.value) =>
  s.at_most ? v.toLocaleString("en-IN") : `${(v * 100).toFixed(1).replace(/\.0$/, "")}%`;

/** Admin: one tab per eval, to run it and see its saved runs. The tabs are fixed; each loads its own runs. */
export default function EvalsView() {
  const [params, setParams] = useSearchParams();
  const [viewing, setViewing] = useState<{ evalId: string; runId: string } | null>(null);
  const closeModal = useCallback(() => setViewing(null), []);

  const current = EVALS.find((e) => e.id === params.get("tab")) ?? EVALS[0];
  const selectTab = (id: string) => setParams(id === EVALS[0].id ? {} : { tab: id }, { replace: true });

  /** Arrow keys move between tabs (and select them), Home / End jump to the first / last. */
  function onTabKey(e: KeyboardEvent<HTMLDivElement>) {
    const i = EVALS.findIndex((x) => x.id === current.id);
    const next = { ArrowRight: i + 1, ArrowLeft: i - 1, Home: 0, End: EVALS.length - 1 }[e.key];
    if (next === undefined) return;
    e.preventDefault();
    const t = EVALS[(next + EVALS.length) % EVALS.length];
    selectTab(t.id);
    document.getElementById(`eval-tab-${t.id}`)?.focus();
  }

  return (
    <div className="mx-auto max-w-6xl space-y-6 px-5 py-8 sm:px-8 sm:py-10">
      <PageHeader
        eyebrow="Quality"
        title="Evals"
        subtitle="Checks of the assistant's model-driven steps against the bank policy. Run an eval, then open any saved run."
      />

      <div role="tablist" aria-label="Evals" className="flex gap-1 border-b border-line/70" onKeyDown={onTabKey}>
        {EVALS.map((e) => {
          const on = current.id === e.id;
          return (
            <button
              key={e.id}
              id={`eval-tab-${e.id}`}
              type="button"
              role="tab"
              aria-selected={on}
              aria-controls={`eval-panel-${e.id}`}
              tabIndex={on ? 0 : -1}
              onClick={() => selectTab(e.id)}
              className={
                "relative -mb-px flex items-center gap-2 rounded-t-lg px-4 py-2.5 text-sm font-semibold transition focus:outline-none focus-visible:ring-4 focus-visible:ring-primary/25 " +
                (on ? "text-deep" : "text-charcoal/55 hover:text-charcoal")
              }
            >
              <e.Icon width={17} height={17} />
              {e.title}
              <span aria-hidden className={"absolute inset-x-2 bottom-0 h-0.5 rounded-full " + (on ? "bg-primary" : "bg-transparent")} />
            </button>
          );
        })}
      </div>
      <div role="tabpanel" id={`eval-panel-${current.id}`} aria-labelledby={`eval-tab-${current.id}`} tabIndex={-1} className="space-y-6 focus:outline-none">
        <EvalTab key={current.id} ev={current} onView={(runId) => setViewing({ evalId: current.id, runId })} />
      </div>

      {viewing && <RunModal evalId={viewing.evalId} runId={viewing.runId} onClose={closeModal} />}
    </div>
  );
}

// ---------- one eval ----------
function EvalTab({ ev, onView }: { ev: Eval; onView: (runId: string) => void }) {
  const fetcher = useCallback((signal: AbortSignal) => getEvalRuns(ev.id, signal), [ev.id]);
  const { load, reload } = useLoad(fetcher); // this eval's saved runs and its page run
  const [job, setJob] = useState<EvalJob | null>(null);
  const [startError, setStartError] = useState<string | null>(null);
  const [starting, setStarting] = useState(false);
  const running = job?.status === "running";
  const onChanged = reload;

  const loadedJob = load.state === "ready" ? load.data.job : null;
  useEffect(() => setJob(loadedJob), [loadedJob]); // a reload brings the server's view of the run

  // While it runs: poll its progress; once it ends, reload so the saved run is listed.
  useEffect(() => {
    if (!running) return;
    const ctrl = new AbortController();
    const timer = window.setInterval(() => {
      getEvalJob(ev.id, ctrl.signal)
        .then(({ job: next }) => {
          setJob(next);
          if (next?.status !== "running") onChanged();
        })
        .catch(() => undefined); // a missed poll is retried by the next one
    }, POLL_MS);
    return () => {
      window.clearInterval(timer);
      ctrl.abort();
    };
  }, [running, ev.id, onChanged]);

  async function run() {
    setStarting(true);
    setStartError(null);
    try {
      setJob((await startEval(ev.id)).job);
    } catch (err) {
      setStartError(err instanceof Error ? err.message : "Could not start the eval.");
    } finally {
      setStarting(false);
    }
  }

  return (
    <>
      <section aria-label={`${ev.title} eval`} className={CARD + " flex flex-wrap items-start justify-between gap-4 px-5 py-4"}>
        <div className="min-w-0 max-w-3xl">
          <h2 className="text-base font-semibold text-charcoal">{ev.title}</h2>
          <p className="mt-0.5 text-sm text-charcoal/60">{ev.description}</p>
        </div>
        <div className="flex shrink-0 gap-2">
          <button type="button" onClick={reload} className={BUTTON}>
            <RefreshIcon width={16} height={16} /> Refresh
          </button>
          <button
            type="button"
            onClick={run}
            disabled={running || starting}
            className="inline-flex items-center gap-2 rounded-xl bg-primary px-4 py-2.5 text-sm font-semibold text-white transition hover:bg-deep focus:outline-none focus-visible:ring-4 focus-visible:ring-primary/30 disabled:cursor-not-allowed disabled:opacity-60"
          >
            <BoltIcon width={16} height={16} /> {running ? "Running..." : starting ? "Starting..." : "Run eval"}
          </button>
        </div>
      </section>

      {startError && <p role="alert" className="rounded-2xl border border-red-200 bg-red-50 px-5 py-3 text-sm text-red-700">{startError}</p>}
      {job && <JobProgress job={job} onView={onView} />}
      {load.state === "error" && <ErrorNotice message={load.message} onRetry={reload} />}
      {load.state === "loading" && <Skeleton className="h-56" />}
      {load.state === "ready" && <RunsTable runs={load.data.runs} onView={onView} />}
    </>
  );
}

function ResultPill({ passed }: { passed: boolean }) {
  return (
    <span
      className={
        "inline-flex items-center gap-1.5 whitespace-nowrap rounded-full px-2.5 py-1 text-xs font-semibold ring-1 " +
        (passed ? "bg-emerald-50 text-emerald-800 ring-emerald-200" : "bg-red-50 text-red-700 ring-red-200")
      }
    >
      <span aria-hidden className={"h-1.5 w-1.5 rounded-full " + (passed ? "bg-emerald-500" : "bg-red-500")} />
      {passed ? "Passed" : "Failed"}
    </span>
  );
}

function Mark({ ok, label }: { ok: boolean; label?: string }) {
  return (
    <span className={"inline-flex w-16 shrink-0 justify-center rounded-full px-2 py-0.5 text-[11px] font-semibold ring-1 " + (ok ? "bg-emerald-50 text-emerald-800 ring-emerald-200" : "bg-red-50 text-red-700 ring-red-200")}>
      {label ?? (ok ? "Pass" : "Fail")}
    </span>
  );
}

/** The run started from the page: a bar and one line per case as each finishes. */
function JobProgress({ job, onView }: { job: EvalJob; onView: (runId: string) => void }) {
  const list = useRef<HTMLOListElement>(null);
  useEffect(() => {
    if (list.current) list.current.scrollTop = list.current.scrollHeight; // keep the newest case in view
  }, [job.steps.length]);
  const pct = job.total ? Math.round((job.done / job.total) * 100) : 0;
  const failed = job.steps.filter((s) => !s.ok).length;

  return (
    <section aria-label="Current run" className={CARD + " overflow-hidden"}>
      <header className="flex flex-wrap items-center justify-between gap-3 border-b border-line/60 px-5 py-3">
        <div aria-live="polite">
          <h2 className="text-base font-semibold text-charcoal">
            {job.status === "running" ? "Running" : job.status === "done" ? "Run finished" : "Run stopped"}
          </h2>
          <p className="mt-0.5 text-xs text-charcoal/55">
            Started {dateTime(job.started_at)}
            {job.finished_at && <> · ended {dateTime(job.finished_at)}</>} · {job.done} of {job.total ?? "?"} cases
            {failed > 0 && <span className="font-semibold text-red-700"> · {failed} failed</span>}
          </p>
        </div>
        <div className="flex items-center gap-2">
          {job.status === "done" && job.passed !== null && <ResultPill passed={job.passed} />}
          {job.status === "done" && job.run_id && (
            <button type="button" onClick={() => onView(job.run_id as string)} className={BUTTON + " px-3 py-1.5"}>
              <EyeIcon width={15} height={15} /> View
            </button>
          )}
        </div>
      </header>
      <div className="px-5 pt-3">
        <div
          role="progressbar"
          aria-label="Eval progress"
          aria-valuemin={0}
          aria-valuemax={job.total ?? 0}
          aria-valuenow={job.done}
          className="h-2 overflow-hidden rounded-full bg-surface"
        >
          <div className={"h-full rounded-full transition-all " + (job.status === "error" ? "bg-red-500" : "bg-primary")} style={{ width: `${job.status === "done" ? 100 : pct}%` }} />
        </div>
      </div>
      {job.error && <p role="alert" className="px-5 pt-3 text-sm text-red-700">{job.error}</p>}
      {job.status === "running" && job.steps.length === 0 && <p className="px-5 py-4 text-sm text-charcoal/60">Waiting for the first case...</p>}
      {job.steps.length > 0 && (
        <ol ref={list} className="mt-3 max-h-80 divide-y divide-line/50 overflow-auto border-t border-line/60">
          {job.steps.map((s, i) => (
            <li key={i} className="flex items-baseline gap-3 px-5 py-2">
              <span className="w-8 shrink-0 text-right text-xs tabular-nums text-charcoal/45">{i + 1}</span>
              <Mark ok={s.ok} />
              <span className="min-w-0 flex-1">
                <span className="block truncate text-sm text-charcoal" title={s.label}>{s.label}</span>
                <span className="block text-xs text-charcoal/55">{s.detail}</span>
              </span>
            </li>
          ))}
        </ol>
      )}
      {job.status !== "running" && <div className="h-3" />}
    </section>
  );
}

const startedBy = (r: EvalRun) => (r.source === "cli" ? "Command line" : `Evals page${r.started_by ? ` · ${r.started_by}` : ""}`);
const duration = (msValue: number) => (msValue < 60_000 ? `${Math.max(1, Math.round(msValue / 1000))} s` : `${Math.round(msValue / 60_000)} min`);

function RunsTable({ runs, onView }: { runs: EvalRun[]; onView: (runId: string) => void }) {
  return (
    <section aria-label="Saved runs" className={CARD + " overflow-hidden"}>
      <header className="border-b border-line/60 px-5 py-3">
        <h2 className="text-base font-semibold text-charcoal">Saved runs</h2>
        <p className="mt-0.5 text-xs text-charcoal/55">Every saved run of this eval, newest first.</p>
      </header>
      {runs.length === 0 ? (
        <p className="px-5 py-10 text-center text-sm text-charcoal/60">No runs yet. Use Run eval to run it.</p>
      ) : (
        <div className="overflow-x-auto">
          <table className="w-full min-w-[760px]">
            <caption className="sr-only">Saved runs, newest first</caption>
            <thead className="border-b border-line/60 bg-surface/60">
              <tr>
                <th scope="col" className={TH + " text-left"}>When</th>
                <th scope="col" className={TH + " text-left"}>Run from</th>
                <th scope="col" className={TH + " text-left"}>Result</th>
                <th scope="col" className={TH + " text-left"}>Scores</th>
                <th scope="col" className={TH + " text-right"}>
                  <span className="sr-only">Details</span>
                </th>
              </tr>
            </thead>
            <tbody className="divide-y divide-line/50">
              {runs.map((r) => (
                <tr key={r.run_id} className="align-top">
                  <th scope="row" className={TD + " whitespace-nowrap text-left font-medium"}>
                    {dateTime(r.finished_at)}
                    <span className="block text-[11px] font-normal text-charcoal/50">took {duration(r.duration_ms)}</span>
                  </th>
                  <td className={TD + " whitespace-nowrap text-xs text-charcoal/70"}>{startedBy(r)}</td>
                  <td className={TD}><ResultPill passed={r.passed} /></td>
                  <td className={TD + " text-xs text-charcoal/70"}>
                    {r.scores.map((s, i) => (
                      <span key={s.name} className={s.ok === false ? "font-semibold text-red-700" : undefined}>
                        {i > 0 && " · "}
                        {scoreLabel(s.name)} {scoreValue(s)}
                      </span>
                    ))}
                  </td>
                  <td className={TD + " text-right"}>
                    <button type="button" onClick={() => onView(r.run_id)} aria-label={`View the run of ${dateTime(r.finished_at)}`} className={BUTTON + " px-3 py-1.5"}>
                      <EyeIcon width={15} height={15} /> View
                    </button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </section>
  );
}

// ---------- one saved run ----------
function ScoreTable({ scores }: { scores: EvalScore[] }) {
  return (
    <table className="w-full min-w-[520px]">
      <caption className="sr-only">Scores and thresholds</caption>
      <thead className="border-b border-line/60">
        <tr>
          <th scope="col" className={TH + " text-left"}>Score</th>
          <th scope="col" className={TH + " text-right"}>Result</th>
          <th scope="col" className={TH + " text-right"}>Threshold</th>
          <th scope="col" className={TH + " text-left"}>Status</th>
        </tr>
      </thead>
      <tbody className="divide-y divide-line/50">
        {scores.map((s) => (
          <tr key={s.name}>
            <th scope="row" className={TD + " text-left font-medium"}>{scoreLabel(s.name)}</th>
            <td className={TD + " text-right font-semibold tabular-nums"}>{scoreValue(s)}</td>
            <td className={TD + " text-right tabular-nums text-charcoal/70"}>
              {s.threshold === null ? "-" : `${s.at_most ? "at most" : "at least"} ${scoreValue(s, s.threshold)}`}
            </td>
            <td className={TD}>
              {s.ok === null ? (
                <span className="text-charcoal/45">-</span>
              ) : (
                <span className={"text-xs font-semibold " + (s.ok ? "text-emerald-700" : "text-red-700")}>{s.ok ? "Met" : "Not met"}</span>
              )}
            </td>
          </tr>
        ))}
      </tbody>
    </table>
  );
}

function RouterCases({ title, rows }: { title: string; rows: RouterEvalCase[] }) {
  return (
    <section>
      <h3 className="px-5 pb-2 pt-4 text-sm font-semibold text-charcoal">
        {title} <span className="font-normal text-charcoal/55">({rows.filter((r) => r.ok).length} of {rows.length} correct)</span>
      </h3>
      <div className="overflow-x-auto">
        <table className="w-full min-w-[720px]">
          <caption className="sr-only">{title}</caption>
          <thead className="border-y border-line/60 bg-surface/60">
            <tr>
              <th scope="col" className={TH + " text-left"}>Result</th>
              <th scope="col" className={TH + " text-left"}>Step</th>
              <th scope="col" className={TH + " text-left"}>Message</th>
              <th scope="col" className={TH + " text-left"}>Expected</th>
              <th scope="col" className={TH + " text-left"}>Got</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-line/50">
            {rows.map((r, i) => (
              <tr key={i} className={"align-top " + (r.ok ? "" : "bg-red-50/40")}>
                <td className={TD}><Mark ok={r.ok} /></td>
                <td className={TD + " whitespace-nowrap text-xs text-charcoal/70"}>{r.step ?? "none"}</td>
                <th scope="row" className={TD + " text-left font-normal"}>{r.message}</th>
                <td className={TD + " font-mono text-xs"}>{r.expected}{r.key && <span className="block text-charcoal/55">{r.key}</span>}</td>
                <td className={TD + " font-mono text-xs"}>{r.got}{r.got_key && <span className="block text-charcoal/55">{r.got_key}</span>}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </section>
  );
}

const RULE_STATUS: Record<CompilerRuleResult["status"], { ok: boolean; label: string }> = {
  ok: { ok: true, label: "Pass" },
  wrong: { ok: false, label: "Fail" },
  missing: { ok: false, label: "Missing" },
  unexpected: { ok: false, label: "Extra" },
};

const yesNo = (v: boolean | null) => (v === null ? "-" : v ? "Yes" : "No");
const passFail = (v: boolean | string) => (v === true ? "Pass" : v === false ? "Fail" : String(v));

/** A compiled value next to the policy's: red, with the expected value, when they differ. */
function Compared({ got, expected }: { got: string; expected: string | null }) {
  if (expected === null || got === expected) return <>{got}</>;
  return (
    <span className="font-semibold text-red-700">
      {got}
      <span className="block text-[11px] font-normal text-charcoal/60">policy: {expected}</span>
    </span>
  );
}

/** Every rule of a compiler case: the compiled rule, the policy's outcome and waivable flag, and each threshold check. */
function CompilerRules({ rows }: { rows: CompilerRuleResult[] }) {
  return (
    <div className="mt-3 overflow-x-auto">
      <table className="w-full min-w-[860px]">
        <caption className="sr-only">Rules and their results</caption>
        <thead className="border-y border-line/60 bg-surface/60">
          <tr>
            <th scope="col" className={TH + " text-left"}>Result</th>
            <th scope="col" className={TH + " text-left"}>Rule</th>
            <th scope="col" className={TH + " text-left"}>Compiled condition</th>
            <th scope="col" className={TH + " text-left"}>If not met</th>
            <th scope="col" className={TH + " text-left"}>Waivable</th>
            <th scope="col" className={TH + " text-left"}>Threshold checks</th>
          </tr>
        </thead>
        <tbody className="divide-y divide-line/50">
          {rows.map((r) => {
            const st = RULE_STATUS[r.status];
            const passed = r.probes.filter((p) => p.ok).length;
            return (
              <tr key={r.rule_id} className={"align-top " + (st.ok ? "" : "bg-red-50/40")}>
                <td className={TD}><Mark ok={st.ok} label={st.label} /></td>
                <th scope="row" className={TD + " text-left font-medium"}>
                  <span className="font-mono text-xs">{r.rule_id}</span>
                  {r.text && <span className="block text-xs font-normal text-charcoal/60">{r.text}</span>}
                </th>
                <td className={TD + " max-w-xs break-words font-mono text-xs"}>
                  {r.condition ?? <span className="font-sans text-red-700">Not compiled</span>}
                </td>
                <td className={TD + " text-xs"}>
                  {r.outcome === null ? <span className="text-charcoal/45">policy: {r.expected_outcome}</span> : <Compared got={r.outcome} expected={r.expected_outcome} />}
                </td>
                <td className={TD + " text-xs"}>
                  {r.waivable === null ? (
                    <span className="text-charcoal/45">policy: {yesNo(r.expected_waivable)}</span>
                  ) : (
                    <Compared got={yesNo(r.waivable)} expected={r.expected_waivable === null ? null : yesNo(r.expected_waivable)} />
                  )}
                </td>
                <td className={TD + " text-xs"}>
                  {r.probes.length === 0 ? (
                    <span className="text-charcoal/45">-</span>
                  ) : (
                    <details>
                      <summary className={"cursor-pointer font-semibold focus:outline-none focus-visible:ring-4 focus-visible:ring-primary/25 " + (passed === r.probes.length ? "text-emerald-700" : "text-red-700")}>
                        {passed} of {r.probes.length} correct
                      </summary>
                      <ul className="mt-1.5 space-y-1">
                        {r.probes.map((p, i) => (
                          <li key={i} className={p.ok ? "text-charcoal/70" : "font-semibold text-red-700"}>
                            <span className="font-mono">
                              {Object.entries(p.inputs).map(([k, v]) => `${k} = ${v}`).join(", ")}
                            </span>{" "}
                            → {passFail(p.got)}
                            {!p.ok && <> (expected {passFail(p.expected)})</>}
                          </li>
                        ))}
                      </ul>
                    </details>
                  )}
                </td>
              </tr>
            );
          })}
        </tbody>
      </table>
    </div>
  );
}

/** One saved run in a modal: its scores, then every case. Escape or the backdrop closes it. */
function RunModal({ evalId, runId, onClose }: { evalId: string; runId: string; onClose: () => void }) {
  const fetcher = useCallback((signal: AbortSignal) => getEvalRun(evalId, runId, signal), [evalId, runId]);
  const { load, reload } = useLoad(fetcher);
  const closeRef = useRef<HTMLButtonElement>(null);

  useEffect(() => {
    const opener = document.activeElement as HTMLElement | null;
    closeRef.current?.focus();
    const onKey = (e: globalThis.KeyboardEvent) => e.key === "Escape" && onClose();
    document.addEventListener("keydown", onKey);
    const overflow = document.body.style.overflow;
    document.body.style.overflow = "hidden";
    return () => {
      document.removeEventListener("keydown", onKey);
      document.body.style.overflow = overflow;
      opener?.focus();
    };
  }, [onClose]);

  const run = load.state === "ready" ? load.data : null;
  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center p-2 sm:p-6" role="dialog" aria-modal="true" aria-labelledby="eval-run-title">
      <button type="button" aria-label="Close" tabIndex={-1} className="absolute inset-0 bg-charcoal/50 backdrop-blur-sm" onClick={onClose} />
      <div className={CARD + " relative flex max-h-[92vh] w-full max-w-5xl flex-col overflow-hidden"}>
        <header className="flex items-start justify-between gap-3 border-b border-line/60 px-5 py-3">
          <div className="min-w-0">
            <h2 id="eval-run-title" className="text-base font-semibold text-charcoal">
              {titleOf(evalId)} run
            </h2>
            {run && (
              <p className="mt-0.5 text-xs text-charcoal/55">
                {dateTime(run.finished_at)} · took {duration(run.duration_ms)} · {startedBy(run)}
                {run.eval_id === "compiler_rules" && (run.fresh ? " · specs compiled again" : " · cached specs graded")} · {run.run_id}
              </p>
            )}
          </div>
          <div className="flex shrink-0 items-center gap-2">
            {run && <ResultPill passed={run.passed} />}
            <button
              ref={closeRef}
              type="button"
              onClick={onClose}
              aria-label="Close run details"
              className="rounded-lg p-2 text-charcoal/60 transition hover:bg-surface hover:text-deep focus:outline-none focus-visible:ring-4 focus-visible:ring-primary/25"
            >
              <CloseIcon width={18} height={18} aria-hidden />
            </button>
          </div>
        </header>
        <div className="min-h-0 flex-1 overflow-auto pb-5">
          {load.state === "loading" && <Skeleton className="m-5 h-64" />}
          {load.state === "error" && (
            <div className="p-5">
              <ErrorNotice message={load.message} onRetry={reload} />
            </div>
          )}
          {run && (
            <>
              <div className="overflow-x-auto">
                <ScoreTable scores={run.scores} />
              </div>
              {run.cases.map((c, i) => (
                <div key={c.case ?? i} className={i === 0 ? "mt-6 border-t-4 border-surface" : "mt-4 border-t border-line/60"}>
                  {c.case && (
                    <section className="px-5 pt-4">
                      <h3 className="text-sm font-semibold text-charcoal">{c.case}</h3>
                      {c.error ? (
                        <p className="mt-1 text-sm text-red-700">{c.error}</p>
                      ) : (
                        <p className="mt-1 text-xs text-charcoal/60">
                          {c.present} of {c.expected} rules found · outcome correct {c.outcome_ok} · waivable correct {c.waivable_ok} ·{" "}
                          {c.probes_ok} of {c.probes} threshold checks correct · {c.unexpected?.length ?? 0} unexpected rules
                        </p>
                      )}
                    </section>
                  )}
                  {c.intents && <RouterCases title="Messages routed" rows={c.intents} />}
                  {c.typed && <RouterCases title="Typed commands" rows={c.typed} />}
                  {c.rules && c.rules.length > 0 && <CompilerRules rows={c.rules} />}
                  {!c.intents && !c.rules?.length && (
                    <div className="px-5 pt-3">
                      {!c.error && !c.rules && (
                        <p className="mb-2 text-xs text-charcoal/50">This run was saved before rule-by-rule results were kept; run the eval again to see them.</p>
                      )}
                      {c.failures.length === 0 ? (
                        <p className="text-sm text-charcoal/60">No failed checks.</p>
                      ) : (
                        <ul className="space-y-1.5">
                          {c.failures.map((f, j) => (
                            <li key={j} className="rounded-lg bg-red-50/60 px-3 py-2 font-mono text-xs leading-relaxed text-charcoal">{f}</li>
                          ))}
                        </ul>
                      )}
                    </div>
                  )}
                </div>
              ))}
            </>
          )}
        </div>
      </div>
    </div>
  );
}
