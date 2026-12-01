import { useCallback, useEffect, useRef, useState } from "react";
import { streamAnalytics, type AnalyticsTurn, type ChatEvent, type PendingCard } from "../api";
import type { Action, Block, ChatMessage, Why } from "../types";

export const SUGGESTED_PROMPTS = ["Summarize the application", "What needs to be checked?", "Run the policy analysis for this application"];

// The suggested prompts are buttons under the greeting, as "Apply for a loan" is in the assistant chat.
const GREETING: ChatMessage = {
  id: 0,
  role: "assistant",
  text:
    "Hi, I'm the analytics assistant. Ask me about this application: I answer from its saved data and the policy. " +
    "You can also decide here, for example **Approve this application**, **Revert it to the RM because ...** or " +
    "**Reject it because ...**. I'll ask you to confirm before anything is recorded.",
  blocks: [{ type: "buttons", buttons: SUGGESTED_PROMPTS.map((p) => ({ label: p, action: { type: "suggested_prompt", label: p } })) }],
};

const HISTORY_MESSAGES = 6; // the last three exchanges go with each question

/** The decision or allowance card in the latest reply, if nothing has been said since it was shown. */
function pendingCard(messages: ChatMessage[]): PendingCard | undefined {
  const last = messages[messages.length - 1];
  if (!last || last.role !== "assistant") return undefined;
  const card = last.blocks.find((b) => b.type === "decision" || b.type === "allowance");
  if (!card) return undefined;
  return card.type === "decision"
    ? { type: "decision", decision: card.decision, reason: card.reason ?? "" }
    : { type: "allowance", rule_id: card.rule_id, note: card.note ?? "" };
}

/** One application's analytics conversation. It lives in the page only and starts fresh on reload.
 *  `onDecided` runs after a decision is recorded from the chat, so the page can show the new status. */
export function useAnalyticsChat(number: string, onDecided?: () => void) {
  const [messages, setMessages] = useState<ChatMessage[]>([GREETING]);
  const [busy, setBusy] = useState(false);
  const nextId = useRef(1);
  const pending = useRef<AbortController | null>(null);
  const latest = useRef(messages);
  latest.current = messages;
  const decided = useRef(onDecided);
  decided.current = onDecided;

  useEffect(() => () => pending.current?.abort(), []);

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
      updateLast((m) =>
        // A block with an id already in this reply (a status line) is updated in place.
        block.id && m.blocks.some((b) => b.id === block.id)
          ? { ...m, blocks: m.blocks.map((b) => (b.id === block.id ? block : b)) }
          : { ...m, blocks: [...m.blocks, block] },
      );
    } else if (event === "why") {
      updateLast((m) => ({ ...m, why: data as Why }));
    } else if (event === "decided") {
      decided.current?.();
    } else if (event === "error") {
      setMessages((all) => [
        ...all,
        { id: nextId.current++, role: "assistant", text: String(data.message ?? "Something went wrong."), blocks: [], error: true },
      ]);
    }
  }, []);

  const run = useCallback(
    async (input: { message?: string; action?: Action }, shown: string) => {
      if (!shown.trim() || pending.current) return;
      const history: AnalyticsTurn[] = latest.current
        .filter((m) => m.id !== GREETING.id && !m.error && m.text)
        .slice(-HISTORY_MESSAGES)
        .map((m) => ({ role: m.role, text: m.text }));
      // A confirmation card still waiting in the latest reply: a typed "yes" can confirm it.
      const card = input.message ? pendingCard(latest.current) : undefined;
      setMessages((all) => [...all, { id: nextId.current++, role: "user", text: shown, blocks: [] }]);
      setBusy(true);
      const ctrl = new AbortController();
      pending.current = ctrl;
      try {
        await streamAnalytics(number, { ...input, history, pending: card }, onEvent, ctrl.signal);
      } catch (err) {
        if (!(err instanceof DOMException && err.name === "AbortError")) {
          const text = err instanceof Error && err.message ? err.message : "Something went wrong. Please try again.";
          setMessages((all) => [...all, { id: nextId.current++, role: "assistant", text, blocks: [], error: true }]);
        }
      } finally {
        pending.current = null;
        setBusy(false);
      }
    },
    [number, onEvent],
  );

  const send = useCallback((text: string) => run({ message: text.trim() }, text.trim()), [run]);
  const act = useCallback((action: Action) => run({ action }, action.label), [run]);

  return { messages, busy, send, act };
}
