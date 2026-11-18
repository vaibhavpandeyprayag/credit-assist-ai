/** Window events that keep separate parts of the UI in sync. */

/** All chunks and all saved chats were replaced by a re-index. */
export const CORPUS_REINDEXED_EVENT = "corpus-reindexed";

/** The API rejected our token (expired, invalid or account disabled). */
export const AUTH_EXPIRED_EVENT = "auth-expired";

// ---------- saved chats ----------
const CHATS_CHANGED_EVENT = "chats-changed";

export type ChatsChange =
  | { type: "saved"; id: string; title: string }
  | { type: "renamed"; id: string; title: string }
  | { type: "deleted"; id: string };

/** Tell the sidebar list and the open chat that a saved chat changed. */
export const emitChatsChanged = (change: ChatsChange) =>
  window.dispatchEvent(new CustomEvent<ChatsChange>(CHATS_CHANGED_EVENT, { detail: change }));

/** Subscribe to saved-chat changes. Returns the unsubscribe function. */
export function onChatsChanged(handler: (change: ChatsChange) => void): () => void {
  const listener = (e: Event) => handler((e as CustomEvent<ChatsChange>).detail);
  window.addEventListener(CHATS_CHANGED_EVENT, listener);
  return () => window.removeEventListener(CHATS_CHANGED_EVENT, listener);
}
