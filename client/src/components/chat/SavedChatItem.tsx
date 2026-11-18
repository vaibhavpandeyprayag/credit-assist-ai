import { useEffect, useId, useRef, useState, type FormEvent, type KeyboardEvent } from "react";
import { Link, useMatch } from "react-router-dom";
import { CHAT_TITLE_MAX_CHARS } from "../../config/chat";
import type { ChatSummary } from "../../types";
import { PencilIcon, TrashIcon } from "../icons";

interface SavedChatItemProps {
  chat: ChatSummary;
  to: string;
  onRename: (title: string) => Promise<void>;
  onDelete: () => Promise<void>;
}

const errorText = (err: unknown, fallback: string) => (err instanceof Error ? err.message : fallback);
const ICON_BTN =
  "flex h-7 w-7 items-center justify-center rounded-md text-white/60 transition hover:bg-white/15 hover:text-white " +
  "focus:outline-none focus-visible:ring-2 focus-visible:ring-primary disabled:opacity-40";

/** One saved chat in the sidebar: open it, rename it inline, or delete it. */
export default function SavedChatItem({ chat, to, onRename, onDelete }: SavedChatItemProps) {
  const active = useMatch(to) !== null;
  const [editing, setEditing] = useState(false);
  const [draft, setDraft] = useState(chat.title);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const inputId = useId();
  const inputRef = useRef<HTMLInputElement>(null);
  const renameBtnRef = useRef<HTMLButtonElement>(null);
  const finished = useRef(false); // Enter or Escape already ended the edit, so ignore the blur that follows
  const refocus = useRef(false); // put focus back on the rename button after a keyboard finish

  useEffect(() => {
    if (editing) inputRef.current?.select();
    else if (refocus.current) {
      refocus.current = false;
      renameBtnRef.current?.focus();
    }
  }, [editing]);

  function startRename() {
    setDraft(chat.title);
    setError("");
    finished.current = false;
    setEditing(true);
  }

  async function commit() {
    if (finished.current) return;
    finished.current = true;
    const title = draft.replace(/\s+/g, " ").trim();
    if (!title || title === chat.title) {
      setEditing(false); // nothing to save
      return;
    }
    setBusy(true);
    try {
      await onRename(title);
      setEditing(false);
    } catch (err) {
      setError(errorText(err, "Could not rename the chat."));
      finished.current = false; // let the user fix it and try again
    } finally {
      setBusy(false);
    }
  }

  function handleSubmit(e: FormEvent) {
    e.preventDefault();
    refocus.current = true;
    void commit();
  }

  function handleKeyDown(e: KeyboardEvent<HTMLInputElement>) {
    if (e.key !== "Escape") return;
    e.preventDefault();
    finished.current = true;
    refocus.current = true;
    setError("");
    setEditing(false);
  }

  async function handleDelete() {
    if (!window.confirm(`Delete "${chat.title}"?\n\nThis cannot be undone.`)) return;
    setBusy(true);
    setError("");
    try {
      await onDelete(); // the list reloads and this row disappears
    } catch (err) {
      setError(errorText(err, "Could not delete the chat."));
      setBusy(false);
    }
  }

  return (
    <li>
      {editing ? (
        <form onSubmit={handleSubmit}>
          <label htmlFor={inputId} className="sr-only">
            Chat name
          </label>
          <input
            id={inputId}
            ref={inputRef}
            autoFocus
            value={draft}
            maxLength={CHAT_TITLE_MAX_CHARS}
            disabled={busy}
            onChange={(e) => setDraft(e.target.value)}
            onKeyDown={handleKeyDown}
            onBlur={() => void commit()}
            aria-describedby={error ? `${inputId}-error` : undefined}
            className="w-full rounded-lg bg-white/10 px-3 py-2 text-sm text-white ring-2 ring-primary focus:outline-none disabled:opacity-60"
          />
        </form>
      ) : (
        <div
          className={
            "group flex items-center rounded-lg transition " +
            (active ? "bg-white/15 text-white" : "text-white/70 hover:bg-white/10 hover:text-white")
          }
        >
          <Link
            to={to}
            title={chat.title}
            aria-current={active ? "page" : undefined}
            className="min-w-0 flex-1 truncate rounded-lg px-3 py-2 text-sm focus:outline-none focus-visible:ring-2 focus-visible:ring-primary"
          >
            {chat.title}
          </Link>
          {/* Always visible on touch screens; on desktop shown on hover or keyboard focus. */}
          <div className="flex shrink-0 gap-0.5 pr-1 lg:opacity-0 lg:group-focus-within:opacity-100 lg:group-hover:opacity-100">
            <button
              ref={renameBtnRef}
              type="button"
              onClick={startRename}
              disabled={busy}
              aria-label={`Rename chat: ${chat.title}`}
              title="Rename"
              className={ICON_BTN}
            >
              <PencilIcon width={15} height={15} />
            </button>
            <button
              type="button"
              onClick={() => void handleDelete()}
              disabled={busy}
              aria-label={`Delete chat: ${chat.title}`}
              title="Delete"
              className={ICON_BTN + " hover:text-red-300"}
            >
              <TrashIcon width={15} height={15} />
            </button>
          </div>
        </div>
      )}
      {error && (
        <p id={`${inputId}-error`} role="alert" className="px-3 pb-1 pt-0.5 text-xs text-red-300">
          {error}
        </p>
      )}
    </li>
  );
}
