import { useCallback, useEffect, useRef, useState } from "react";
import { runExtraction } from "../api";
import type { DocumentExtraction, ExtractionState, FieldValue, Product, TraceStep } from "../types";

const isAbort = (err: unknown) => err instanceof DOMException && err.name === "AbortError";

export interface ExtractionSummary {
  kind: "ok" | "error";
  text: string;
}

function summarise(results: DocumentExtraction[]): ExtractionSummary {
  const review = results.filter((r) => r.status === "needs_review" || r.status === "error").length;
  const done = results.filter((r) => r.status === "extracted").length;
  if (review) return { kind: "error", text: `Documents checked: ${done} extracted, ${review} need review. See the details under each document.` };
  return { kind: "ok", text: `Documents checked: all ${done} extracted.` };
}

/** Runs the Document Agent on the form's documents and tracks each document's state. */
export function useExtraction(product: Product | null) {
  const [states, setStates] = useState<Record<string, ExtractionState>>({});
  const [running, setRunning] = useState(false);
  const [summary, setSummary] = useState<ExtractionSummary | null>(null);
  const [trace, setTrace] = useState<TraceStep[]>([]);
  const pending = useRef<AbortController | null>(null);

  useEffect(() => () => pending.current?.abort(), []);

  const run = useCallback(
    async (values: Record<string, FieldValue>) => {
      if (!product) return;
      const files: Record<string, File[]> = {};
      const typed: Record<string, unknown> = {};
      for (const [key, v] of Object.entries(values)) {
        if (Array.isArray(v)) files[key] = v;
        else typed[key] = v;
      }

      pending.current?.abort();
      const ctrl = new AbortController();
      pending.current = ctrl;
      setRunning(true);
      setSummary(null);
      // Show progress at once under every document that was provided; events then refine it.
      const provided = product.documents.filter((d) => {
        const v = values[d.key];
        return Array.isArray(v) ? v.length > 0 : v !== undefined && v !== "" && v !== false;
      });
      setStates(Object.fromEntries(provided.map((d) => [d.key, { status: "processing" } as ExtractionState])));
      const results: Record<string, DocumentExtraction> = {};

      try {
        await runExtraction(
          product.code,
          files,
          typed,
          (event) => {
            if (event.type === "queued" || event.type === "retry") {
              const status = event.type === "queued" ? "processing" : "retrying";
              setStates((s) => ({ ...s, ...Object.fromEntries(event.keys.map((k) => [k, { status, result: results[k] }])) }));
            } else if (event.type === "result") {
              results[event.key] = event.result;
              setStates((s) => ({ ...s, [event.key]: { status: "result", result: event.result } }));
            } else if (event.type === "done") {
              setTrace(event.trace);
              setSummary(summarise(Object.values(results)));
            } else if (event.type === "error") {
              setSummary({ kind: "error", text: event.message });
            }
          },
          ctrl.signal,
        );
      } catch (err) {
        if (isAbort(err)) return;
        setSummary({ kind: "error", text: err instanceof Error ? err.message : "The document check failed." });
        setStates((s) => Object.fromEntries(Object.entries(s).filter(([, st]) => st.status === "result")));
      } finally {
        if (pending.current === ctrl) {
          pending.current = null;
          setRunning(false);
        }
      }
    },
    [product],
  );

  /** A changed document's old result no longer applies. */
  const clear = useCallback((key: string) => {
    setStates((s) => {
      if (!(key in s)) return s;
      const next = { ...s };
      delete next[key];
      return next;
    });
  }, []);

  /** Stop any run and forget every result (another product was chosen). */
  const reset = useCallback(() => {
    pending.current?.abort();
    pending.current = null;
    setRunning(false);
    setStates({});
    setSummary(null);
    setTrace([]);
  }, []);

  return { states, running, summary, trace, run, clear, reset };
}
