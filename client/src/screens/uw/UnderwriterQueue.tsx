import { getUnderwriterQueue } from "../../api";
import { useAuth } from "../../auth/AuthContext";
import { RefreshIcon } from "../../components/icons";
import ApplicationsTable from "../../components/ui/ApplicationsTable";
import { ErrorNotice, PageHeader, useLoad } from "../../components/ui/common";
import { STATUS_AWAITING } from "../../types";

/** Underwriter home: the applications waiting for review. */
export default function UnderwriterQueue() {
  const { user } = useAuth();
  const { load, reload } = useLoad(getUnderwriterQueue);
  // The queue holds every application; those already decided are under their status filters.
  const count = load.state === "ready" ? load.data.applications.filter((a) => a.status === STATUS_AWAITING).length : null;

  return (
    <div className="mx-auto max-w-6xl space-y-6 px-5 py-8 sm:px-8 sm:py-10">
      <PageHeader
        eyebrow={`Welcome, ${user?.name.split(" ")[0] ?? ""}`}
        title="Application queue"
        subtitle={count === null ? "Applications submitted for underwriting." : `${count} application${count === 1 ? "" : "s"} awaiting review.`}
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
      {load.state !== "error" && (
        <ApplicationsTable
          load={load}
          showSubmitter
          defaultFilter="awaiting"
          empty={{ title: "The queue is empty", text: "Applications submitted by Relationship Managers will appear here." }}
        />
      )}
    </div>
  );
}
