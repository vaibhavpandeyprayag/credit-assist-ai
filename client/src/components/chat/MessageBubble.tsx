import type { Action, ChatMessage } from "../../types";
import BlockView from "../blocks/Blocks";
import Why from "../blocks/Why";
import { SparkIcon } from "../icons";
import AnswerText from "./AnswerText";

export const AGENT_NAME = "Credit Assist";
const BUBBLE = "rounded-2xl px-4 py-3 text-[15px] leading-relaxed";

export function Avatar() {
  return (
    <span aria-hidden className="mt-1 flex h-8 w-8 shrink-0 items-center justify-center rounded-full bg-gradient-to-br from-primary to-deep text-white">
      <SparkIcon width={16} height={16} />
    </span>
  );
}

interface Props {
  message: ChatMessage;
  active: boolean;
  act: (action: Action) => void;
  upload: (files: File[]) => void;
}

export default function MessageBubble({ message, active, act, upload }: Props) {
  if (message.role === "user") {
    return (
      <div className="flex justify-end">
        <div className={BUBBLE + " max-w-[85%] whitespace-pre-wrap rounded-br-md bg-primary text-white sm:max-w-[75%] xl:max-w-[60%]"}>
          <span className="sr-only">You: </span>
          {message.text}
        </div>
      </div>
    );
  }
  const tone = message.error ? "border border-red-200 bg-red-50 text-red-700" : "border border-line bg-white text-charcoal";
  return (
    <div className="flex justify-start gap-3">
      <Avatar />
      <div className="min-w-0 max-w-[92%] flex-1 space-y-2 sm:max-w-[85%]">
        {message.text && (
          <div className={BUBBLE + " w-fit max-w-full rounded-bl-md " + tone}>
            <span className="sr-only">{AGENT_NAME}: </span>
            {message.error ? message.text : <AnswerText text={message.text} />}
            <Why why={message.why} />
          </div>
        )}
        {message.blocks.map((b, i) => (
          <BlockView key={i} block={b} active={active} act={act} upload={upload} />
        ))}
      </div>
    </div>
  );
}

export function TypingIndicator() {
  return (
    <div className="flex items-center gap-3" role="status" aria-label={`${AGENT_NAME} is typing`}>
      <Avatar />
      <div className="flex gap-1 rounded-2xl rounded-bl-md border border-line bg-white px-4 py-3">
        {[0, 150, 300].map((d) => (
          <span key={d} className="h-2 w-2 animate-bounce rounded-full bg-charcoal/40" style={{ animationDelay: `${d}ms` }} />
        ))}
      </div>
    </div>
  );
}
