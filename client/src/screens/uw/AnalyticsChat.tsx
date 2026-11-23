import { useEffect, useRef } from "react";
import ChatComposer from "../../components/chat/ChatComposer";
import MessageBubble, { Avatar, TypingIndicator } from "../../components/chat/MessageBubble";
import { useAnalyticsChat } from "../../hooks/useAnalyticsChat";

// The same column as the breadcrumb and tabs above it, so the page lines up.
const COLUMN = "mx-auto w-full max-w-6xl px-5 sm:px-8";

const noop = () => undefined;

/** The Underwriter's Analytics tab: a chat about one submitted application, laid out like the assistant chat. */
export default function AnalyticsChat({ number, onDecided }: { number: string; onDecided?: () => void }) {
  const chat = useAnalyticsChat(number, onDecided);
  const scroller = useRef<HTMLDivElement>(null);
  const last = chat.messages[chat.messages.length - 1];
  const streaming = chat.busy && last?.role === "assistant" && last.text.length > 0;
  // The greeting's suggested prompts stay usable; other widgets (a decision card) only in the latest reply.
  const lastUser = chat.messages.map((m) => m.role).lastIndexOf("user");

  // Keep the newest message in view as it streams.
  useEffect(() => {
    const el = scroller.current;
    el?.scrollTo({ top: el.scrollHeight, behavior: "smooth" });
  }, [chat.messages.length, last?.text.length, chat.busy]);

  return (
    <div className="flex min-h-0 flex-1 flex-col">
      <header className="border-y border-line/70 bg-white">
        <div className={COLUMN + " flex items-start gap-3 py-3"}>
          <Avatar />
          <div className="min-w-0 flex-1">
            <h2 className="text-base font-bold text-charcoal">Analytics assistant</h2>
            <p className="text-xs text-charcoal/60">Answers from this application's data and the analysis policy · {number}</p>
          </div>
        </div>
      </header>

      <div ref={scroller} className="relative min-h-0 flex-1 overflow-y-auto">
        <div className={COLUMN + " space-y-5 py-6"} role="log" aria-live="polite" aria-label="Analytics conversation">
          {chat.messages.map((m, i) => (
            <MessageBubble key={m.id} message={m} active={!chat.busy && (i === 0 || i > lastUser)} act={chat.act} upload={noop} />
          ))}
          {chat.busy && !streaming && <TypingIndicator />}
        </div>
      </div>

      <div className={COLUMN + " pb-4 pt-2"}>
        <ChatComposer onSend={chat.send} disabled={chat.busy} placeholder="Ask about this application..." />
      </div>
    </div>
  );
}
