import type { Why as WhyData } from "../../types";

/** The policy sources behind a message or a block, shown directly in small text (no expander).
 *  Each source: document · section · page; repeated sources are listed once. */
export default function Why({ why }: { why?: WhyData | null }) {
  const seen = new Set<string>();
  const sources = (why?.citations ?? [])
    .filter((c) => c.source)
    .map((c) => [c.source, c.section, c.page ? `p. ${c.page}` : null].filter(Boolean).join(" · "))
    .filter((s) => !seen.has(s) && seen.add(s));
  if (!sources.length) return null;
  return (
    <p className="mt-2 text-xs leading-relaxed text-charcoal/55">
      <span className="font-medium">Source: </span>
      {sources.join("; ")}
    </p>
  );
}
