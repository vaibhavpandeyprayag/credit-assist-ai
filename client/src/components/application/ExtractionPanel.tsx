import { useState } from "react";
import type { DocumentExtraction, ExtractedField, ExtractionState, FileExtraction, QualityCheck } from "../../types";

/** What the Document Agent found in one document, shown under its upload. */
export default function ExtractionPanel({ state }: { state?: ExtractionState }) {
  if (!state) return null;
  if (state.status !== "result") {
    return (
      <p role="status" className="mt-3 flex items-center gap-2 text-sm text-deep">
        <span aria-hidden className="h-4 w-4 animate-spin rounded-full border-2 border-primary border-t-transparent" />
        {state.status === "retrying" ? "Low confidence, so re-checking with OCR..." : "Document Agent is reading this document..."}
      </p>
    );
  }
  return <Result result={state.result} />;
}

const NOTE_TONE: Record<string, string> = {
  missing: "text-amber-800",
  skipped: "text-charcoal/50",
  not_configured: "text-charcoal/50",
  error: "text-red-700",
};

function Result({ result }: { result: DocumentExtraction }) {
  if (!result.files.length) {
    return <p className={"mt-3 text-sm " + (NOTE_TONE[result.status] ?? "text-charcoal/60")}>{result.message}</p>;
  }
  const review = result.status === "needs_review";
  return (
    <section aria-label={`${result.label}: extracted information`} className="mt-3 rounded-xl border border-line bg-surface/60 p-3">
      <div className="mb-2 flex flex-wrap items-center gap-2 text-xs">
        <span className={"rounded-full px-2 py-0.5 font-semibold " + (review ? "bg-amber-100 text-amber-900" : "bg-emerald-100 text-emerald-900")}>
          {review ? "Needs review" : "Extracted"}
        </span>
        {result.message && <span className="text-charcoal/70">{result.message}</span>}
        {result.attempt > 1 && <span className="text-charcoal/50">Re-checked with OCR</span>}
      </div>
      <div className="space-y-3">
        {result.files.map((f, i) => (
          <FileView key={`${f.name}-${i}`} file={f} />
        ))}
      </div>
    </section>
  );
}

function FileView({ file }: { file: FileExtraction }) {
  const fields = file.fields.filter((f) => f.applicable);
  const meta = [
    file.pages ? `${file.pages} page${file.pages === 1 ? "" : "s"}` : null,
    file.ocr_pages.length ? `OCR on page ${file.ocr_pages.join(", ")}` : null,
  ].filter(Boolean);

  return (
    <div className="rounded-lg border border-line bg-white p-3">
      <p className="text-sm font-semibold text-charcoal">
        {file.name}
        {meta.length > 0 && <span className="font-normal text-charcoal/50"> · {meta.join(" · ")}</span>}
      </p>
      {file.error && <p className="mt-1 text-sm text-red-700">{file.error}</p>}
      {file.checks.length > 0 && (
        <ul className="mt-2 space-y-1">
          {file.checks.map((c) => (
            <CheckRow key={c.key} check={c} />
          ))}
        </ul>
      )}
      {fields.length > 0 && (
        <dl className="mt-2 divide-y divide-line/70">
          {fields.map((f) => (
            <FieldRow key={f.key} field={f} />
          ))}
        </dl>
      )}
    </div>
  );
}

function CheckRow({ check }: { check: QualityCheck }) {
  return (
    <li className="flex items-start gap-2 text-sm">
      <span aria-hidden className={check.passed ? "text-emerald-700" : "text-red-700"}>
        {check.passed ? "✓" : "✗"}
      </span>
      <span>
        <span className="font-medium">{check.label}</span>
        <span className="sr-only">{check.passed ? ": passed" : ": failed"}</span>
        <span className="text-charcoal/60"> · {check.detail}</span>
      </span>
    </li>
  );
}

