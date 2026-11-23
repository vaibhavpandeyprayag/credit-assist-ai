import { Link } from "react-router-dom";
import { getRmDashboard } from "../../api";
import { useAuth } from "../../auth/AuthContext";
import { AlertCircleIcon, ArrowRightIcon, CheckCircleIcon, ChatPlusIcon, ClipboardIcon, InboxIcon, ScaleIcon, SparkIcon } from "../../components/icons";
import { ApplicationLink, CARD, ErrorNotice, OutcomePill, PageHeader, ReportButton, Skeleton, StatCard, StatusPill, useLoad } from "../../components/ui/common";
import { compactInr, shortDate, tenure } from "../../lib/format";
import type { ApplicationRow } from "../../types";
import { useNewChat } from "./useNewChat";

const greeting = () => {
  const h = new Date().getHours();
  return h < 12 ? "Good morning" : h < 17 ? "Good afternoon" : "Good evening";
};

/** Relationship Manager home: counts, a shortcut to a new application, and the last five submissions. */
export default function RmDashboard() {
  const { user } = useAuth();
  const newChat = useNewChat();
  const { load, reload } = useLoad(getRmDashboard);
  const first = user?.name.split(" ")[0] ?? "";
  const today = new Date().toLocaleDateString("en-IN", { weekday: "long", day: "numeric", month: "long", year: "numeric" });

  return (
    <div className="mx-auto max-w-6xl space-y-8 px-5 py-8 sm:px-8 sm:py-10">
      <PageHeader
        eyebrow={today}
        title={`${greeting()}, ${first}`}
        subtitle="Here is how your applications are moving."
        actions={
          <button type="button" onClick={newChat} className={PRIMARY}>
            <ChatPlusIcon width={18} height={18} /> New application
          </button>
        }
      />

      {load.state === "error" && <ErrorNotice message={load.message} onRetry={reload} />}

      {/* ---------- counts ---------- */}
      <section aria-label="Summary" className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
        {load.state === "ready" ? (
          <>
            <StatCard
              label="Submitted"
              value={load.data.counts.submitted}
              hint={`${load.data.counts.this_month} this month${load.data.counts.total_amount ? ` · ${compactInr(load.data.counts.total_amount)} requested` : ""}`}
              Icon={InboxIcon}
            />
            <StatCard label="Eligible" value={load.data.counts.eligible} hint="Cleared every policy check" Icon={CheckCircleIcon} tone="emerald" />
            <StatCard label="Referred to underwriter" value={load.data.counts.referred} hint="Need an underwriter's review" Icon={ScaleIcon} tone="amber" />
            <StatCard
              label="Returned by underwriter"
              value={load.data.counts.reverted + load.data.counts.rejected}
              hint={`${load.data.counts.reverted} reverted · ${load.data.counts.rejected} rejected · ${load.data.counts.approved} approved`}
              Icon={AlertCircleIcon}
              tone="amber"
            />
          </>
        ) : (
          [0, 1, 2, 3].map((i) => (
            <div key={i} className={CARD + " space-y-3 p-5"}>
              <Skeleton className="h-4 w-24" />
              <Skeleton className="h-8 w-14" />
              <Skeleton className="h-3 w-32" />
            </div>
          ))
        )}
      </section>

      <div className="grid gap-6 lg:grid-cols-[minmax(0,1fr)_320px]">
        {/* ---------- recent ---------- */}
        <section aria-labelledby="recent-title" className={CARD}>
          <div className="flex items-center justify-between gap-3 border-b border-line/60 px-5 py-4 sm:px-6">
            <div>
              <h2 id="recent-title" className="font-semibold text-charcoal">
                Recent applications
              </h2>
              <p className="text-xs text-charcoal/55">Your last five submissions</p>
            </div>
            <Link to="/rm/applications" className="inline-flex items-center gap-1 rounded-lg px-2 py-1 text-sm font-semibold text-primary transition hover:text-deep focus:outline-none focus-visible:ring-4 focus-visible:ring-primary/25">
              View all <ArrowRightIcon width={16} height={16} />
            </Link>
          </div>
          {load.state === "loading" && (
            <ul aria-hidden className="divide-y divide-line/50">
              {[0, 1, 2].map((i) => (
                <li key={i} className="flex items-center gap-4 px-6 py-4">
                  <Skeleton className="h-10 w-10 rounded-full" />
                  <div className="flex-1 space-y-2">
                    <Skeleton className="h-4 w-40" />
                    <Skeleton className="h-3 w-56" />
                  </div>
                </li>
              ))}
            </ul>
          )}
          {load.state === "ready" &&
            (load.data.recent.length ? (
              <ul className="divide-y divide-line/50">
                {load.data.recent.map((a) => (
                  <RecentRow key={a.number} app={a} />
                ))}
              </ul>
            ) : (
              <EmptyRecent onStart={newChat} />
            ))}
        </section>

        {/* ---------- shortcut ---------- */}
        <aside className="relative overflow-hidden rounded-2xl bg-gradient-to-br from-charcoal via-[#123a52] to-deep p-6 text-white shadow-lg shadow-charcoal/20">
          <div aria-hidden className="pointer-events-none absolute -right-16 -top-16 h-48 w-48 rounded-full bg-primary/30 blur-3xl" />
          <span className="relative flex h-10 w-10 items-center justify-center rounded-xl bg-white/10 ring-1 ring-white/15">
            <SparkIcon width={18} height={18} />
          </span>
          <h2 className="relative mt-5 text-lg font-semibold">Start with a conversation</h2>
          <p className="relative mt-2 text-sm leading-relaxed text-white/70">
            Credit Assist collects the applicant's details, reads their documents and checks eligibility against policy, then
            submits to an underwriter.
          </p>
          <button
            type="button"
            onClick={newChat}
            className="relative mt-6 inline-flex items-center gap-2 rounded-xl bg-white px-4 py-2.5 text-sm font-semibold text-charcoal transition hover:bg-surface focus:outline-none focus-visible:ring-4 focus-visible:ring-white/40"
          >
            Open a new chat <ArrowRightIcon width={16} height={16} />
          </button>
        </aside>
      </div>
    </div>
  );
}

