import type { FieldValue, ProductDocument } from "../types";

/** Starting value for a document field. */
export function emptyValue(d: ProductDocument): FieldValue {
  if (d.type === "boolean") return false;
  if (d.type === "file") return [];
  return "";
}

export const fieldId = (key: string) => `doc-${key}`;

/** A number with its unit; INR uses Indian digit grouping (5,00,000). */
export function formatNumber(n: number, d: Pick<ProductDocument, "unit">): string {
  const text = d.unit === "INR" ? n.toLocaleString("en-IN") : String(n);
  return d.unit ? `${text} ${d.unit}` : text;
}

export const extensionOf = (name: string) => {
  const dot = name.lastIndexOf(".");
  return dot >= 0 ? name.slice(dot).toLowerCase() : "";
};

export function formatBytes(bytes: number): string {
  if (bytes < 1024) return `${bytes} B`;
  if (bytes < 1024 * 1024) return `${Math.round(bytes / 1024)} KB`;
  return `${(bytes / (1024 * 1024)).toFixed(1)} MB`;
}

/** Why a single file cannot be added to this field, or null if it is fine. */
export function fileProblem(d: ProductDocument, file: File): string | null {
  const accept = d.accept?.map((a) => a.toLowerCase());
  if (accept?.length && !accept.includes(extensionOf(file.name))) {
    return `${file.name}: only ${accept.join(", ")} files are allowed.`;
  }
  if (d.max_size_mb && file.size > d.max_size_mb * 1024 * 1024) {
    return `${file.name}: larger than ${d.max_size_mb} MB.`;
  }
  return null;
}

/** Has the user provided this item? (Used for the progress count.) */
export function isProvided(d: ProductDocument, v: FieldValue | undefined): boolean {
  if (d.type === "boolean") return v === true;
  if (d.type === "file") return Array.isArray(v) && v.length > 0;
  return typeof v === "string" && v.trim() !== "";
}

function matches(pattern: string, value: string): boolean {
  try {
    return new RegExp(pattern).test(value);
  } catch {
    return true; // the API validates patterns; never block the user on a bad one
  }
}

/** Error message for this field, or "" when it is valid. */
export function validate(d: ProductDocument, v: FieldValue | undefined): string {
  if (!isProvided(d, v)) {
    if (!d.required) return "";
    if (d.type === "boolean") return "Please confirm this.";
    if (d.type === "file") return "Please upload this document.";
    return `Please enter ${d.label}.`;
  }

  switch (d.type) {
    case "text": {
      const text = (v as string).trim();
      if (d.max_length && text.length > d.max_length) return `Use at most ${d.max_length} characters.`;
      if (d.pattern && !matches(d.pattern, text)) return d.pattern_message ?? "This value is not in the expected format.";
      return "";
    }
    case "number": {
      const n = Number(v);
      if (!Number.isFinite(n)) return "Enter a number.";
      if (d.integer && !Number.isInteger(n)) return "Enter a whole number.";
      if (d.min != null && n < d.min) return `Must be at least ${formatNumber(d.min, d)}.`;
      if (d.max != null && n > d.max) return `Must be at most ${formatNumber(d.max, d)}.`;
      return "";
    }
    case "select":
      return d.options?.some((o) => o.value === v) ? "" : "Choose one of the options.";
    case "file": {
      const files = v as File[];
      if (d.max_files && files.length > d.max_files) return `Upload at most ${d.max_files} files.`;
      return files.map((f) => fileProblem(d, f)).find(Boolean) ?? "";
    }
    default:
      return "";
  }
}

/** Documents grouped by section, keeping the order they are listed in. */
export function groupDocuments<T extends { group: string }>(docs: T[]): [string, T[]][] {
  const groups = new Map<string, T[]>();
  for (const d of docs) groups.set(d.group, [...(groups.get(d.group) ?? []), d]);
  return [...groups.entries()];
}
