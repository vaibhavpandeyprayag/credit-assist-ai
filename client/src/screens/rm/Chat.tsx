import { useEffect, useRef } from "react";
import { useParams } from "react-router-dom";
import ChatComposer from "../../components/chat/ChatComposer";
import ChatEmptyState from "../../components/chat/ChatEmptyState";
import ChatHeader from "../../components/chat/ChatHeader";
import ChatMessage, { TypingIndicator } from "../../components/chat/ChatMessage";
import { useSession } from "../../components/layout/AppShell";
import { RM_CHAT_PATH } from "../../config/chat";
import { useChat } from "../../hooks/useChat";

export default function Chat() {
  const session = useSession();
  const { chatId } = useParams();
  const chat = useChat({ chatId, basePath: RM_CHAT_PATH });
  const scrollerRef = useRef<HTMLDivElement>(null);

  // Start loading the answer formatter now, so the first answer appears formatted.
  useEffect(() => {
    void import("../../components/chat/AnswerText");
  }, []);

  // Keep the newest message in view. Scroll only the message area: scrollIntoView
  // would also scroll the page itself. Depends on the count, not the array, so
  // caching a source's text (which updates messages) does not jump to the bottom.
  useEffect(() => {
    const el = scrollerRef.current;
    el?.scrollTo({ top: el.scrollHeight, behavior: "smooth" });
  }, [chat.messages.length, chat.thinking]);

  return (
    // Cancel AppShell padding so the chat fills the content area exactly (navbar is 4rem).
    // dvh = the visible height, so phone browser toolbars cannot push the page taller.
    <div className="-m-4 flex h-[calc(100dvh-4rem)] sm:-m-6 lg:-m-8">
      <section aria-label="Chat" className="flex min-w-0 flex-1 flex-col bg-surface">
        <ChatHeader
          title={chat.title}
          isSaved={chat.isSaved}
          dirty={chat.dirty}
          saving={chat.saving}
          hasMessages={chat.messages.length > 0}
          canSave={chat.canSave}
          error={chat.error}
          onSave={chat.save}
        />

        {/* `relative` keeps absolutely positioned bits (e.g. screen-reader labels) inside
            the scroll area; without it they stretch the whole page as the chat grows. */}
        <div ref={scrollerRef} className="relative min-h-0 flex-1 overflow-y-auto">
          {chat.loading ? (
            <p role="status" className="py-10 text-center text-sm text-charcoal/60">
              Opening chat...
            </p>
          ) : chat.messages.length === 0 ? (
            <ChatEmptyState name={session.name.split(" ")[0]} onPick={chat.send} />
          ) : (
            <div
              className="mx-auto max-w-3xl space-y-5 px-4 py-6"
              role="log"
              aria-live="polite"
              aria-label="Conversation"
            >
              {chat.messages.map((m) => (
                <ChatMessage key={m.id} message={m} onLoadChunk={chat.loadChunk} />
              ))}
              {chat.thinking && <TypingIndicator />}
            </div>
          )}
        </div>

        <div className="px-4 pb-4 pt-2">
          <ChatComposer onSend={chat.send} disabled={chat.thinking || chat.loading || chat.saving} />
        </div>
      </section>
    </div>
  );
}
