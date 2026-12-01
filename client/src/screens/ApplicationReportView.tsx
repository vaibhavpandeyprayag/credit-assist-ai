import { useCallback, type KeyboardEvent, type ReactNode } from "react";
import { Link, useParams, useSearchParams } from "react-router-dom";
import { getApplication } from "../api";
import { useAuth } from "../auth/AuthContext";
import { ArrowRightIcon, BoltIcon, ChartIcon, ClipboardIcon, ClockIcon } from "../components/icons";
import { CARD, ErrorNotice, OutcomePill, ReportButton, Skeleton, StatusPill, isDecided, useLoad } from "../components/ui/common";
import { dateTime, pct } from "../lib/format";
import Markdown from "../components/chat/Markdown";
import {
  STATUS_AWAITING,
  STATUS_REVERTED,
  type ApplicationDecision,
  type ApplicationReport,
  type FaceMatch,
  type FaceMatchSide,
  type RevertView,
  type StatementView,
} from "../types";
import RevertChat from "./rm/RevertChat";
import AnalyticsChat from "./uw/AnalyticsChat";
import DecisionControls from "./uw/DecisionControls";

const RULE_TONE: Record<string, string> = {
  Pass: "bg-emerald-50 text-emerald-800 ring-emerald-200",
  Fail: "bg-red-50 text-red-700 ring-red-200",
  Refer: "bg-amber-50 text-amber-800 ring-amber-200",
  Unknown: "bg-surface text-charcoal/70 ring-line",
};

type TabId = "report" | "analytics" | "action";
type Tab = { id: TabId; label: string; Icon: typeof ClipboardIcon };
// Underwriter: the report and the analytics chat. Relationship Manager: the application, and the action
// asked of them (the underwriter's decision and, on a revert, the follow-up chat that resubmits it).
const TABS: Record<"uw" | "rm", Tab[]> = {
  uw: [
    { id: "report", label: "Application Report", Icon: ClipboardIcon },
    { id: "analytics", label: "Analytics", Icon: ChartIcon },
  ],
  rm: [
    { id: "report", label: "Application", Icon: ClipboardIcon },
    { id: "action", label: "Action", Icon: BoltIcon },
  ],
};

const SECTIONS = [
  { id: "applicant", title: "Applicant details" },
  { id: "details", title: "Collected details" },
  { id: "documents", title: "Documents and assigned files" },
  { id: "fields", title: "Extracted fields" },
  { id: "transactions", title: "Bank statement transactions" },
  { id: "eligibility", title: "Eligibility" },
  { id: "reverts", title: "Reverts and responses" },
  { id: "history", title: "Application history" },
];

