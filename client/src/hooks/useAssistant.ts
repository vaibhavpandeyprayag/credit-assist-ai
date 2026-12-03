import { useCallback, useEffect, useRef, useState } from "react";
import { getChatSession, streamChat, uploadFiles, type ChatEvent } from "../api";
import type { Action, Block, ChatMessage, SavedMessage, Why } from "../types";

const SESSION_KEY = "credit-assist-session";

/** The conversation to show: the one asked for (resumed), else this tab's current one, else a new one.
 *  `fresh` is true only for a new id, which has nothing saved on the server yet. */
function openSession(resume?: string): { id: string; fresh: boolean } {
  if (resume) {
    sessionStorage.setItem(SESSION_KEY, resume);
    return { id: resume, fresh: false };
  }
  const current = sessionStorage.getItem(SESSION_KEY);
  if (current) return { id: current, fresh: false };
  const id = crypto.randomUUID().replace(/-/g, "");
  sessionStorage.setItem(SESSION_KEY, id);
  return { id, fresh: true };
}

/** Forget the current conversation; the next chat screen starts a new session. */
export function startNewChat(): void {
  sessionStorage.removeItem(SESSION_KEY);
}

/** A conversation was deleted: if it is this tab's current one, the next chat screen starts a new session. */
export function forgetChat(sessionId: string): void {
  if (sessionStorage.getItem(SESSION_KEY) === sessionId) startNewChat();
}

const GREETING: ChatMessage = {
  id: 0,
  role: "assistant",
  text: "Hi, I'm Credit Assist. Ask me anything about our loan policies, or apply for a loan here in the chat.",
  blocks: [{ type: "buttons", buttons: [{ label: "Apply for a loan", action: { type: "start_application", label: "Apply for a loan" } }] }],
};

const errorText = (err: unknown, fallback: string) => (err instanceof Error && err.message ? err.message : fallback);

/** Add a block to the latest reply; a block with an id already on screen (e.g. a status line) is updated in place. */
function addBlock(all: ChatMessage[], block: Block): ChatMessage[] {
  if (block.id && all.some((m) => m.blocks.some((b) => b.id === block.id))) {
    return all.map((m) => ({ ...m, blocks: m.blocks.map((b) => (b.id === block.id ? block : b)) }));
  }
  const i = all.length - 1;
  if (i < 0 || all[i].role !== "assistant") return all;
  return [...all.slice(0, i), { ...all[i], blocks: [...all[i].blocks, block] }];
}

/** A reply has ended: a status line still marked busy will not be updated any more. */
function stopBusy(all: ChatMessage[]): ChatMessage[] {
  const busy = (b: Block) => b.type === "status" && b.state === "busy";
  if (!all.some((m) => m.blocks.some(busy))) return all;
  return all.map((m) => ({ ...m, blocks: m.blocks.map((b) => (busy(b) ? { ...b, state: "error", label: `${b.label} stopped` } : b)) }));
}

/** Rebuild the screen from the saved transcript, the same way the live events built it. */
function restore(saved: SavedMessage[]): ChatMessage[] {
  let all: ChatMessage[] = [GREETING];
  for (const m of saved) {
    const why = m.why ?? null;
    all = [...all, { id: all.length, role: m.role, text: m.text ?? "", blocks: [], ...(m.role === "assistant" ? { why: why?.error ? null : why, error: !!why?.error } : {}) }];
    for (const b of m.blocks ?? []) all = addBlock(all, b);
  }
  return stopBusy(all);
}

/** The whole conversation: sending text and widget actions, streaming replies, uploads.
 *  `resume` opens a saved conversation; otherwise this tab's current one is reloaded from the server. */
export function useAssistant(resume?: string) {
  const [opened] = useState(() => openSession(resume));
  const [messages, setMessages] = useState<ChatMessage[]>([GREETING]);
  const [busy, setBusy] = useState(!opened.fresh);
  const [loading, setLoading] = useState(!opened.fresh);
  const nextId = useRef(1);
  const session = useRef(opened.id);
  const pending = useRef<AbortController | null>(null);

  useEffect(() => () => pending.current?.abort(), []);

  // Load what was already said in this conversation, so it can be continued.
  useEffect(() => {
    if (opened.fresh) return;
    const ctrl = new AbortController();
    getChatSession(opened.id, ctrl.signal)
      .then((r) => {
        const restored = restore(r.messages);
        nextId.current = restored.length;
        setMessages(restored);
      })
      .catch((err) => {
        if (ctrl.signal.aborted) return;
        setMessages((all) => [...all, { id: nextId.current++, role: "assistant", text: errorText(err, "Could not open this conversation."), blocks: [], error: true }]);
      })
      .finally(() => {
        if (ctrl.signal.aborted) return;
        setLoading(false);
        setBusy(false);
      });
    return () => ctrl.abort();
  }, [opened]);

  const push = (m: Omit<ChatMessage, "id">) => setMessages((all) => [...all, { ...m, id: nextId.current++ }]);

  const updateLast = (fn: (m: ChatMessage) => ChatMessage) =>
    setMessages((all) => {
      const i = all.length - 1;
      if (i < 0 || all[i].role !== "assistant") return all;
      return [...all.slice(0, i), fn(all[i])];
    });

  const onEvent = useCallback(({ event, data }: ChatEvent) => {
    if (event === "message") {
      setMessages((all) => [...all, { id: nextId.current++, role: "assistant", text: "", blocks: [] }]);
    } else if (event === "token") {
      updateLast((m) => ({ ...m, text: m.text + String(data.delta ?? "") }));
    } else if (event === "block") {
      const block = data.block as Block;
      setMessages((all) => addBlock(all, block));
    } else if (event === "why") {
      const why = data as Why;
      updateLast((m) => ({ ...m, why: why.error ? m.why : why, error: why.error || m.error }));
    } else if (event === "error") {
      setMessages((all) => [
        ...all,
        { id: nextId.current++, role: "assistant", text: String(data.message ?? "Something went wrong."), blocks: [], error: true },
      ]);
    }
  }, []);

  const run = useCallback(
    async (input: { message?: string; action?: Action }, shown: string) => {
      if (pending.current) return;
      push({ role: "user", text: shown, blocks: [] });
      setBusy(true);
      const ctrl = new AbortController();
      pending.current = ctrl;
      try {
        await streamChat(session.current, input, onEvent, ctrl.signal);
      } catch (err) {
        if (!(err instanceof DOMException && err.name === "AbortError")) {
          push({ role: "assistant", text: errorText(err, "Something went wrong. Please try again."), blocks: [], error: true });
        }
      } finally {
        pending.current = null;
        setBusy(false);
        setMessages(stopBusy);
      }
    },
    [onEvent],
  );

  const send = useCallback((text: string) => run({ message: text }, text), [run]);
  const act = useCallback((action: Action) => run({ action }, action.label), [run]);

  const upload = useCallback(
    async (files: File[]) => {
      if (!files.length || pending.current) return;
      setBusy(true);
      try {
        const result = await uploadFiles(session.current, files);
        for (const e of result.errors) push({ role: "assistant", text: e.message, blocks: [], error: true });
        setBusy(false);
        if (result.files.length) {
          const names = result.files.map((f) => f.name).join(", ");
          await act({ type: "files_uploaded", file_ids: result.files.map((f) => f.file_id), label: `Uploaded ${names}` });
        }
      } catch (err) {
        push({ role: "assistant", text: errorText(err, "The upload failed. Please try again."), blocks: [], error: true });
        setBusy(false);
      }
    },
    [act],
  );

  return { messages, busy, loading, send, act, upload };
}
