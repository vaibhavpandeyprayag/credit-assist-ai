import { lazy, Suspense, useEffect, useState } from "react";
import type { Citation } from "../../types";
import HoverCard from "../ui/HoverCard";

// The markdown renderer is only downloaded the first time a preview opens.
const Markdown = lazy(() => import("../ui/Markdown"));

type LoadChunk = (chunkId: string) => Promise<void>;

/** Chunk text without the "[Document title]" line the chunker puts first (the card header shows the title). */
const forMarkdown = (text: string) => text.replace(/^\[[^\]\n]+\]\s*\n/, "");

const where = (c: Citation) =>
  [c.section, c.page != null ? `p. ${c.page}` : null].filter(Boolean).join(" · ");

const NOTE = "text-xs text-charcoal/60";

/** Card body. Shows the cached text, or fetches it the first time the card opens. */
function SourcePreview({ citation: c, onLoadChunk }: { citation: Citation; onLoadChunk: LoadChunk }) {
  const [error, setError] = useState("");
  const [attempt, setAttempt] = useState(0);

  useEffect(() => {
    if (c.text !== undefined) return; // already in the chat's messages
    let active = true;
    setError("");
    onLoadChunk(c.chunk_id).catch((err) => {
      if (active) setError(err instanceof Error ? err.message : "Could not load this passage.");
    });
    return () => {
      active = false;
    };
  }, [c.chunk_id, c.text, onLoadChunk, attempt]);

  return (
    <>
      <div className="mb-2 border-b border-line pb-2">
        <p className="font-semibold text-charcoal">{c.source}</p>
        {where(c) && <p className={NOTE}>{where(c)}</p>}
      </div>
      {c.text !== undefined ? (
        <Suspense fallback={<p className={NOTE}>Loading preview...</p>}>
          <Markdown>{forMarkdown(c.text)}</Markdown>
        </Suspense>
      ) : error ? (
        <p role="alert" className="text-xs text-red-700">
          {error}{" "}
          <button type="button" onClick={() => setAttempt((n) => n + 1)} className="font-semibold underline">
            Retry
          </button>
        </p>
      ) : (
        <p role="status" className={NOTE}>
          Loading passage...
        </p>
      )}
    </>
  );
}

interface CitationsProps {
  citations: Citation[];
  onLoadChunk: LoadChunk;
}

/** Sources under an answer, as chips. Hover, focus or tap a chip to preview the passage. */
export default function Citations({ citations, onLoadChunk }: CitationsProps) {
  if (!citations.length) return null;

  return (
    <div className="mt-2">
      <p className="mb-1.5 text-xs font-semibold uppercase tracking-wide text-charcoal/50">Sources</p>
      <ul className="flex flex-wrap gap-1.5">
        {citations.map((c) => (
          <li key={c.ref} className="max-w-full">
            <HoverCard
              label={`Source ${c.ref}: ${c.source}`}
              trigger={(props) => (
                <button
                  type="button"
                  {...props}
                  className="inline-flex max-w-full items-center gap-1.5 rounded-full border border-line bg-white py-1 pl-1 pr-3 text-xs text-charcoal transition hover:border-primary hover:bg-primary/5 focus:outline-none focus-visible:ring-2 focus-visible:ring-primary/40 aria-expanded:border-primary aria-expanded:bg-primary/5"
                >
                  <span className="flex h-5 min-w-5 shrink-0 items-center justify-center rounded-full bg-primary/10 px-1 text-[11px] font-semibold text-deep">
                    {c.ref}
                  </span>
                  <span className="truncate font-medium">{c.source}</span>
                  {c.page != null && <span className="shrink-0 text-charcoal/60">· p. {c.page}</span>}
                </button>
              )}
            >
              {() => <SourcePreview citation={c} onLoadChunk={onLoadChunk} />}
            </HoverCard>
          </li>
        ))}
      </ul>
    </div>
  );
}