/** One submitted application, laid out like its PDF report. */
export default function ApplicationReportView() {
  const { number = "" } = useParams();
  const { user } = useAuth();
  const fetcher = useCallback((signal: AbortSignal) => getApplication(number, signal), [number]);
  const { load, reload } = useLoad(fetcher);
  const back = user?.role === "uw" ? { to: "/uw", label: "Application queue" } : { to: "/rm/applications", label: "My applications" };
  // The open tab is in the URL (?tab=analytics, ?tab=action), so a refresh or a shared link keeps it.
  const tabs = TABS[user?.role === "uw" ? "uw" : "rm"];
  const [params, setParams] = useSearchParams();
  const tab: TabId = tabs.find((t) => t.id === params.get("tab"))?.id ?? "report";
  const selectTab = (id: TabId) => setParams(id === "report" ? {} : { tab: id }, { replace: true });

  /** Arrow keys move between tabs (and select them), Home / End jump to the first / last. */
  function onTabKey(e: KeyboardEvent<HTMLDivElement>) {
    const i = tabs.findIndex((t) => t.id === tab);
    const next = { ArrowRight: i + 1, ArrowLeft: i - 1, Home: 0, End: tabs.length - 1 }[e.key];
    if (next === undefined) return;
    e.preventDefault();
    const t = tabs[(next + tabs.length) % tabs.length];
    selectTab(t.id);
    document.getElementById(`tab-${t.id}`)?.focus();
  }

  const panel = tabs.length > 1 ? { role: "tabpanel", id: `panel-${tab}`, "aria-labelledby": `tab-${tab}`, tabIndex: -1 } : {};

  const report = load.state === "ready" ? load.data : null;
  const canDecide = user?.role === "uw" && report?.status === STATUS_AWAITING;
  const forRm = user?.role === "rm";
  // A dot on the Action tab while the underwriter's decision has not been opened in it.
  const actionPending = forRm && !!report?.decision && tab !== "action";

  const top = (
    <>
      <div className="flex flex-wrap items-center justify-between gap-3">
      <nav aria-label="Breadcrumb" className="flex items-center gap-2 text-sm">
        <Link to={back.to} className="font-medium text-charcoal/60 transition hover:text-primary focus:outline-none focus-visible:ring-4 focus-visible:ring-primary/25">
          {back.label}
        </Link>
        <ArrowRightIcon width={14} height={14} className="text-charcoal/30" />
        <span aria-current="page" className="font-mono text-xs tracking-wide text-charcoal">
          {number}
        </span>
        {report && <StatusPill status={report.status} />}
      </nav>
      {canDecide && <DecisionControls number={number} onDecided={reload} />}
      </div>

      {tabs.length > 1 && (
      <div role="tablist" aria-label="Application views" className="flex gap-1 border-b border-line/70" onKeyDown={onTabKey}>
        {tabs.map((t) => {
          const on = tab === t.id;
          return (
            <button
              key={t.id}
              id={`tab-${t.id}`}
              type="button"
              role="tab"
              aria-selected={on}
              aria-controls={`panel-${t.id}`}
              tabIndex={on ? 0 : -1}
              onClick={() => selectTab(t.id)}
              className={
                "relative -mb-px flex items-center gap-2 rounded-t-lg px-4 py-2.5 text-sm font-semibold transition focus:outline-none focus-visible:ring-4 focus-visible:ring-primary/25 " +
                (on ? "text-deep" : "text-charcoal/55 hover:text-charcoal")
              }
            >
              <t.Icon width={17} height={17} />
              {t.label}
              {t.id === "action" && actionPending && (
                <>
                  <span aria-hidden className="h-2 w-2 rounded-full bg-amber-500" />
                  <span className="sr-only">(underwriter decision)</span>
                </>
              )}
              <span aria-hidden className={"absolute inset-x-2 bottom-0 h-0.5 rounded-full " + (on ? "bg-primary" : "bg-transparent")} />
            </button>
          );
        })}
      </div>
      )}
    </>
  );

  // Action on a reverted application: the underwriter's remark, then the follow-up chat filling the window.
  if (tab === "action" && forRm && report?.status === STATUS_REVERTED) {
    return (
      <div className="flex h-full flex-col">
        <div className="mx-auto w-full max-w-6xl space-y-6 px-5 pt-8 sm:px-8 sm:pt-10">{top}</div>
        <div {...panel} className="mt-4 flex min-h-0 flex-1 flex-col focus:outline-none">
          {/* The remark scrolls with the conversation instead of staying fixed above it. */}
          <RevertChat number={number} onResubmitted={reload} intro={report.decision && <DecisionBanner d={report.decision} forRm />} />
        </div>
      </div>
    );
  }

  // Analytics: the chat fills the rest of the window (header, scrolling conversation, composer at the
  // bottom), like the assistant chat. The breadcrumb and tabs stay where they are on the report.
  if (tab === "analytics") {
    return (
      <div className="flex h-full flex-col">
        <div className="mx-auto w-full max-w-6xl space-y-6 px-5 pt-8 sm:px-8 sm:pt-10">{top}</div>
        <div {...panel} className="mt-4 flex min-h-0 flex-1 flex-col focus:outline-none">
          <AnalyticsChat number={number} onDecided={reload} />
        </div>
      </div>
    );
  }

  return (
    <div className="mx-auto max-w-6xl space-y-6 px-5 py-8 sm:px-8 sm:py-10">
      {top}
      <div {...panel} className="focus:outline-none">
        {load.state === "error" && <ErrorNotice message={load.message} onRetry={reload} />}
        {load.state === "loading" && <LoadingReport />}
        {load.state === "ready" &&
          (tab === "action" ? (
            <ActionPanel r={load.data} />
          ) : (
            <div className="space-y-6">
              {/* The Relationship Manager reads the decision in the Action tab. */}
              {load.data.decision && !forRm && <DecisionBanner d={load.data.decision} forRm={false} />}
              <Report r={load.data} />
            </div>
          ))}
      </div>
    </div>
  );
}

