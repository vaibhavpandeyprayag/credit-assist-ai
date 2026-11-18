import { useRef, useState, type FormEvent, type KeyboardEvent } from "react";
import { SendIcon } from "../icons";

interface ChatComposerProps {
  onSend: (text: string) => void;
  disabled?: boolean;
}

export default function ChatComposer({ onSend, disabled }: ChatComposerProps) {
  const [value, setValue] = useState("");
  const ref = useRef<HTMLTextAreaElement>(null);

  function submit(e?: FormEvent) {
    e?.preventDefault();
    const text = value.trim();
    if (!text || disabled) return;
    onSend(text);
    setValue("");
    if (ref.current) ref.current.style.height = "auto";
  }

  function handleKeyDown(e: KeyboardEvent<HTMLTextAreaElement>) {
    if (e.key === "Enter" && !e.shiftKey) {
      e.preventDefault();
      submit();
    }
  }

  function autoGrow() {
    const el = ref.current;
    if (!el) return;
    el.style.height = "auto";
    el.style.height = `${Math.min(el.scrollHeight, 160)}px`;
  }

  return (
    <form onSubmit={submit} className="mx-auto w-full max-w-3xl">
      <div className="flex items-end gap-2 rounded-3xl border border-line bg-white p-2 shadow-sm focus-within:border-primary focus-within:ring-4 focus-within:ring-primary/15">
        <label htmlFor="chat-input" className="sr-only">
          Message Credit Assist AI
        </label>
        <textarea
          id="chat-input"
          ref={ref}
          rows={1}
          value={value}
          onChange={(e) => {
            setValue(e.target.value);
            autoGrow();
          }}
          onKeyDown={handleKeyDown}
          placeholder="Ask about a credit policy..."
          className="max-h-40 flex-1 resize-none bg-transparent px-3 py-2 text-[15px] text-charcoal placeholder:text-charcoal/40 focus:outline-none"
        />
        <button
          type="submit"
          disabled={!value.trim() || disabled}
          aria-label="Send message"
          className="flex h-10 w-10 shrink-0 items-center justify-center rounded-full bg-primary text-white transition hover:bg-deep focus:outline-none focus:ring-4 focus:ring-primary/30 disabled:cursor-not-allowed disabled:bg-line"
        >
          <SendIcon />
        </button>
      </div>
      <p className="mt-2 text-center text-xs text-charcoal/60">
        AI-assisted, human decides. Always verify important details.
      </p>
    </form>
  );
}
