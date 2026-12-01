import { useRef, useState, type FormEvent, type KeyboardEvent } from "react";
import { PaperclipIcon, SendIcon } from "../icons";

interface ChatComposerProps {
  onSend: (text: string) => void;
  disabled?: boolean;
  placeholder?: string;
  /** Shows an attach button; called with the chosen files. */
  onAttach?: (files: File[]) => void;
  /** File types the attach button offers, e.g. [".pdf", ".png"]. */
  accept?: string[];
}

export default function ChatComposer({ onSend, disabled, placeholder = "Type a message...", onAttach, accept }: ChatComposerProps) {
  const [value, setValue] = useState("");
  const ref = useRef<HTMLTextAreaElement>(null);
  const fileInput = useRef<HTMLInputElement>(null);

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
    <form onSubmit={submit} className="w-full">
      <div className="flex items-end gap-2 rounded-3xl border border-line bg-white p-2 shadow-sm focus-within:border-primary focus-within:ring-4 focus-within:ring-primary/15">
        {onAttach && (
          <>
            <input
              ref={fileInput}
              type="file"
              multiple
              accept={accept?.join(",")}
              className="sr-only"
              tabIndex={-1}
              aria-hidden
              onChange={(e) => {
                const chosen = Array.from(e.target.files ?? []);
                if (chosen.length) onAttach(chosen);
                e.target.value = "";
              }}
            />
            <button
              type="button"
              onClick={() => fileInput.current?.click()}
              disabled={disabled}
              aria-label="Attach a PDF or image"
              title="Attach a PDF or image"
              className="flex h-10 w-10 shrink-0 items-center justify-center rounded-full text-charcoal/60 transition hover:bg-surface hover:text-deep focus:outline-none focus-visible:ring-4 focus-visible:ring-primary/25 disabled:cursor-not-allowed disabled:opacity-40"
            >
              <PaperclipIcon />
            </button>
          </>
        )}
        <label htmlFor="chat-input" className="sr-only">
          Message Credit Assist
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
          placeholder={placeholder}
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
        AI-assisted. An underwriter makes the final decision.
      </p>
    </form>
  );
}