const DECISION_TONE: Record<string, string> = {
  approve: "border-emerald-200 border-l-emerald-600 bg-emerald-50/60 text-emerald-900",
  revert: "border-amber-200 border-l-amber-500 bg-amber-50/60 text-amber-900",
  reject: "border-red-200 border-l-red-600 bg-red-50/60 text-red-900",
};

/** The underwriter's decision and reason, shown to the underwriter and to the Relationship Manager. */
function DecisionBanner({ d, forRm }: { d: ApplicationDecision; forRm: boolean }) {
  const heading =
    d.decision === "approve"
      ? "Approved by the underwriter"
      : d.decision === "revert"
        ? forRm
          ? "Reverted to you by the underwriter"
          : "Reverted to the Relationship Manager"
        : "Rejected by the underwriter";
  return (
    <section aria-label="Underwriter decision" className={"rounded-2xl border border-l-4 px-5 py-4 " + (DECISION_TONE[d.decision] ?? "border-line bg-white")}>
      <div className="flex flex-wrap items-baseline justify-between gap-x-4 gap-y-1">
        <h2 className="font-semibold">{heading}</h2>
        <p className="text-xs opacity-75">
          {[d.by, d.at ? dateTime(d.at) : null].filter(Boolean).join(" · ")}
        </p>
      </div>
      {d.reason ? (
        <div className="mt-2 text-sm leading-relaxed text-charcoal">
          <p className="mb-1 text-[11px] font-semibold uppercase tracking-[0.08em] opacity-70">{d.decision === "approve" ? "Note" : "Reason"}</p>
          <Markdown>{d.reason}</Markdown>
        </div>
      ) : null}
    </section>
  );
}

/** The Relationship Manager's Action tab when the application is not reverted: the underwriter's decision
 *  (or that it awaits review), and the latest revert's follow-up conversation, read-only. A reverted
 *  application shows the follow-up chat instead (see ApplicationReportView). */
function ActionPanel({ r }: { r: ApplicationReport }) {
  const d = r.decision;
  return (
    <div className="space-y-4">
      {d ? (
        <DecisionBanner d={d} forRm />
      ) : (
        <section aria-labelledby="action-title" className={CARD + " flex items-start gap-4 px-6 py-6"}>
          <span aria-hidden className="flex h-10 w-10 shrink-0 items-center justify-center rounded-xl bg-primary/10 text-deep">
            <ClockIcon width={20} height={20} />
          </span>
          <div>
            <h2 id="action-title" className="font-semibold text-charcoal">
              {r.reverts.length ? "Resubmitted: awaiting the underwriter's review" : "Awaiting the underwriter's review"}
            </h2>
            <p className="mt-1 text-sm text-charcoal/70">
              No action is needed from you right now. The underwriter's decision and any request will appear here.
            </p>
          </div>
        </section>
      )}
      {r.reverts.length > 0 && (
        <div className={CARD + " overflow-hidden"}>
          <RevertChat number={r.number} />
        </div>
      )}
    </div>
  );
}

