import { SaveIcon } from "../icons";

interface ChatHeaderProps {
  title: string | null;
  isSaved: boolean;
  dirty: boolean;
  saving: boolean;
  hasMessages: boolean;
  canSave: boolean;
  error: string;
  onSave: () => void;
}

function statusText({ isSaved, dirty, saving, hasMessages }: ChatHeaderProps): string {
  if (saving) return "Saving...";
  if (isSaved) return dirty ? "Unsaved changes" : "Saved";
  return hasMessages ? "Not saved yet" : "";
}

/** Chat title, save state and the Save / Update button. */
export default function ChatHeader(props: ChatHeaderProps) {
  const { title, isSaved, canSave, error, onSave } = props;
  const status = statusText(props);

  return (
    <header className="flex items-center justify-between gap-3 border-b border-line bg-white px-4 py-2.5 sm:px-6">
      <div className="min-w-0">
        <h1 className="truncate text-sm font-semibold text-charcoal">{title ?? "New chat"}</h1>
        <div aria-live="polite" className="min-h-4 truncate text-xs">
          {error ? (
            <span role="alert" className="text-red-700">
              {error}
            </span>
          ) : (
            <span className="text-charcoal/60">{status}</span>
          )}
        </div>
      </div>

      <button
        type="button"
        onClick={onSave}
        disabled={!canSave}
        className="inline-flex shrink-0 items-center gap-2 rounded-lg border border-primary px-3 py-1.5 text-sm font-semibold text-primary transition hover:bg-primary hover:text-white focus:outline-none focus:ring-4 focus:ring-primary/20 disabled:cursor-not-allowed disabled:border-line disabled:text-charcoal/40 disabled:hover:bg-transparent"
      >
        <SaveIcon width={16} height={16} />
        {isSaved ? "Update chat" : "Save chat"}
      </button>
    </header>
  );
}
