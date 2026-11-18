import { useCallback, useEffect, useRef, useState } from "react";
import { checkEligibility } from "../api";
import type { AgentStep, DocumentExtraction, EligibilityResult, FieldValue } from "../types";

const isAbort = (err: unknown) => err instanceof DOMException && err.name === "AbortError";

/** Typed form values only: files were already read by the Document Agent. */
export const typedValues = (values: Record<string, FieldValue>) =>
  Object.fromEntries(Object.entries(values).filter(([, v]) => !Array.isArray(v)));

/** Runs the Policy Agent's eligibility check and follows its steps as they stream in. */
export function useEligibility(productCode: string | null) {
  const [result, setResult] = useState<EligibilityResult | null>(null);
  const [steps, setSteps] = useState<AgentStep[]>([]);
  const [running, setRunning] = useState(false);
  const [error, setError] = useState("");
  const [startedAt, setStartedAt] = useState<number | null>(null);
  const [finishedAt, setFinishedAt] = useState<number | null>(null);
  const pending = useRef<AbortController | null>(null);

  useEffect(() => () => pending.current?.abort(), []);

  const run = useCallback(
    async (values: Record<string, FieldValue>, documents: DocumentExtraction[]) => {
      if (!productCode) return;
      pending.current?.abort();
      const ctrl = new AbortController();
      pending.current = ctrl;
      setRunning(true);
      setError("");
      setResult(null);
      setSteps([]);
      setStartedAt(Date.now());
      setFinishedAt(null);
      try {
        await checkEligibility(
          productCode,
          typedValues(values),
          documents,
          (event) => {
            if (event.type === "step") {
              const step: AgentStep = { id: event.id, label: event.label, status: event.status, detail: event.detail, ms: event.ms };
              // A step arrives as "running", then again as "done": replace it in place.
              setSteps((s) => (s.some((x) => x.id === step.id) ? s.map((x) => (x.id === step.id ? step : x)) : [...s, step]));
            } else if (event.type === "result") {
              setResult(event.result);
            } else {
              setError(event.message);
            }
          },
          ctrl.signal,
        );
      } catch (err) {
        if (isAbort(err)) return;
        setError(err instanceof Error ? err.message : "Could not check eligibility.");
      } finally {
        if (pending.current === ctrl) {
          pending.current = null;
          setRunning(false);
          setFinishedAt(Date.now());
        }
      }
    },
    [productCode],
  );

  /** The application changed: an earlier result no longer applies. */
  const reset = useCallback(() => {
    pending.current?.abort();
    pending.current = null;
    setRunning(false);
    setResult(null);
    setSteps([]);
    setError("");
    setStartedAt(null);
    setFinishedAt(null);
  }, []);

  return { result, steps, running, error, startedAt, finishedAt, run, reset };
}