function Report({ r }: { r: ApplicationReport }) {
  return (
    // overflow-clip, not overflow-hidden: it rounds the corners without stopping the section bar from sticking.
    <article aria-labelledby="report-title" className={CARD + " overflow-clip"}>
      {/* ---------- banner (as on the PDF) ---------- */}
      <header className="relative overflow-hidden bg-gradient-to-r from-deep to-[#0a5a83] px-6 py-5 text-white sm:px-8">
        <div aria-hidden className="pointer-events-none absolute -right-10 -top-16 h-48 w-48 rounded-full bg-primary/40 blur-3xl" />
        <div className="relative flex flex-col gap-4 sm:flex-row sm:items-center sm:justify-between">
          <div className="flex items-center gap-3.5">
            <span aria-hidden className="flex h-11 w-11 items-center justify-center rounded-xl bg-primary text-sm font-bold tracking-wide shadow-md shadow-black/20">
              CA
            </span>
            <div>
              <h1 id="report-title" className="text-lg font-semibold leading-tight">
                Credit Assist
              </h1>
              <p className="text-sm text-white/75">Loan application report</p>
            </div>
          </div>
          <div className="flex items-center gap-4 sm:text-right">
            <div>
              <p className="text-[11px] font-semibold uppercase tracking-[0.16em] text-white/65">Application no.</p>
              <p className="font-mono text-xl font-bold tracking-wide">{r.number}</p>
            </div>
            <ReportButton number={r.number} />
          </div>
        </div>
      </header>

      <div className="space-y-9 px-6 py-6 sm:px-8 sm:py-8">
        {/* ---------- key facts ---------- */}
        <dl className="grid grid-cols-2 overflow-hidden rounded-xl border border-line/70 lg:grid-cols-4">
          <Fact label="Application number" value={<span className="font-mono">{r.number}</span>} />
          <Fact label="Date" value={dateTime(r.submitted_at)} />
          <Fact label="Product" value={r.product || "-"} />
          <Fact label="Category" value={r.category || "-"} />
          <Fact label={r.submitted_by ? "Files · Submitted by" : "Files"} value={r.submitted_by ? `${r.file_count} · ${r.submitted_by}` : String(r.file_count)} />
          <Fact label="Applicant" value={r.applicant_name || "-"} />
          {/* Once approved or rejected, the decision takes the eligibility box's place (the outcome stays in section 6). */}
          {isDecided(r.status) ? (
            <Fact label="Status" value={r.status} highlight={DECIDED_RING[r.status ?? ""] ?? "ring-line"} wide />
          ) : (
            <>
              <Fact label="Status" value={r.status || "-"} />
              <Fact label="Eligibility" value={<OutcomePill outcome={r.outcome} />} highlight={OUTCOME_RING[r.outcome ?? ""] ?? "ring-line"} />
            </>
          )}
        </dl>

        {/* Stays at the top of the page while the report scrolls. */}
        <nav
          aria-label="Report sections"
          className="sticky top-0 z-20 -mx-6 flex flex-wrap gap-1.5 border-b border-line/60 bg-white/95 px-6 py-3 backdrop-blur sm:-mx-8 sm:px-8"
        >
          {SECTIONS.map((s, i) => (
            <a
              key={s.id}
              href={`#${s.id}`}
              className="rounded-full bg-surface px-3 py-1.5 text-xs font-medium text-charcoal/70 transition hover:bg-primary/10 hover:text-deep focus:outline-none focus-visible:ring-4 focus-visible:ring-primary/25"
            >
              {i + 1}. {s.title}
            </a>
          ))}
        </nav>

        <Section n={1}>
          {r.applicant.length ? (
            <Grid head={["Detail", "Value", "Read from"]} rows={r.applicant.map((a) => [a.label, <b key="v">{a.value}</b>, <Muted key="d">{a.document}</Muted>])} />
          ) : (
            <Muted>Not available.</Muted>
          )}
        </Section>

        <Section n={2}>
          <Grid head={["Question", "Answer"]} rows={r.details.map((d) => [d.question, <b key="a">{d.answer}</b>])} widths={["60%", "40%"]} />
        </Section>

        <Section n={3}>
          <Grid
            head={["Document", "Required because", "Files"]}
            rows={r.documents.map((d) => [
              <b key="n">{d.name}</b>,
              <span key="r" className="text-charcoal/75">{d.reason}</span>,
              d.files.length ? (
                <ul key="f" className="space-y-0.5">
                  {d.files.map((f) => (
                    <li key={f}>{f}</li>
                  ))}
                </ul>
              ) : (
                <Muted key="f">-</Muted>
              ),
            ])}
          />
        </Section>

        <Section n={4}>
          <Grid
            head={["Field", "Value", "Confidence", "Document", "Page"]}
            rows={r.facts.map((f) => [
              f.field,
              <span key="v">
                <b>{f.value}</b>
                {f.confirmed && <span className="ml-1.5 text-xs text-charcoal/50">(confirmed by applicant)</span>}
                {f.after_revert && <span className="ml-1.5 text-xs text-charcoal/50">(provided after revert)</span>}
                {f.verified_by && <span className="ml-1.5 text-xs text-charcoal/50">(verified by underwriter {f.verified_by})</span>}
              </span>,
              <Confidence key="c" value={f.confidence} />,
              <Muted key="d">{f.document}</Muted>,
              <span key="p" className="tabular-nums">{f.page ?? "-"}</span>,
            ])}
          />
          {r.external.length > 0 && (
            <div className="mt-5">
              <h3 className="mb-2 text-sm font-semibold text-charcoal">External data</h3>
              <Grid head={["Field", "Value", "Source"]} rows={r.external.map((x) => [x.field, <b key="v">{x.value}</b>, <Muted key="s">{x.source}</Muted>])} />
            </div>
          )}
        </Section>

        <Section n={5}>
          {r.statements === null ? (
            <Muted>Not saved: this application was submitted before transactions were stored.</Muted>
          ) : r.statements.length === 0 ? (
            <Muted>No bank statement in this application.</Muted>
          ) : (
            <div className="space-y-6">
              {r.statements.map((s, i) => (
                <StatementTable key={`${s.file_name}-${i}`} s={s} />
              ))}
            </div>
          )}
        </Section>

        <Section n={6}>
          {r.eligibility.explanation && (
            <p className="mb-3 rounded-xl border border-line/70 bg-surface/50 px-4 py-3 text-sm leading-relaxed text-charcoal">{r.eligibility.explanation}</p>
          )}
          <Grid
            head={["Rule", "Applicant value", "Policy limit", "Status", "Citation"]}
            rows={r.eligibility.rules.map((x) => [
              <span key="r">
                <b className="font-mono text-xs">{x.rule_id}</b> {x.text}
              </span>,
              x.value,
              <span key="l" className="whitespace-nowrap">{x.limit}</span>,
              <span key="s" className="flex flex-col items-start gap-0.5">
                <Status status={x.status} />
                {x.waivable_fail && <Muted>waivable</Muted>}
                {x.needs?.length > 0 && <span className="text-xs text-charcoal/55">Needs {x.needs.join(", ")}</span>}
                {x.allowed && (
                  <span className="text-xs text-amber-800" title={x.allowed.note || undefined}>
                    Allowed by underwriter{x.allowed.by ? ` (${x.allowed.by})` : ""}
                    {x.allowed.note && <span className="block text-charcoal/55">{x.allowed.note}</span>}
                  </span>
                )}
              </span>,
              x.citation ? (
                <span key="c" className="block text-xs">
                  {x.citation.source}
                  <span className="block text-charcoal/50">
                    {[x.citation.section, x.citation.page ? `p. ${x.citation.page}` : null].filter(Boolean).join(" | ")}
                  </span>
                </span>
              ) : (
                <Muted key="c">-</Muted>
              ),
            ])}
          />
          {r.eligibility.face_match && <FaceMatchCard f={r.eligibility.face_match} />}
        </Section>

        {/* The items needing attention are not shown here: the analytics chat lists them ("What needs to be checked?"). */}
        <Section n={7}>
          {r.reverts.length ? (
            <div className="space-y-6">
              {r.reverts.map((x) => (
                <RevertCard key={x.n} x={x} />
              ))}
            </div>
          ) : (
            <Muted>None.</Muted>
          )}
        </Section>

        <Section n={8}>
          <ol className="relative space-y-4 border-l-2 border-line/70 pl-6">
            {r.history.map((h, i) => (
              <li key={i} className="relative">
                <span aria-hidden className="absolute -left-[31px] top-1 h-3.5 w-3.5 rounded-full border-2 border-white bg-primary ring-2 ring-primary/25" />
                <div className="flex flex-wrap items-baseline gap-x-3 gap-y-1">
                  <span className="font-semibold text-charcoal">{h.event}</span>
                  <span className="rounded-full bg-surface px-2.5 py-0.5 text-xs font-medium text-charcoal/75">{h.status}</span>
                </div>
                <p className="mt-0.5 text-sm text-charcoal/60">
                  <time dateTime={h.at ?? undefined}>{dateTime(h.at)}</time>
                  {h.by && ` · ${h.by}`}
                </p>
                {h.note && <p className="mt-0.5 text-sm text-charcoal/75">{h.note}</p>}
              </li>
            ))}
          </ol>
        </Section>

        <aside className="rounded-xl border border-line/70 border-l-4 border-l-primary bg-surface/40 px-4 py-3 text-sm">
          <b>{r.note[0]}</b> <span className="text-charcoal/75">{r.note[1]}</span>
        </aside>
      </div>
    </article>
  );
}

