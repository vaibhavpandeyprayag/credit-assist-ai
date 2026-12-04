import { getRmApplications } from "../../api";
import { ChatPlusIcon } from "../../components/icons";
import ApplicationsTable from "../../components/ui/ApplicationsTable";
import { ErrorNotice, PageHeader, useLoad } from "../../components/ui/common";
import { useNewChat } from "./useNewChat";

const PRIMARY =
  "inline-flex items-center gap-2 rounded-xl bg-primary px-4 py-2.5 text-sm font-semibold text-white shadow-md shadow-primary/25 transition hover:bg-deep focus:outline-none focus-visible:ring-4 focus-visible:ring-primary/30";

/** Every application the signed-in Relationship Manager submitted. */
export default function MyApplications() {
  const newChat = useNewChat();
  const { load, reload } = useLoad(getRmApplications);
  const count = load.state === "ready" ? load.data.count : null;

  return (
    <div className="mx-auto max-w-6xl space-y-6 px-5 py-8 sm:px-8 sm:py-10">
      <PageHeader
        eyebrow="Applications"
        title="My applications"
        subtitle={count === null ? "Applications you have submitted to underwriting." : `${count} application${count === 1 ? "" : "s"} submitted to underwriting.`}
        actions={
          // With no applications yet, the empty state below has its own "Start an application" button.
          count ? (
            <button type="button" onClick={newChat} className={PRIMARY}>
              <ChatPlusIcon width={18} height={18} /> New application
            </button>
          ) : undefined
        }
      />
      {load.state === "error" && <ErrorNotice message={load.message} onRetry={reload} />}
      {load.state !== "error" && (
        <ApplicationsTable
          load={load}
          empty={{
            title: "No applications yet",
            text: "Applications you submit from the chat will appear here, with their eligibility outcome and report.",
            action: (
              <button type="button" onClick={newChat} className={PRIMARY}>
                <ChatPlusIcon width={18} height={18} /> Start an application
              </button>
            ),
          }}
        />
      )}
    </div>
  );
}