const PRIMARY =
  "inline-flex items-center gap-2 rounded-xl bg-primary px-4 py-2.5 text-sm font-semibold text-white shadow-md shadow-primary/25 transition hover:bg-deep focus:outline-none focus-visible:ring-4 focus-visible:ring-primary/30";

function RecentRow({ app }: { app: ApplicationRow }) {
  const name = app.applicant_name || "Applicant";
  const facts = [
    app.product && app.category ? `${app.product} · ${app.category}` : app.product,
    app.loan_amount != null ? compactInr(app.loan_amount) : null,
    tenure(app.tenure_months),
  ].filter(Boolean);
  return (
    <li className="flex flex-col gap-3 px-5 py-4 transition hover:bg-surface/50 sm:flex-row sm:items-center sm:gap-4 sm:px-6">
      <div className="flex min-w-0 flex-1 items-center gap-3.5">
        <span aria-hidden className="flex h-10 w-10 shrink-0 items-center justify-center rounded-full bg-primary/10 text-sm font-semibold text-deep">
          {name
            .split(/\s+/)
            .slice(0, 2)
            .map((w) => w[0])
            .join("")
            .toUpperCase()}
        </span>
        <div className="min-w-0">
          <p className="truncate font-semibold text-charcoal">{name}</p>
          <p className="truncate text-sm text-charcoal/60">{facts.join(" · ")}</p>
          <p className="mt-0.5 text-[11px]">
            <ApplicationLink number={app.number} />
          </p>
        </div>
      </div>
      <div className="flex items-center gap-3 pl-[54px] sm:pl-0">
        <span className="text-xs text-charcoal/55 sm:w-24 sm:text-right">
          <span className="sr-only">Submitted </span>
          {shortDate(app.submitted_at)}
        </span>
        <span className="sm:w-28 sm:text-right">
          <OutcomePill outcome={app.outcome} />
        </span>
        <span className="sm:w-32 sm:text-right" title={app.decision_reason ?? undefined}>
          <StatusPill status={app.status} />
        </span>
        <ReportButton number={app.number} compact />
      </div>
    </li>
  );
}

function EmptyRecent({ onStart }: { onStart: () => void }) {
  return (
    <div className="flex flex-col items-center px-6 py-14 text-center">
      <span className="flex h-12 w-12 items-center justify-center rounded-2xl bg-surface text-charcoal/50">
        <ClipboardIcon width={22} height={22} />
      </span>
      <p className="mt-4 font-semibold text-charcoal">No applications yet</p>
      <p className="mt-1 max-w-xs text-sm text-charcoal/60">Applications you submit from the chat will appear here.</p>
      <button type="button" onClick={onStart} className={PRIMARY + " mt-5"}>
        <ChatPlusIcon width={18} height={18} /> Start an application
      </button>
    </div>
  );
}