// Thick border of the eligibility box, in a lighter shade of the outcome's colour (the PDF uses the same).
const OUTCOME_RING: Record<string, string> = {
  Eligible: "ring-primary/60",
  "Refer to underwriter": "ring-amber-400",
  "Not eligible": "ring-red-400",
};

// The same box once the underwriter has decided: a light shade of the decision's colour.
const DECIDED_RING: Record<string, string> = {
  Approved: "ring-emerald-400",
  Rejected: "ring-red-400",
};

function Fact({ label, value, highlight, wide = false }: { label: string; value: ReactNode; highlight?: string; wide?: boolean }) {
  return (
    <div
      className={
        // A wide fact fills the last two columns of its row, so it never needs a right border.
        (wide
          ? "col-span-2 border-b border-line/60 px-4 py-3 "
          : "border-b border-r border-line/60 px-4 py-3 [&:nth-child(2n)]:border-r-0 lg:[&:nth-child(2n)]:border-r lg:[&:nth-child(4n)]:border-r-0 ") +
        (highlight ? `relative z-10 rounded-br-xl ring-[3px] ring-inset ${highlight}` : "")
      }
    >
      <dt className="text-[11px] font-medium uppercase tracking-[0.08em] text-charcoal/50">{label}</dt>
      <dd className="mt-1 text-[15px] font-semibold text-charcoal">{value}</dd>
    </div>
  );
}

