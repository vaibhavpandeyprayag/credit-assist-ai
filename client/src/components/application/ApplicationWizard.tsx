import { useEffect, useRef, useState, type ReactNode } from "react";
import { submitApplication } from "../../api";
import { ELIGIBILITY_PRODUCTS } from "../../config/eligibility";
import { typedValues, useEligibility } from "../../hooks/useEligibility";
import { useExtraction } from "../../hooks/useExtraction";
import { emptyValue, fieldId, formatBytes, groupDocuments, isProvided, validate } from "../../lib/documents";
import type { DocumentExtraction, FieldValue, Product, ProductDocument, SubmittedApplication } from "../../types";
import AgentProgress from "./AgentProgress";
import DocumentField from "./DocumentField";
import EligibilityPanel from "./EligibilityPanel";
import ExtractionPanel from "./ExtractionPanel";
import StepTabs, { panelId, tabId, type StepTab } from "./StepTabs";
import SubmittedDialog from "./SubmittedDialog";

const STEPS: StepTab[] = [
  { id: "product", label: "Product" },
  { id: "loan", label: "Loan details" },
  { id: "documents", label: "Documents" },
  { id: "extraction", label: "Extraction" },
  { id: "eligibility", label: "Eligibility" },
];
const [PRODUCT, LOAN, DOCUMENTS, EXTRACTION, ELIGIBILITY] = [0, 1, 2, 3, 4];

const PRIMARY =
  "rounded-xl bg-primary px-6 py-3 font-semibold text-white shadow-lg shadow-primary/30 transition hover:bg-deep focus:outline-none focus:ring-4 focus:ring-primary/30 disabled:cursor-not-allowed disabled:opacity-60";
const SECONDARY =
  "rounded-xl border border-line bg-white px-5 py-3 font-semibold text-charcoal transition hover:border-primary focus:outline-none focus:ring-4 focus:ring-primary/30 disabled:cursor-not-allowed disabled:opacity-60";

type Banner = { kind: "error" | "ok"; text: string } | null;
type Submit = { state: "idle" | "sending" } | { state: "error"; message: string } | { state: "done"; app: SubmittedApplication };

function Message({ banner }: { banner: Banner }) {
  if (!banner) return null;
  return (
    <p
      role={banner.kind === "error" ? "alert" : "status"}
      className={
        "rounded-xl border px-4 py-3 text-sm " +
        (banner.kind === "error" ? "border-red-200 bg-red-50 text-red-700" : "border-primary/30 bg-primary/10 text-deep")
      }
    >
      {banner.text}
    </p>
  );
}

interface ApplicationWizardProps {
  productStep: ReactNode; // product choice (and its loading state), rendered by the page
  product: Product | null; // null until a product is chosen and loaded
  values: Record<string, FieldValue>;
  onChange: (key: string, value: FieldValue) => void;
  onStartNew: () => void; // clear this application and go back to the first tab
}

