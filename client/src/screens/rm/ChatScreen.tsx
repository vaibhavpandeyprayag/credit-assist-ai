import { useEffect, useRef } from "react";
import ChatComposer from "../../components/chat/ChatComposer";
import MessageBubble, { AGENT_NAME, Avatar, TypingIndicator } from "../../components/chat/MessageBubble";
import { useAssistant } from "../../hooks/useAssistant";

// One column for the header, conversation and composer: wide, with comfortable side margins.
const COLUMN = "mx-auto w-full max-w-[1400px] px-4 sm:px-6 lg:px-10";

/** The assistant chat: policy questions and the application flow. `resume` opens a saved conversation. */
export default function ChatScreen({ resume }: { resume?: string }) {
  const chat = useAssistant(resume);
  const scroller = useRef<HTMLDivElement>(null);
  const last = chat.messages[chat.messages.length - 1];

  // Keep the newest message in view as it streams.
  useEffect(() => {
    const el = scroller.current;
    el?.scrollTo({ top: el.scrollHeight, behavior: "smooth" });
  }, [chat.messages.length, last?.text.length, last?.blocks.length, chat.busy]);

  // Widgets of the latest reply (after the last user message) accept input.
  const lastUser = chat.messages.map((m) => m.role).lastIndexOf("user");
  const streaming = chat.busy && last?.role === "assistant" && last.text.length > 0;

  return (
    <div className="flex h-full flex-col">
      <header className="border-b border-line/70 bg-white">
        <div className={COLUMN + " flex items-start gap-3 py-3"}>
          <Avatar />
          <div className="flex-1">
            <h1 className="text-base font-bold text-charcoal">{AGENT_NAME}</h1>
            <p className="text-xs text-charcoal/60">Loan assistant · answers from our policy documents</p>
          </div>
        </div>
      </header>

      <div ref={scroller} className="relative min-h-0 flex-1 overflow-y-auto">
        <div className={COLUMN + " space-y-5 py-6"} role="log" aria-live="polite" aria-label="Conversation">
          {chat.messages.map((m, i) => (
            <MessageBubble key={m.id} message={m} active={!chat.busy && i > lastUser} act={chat.act} upload={chat.upload} />
          ))}
          {chat.loading && (
            <p role="status" className="flex items-center gap-2 px-1 text-sm text-charcoal/60">
              <span aria-hidden className="h-4 w-4 animate-spin rounded-full border-2 border-primary border-t-transparent" />
              Loading conversation...
            </p>
          )}
          {chat.busy && !chat.loading && !streaming && <TypingIndicator />}
        </div>
      </div>

      <div className={COLUMN + " w-full pb-4 pt-2"}>
        <ChatComposer onSend={chat.send} disabled={chat.busy} placeholder="Ask a question or answer here..." />
      </div>
    </div>
  );
}