function FieldRow({ field }: { field: ExtractedField }) {
  const found = field.value !== null && field.value !== undefined && field.value !== "";
  return (
    <div className="grid gap-x-3 gap-y-0.5 py-1.5 text-sm sm:grid-cols-[minmax(9rem,14rem)_1fr]">
      <dt className="text-charcoal/60">{field.label}</dt>
      <dd className="min-w-0">
        <div className="flex flex-wrap items-baseline gap-x-2">
          {found ? <Value field={field} /> : <span className="italic text-charcoal/40">Not found</span>}
          {found && field.confidence !== null && <Confidence field={field} />}
          {found && field.page !== null && <span className="text-xs text-charcoal/50">p. {field.page}</span>}
        </div>
        {field.snippet && !Array.isArray(field.value) && (
          <p className="truncate text-xs italic text-charcoal/50" title={field.snippet}>
            “{field.snippet}”
          </p>
        )}
        {field.flags.map((flag) => (
          <p key={flag} className="text-xs font-medium text-amber-800">
            {flag}
          </p>
        ))}
      </dd>
    </div>
  );
}

function Confidence({ field }: { field: ExtractedField }) {
  const pct = Math.round((field.confidence ?? 0) * 100);
  const ok = (field.confidence ?? 0) >= field.min_confidence;
  return (
    <span
      className={"rounded px-1.5 text-[11px] font-semibold " + (ok ? "bg-emerald-50 text-emerald-800" : "bg-amber-100 text-amber-900")}
      title={`Confidence ${pct}% (needs ${Math.round(field.min_confidence * 100)}%)`}
    >
      <span className="sr-only">Confidence </span>
      {pct}%
    </span>
  );
}

const formatScalar = (v: unknown): string => {
  if (typeof v === "number") return v.toLocaleString("en-IN");
  if (typeof v === "boolean") return v ? "Yes" : "No";
  return String(v);
};

function Value({ field }: { field: ExtractedField }) {
  const v = field.value;
  if (Array.isArray(v)) {
    const rows = v as Record<string, unknown>[];
    const keys = rows.length ? Object.keys(rows[0]) : [];
    if (keys.length === 1) return <span className="font-medium">{rows.map((r) => formatScalar(r[keys[0]])).join(", ")}</span>;
    return <Rows rows={rows} keys={keys} label={field.label} />;
  }
  return <span className="break-words font-medium text-charcoal">{formatScalar(v)}</span>;
}

const PREVIEW_ROWS = 5;

function Rows({ rows, keys, label }: { rows: Record<string, unknown>[]; keys: string[]; label: string }) {
  const [all, setAll] = useState(false);
  const shown = all ? rows : rows.slice(0, PREVIEW_ROWS);
  return (
    <div className="w-full">
      <p className="text-xs text-charcoal/60">{rows.length} rows</p>
      <div className="mt-1 max-h-80 overflow-auto rounded-md border border-line">
        <table className="w-full text-left text-xs">
          <caption className="sr-only">{label}</caption>
          <thead className="sticky top-0 bg-surface">
            <tr>
              {keys.map((k) => (
                <th key={k} scope="col" className="px-2 py-1 font-semibold capitalize">
                  {k.replace(/_/g, " ")}
                </th>
              ))}
            </tr>
          </thead>
          <tbody>
            {shown.map((r, i) => (
              <tr key={i} className="border-t border-line">
                {keys.map((k) => (
                  <td key={k} className={"px-2 py-1 align-top " + (typeof r[k] === "number" ? "text-right tabular-nums" : "")}>
                    {r[k] === null || r[k] === undefined ? "" : formatScalar(r[k])}
                  </td>
                ))}
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      {rows.length > PREVIEW_ROWS && (
        <button type="button" onClick={() => setAll((a) => !a)} className="mt-1 text-xs font-semibold text-primary hover:text-deep">
          {all ? "Show fewer" : `Show all ${rows.length} rows`}
        </button>
      )}
    </div>
  );
}
