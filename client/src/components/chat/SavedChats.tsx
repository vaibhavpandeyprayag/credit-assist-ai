import { useCallback, useEffect, useId, useState } from "react";
import { deleteChat, listChats, renameChat } from "../../api";
import { CORPUS_REINDEXED_EVENT, emitChatsChanged, onChatsChanged } from "../../events";
import type { ChatSummary } from "../../types";
import { ChevronDownIcon } from "../icons";
import SavedChatItem from "./SavedChatItem";

interface SavedChatsProps {
  basePath: string; // a chat opens at `${basePath}/<id>`
}

const NOTE = "px-3 py-2 text-xs text-white/50";

/** Collapsible "Saved chats" list for the signed-in user's chats. */
export default function SavedChats({ basePath }: SavedChatsProps) {
  const [open, setOpen] = useState(true);
  const [chats, setChats] = useState<ChatSummary[]>([]);
  const [state, setState] = useState<"loading" | "ready" | "error">("loading");
  const listId = useId();

  const load = useCallback(() => {
    listChats()
      .then((c) => {
        setChats(c);
        setState("ready");
      })
      .catch(() => setState("error"));
  }, []);

  // Load once, then refresh whenever a chat is saved, renamed or deleted, or a re-index wipes them.
  useEffect(() => {
    load();
    const unsubscribe = onChatsChanged(load);
    window.addEventListener(CORPUS_REINDEXED_EVENT, load);
    return () => {
      unsubscribe();
      window.removeEventListener(CORPUS_REINDEXED_EVENT, load);
    };
  }, [load]);

  async function rename(id: string, title: string) {
    const saved = await renameChat(id, title);
    emitChatsChanged({ type: "renamed", id, title: saved.title });
  }

  async function remove(id: string) {
    await deleteChat(id);
    emitChatsChanged({ type: "deleted", id });
  }

  return (
    <section className="mt-4 border-t border-white/10 pt-3">
      <button
        type="button"
        onClick={() => setOpen((o) => !o)}
        aria-expanded={open}
        aria-controls={listId}
        className="flex w-full items-center justify-between rounded-lg px-3 py-2 text-xs font-semibold uppercase tracking-wide text-white/60 transition hover:bg-white/10 hover:text-white focus:outline-none focus:ring-2 focus:ring-primary"
      >
        <span>Saved chats{state === "ready" && ` (${chats.length})`}</span>
        <ChevronDownIcon
          width={16}
          height={16}
          className={"transition-transform " + (open ? "rotate-180" : "")}
        />
      </button>

      <nav id={listId} aria-label="Saved chats" hidden={!open} className="mt-1">
        {state === "loading" && chats.length === 0 && <p className={NOTE}>Loading...</p>}
        {state === "error" && (
          <p className={NOTE}>
            Could not load saved chats.{" "}
            <button type="button" onClick={load} className="underline hover:text-white">
              Retry
            </button>
          </p>
        )}
        {state === "ready" && chats.length === 0 && <p className={NOTE}>No saved chats yet.</p>}

        {chats.length > 0 && (
          <ul className="space-y-0.5">
            {chats.map((c) => (
              <SavedChatItem
                key={c.id}
                chat={c}
                to={`${basePath}/${c.id}`}
                onRename={(title) => rename(c.id, title)}
                onDelete={() => remove(c.id)}
              />
            ))}
          </ul>
        )}
      </nav>
    </section>
  );
}
