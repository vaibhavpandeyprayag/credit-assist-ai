import type { ReactNode } from "react";
import { fieldId, formatNumber } from "../../lib/documents";
import type { FieldValue, ProductDocument } from "../../types";
import FileField from "./FileField";

interface DocumentFieldProps {
  doc: ProductDocument;
  value: FieldValue;
  error: string; // shown only when non-empty
  onChange: (value: FieldValue) => void;
  onBlur: () => void;
  children?: ReactNode; // shown under the field, e.g. what the Document Agent extracted
}

const INPUT =
  "mt-1.5 w-full rounded-xl border bg-white px-3.5 py-2.5 text-charcoal placeholder:text-charcoal/40 transition " +
  "focus:border-primary focus:outline-none focus:ring-4 focus:ring-primary/20";

/** One document field. The control comes from the document's `type`. */
export default function DocumentField({ doc, value, error, onChange, onBlur, children }: DocumentFieldProps) {
  const id = fieldId(doc.key);
  const helpId = doc.help ? `${id}-help` : undefined;
  const errorId = error ? `${id}-error` : undefined;
  const describedBy = [helpId, errorId].filter(Boolean).join(" ") || undefined;
  const aria = {
    "aria-describedby": describedBy,
    "aria-invalid": error ? true : undefined,
    "aria-required": doc.required || undefined,
  };
  const inputClass = INPUT + (error ? " border-red-400" : " border-line");

  const requiredMark = doc.required ? (
    <span className="text-red-600" aria-hidden>
      {" "}*
    </span>
  ) : (
    <span className="font-normal text-charcoal/50"> (optional)</span>
  );

  const help = doc.help && (
    <p id={helpId} className="mt-1 text-xs text-charcoal/60">
      {doc.help}
    </p>
  );
  const errorText = error && (
    <p id={errorId} className="mt-1 text-xs font-medium text-red-700">
      {error}
    </p>
  );

  if (doc.type === "boolean") {
    return (
      <div onBlur={onBlur}>
        <div className="flex items-start gap-3">
          <input
            id={id}
            type="checkbox"
            checked={value === true}
            onChange={(e) => onChange(e.target.checked)}
            className="mt-0.5 h-5 w-5 shrink-0 cursor-pointer rounded border-line accent-primary focus:outline-none focus-visible:ring-4 focus-visible:ring-primary/30"
            {...aria}
          />
          <label htmlFor={id} className="cursor-pointer text-sm font-medium text-charcoal">
            {doc.label}
            {requiredMark}
          </label>
        </div>
        <div className="pl-8">
          {help}
          {errorText}
          {children}
        </div>
      </div>
    );
  }

  let control;
  switch (doc.type) {
    case "file":
      control = (
        <div className="mt-1.5" onBlur={onBlur}>
          <FileField
            doc={doc}
            files={value as File[]}
            onChange={onChange}
            describedBy={describedBy}
            invalid={!!error}
          />
        </div>
      );
      break;
    case "select":
      control = (
        <select id={id} value={value as string} onChange={(e) => onChange(e.target.value)} onBlur={onBlur} className={inputClass} {...aria}>
          <option value="">Select...</option>
          {doc.options?.map((o) => (
            <option key={o.value} value={o.value}>
              {o.label}
            </option>
          ))}
        </select>
      );
      break;
    default: { // text, number, date
      const isNumber = doc.type === "number";
      const amount = isNumber && doc.unit === "INR" && value !== "" && Number.isFinite(Number(value)) ? Number(value) : null;
      control = (
        <>
          <div className="relative">
            <input
              id={id}
              type={doc.type}
              value={value as string}
              placeholder={doc.placeholder}
              maxLength={doc.type === "text" ? doc.max_length : undefined}
              min={doc.min}
              max={doc.max}
              step={isNumber && doc.integer ? 1 : undefined}
              inputMode={isNumber ? (doc.integer ? "numeric" : "decimal") : undefined}
              autoCapitalize={doc.uppercase ? "characters" : undefined}
              onChange={(e) => onChange(doc.uppercase ? e.target.value.toUpperCase() : e.target.value)}
              onBlur={onBlur}
              className={inputClass + (doc.unit ? " pr-16" : "")}
              {...aria}
            />
            {doc.unit && (
              <span aria-hidden className="pointer-events-none absolute right-3.5 top-1/2 mt-[3px] -translate-y-1/2 text-sm text-charcoal/50">
                {doc.unit}
              </span>
            )}
          </div>
          {/* Large amounts are easy to mistype, so echo them in Indian digit grouping. */}
          {amount !== null && (
            <p className="mt-1 text-xs text-charcoal/60" aria-live="polite">
              {formatNumber(amount, doc)}
            </p>
          )}
        </>
      );
    }
  }

  return (
    <div>
      <label htmlFor={id} className="text-sm font-medium text-charcoal">
        {doc.label}
        {doc.unit && <span className="sr-only"> ({doc.unit})</span>}
        {requiredMark}
      </label>
      {help}
      {control}
      {errorText}
      {children}
    </div>
  );
}
