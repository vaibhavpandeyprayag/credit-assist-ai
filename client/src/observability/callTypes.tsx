/** The two kinds of model call and their colours, used on every observability page:
 *  blue for the LLM (chat model: structured and streamed calls), amber for the embedding model. */
export const CALL_TYPES = [
  { id: "llm", label: "LLM call", hint: "chat model", border: "border-l-primary", swatch: "bg-primary", text: "text-deep" },
  {
    id: "embedding",
    label: "Embedding model call",
    hint: "policy search and indexing",
    border: "border-l-amber-500",
    swatch: "bg-amber-500",
    text: "text-amber-700",
  },
] as const;

export type CallType = (typeof CALL_TYPES)[number];

/** A call's kind ("chat", "stream", "embedding") or a model's type ("llm", "embedding") to its colours. */
export const typeOf = (kind: string | null | undefined): CallType => CALL_TYPES[kind === "embedding" ? 1 : 0];

/** The colour key, shown above anything coloured by call type. */
export function CallTypeLegend({ className = "" }: { className?: string }) {
  return (
    <ul aria-label="Colour key" className={"flex flex-wrap items-center gap-x-6 gap-y-2 text-xs text-charcoal/70 " + className}>
      {CALL_TYPES.map((t) => (
        <li key={t.id} className="flex items-center gap-2">
          <span aria-hidden className={"h-4 w-1 rounded-full " + t.swatch} />
          <span>
            <span className="font-semibold text-charcoal">{t.label}</span> ({t.hint})
          </span>
        </li>
      ))}
    </ul>
  );
}

/** "● 18  ● 3": how many of a group's calls were LLM and embedding calls, in their colours. */
export function CallSplit({ llm, embedding }: { llm: number; embedding: number }) {
  const parts: [CallType, number][] = [
    [CALL_TYPES[0], llm],
    [CALL_TYPES[1], embedding],
  ];
  return (
    <span className="mt-0.5 flex justify-end gap-2 text-[11px] font-normal text-charcoal/60">
      {parts.map(([t, n]) => (
        <span key={t.id} className="inline-flex items-center gap-1" title={`${n} × ${t.label}`}>
          <span aria-hidden className={"h-1.5 w-1.5 rounded-full " + t.swatch} />
          <span className="sr-only">{t.label}:</span>
          {n}
        </span>
      ))}
    </span>
  );
}
