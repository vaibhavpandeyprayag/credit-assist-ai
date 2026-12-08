import { useCallback, useEffect, useRef } from "react";
import { CloseIcon } from "../components/icons";
import { CARD, ErrorNotice, Skeleton, useLoad } from "../components/ui/common";
import { getUploadContent } from "./api";

/** An uploaded file in a modal: a PDF in a frame, an image as is. Escape or the backdrop closes it. */
export default function FileModal({ f, onClose }: { f: { file_id: string; name: string; type: string }; onClose: () => void }) {
  const fetcher = useCallback(
    (signal: AbortSignal) => getUploadContent(f.file_id, signal).then((blob) => URL.createObjectURL(blob)),
    [f.file_id],
  );
  const { load, reload } = useLoad(fetcher);
  const url = load.state === "ready" ? load.data : null;
  const closeRef = useRef<HTMLButtonElement>(null);

  useEffect(() => () => void (url && URL.revokeObjectURL(url)), [url]);
  useEffect(() => {
    const opener = document.activeElement as HTMLElement | null;
    closeRef.current?.focus();
    const onKey = (e: KeyboardEvent) => e.key === "Escape" && onClose();
    document.addEventListener("keydown", onKey);
    const overflow = document.body.style.overflow;
    document.body.style.overflow = "hidden";
    return () => {
      document.removeEventListener("keydown", onKey);
      document.body.style.overflow = overflow;
      opener?.focus();
    };
  }, [onClose]);

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center p-2 sm:p-6" role="dialog" aria-modal="true" aria-labelledby="file-modal-title">
      <button type="button" aria-label="Close" tabIndex={-1} className="absolute inset-0 bg-charcoal/50 backdrop-blur-sm" onClick={onClose} />
      <div className={CARD + " relative flex h-full max-h-[92vh] w-full max-w-5xl flex-col overflow-hidden"}>
        <header className="flex items-center justify-between gap-3 border-b border-line/60 px-4 py-2.5">
          <h2 id="file-modal-title" className="min-w-0 truncate text-sm font-semibold text-charcoal" title={f.name}>
            {f.name}
          </h2>
          <div className="flex shrink-0 items-center gap-1">
            {url && (
              <a
                href={url}
                target="_blank"
                rel="noopener noreferrer"
                className="rounded-lg px-2.5 py-1.5 text-xs font-semibold text-deep hover:underline focus:outline-none focus-visible:ring-4 focus-visible:ring-primary/25"
              >
                Open in new tab
              </a>
            )}
            <button
              ref={closeRef}
              type="button"
              onClick={onClose}
              aria-label="Close file viewer"
              className="rounded-lg p-2 text-charcoal/60 transition hover:bg-surface hover:text-deep focus:outline-none focus-visible:ring-4 focus-visible:ring-primary/25"
            >
              <CloseIcon width={18} height={18} aria-hidden />
            </button>
          </div>
        </header>
        <div className="min-h-0 flex-1 bg-surface/60">
          {load.state === "loading" && <Skeleton className="m-4 h-[calc(100%-2rem)]" />}
          {load.state === "error" && (
            <div className="p-4">
              <ErrorNotice message={load.message} onRetry={reload} />
            </div>
          )}
          {url &&
            (f.type === "Image" ? (
              <div className="flex h-full items-center justify-center overflow-auto p-4">
                <img src={url} alt={f.name} className="max-h-full max-w-full object-contain" />
              </div>
            ) : (
              <iframe src={url} title={f.name} className="h-full w-full border-0" />
            ))}
        </div>
      </div>
    </div>
  );
}
