import { lazy, Suspense } from "react";
import type { Message } from "../../types";
import { SparkIcon } from "../icons";
import Citations from "./Citations";

// The markdown renderer loads separately (the chat page preloads it). Until it is
// ready, the answer shows as plain text.
const AnswerText = lazy(() => import("./AnswerText"));

function Avatar() {
  return (
    <span
      aria-hidden
      className="mt-1 flex h-8 w-8 shrink-0 items-center justify-center rounded-full bg-gradient-to-br from-primary to-deep text-white"
    >
      <SparkIcon width={16} height={16} />
    </span>
  );
}

/** Plain-text fallback: [n] markers as superscripts, line breaks kept. */
function PlainAnswer({ text }: { text: string }) {
  return (
    <span className="whitespace-pre-wrap">
      {text.split(/(\[\d+\])/g).map((part, i) => {
        const m = /^\[(\d+)\]$/.exec(part);
        return m ? (
          <sup key={i} className="ml-0.5 rounded bg-primary/10 px-1 text-[11px] font-semibold text-deep">
            <span className="sr-only">source </span>
            {m[1]}
          </sup>
        ) : (
          part
        );
      })}
    </span>
  );
}

const BUBBLE = "rounded-2xl px-4 py-3 text-[15px] leading-relaxed";

interface ChatMessageProps {
  message: Message;
  onLoadChunk: (chunkId: string) => Promise<void>; // fetch a source's text for its preview
}

export default function ChatMessage({ message, onLoadChunk }: ChatMessageProps) {
  if (message.role === "user") {
    return (
      <div className="flex justify-end">
        <div className={BUBBLE + " max-w-[85%] whitespace-pre-wrap rounded-br-md bg-primary text-white sm:max-w-[75%]"}>
          <span className="sr-only">You: </span>
          {message.text}
        </div>
      </div>
    );
  }

  const tone = message.error
    ? "whitespace-pre-wrap border border-red-200 bg-red-50 text-red-700"
    : message.found === false
      ? "border border-dashed border-line bg-white/60 italic text-charcoal/70"
      : "border border-line bg-white text-charcoal";

  return (
    <div className="flex justify-start gap-3">
      <Avatar />
      <div className="min-w-0 max-w-[85%] sm:max-w-[75%]">
        <div className={BUBBLE + " rounded-bl-md " + tone}>
          <span className="sr-only">Assistant: </span>
          {message.error ? (
            message.text
          ) : (
            <Suspense fallback={<PlainAnswer text={message.text} />}>
              <AnswerText text={message.text} />
            </Suspense>
          )}
        </div>
        {message.citations && <Citations citations={message.citations} onLoadChunk={onLoadChunk} />}
      </div>
    </div>
  );
}

export function TypingIndicator() {
  return (
    <div className="flex items-center gap-3" role="status" aria-label="Assistant is typing">
      <Avatar />
      <div className="flex gap-1 rounded-2xl rounded-bl-md border border-line bg-white px-4 py-3">
        {[0, 150, 300].map((d) => (
          <span
            key={d}
            className="h-2 w-2 animate-bounce rounded-full bg-charcoal/40"
            style={{ animationDelay: `${d}ms` }}
          />
        ))}
      </div>
    </div>
  );
}
