import { useEffect, useRef, type ReactNode } from "react";
import ChatComposer from "../../components/chat/ChatComposer";
import MessageBubble, { TypingIndicator } from "../../components/chat/MessageBubble";
import { ErrorNotice } from "../../components/ui/common";
import { useRevertChat } from "../../hooks/useRevertChat";

// The same column as the breadcrumb and tabs above it, so the page lines up.
const COLUMN = "mx-auto w-full max-w-6xl px-5 sm:px-8";
const ACCEPT = [".pdf", ".png", ".jpg", ".jpeg"];

/** The Relationship Manager's Action tab on a reverted application: the revert follower asks for what the
 *  underwriter wants, reads typed values and attached PDFs / images, and resubmits the same application. */
export default function RevertChat({
  number,
  onResubmitted,
  intro,
}: {
  number: string;
  onResubmitted?: () => void;
  /** Shown above the conversation and scrolled with it (e.g. the underwriter's remark). */
  intro?: ReactNode;
}) {
  const chat = useRevertChat(number, onResubmitted);
  const scroller = useRef<HTMLDivElement>(null);
  const last = chat.messages[chat.messages.length - 1];
  const streaming = chat.busy && last?.role === "assistant" && last.text.length > 0;
  // Widgets of the latest reply (after the last user message) accept input.
  const lastUser = chat.messages.map((m) => m.role).lastIndexOf("user");
  const open = chat.info?.can_follow_up ?? false;

  useEffect(() => {
    const el = scroller.current;
    el?.scrollTo({ top: el.scrollHeight, behavior: "smooth" });
  }, [chat.messages.length, last?.text.length, last?.blocks.length, chat.busy]);

  return (
    <div className="flex min-h-0 flex-1 flex-col">
      <div ref={scroller} className="relative min-h-0 flex-1 overflow-y-auto">
        {intro && <div className={COLUMN + " pt-2"}>{intro}</div>}
        <div className={COLUMN + " space-y-5 py-6"} role="log" aria-live="polite" aria-label="Revert follow-up conversation">
          {chat.loadError && <ErrorNotice message={chat.loadError} onRetry={() => window.location.reload()} />}
          {chat.messages.map((m, i) => (
            <MessageBubble key={m.id} message={m} active={open && !chat.busy && i > lastUser} act={chat.act} upload={chat.upload} />
          ))}
          {chat.busy && !streaming && <TypingIndicator />}
        </div>
      </div>

      {open && (
        <div className={COLUMN + " pb-4 pt-2"}>
          <ChatComposer
            onSend={chat.send}
            onAttach={chat.upload}
            accept={ACCEPT}
            disabled={chat.busy || !chat.info?.open}
            placeholder="Type the requested values, or attach a document..."
          />
        </div>
      )}
    </div>
  );
}
