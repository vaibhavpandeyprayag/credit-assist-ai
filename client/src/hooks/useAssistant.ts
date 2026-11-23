import { useCallback, useEffect, useRef, useState } from "react";
import { streamChat, uploadFiles, type ChatEvent } from "../api";
import type { Action, Block, ChatMessage, Why } from "../types";

const SESSION_KEY = "credit-assist-session";

function sessionId(): string {
  let id = sessionStorage.getItem(SESSION_KEY);
  if (!id) {
    id = crypto.randomUUID().replace(/-/g, "");
    sessionStorage.setItem(SESSION_KEY, id);
  }
  return id;
}

/** Forget the current conversation; the next chat screen starts a new session. */
export function startNewChat(): void {
  sessionStorage.removeItem(SESSION_KEY);
}

const GREETING: ChatMessage = {
  id: 0,
  role: "assistant",
  text: "Hi, I'm Credit Assist. Ask me anything about our loan policies, or apply for a loan here in the chat.",
  blocks: [{ type: "buttons", buttons: [{ label: "Apply for a loan", action: { type: "start_application", label: "Apply for a loan" } }] }],
};

const errorText = (err: unknown, fallback: string) => (err instanceof Error && err.message ? err.message : fallback);

/** The whole conversation: sending text and widget actions, streaming replies, uploads. */
export function useAssistant() {
  const [messages, setMessages] = useState<ChatMessage[]>([GREETING]);
  const [busy, setBusy] = useState(false);
  const nextId = useRef(1);
  const session = useRef(sessionId());
  const pending = useRef<AbortController | null>(null);

  useEffect(() => () => pending.current?.abort(), []);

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
      setMessages((all) => {
        // A block with an id already on screen (e.g. a status line) is updated in place.
        if (block.id && all.some((m) => m.blocks.some((b) => b.id === block.id))) {
          return all.map((m) => ({ ...m, blocks: m.blocks.map((b) => (b.id === block.id ? block : b)) }));
        }
        const i = all.length - 1;
        if (i < 0 || all[i].role !== "assistant") return all;
        return [...all.slice(0, i), { ...all[i], blocks: [...all[i].blocks, block] }];
      });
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
        // The reply has ended: a status line still marked busy will not be updated any more.
        setMessages((all) =>
          all.some((m) => m.blocks.some((b) => b.type === "status" && b.state === "busy"))
            ? all.map((m) => ({
                ...m,
                blocks: m.blocks.map((b) => (b.type === "status" && b.state === "busy" ? { ...b, state: "error", label: `${b.label} stopped` } : b)),
              }))
            : all,
        );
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

  return { messages, busy, send, act, upload };
}
