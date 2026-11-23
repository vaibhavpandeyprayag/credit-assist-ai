import type { Why as WhyData } from "../../types";

/** Policy citations and rule IDs, only inside a "Why?" expander. */
export default function Why({ why }: { why?: WhyData | null }) {
  if (!why || (!why.citations?.length && !why.rules?.length)) return null;
  return (
    <details className="group mt-2 text-xs text-charcoal/70">
      <summary className="inline-flex cursor-pointer select-none items-center gap-1 rounded-full px-2 py-0.5 font-semibold text-deep hover:bg-primary/10 focus:outline-none focus-visible:ring-2 focus-visible:ring-primary/40">
        Why?
      </summary>
      <div className="mt-1.5 space-y-1 rounded-lg border border-line bg-surface/60 p-2.5">
        {why.rules?.length ? (
          <p>
            <span className="font-semibold">Policy items: </span>
            {why.rules.join(", ")}
          </p>
        ) : null}
        {why.citations?.length ? (
          <ul className="space-y-0.5">
            {why.citations.map((c, i) => (
              <li key={i}>
                <span className="font-medium text-charcoal">{c.source}</span>
                {c.section ? ` · ${c.section}` : ""}
                {c.page ? ` · p. ${c.page}` : ""}
              </li>
            ))}
          </ul>
        ) : null}
      </div>
    </details>
  );
}
