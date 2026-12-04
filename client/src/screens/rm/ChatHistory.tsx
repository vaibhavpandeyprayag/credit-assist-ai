import { useState } from "react";
import { Link } from "react-router-dom";
import { deleteChatSession, getChatSessions } from "../../api";
import { ArrowRightIcon, ChatIcon, ChatPlusIcon, RefreshIcon, TrashIcon } from "../../components/icons";
import { forgetChat } from "../../hooks/useAssistant";
import { CARD, ErrorNotice, PageHeader, Skeleton, useLoad } from "../../components/ui/common";
import { dateTime } from "../../lib/format";
import type { ChatSessionRow } from "../../types";
import { CHATS_PATH, useNewChat } from "./useNewChat";

const PRIMARY =
  "inline-flex items-center gap-2 rounded-xl bg-primary px-4 py-2.5 text-sm font-semibold text-white shadow-md shadow-primary/25 transition hover:bg-deep focus:outline-none focus-visible:ring-4 focus-visible:ring-primary/30";
const SECONDARY =
  "inline-flex items-center gap-2 rounded-xl border border-line bg-white px-4 py-2.5 text-sm font-semibold text-charcoal transition hover:border-primary hover:text-deep focus:outline-none focus-visible:ring-4 focus-visible:ring-primary/25";

// Most chats open with the same "Apply for a loan" button, so the product names an application chat better.
const title = (s: ChatSessionRow) => (s.product ? `${s.product} application` : s.title);

/** What a conversation led to, shown under its title. */
function summary(s: ChatSessionRow): string {
  const parts = [`${s.message_count} message${s.message_count === 1 ? "" : "s"}`];
  if (s.application_number) parts.push(`Submitted as ${s.application_number}`);
  else if (s.product && s.pending_step && s.pending_step !== "done") parts.push("In progress");
  return parts.join(" · ");
}

/** The Relationship Manager's saved conversations; opening one resumes it. */
export default function ChatHistory() {
  const newChat = useNewChat();
  const { load, reload } = useLoad(getChatSessions);
  const count = load.state === "ready" ? load.data.count : null;

  return (
    <div className="mx-auto max-w-6xl space-y-6 px-5 py-8 sm:px-8 sm:py-10">
      <PageHeader
        eyebrow="Chats"
        title="Chat history"
        subtitle={count === null ? "Your saved conversations." : `${count} saved conversation${count === 1 ? "" : "s"}. Open one to continue where you left off, or delete it.`}
        actions={
          <>
            <button type="button" onClick={reload} className={SECONDARY}>
              <RefreshIcon width={16} height={16} /> Refresh
            </button>
            {/* With no conversations yet, the empty state below has its own "Start a chat" button. */}
            {!!count && (
              <button type="button" onClick={newChat} className={PRIMARY}>
                <ChatPlusIcon width={18} height={18} /> New chat
              </button>
            )}
          </>
        }
      />

      {load.state === "error" && <ErrorNotice message={load.message} onRetry={reload} />}

      {load.state === "loading" && (
        <div className={CARD + " space-y-4 p-5"} aria-busy="true" aria-label="Loading conversations">
          {[0, 1, 2].map((i) => (
            <Skeleton key={i} className="h-12 w-full" />
          ))}
        </div>
      )}

      {load.state === "ready" && load.data.sessions.length === 0 && (
        <div className={CARD + " flex flex-col items-center px-6 py-16 text-center"}>
          <span className="flex h-12 w-12 items-center justify-center rounded-2xl bg-primary/10 text-deep">
            <ChatIcon width={22} height={22} aria-hidden />
          </span>
          <h2 className="mt-4 text-base font-semibold text-charcoal">No conversations yet</h2>
          <p className="mt-1 max-w-sm text-sm text-charcoal/60">Every chat you start is saved here, so you can come back and continue it.</p>
          <button type="button" onClick={newChat} className={PRIMARY + " mt-5"}>
            <ChatPlusIcon width={18} height={18} /> Start a chat
          </button>
        </div>
      )}

      {load.state === "ready" && load.data.sessions.length > 0 && (
        <ul className={CARD + " divide-y divide-line/60 overflow-hidden"}>
          {load.data.sessions.map((s) => (
            <SessionRow key={s.session_id} session={s} onDeleted={reload} />
          ))}
        </ul>
      )}
    </div>
  );
}

/** One conversation: opens it to resume, with a delete button beside it. */
function SessionRow({ session: s, onDeleted }: { session: ChatSessionRow; onDeleted: () => void }) {
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  async function remove() {
    const note = s.application_number
      ? `\n\nApplication ${s.application_number} stays submitted and its report is kept.`
      : "";
    if (!window.confirm(`Delete "${title(s)}"?\n\nThis permanently deletes the conversation and every document uploaded in it.${note}`)) return;
    setBusy(true);
    setError("");
    try {
      await deleteChatSession(s.session_id);
      forgetChat(s.session_id);
      onDeleted();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not delete this conversation. Please try again.");
      setBusy(false);
    }
  }

  return (
    <li className={"flex items-center gap-2 pr-3 " + (busy ? "opacity-60" : "")}>
      <Link
        to={`${CHATS_PATH}/${encodeURIComponent(s.session_id)}`}
        className="group flex min-w-0 flex-1 items-center gap-4 px-5 py-4 transition hover:bg-surface focus:outline-none focus-visible:bg-surface focus-visible:ring-4 focus-visible:ring-inset focus-visible:ring-primary/25"
      >
        <span aria-hidden className="flex h-10 w-10 shrink-0 items-center justify-center rounded-xl bg-primary/10 text-deep">
          <ChatIcon width={18} height={18} />
        </span>
        <span className="min-w-0 flex-1">
          <span className="block truncate text-sm font-semibold text-charcoal">{title(s)}</span>
          <span className="mt-0.5 block truncate text-xs text-charcoal/55">{summary(s)}</span>
          {error && (
            <span role="alert" className="mt-1 block text-xs text-red-700">
              {error}
            </span>
          )}
        </span>
        <span className="hidden shrink-0 text-xs text-charcoal/55 sm:block">{dateTime(s.updated_at)}</span>
        <ArrowRightIcon width={16} height={16} aria-hidden className="shrink-0 text-charcoal/40 transition group-hover:translate-x-0.5 group-hover:text-deep" />
      </Link>
      <button
        type="button"
        onClick={remove}
        disabled={busy}
        aria-busy={busy || undefined}
        aria-label={`Delete ${title(s)}, ${dateTime(s.updated_at)}`}
        title="Delete conversation"
        className="shrink-0 rounded-lg p-2 text-charcoal/45 transition hover:bg-red-50 hover:text-red-700 focus:outline-none focus-visible:ring-4 focus-visible:ring-red-200 disabled:cursor-wait"
      >
        {busy ? (
          <span aria-hidden className="block h-[18px] w-[18px] animate-spin rounded-full border-2 border-red-600 border-t-transparent" />
        ) : (
          <TrashIcon width={18} height={18} aria-hidden />
        )}
      </button>
    </li>
  );
}