/** New Application as five tabs: product, loan details, documents, extraction, eligibility. */
export default function ApplicationWizard({ productStep, product, values, onChange, onStartNew }: ApplicationWizardProps) {
  const [step, setStep] = useState(PRODUCT);
  const [furthest, setFurthest] = useState(PRODUCT); // the furthest tab reached with Continue
  const [touched, setTouched] = useState<Set<string>>(new Set());
  const [showErrors, setShowErrors] = useState<Set<number>>(new Set()); // steps whose Next was pressed
  const [banner, setBanner] = useState<Banner>(null);
  const [submit, setSubmit] = useState<Submit>({ state: "idle" });
  const [dialogOpen, setDialogOpen] = useState(false);
  const extraction = useExtraction(product);
  const eligibility = useEligibility(product?.code ?? null);
  const headingRef = useRef<HTMLHeadingElement>(null);
  const moved = useRef(false);

  // Another product: start over (its entered values are kept by the page).
  const code = product?.code;
  const { reset: resetExtraction } = extraction;
  const { reset: resetEligibility } = eligibility;
  useEffect(() => {
    resetExtraction();
    resetEligibility();
    setFurthest(PRODUCT);
    setTouched(new Set());
    setShowErrors(new Set());
    setBanner(null);
    setSubmit({ state: "idle" });
    setDialogOpen(false);
  }, [code, resetExtraction, resetEligibility]);

  // After moving to another tab, put focus on its heading so keyboard and screen reader users follow.
  useEffect(() => {
    if (!moved.current) return;
    headingRef.current?.focus();
    headingRef.current?.scrollIntoView({ behavior: "smooth", block: "nearest" });
  }, [step]);

  // The Loan details tab: the applicant's name and phone (every product), then the product's loan fields.
  const loanFields = [...(product?.applicant_fields ?? []), ...(product?.loan_fields ?? [])];
  const documents = product?.documents ?? [];
  const valueOf = (d: ProductDocument) => values[d.key] ?? emptyValue(d);
  const invalid = (fields: ProductDocument[]) => fields.filter((d) => validate(d, valueOf(d)));
  const allValues = () => Object.fromEntries([...loanFields, ...documents].map((d) => [d.key, valueOf(d)]));

  // Extraction counts as done when every provided document has a result for its current files.
  const provided = documents.filter((d) => isProvided(d, valueOf(d)));
  const extracted: DocumentExtraction[] = Object.values(extraction.states).flatMap((s) => (s.status === "result" ? [s.result] : []));
  const extractionDone =
    !extraction.running && provided.length > 0 && provided.every((d) => extraction.states[d.key]?.status === "result");

  // A tab's own content is valid...
  const valid = [
    !!product,
    !!product && invalid(loanFields).length === 0,
    !!product && invalid(documents).length === 0,
    extractionDone,
    !!eligibility.result,
  ];
  // ...it is complete once the user has moved past it (a tab with nothing to fill in is not
  // ticked just for being empty), and a tab opens once reached with every earlier tab still valid.
  const complete = valid.map((ok, i) => ok && i < furthest);
  const reachable = valid.map((_, i) => i <= furthest && valid.slice(0, i).every(Boolean));
  const submitted = submit.state === "done";

  async function submitNow() {
    if (!product || !eligibility.result) return;
    const files = Object.fromEntries(
      documents
        .map((d) => [d.key, valueOf(d)] as const)
        .filter(([, v]) => Array.isArray(v) && v.length > 0)
        .map(([k, v]) => [k, (v as File[]).map((f) => ({ name: f.name, size: f.size, type: f.type }))]),
    );
    setSubmit({ state: "sending" });
    try {
      const app = await submitApplication({
        product_code: product.code,
        values: typedValues(allValues()),
        files,
        documents: extracted,
        extraction_trace: extraction.trace,
        eligibility: eligibility.result, // exactly what is on screen
        eligibility_steps: eligibility.steps,
      });
      setSubmit({ state: "done", app });
      setDialogOpen(true);
    } catch (err) {
      setSubmit({ state: "error", message: err instanceof Error ? err.message : "Could not submit." });
    }
  }

  const eligibilityConfigured = !!product && ELIGIBILITY_PRODUCTS.has(product.code);
  const startExtraction = () => {
    eligibility.reset();
    void extraction.run(allValues());
  };
  const startEligibility = () => {
    setSubmit({ state: "idle" });
    void eligibility.run(allValues(), extracted);
  };

  function go(to: number) {
    moved.current = true;
    setBanner(null);
    setStep(to);
    setFurthest((f) => Math.max(f, to));
  }

  /** Next from a form step: show the errors, or move on. */
  function next(from: number, fields: ProductDocument[]): boolean {
    const bad = invalid(fields);
    if (bad.length) {
      setShowErrors((s) => new Set(s).add(from));
      setBanner({ kind: "error", text: `${bad.length} item${bad.length === 1 ? " needs" : "s need"} attention.` });
      document.getElementById(fieldId(bad[0].key))?.focus();
      return false;
    }
    go(from + 1);
    return true;
  }

  function change(d: ProductDocument, v: FieldValue) {
    onChange(d.key, v);
    setBanner(null);
    eligibility.reset(); // checked against the old values
    if (documents.includes(d)) extraction.clear(d.key); // the old result no longer matches
  }

  const sections = (fields: ProductDocument[], stepIndex: number) =>
    groupDocuments(fields).map(([group, items]) => (
      <fieldset key={group} disabled={submitted} className="rounded-2xl border border-line bg-white p-5 shadow-sm">
        <legend className="px-1 text-sm font-semibold uppercase tracking-wide text-charcoal/60">{group}</legend>
        <div className="space-y-5">
          {items.map((d) => {
            const v = valueOf(d);
            const showError = showErrors.has(stepIndex) || touched.has(d.key);
            return (
              <DocumentField
                key={d.key}
                doc={d}
                value={v}
                error={showError ? validate(d, v) : ""}
                onChange={(nv) => change(d, nv)}
                onBlur={() => setTouched((t) => (t.has(d.key) ? t : new Set(t).add(d.key)))}
              />
            );
          })}
        </div>
      </fieldset>
    ));

  const nav = (back: boolean, forward: ReactNode) => (
    <div className="flex flex-col-reverse gap-3 sm:flex-row sm:items-center sm:justify-between">
      {back ? (
        <button type="button" onClick={() => go(step - 1)} className={SECONDARY}>
          Back
        </button>
      ) : (
        <span />
      )}
      <div className="flex flex-col gap-3 sm:flex-row">{forward}</div>
    </div>
  );

  const heading = (title: string, subtitle?: string) => (
    <div>
      <h2 ref={headingRef} tabIndex={-1} className="text-lg font-semibold text-charcoal focus:outline-none">
        {title}
      </h2>
      {subtitle && <p className="mt-1 text-sm text-charcoal/70">{subtitle}</p>}
    </div>
  );

  // ---------- panels ----------
  let panel: ReactNode;
  if (step === PRODUCT) {
    panel = (
      <>
        {heading("Choose the loan product", "The product decides which loan details and documents are needed.")}
        {productStep}
        {nav(false, (
          <button type="button" className={PRIMARY} disabled={!product} onClick={() => go(LOAN)}>
            Continue to loan details
          </button>
        ))}
      </>
    );
  } else if (step === LOAN) {
    panel = (
      <>
        {heading(`${product?.name} · Applicant and loan details`, product?.note)}
        {loanFields.length ? (
          sections(loanFields, LOAN)
        ) : (
          <p className="rounded-xl border border-line bg-white px-4 py-3 text-sm text-charcoal/70">This product has no loan details to enter.</p>
        )}
        <Message banner={banner} />
        {nav(true, (
          <button type="button" className={PRIMARY} onClick={() => next(LOAN, loanFields)}>
            Continue to documents
          </button>
        ))}
      </>
    );
  } else if (step === DOCUMENTS) {
    const required = documents.filter((d) => d.required);
    const done = required.filter((d) => isProvided(d, valueOf(d))).length;
    panel = (
      <>
        <div className="flex flex-col gap-1 sm:flex-row sm:items-end sm:justify-between">
          {heading(`${product?.name} · Documents`, "Upload each document. Fields are read from them in the next step.")}
          <p className="shrink-0 text-sm text-charcoal/70" aria-live="polite">
            <span className="font-semibold text-charcoal">{done}</span> of {required.length} required
          </p>
        </div>
        <div
          className="h-1.5 overflow-hidden rounded-full bg-line/60"
          role="progressbar"
          aria-label="Required documents provided"
          aria-valuemin={0}
          aria-valuemax={required.length}
          aria-valuenow={done}
        >
          <div className="h-full rounded-full bg-primary transition-all" style={{ width: `${required.length ? (done / required.length) * 100 : 100}%` }} />
        </div>
        {sections(documents, DOCUMENTS)}
        <Message banner={banner} />
        {nav(true, (
          <button
            type="button"
            className={PRIMARY}
            disabled={submitted}
            onClick={() => {
              // Only this button starts the Document Agent (results still current are kept).
              if (next(DOCUMENTS, documents) && !extraction.running && !extractionDone) startExtraction();
            }}
          >
            Process documents
          </button>
        ))}
        {product?.source && <p className="text-right text-xs text-charcoal/50">Checklist source: {product.source}</p>}
      </>
    );
  } else if (step === EXTRACTION) {
    panel = (
      <>
        {heading("Extraction", "The Document Agent reads each document and extracts its fields.")}
        <p role="status" className="flex items-center gap-2 text-xs text-charcoal/70">
          {extraction.running ? (
            <>
              <span aria-hidden className="h-3.5 w-3.5 animate-spin rounded-full border-2 border-primary border-t-transparent" />
              Processing {provided.length} document{provided.length === 1 ? "" : "s"}...
            </>
          ) : extractionDone ? (
            `${provided.length} document${provided.length === 1 ? "" : "s"} processed.`
          ) : (
            <>
              {extraction.summary?.kind === "error" ? "Processing did not finish." : "The documents changed since they were processed."}
              <RetryButton onClick={startExtraction} disabled={submitted} label="Process documents" />
            </>
          )}
        </p>
        {groupDocuments(provided).map(([group, items]) => (
          <section key={group} className="rounded-2xl border border-line bg-white p-5 shadow-sm" aria-label={group}>
            <h3 className="text-sm font-semibold uppercase tracking-wide text-charcoal/60">{group}</h3>
            <div className="mt-3 space-y-4 divide-y divide-line/70">
              {items.map((d) => (
                <ProvidedDocument key={d.key} doc={d} value={valueOf(d)}>
                  <ExtractionPanel state={extraction.states[d.key]} />
                </ProvidedDocument>
              ))}
            </div>
          </section>
        ))}
        <Message banner={extraction.summary} />
        {nav(true, (
          <button
            type="button"
            className={PRIMARY}
            disabled={!extractionDone}
            onClick={() => {
              go(ELIGIBILITY);
              // Only this button starts the Policy Agent (a result still current is kept).
              if (eligibilityConfigured && !submitted && !eligibility.running && !eligibility.result) startEligibility();
            }}
          >
            Check eligibility
          </button>
        ))}
      </>
    );
  } else {
    const result = eligibility.result;
    panel = (
      <>
        {heading("Eligibility", "The Policy Agent reads the rules from the bank's policy and checks this application against them.")}
        {!eligibilityConfigured && (
          <p className="rounded-xl border border-line bg-white px-4 py-3 text-sm text-charcoal/70">
            Eligibility rules are not configured for {product?.name ?? "this product"} yet.
          </p>
        )}

        <AgentProgress
          agent="Policy Agent"
          steps={eligibility.steps}
          running={eligibility.running}
          failed={!!eligibility.error}
          startedAt={eligibility.startedAt}
          finishedAt={eligibility.finishedAt}
        />
        {eligibilityConfigured && !eligibility.running && !result && !eligibility.error && !submitted && (
          <p role="status" className="flex flex-wrap items-center gap-2 text-xs text-charcoal/70">
            Not checked for the current details yet.
            <RetryButton onClick={startEligibility} label="Check eligibility" />
          </p>
        )}
        {eligibility.error && (
          <p role="alert" className="flex flex-wrap items-center gap-2 rounded-xl border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-700">
            {eligibility.error}
            <RetryButton onClick={startEligibility} disabled={submitted || eligibility.running} />
          </p>
        )}
        {result && <EligibilityPanel result={result} />}

        {result && !submitted && (
          <div className="rounded-2xl border border-line bg-white p-5 shadow-sm">
            {result.decision === "eligible" || result.decision === "refer" ? (
              <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
                <p className="text-sm text-charcoal/70">
                  {result.decision === "eligible"
                    ? "All checks passed."
                    : "The approver will review the checks marked Refer."}{" "}
                  Submitting saves the application with this report; the server re-checks eligibility first.
                </p>
                <button
                  type="button"
                  className={PRIMARY + " shrink-0"}
                  disabled={submit.state === "sending"}
                  aria-busy={submit.state === "sending" || undefined}
                  onClick={submitNow}
                >
                  {submit.state === "sending" ? "Submitting..." : "Submit application"}
                </button>
              </div>
            ) : (
              <p className="text-sm text-charcoal/70">
                A <span className="font-semibold">Not eligible</span> application cannot be submitted. Change what failed
                (for example, the amount or tenure) and check again.
              </p>
            )}
            {submit.state === "error" && <p role="alert" className="mt-2 text-sm text-red-700">{submit.message}</p>}
          </div>
        )}
        {nav(true, null)}
      </>
    );
  }

  const current = STEPS[step];
  return (
    <div className="space-y-5">
      <StepTabs steps={STEPS} current={step} reachable={(i) => reachable[i]} complete={(i) => complete[i]} onSelect={go} />
      <div role="tabpanel" id={panelId(current.id)} aria-labelledby={tabId(current.id)} className="space-y-5">
        {panel}
      </div>
      {submit.state === "done" && dialogOpen && (
        <SubmittedDialog
          app={submit.app}
          applicantName={typeof values.applicant_name === "string" ? values.applicant_name : ""}
          productName={product?.name ?? ""}
          onClose={() => setDialogOpen(false)}
          onStartNew={onStartNew}
        />
      )}
    </div>
  );
}

/** Restart an agent run that failed or stopped. */
function RetryButton({ onClick, disabled, label = "Try again" }: { onClick: () => void; disabled?: boolean; label?: string }) {
  return (
    <button type="button" onClick={onClick} disabled={disabled} className="font-semibold text-primary underline hover:text-deep disabled:opacity-60">
      {label}
    </button>
  );
}

/** A provided document on the Extraction tab: its files (or typed value) and what was extracted. */
function ProvidedDocument({ doc, value, children }: { doc: ProductDocument; value: FieldValue; children: ReactNode }) {
  const files = Array.isArray(value) ? value : [];
  return (
    <div className="pt-4 first:pt-0">
      <p className="text-sm font-semibold text-charcoal">{doc.label}</p>
      {files.length ? (
        <ul className="mt-1 flex flex-wrap gap-1.5">
          {files.map((f, i) => (
            <li key={`${f.name}-${i}`} className="rounded-full bg-surface px-2.5 py-0.5 text-xs text-charcoal/70">
              {f.name} · {formatBytes(f.size)}
            </li>
          ))}
        </ul>
      ) : (
        <p className="mt-1 text-xs text-charcoal/60">Entered value: {String(value)}</p>
      )}
      {children}
    </div>
  );
}
