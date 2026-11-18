import { useState, type ChangeEvent, type DragEvent } from "react";
import { extensionOf, fieldId, fileProblem, formatBytes } from "../../lib/documents";
import type { ProductDocument } from "../../types";
import { CloseIcon, FileIcon, UploadIcon } from "../icons";

interface FileFieldProps {
  doc: ProductDocument;
  files: File[];
  onChange: (files: File[]) => void;
  describedBy?: string;
  invalid: boolean;
}

const sameFile = (a: File, b: File) => a.name === b.name && a.size === b.size && a.lastModified === b.lastModified;

/** Upload control: choose or drop files; invalid files are rejected with a reason. */
export default function FileField({ doc, files, onChange, describedBy, invalid }: FileFieldProps) {
  const [dragging, setDragging] = useState(false);
  const [rejected, setRejected] = useState<string[]>([]);
  const id = fieldId(doc.key);
  const max = doc.max_files ?? Infinity;
  const accept = doc.accept?.join(",");

  function add(incoming: File[]) {
    const problems: string[] = [];
    const next = [...files];
    for (const f of incoming) {
      if (next.some((x) => sameFile(x, f))) continue; // already added
      const problem = fileProblem(doc, f);
      if (problem) problems.push(problem);
      else if (next.length >= max) problems.push(`${f.name}: limit is ${max} file${max === 1 ? "" : "s"}.`);
      else next.push(f);
    }
    setRejected(problems);
    if (next.length !== files.length) onChange(next);
  }

  function handlePick(e: ChangeEvent<HTMLInputElement>) {
    add([...(e.target.files ?? [])]);
    e.target.value = ""; // so picking the same file again still fires
  }

  function handleDrop(e: DragEvent) {
    e.preventDefault();
    setDragging(false);
    add([...e.dataTransfer.files]);
  }

  const full = files.length >= max;
  const hint = [
    doc.accept?.map((a) => a.slice(1).toUpperCase()).join(", "),
    doc.max_size_mb && `up to ${doc.max_size_mb} MB each`,
    Number.isFinite(max) && `max ${max} file${max === 1 ? "" : "s"}`,
  ]
    .filter(Boolean)
    .join(" · ");

  return (
    <div>
      <div
        onDragOver={(e) => {
          e.preventDefault();
          if (!full) setDragging(true);
        }}
        onDragLeave={() => setDragging(false)}
        onDrop={handleDrop}
        className={
          "relative flex flex-col items-center gap-2 rounded-xl border-2 border-dashed px-4 py-4 text-center transition sm:flex-row sm:text-left " +
          (dragging ? "border-primary bg-primary/5 " : invalid ? "border-red-300 bg-red-50/40 " : "border-line bg-surface/50 ")
        }
      >
        <UploadIcon className="shrink-0 text-charcoal/50" />
        <p className="flex-1 text-sm text-charcoal/70">
          {full ? "File limit reached. Remove a file to add another." : "Drag files here, or"}
          <span className="block text-xs text-charcoal/50">{hint}</span>
        </p>
        {/* Real file input, visually hidden but focusable; the label is the visible button. */}
        <input
          id={id}
          type="file"
          multiple={max > 1}
          accept={accept}
          disabled={full}
          onChange={handlePick}
          aria-describedby={describedBy}
          aria-invalid={invalid || undefined}
          aria-required={doc.required || undefined}
          className="peer sr-only"
        />
        <label
          htmlFor={id}
          aria-hidden
          className="cursor-pointer rounded-lg border border-primary bg-white px-3 py-1.5 text-sm font-semibold text-primary transition hover:bg-primary hover:text-white peer-focus-visible:ring-4 peer-focus-visible:ring-primary/30 peer-disabled:cursor-not-allowed peer-disabled:border-line peer-disabled:text-charcoal/40 peer-disabled:hover:bg-white"
        >
          Choose files
        </label>
      </div>

      {rejected.length > 0 && (
        <ul role="alert" className="mt-2 space-y-0.5 text-xs text-red-700">
          {rejected.map((r) => (
            <li key={r}>{r}</li>
          ))}
        </ul>
      )}

      {files.length > 0 && (
        <ul aria-label={`${doc.label}: selected files`} className="mt-2 space-y-1.5">
          {files.map((f, i) => (
            <li key={`${f.name}-${f.size}-${f.lastModified}`} className="flex items-center gap-2 rounded-lg border border-line bg-white px-3 py-2 text-sm">
              <FileIcon width={16} height={16} className="shrink-0 text-primary" />
              <span className="min-w-0 flex-1 truncate" title={f.name}>
                {f.name}
              </span>
              <span className="shrink-0 text-xs text-charcoal/50">
                {extensionOf(f.name).slice(1).toUpperCase()} · {formatBytes(f.size)}
              </span>
              <button
                type="button"
                onClick={() => onChange(files.filter((_, j) => j !== i))}
                aria-label={`Remove ${f.name}`}
                className="rounded-md p-1 text-charcoal/50 hover:bg-surface hover:text-red-700 focus:outline-none focus-visible:ring-2 focus-visible:ring-primary/40"
              >
                <CloseIcon width={14} height={14} />
              </button>
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}
