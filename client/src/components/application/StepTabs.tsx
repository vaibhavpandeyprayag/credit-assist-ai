import { useRef, type KeyboardEvent } from "react";

export interface StepTab {
  id: string;
  label: string;
}

interface StepTabsProps {
  steps: StepTab[];
  current: number;
  reachable: (i: number) => boolean; // a later step opens once the earlier ones are complete
  complete: (i: number) => boolean;
  onSelect: (i: number) => void;
}

export const tabId = (id: string) => `step-tab-${id}`;
export const panelId = (id: string) => `step-panel-${id}`;

/** The application's sections as tabs. Arrow keys move between the tabs that are open. */
export default function StepTabs({ steps, current, reachable, complete, onSelect }: StepTabsProps) {
  const refs = useRef<(HTMLButtonElement | null)[]>([]);

  function onKeyDown(e: KeyboardEvent) {
    const open = steps.map((_, i) => i).filter(reachable);
    const at = open.indexOf(current);
    const next =
      e.key === "ArrowRight" ? open[(at + 1) % open.length]
        : e.key === "ArrowLeft" ? open[(at - 1 + open.length) % open.length]
          : e.key === "Home" ? open[0]
            : e.key === "End" ? open[open.length - 1]
              : undefined;
    if (next === undefined) return;
    e.preventDefault();
    onSelect(next);
    refs.current[next]?.focus();
  }

  return (
    <div className="overflow-x-auto rounded-2xl border border-line bg-white p-2 shadow-sm">
      <div role="tablist" aria-label="Application steps" className="flex min-w-max gap-1" onKeyDown={onKeyDown}>
        {steps.map((s, i) => {
          const selected = i === current;
          const open = reachable(i);
          const done = complete(i) && !selected;
          return (
            <button
              key={s.id}
              ref={(el) => (refs.current[i] = el)}
              type="button"
              role="tab"
              id={tabId(s.id)}
              aria-controls={panelId(s.id)}
              aria-selected={selected}
              aria-disabled={!open || undefined}
              tabIndex={selected ? 0 : -1}
              onClick={() => open && onSelect(i)}
              className={
                "flex flex-1 items-center gap-2 rounded-xl px-3 py-2 text-sm font-medium transition focus:outline-none focus-visible:ring-4 focus-visible:ring-primary/30 " +
                (selected
                  ? "bg-primary text-white shadow-sm"
                  : open
                    ? "text-charcoal hover:bg-primary/10"
                    : "cursor-not-allowed text-charcoal/40")
              }
            >
              <span
                aria-hidden
                className={
                  "flex h-6 w-6 shrink-0 items-center justify-center rounded-full text-xs font-semibold " +
                  (selected ? "bg-white text-primary" : done ? "bg-emerald-600 text-white" : open ? "bg-primary/10 text-deep" : "bg-line/60 text-charcoal/50")
                }
              >
                {done ? "✓" : i + 1}
              </span>
              <span className="whitespace-nowrap">{s.label}</span>
              {done && <span className="sr-only"> (complete)</span>}
              {!open && <span className="sr-only"> (complete the earlier steps first)</span>}
            </button>
          );
        })}
      </div>
    </div>
  );
}