function Section({ n, children }: { n: number; children: ReactNode }) {
  const s = SECTIONS[n - 1];
  return (
    <section id={s.id} aria-labelledby={`${s.id}-title`} className="scroll-mt-28">
      <h2 id={`${s.id}-title`} className="mb-3 flex items-center gap-3 border-b border-primary/40 pb-2 text-base font-semibold text-deep">
        <span aria-hidden className="h-5 w-1 rounded-full bg-primary" />
        {n}. {s.title}
      </h2>
      {children}
    </section>
  );
}

function Grid({ head, rows, widths }: { head: string[]; rows: ReactNode[][]; widths?: string[] }) {
  if (!rows.length) return <Muted>None.</Muted>;
  return (
    <div className="overflow-x-auto rounded-xl border border-line/70">
      <table className="w-full text-left text-sm">
        <thead className="bg-surface/70">
          <tr>
            {head.map((h, i) => (
              <th key={h} scope="col" style={widths ? { width: widths[i] } : undefined} className="px-4 py-2.5 text-[11px] font-semibold uppercase tracking-[0.08em] text-deep">
                {h}
              </th>
            ))}
          </tr>
        </thead>
        <tbody className="divide-y divide-line/50">
          {rows.map((row, i) => (
            <tr key={i} className="align-top transition hover:bg-surface/40">
              {row.map((cell, j) => (
                <td key={j} className="px-4 py-2.5 text-charcoal">
                  {cell}
                </td>
              ))}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

const AMOUNT = "whitespace-nowrap text-right tabular-nums";

/** One bank statement's transactions, as parsed and saved at submission. */
function StatementTable({ s }: { s: StatementView }) {
  const meta = [s.document, s.pages, s.period, s.opening && `opening balance ${s.opening}`, `${s.rows.length} transactions`].filter(Boolean);
  return (
    <div>
      <div className="mb-2 flex flex-wrap items-baseline gap-x-3 gap-y-1">
        <h3 className="text-sm font-semibold text-charcoal">{s.file_name}</h3>
        <span className="text-xs text-charcoal/55">{meta.join(" · ")}</span>
      </div>
      {s.problems.length > 0 && (
        <ul className="mb-2 space-y-0.5 rounded-lg border border-amber-200 bg-amber-50 px-3 py-2 text-xs text-amber-900">
          {s.problems.map((p) => (
            <li key={p}>{p}</li>
          ))}
        </ul>
      )}
      <div className="max-h-[32rem] overflow-auto rounded-xl border border-line/70">
        <table className="w-full text-left text-sm">
          <caption className="sr-only">Transactions in {s.file_name}</caption>
          <thead className="sticky top-0 z-10 bg-surface">
            <tr>
              {["Date", "Narration", "Debit", "Credit", "Balance"].map((h, i) => (
                <th key={h} scope="col" className={"px-4 py-2.5 text-[11px] font-semibold uppercase tracking-[0.08em] text-deep " + (i > 1 ? "text-right" : "")}>
                  {h}
                </th>
              ))}
            </tr>
          </thead>
          <tbody className="divide-y divide-line/50">
            {s.rows.map((row, i) => (
              <tr key={i} className={"align-top " + (row.note ? "bg-amber-50/50" : "hover:bg-surface/40")}>
                <td className="whitespace-nowrap px-4 py-2 text-charcoal/75">{row.date}</td>
                <td className="px-4 py-2 text-charcoal">
                  {row.narration}
                  {row.label && <span className="ml-2 rounded-full bg-primary/10 px-2 py-0.5 text-[11px] font-medium text-deep">{row.label}</span>}
                  {row.note && <span className="mt-0.5 block text-xs text-amber-800">{row.note}</span>}
                </td>
                <td className={"px-4 py-2 text-red-700 " + AMOUNT}>{row.debit}</td>
                <td className={"px-4 py-2 text-emerald-700 " + AMOUNT}>{row.credit}</td>
                <td className={"px-4 py-2 text-charcoal " + AMOUNT}>{row.balance}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}

function Status({ status }: { status: string }) {
  return (
    <span className={"inline-flex whitespace-nowrap rounded-full px-2 py-0.5 text-xs font-semibold ring-1 " + (RULE_TONE[status] ?? RULE_TONE.Unknown)}>
      {status}
    </span>
  );
}

function Confidence({ value }: { value: number | null }) {
  if (typeof value !== "number") return <Muted>-</Muted>;
  const tone =
    value >= 0.8
      ? "bg-emerald-50 text-emerald-800 ring-emerald-200"
      : value >= 0.6
        ? "bg-amber-50 text-amber-800 ring-amber-200"
        : "bg-red-50 text-red-700 ring-red-200";
  return (
    <span className={"inline-flex min-w-[3.25rem] justify-center rounded-full px-2 py-0.5 text-xs font-semibold tabular-nums ring-1 " + tone}>
      <span className="sr-only">Confidence </span>
      {pct(value)}
    </span>
  );
}

/** One revert: the underwriter's remark, what was asked and what the Relationship Manager provided. */
function RevertCard({ x }: { x: RevertView }) {
  const who = [x.reverted_by && `by ${x.reverted_by}`, x.reverted_at ? dateTime(x.reverted_at) : null].filter(Boolean).join(" · ");
  const done = x.resubmitted
    ? ["Resubmitted", x.resubmitted_by && `by ${x.resubmitted_by}`, x.resubmitted_at ? dateTime(x.resubmitted_at) : null].filter(Boolean).join(" · ")
    : x.status;
  return (
    <div>
      <div className="mb-2 flex flex-wrap items-baseline gap-x-3 gap-y-1">
        <h3 className="text-sm font-semibold text-charcoal">Revert {x.n}</h3>
        <span className="text-xs text-charcoal/55">{who}</span>
        <span
          className={
            "rounded-full px-2.5 py-0.5 text-xs font-medium ring-1 " +
            (x.resubmitted ? "bg-primary/10 text-deep ring-primary/25" : "bg-amber-50 text-amber-800 ring-amber-200")
          }
        >
          {done}
        </span>
      </div>
      <p className="mb-3 rounded-xl border border-l-4 border-amber-200 border-l-amber-500 bg-amber-50/50 px-4 py-2.5 text-sm text-charcoal">
        <span className="mr-1.5 text-[11px] font-semibold uppercase tracking-[0.08em] text-amber-900/70">Underwriter's remark</span>
        {x.reason || "-"}
      </p>
      <Grid
        head={["Requested", "Provided", "Source"]}
        rows={x.items.map((i) => [
          <span key="l">
            {i.label}
            {i.kind === "document" && <span className="ml-1.5 text-xs text-charcoal/50">(document)</span>}
          </span>,
          i.value ? <b key="v">{i.value}</b> : <Muted key="v">Not yet provided</Muted>,
          <Muted key="s">{i.source || "-"}</Muted>,
        ])}
      />
      {(x.outcome_before || x.outcome_after) && (
        <p className="mt-3 flex flex-wrap items-center gap-2 text-sm text-charcoal/75">
          Eligibility <OutcomePill outcome={x.outcome_before} /> before
          <ArrowRightIcon width={14} height={14} className="text-charcoal/40" aria-hidden />
          <OutcomePill outcome={x.outcome_after} /> after resubmission
        </p>
      )}
      {x.rule_changes.length > 0 && (
        <div className="mt-3">
          <Grid
            head={["Check", "Before", "After"]}
            rows={x.rule_changes.map((c) => [
              <span key="r">
                <b className="font-mono text-xs">{c.rule_id}</b> {c.text}
              </span>,
              <Status key="b" status={c.before} />,
              <Status key="a" status={c.after} />,
            ])}
          />
        </div>
      )}
    </div>
  );
}

/** Identity document vs PAN card face comparison. No threshold is applied: the score is for the underwriter. */
function FaceMatchCard({ f }: { f: FaceMatch }) {
  const side = (label: string, s: FaceMatchSide) => (
    <div className="min-w-0">
      <dt className="text-[11px] font-medium uppercase tracking-[0.08em] text-charcoal/50">{label}</dt>
      <dd className="mt-1 text-sm">
        <span className="block font-semibold text-charcoal">{s.document || "-"}</span>
        <span className="block truncate text-xs text-charcoal/55">{[s.file_name || "no file", s.page ? `page ${s.page}` : null].filter(Boolean).join(" · ")}</span>
      </dd>
    </div>
  );
  return (
    <section aria-labelledby="face-match-title" className="mt-5 rounded-xl border border-line/70 px-4 py-4">
      <div className="flex flex-wrap items-baseline justify-between gap-2">
        <h3 id="face-match-title" className="text-sm font-semibold text-charcoal">
          Face match: identity document vs PAN card
        </h3>
        <span className="text-xs text-charcoal/55">No threshold: underwriter review</span>
      </div>
      <dl className="mt-3 grid gap-4 sm:grid-cols-3">
        {side("Identity document", f.identity)}
        {side("PAN card", f.pan)}
        <div>
          <dt className="text-[11px] font-medium uppercase tracking-[0.08em] text-charcoal/50">Match confidence</dt>
          <dd className="mt-1">
            {f.compared ? (
              <span className="flex items-center gap-3">
                <span className="text-lg font-bold tabular-nums text-deep">{f.confidence_display}</span>
                <span
                  role="meter"
                  aria-label="Face match confidence"
                  aria-valuemin={0}
                  aria-valuemax={100}
                  aria-valuenow={Math.round((f.confidence ?? 0) * 100)}
                  className="h-2 w-24 overflow-hidden rounded-full bg-surface ring-1 ring-line"
                >
                  <span className="block h-full rounded-full bg-primary" style={{ width: `${Math.round((f.confidence ?? 0) * 100)}%` }} />
                </span>
              </span>
            ) : (
              <span className="flex flex-col items-start gap-1">
                <Status status="Unknown" />
                {f.note && <Muted>{f.note}</Muted>}
              </span>
            )}
          </dd>
        </div>
      </dl>
    </section>
  );
}

function Muted({ children }: { children: ReactNode }) {
  return <span className="text-sm text-charcoal/55">{children}</span>;
}

function LoadingReport() {
  return (
    <div aria-busy="true" aria-label="Loading the application" className={CARD + " overflow-hidden"}>
      <div className="h-24 bg-deep/80" />
      <div className="space-y-4 p-8">
        <Skeleton className="h-20 w-full" />
        {[0, 1, 2].map((i) => (
          <div key={i} className="space-y-2">
            <Skeleton className="h-5 w-48" />
            <Skeleton className="h-24 w-full" />
          </div>
        ))}
      </div>
    </div>
  );
}
