import { useEffect, useId, useState } from "react";
import type { AgentStep } from "../../types";
import { ChevronDownIcon } from "../icons";

interface AgentProgressProps {
  agent: string; // e.g. "Policy Agent"
  steps: AgentStep[];
  running: boolean;
  failed: boolean;
  startedAt: number | null;
  finishedAt: number | null;
}

const seconds = (ms: number) => (ms < 1000 ? `${ms} ms` : `${(ms / 1000).toFixed(1)}s`);

function Spinner({ className = "h-3 w-3" }: { className?: string }) {
  return <span aria-hidden className={`${className} inline-block animate-spin rounded-full border-2 border-primary border-t-transparent`} />;
}

function StepIcon({ status, className = "h-3 w-3" }: { status: AgentStep["status"]; className?: string }) {
  if (status === "running") return <Spinner className={className} />;
  return (
    <span
      aria-hidden
      className={
        `${className} flex items-center justify-center rounded-full text-[8px] font-bold leading-none text-white ` +
        (status === "done" ? "bg-emerald-600" : "bg-red-600")
      }
    >
      {status === "done" ? "✓" : "✗"}
    </span>
  );
}

/** What an agent is doing in the background, step by step. Open while it works, folded when done. */
export default function AgentProgress({ agent, steps, running, failed, startedAt, finishedAt }: AgentProgressProps) {
  const id = useId();
  const [open, setOpen] = useState(true);
  const [now, setNow] = useState(Date.now());

  // Open while running; fold away once it finished cleanly (a failure stays open).
  useEffect(() => {
    setOpen(running || failed);
  }, [running, failed]);

  useEffect(() => {
    if (!running) return;
    const t = window.setInterval(() => setNow(Date.now()), 500);
    return () => window.clearInterval(t);
  }, [running]);

  if (!startedAt) return null;
  const elapsed = (finishedAt ?? now) - startedAt;
  const current = [...steps].reverse().find((s) => s.status === "running");
  const title = running
    ? `${agent} is working · ${seconds(Math.max(elapsed, 0))}`
    : failed
      ? `${agent} stopped after ${seconds(elapsed)}`
      : `${agent} finished in ${seconds(elapsed)} · ${steps.length} steps`;

  return (
    <section className="rounded-xl border border-line bg-white shadow-sm" aria-label={`${agent} progress`}>
      <h3>
        <button
          type="button"
          aria-expanded={open}
          aria-controls={id}
          onClick={() => setOpen((o) => !o)}
          className="flex w-full items-center gap-2 rounded-xl px-3 py-2 text-left transition hover:bg-surface/60 focus:outline-none focus-visible:ring-4 focus-visible:ring-primary/30"
        >
          {running ? <Spinner className="h-3.5 w-3.5" /> : <StepIcon status={failed ? "error" : "done"} className="h-3.5 w-3.5" />}
          <span className="min-w-0 flex-1">
            <span className="block text-xs font-semibold text-charcoal">{title}</span>
            {running && current && <span className="block truncate text-[11px] text-charcoal/60">{current.label}...</span>}
          </span>
          <ChevronDownIcon className={"h-4 w-4 shrink-0 text-charcoal/50 transition " + (open ? "rotate-180" : "")} />
        </button>
      </h3>

      {/* Screen readers hear each new step without the whole list being re-read. */}
      <p className="sr-only" aria-live="polite">
        {running && current ? current.label : ""}
      </p>

      <div id={id} hidden={!open} className="border-t border-line px-3 py-2">
        {steps.length === 0 ? (
          <p className="flex items-center gap-2 text-[11px] text-charcoal/60">
            <Spinner /> Starting...
          </p>
        ) : (
          <ol className="relative space-y-1.5 before:absolute before:bottom-1.5 before:left-[5.5px] before:top-1.5 before:w-px before:bg-line">
            {steps.map((s) => (
              <li key={s.id} className="relative flex gap-2">
                <span className="relative z-10 mt-[3px] flex h-3 w-3 shrink-0 items-center justify-center bg-white">
                  <StepIcon status={s.status} />
                </span>
                <div className="min-w-0 flex-1 leading-snug">
                  <p className="flex flex-wrap items-baseline justify-between gap-x-3 text-xs">
                    <span className={"font-medium " + (s.status === "error" ? "text-red-700" : "text-charcoal")}>
                      {s.label}
                      <span className="sr-only">
                        {s.status === "running" ? " (in progress)" : s.status === "error" ? " (failed)" : " (done)"}
                      </span>
                    </span>
                    {s.ms !== null && <span className="text-[11px] tabular-nums text-charcoal/50">{seconds(s.ms)}</span>}
                  </p>
                  {s.detail && <p className="break-words text-[11px] text-charcoal/60">{s.detail}</p>}
                </div>
              </li>
            ))}
          </ol>
        )}
      </div>
    </section>
  );
}
