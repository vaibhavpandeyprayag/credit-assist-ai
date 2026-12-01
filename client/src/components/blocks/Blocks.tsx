import { useId, useRef, useState, type DragEvent, type FormEvent } from "react";
import { downloadReport } from "../../api";
import type { Action, Block } from "../../types";
import { ApplicationLink } from "../ui/common";
import { pct } from "../../lib/format";
import { AlertCircleIcon, CheckCircleIcon, CopyIcon, DownloadIcon, FileIcon, UploadIcon } from "../icons";
import Why from "./Why";

export interface BlockProps {
  block: Block;
  active: boolean; // only the latest reply's widgets accept input
  act: (action: Action) => void;
  upload: (files: File[]) => void;
}

const CARD = "rounded-xl border border-line bg-white p-3";
const BTN =
  "rounded-full border border-primary px-3.5 py-1.5 text-sm font-medium text-deep transition hover:bg-primary hover:text-white focus:outline-none focus-visible:ring-4 focus-visible:ring-primary/30 disabled:cursor-not-allowed disabled:border-line disabled:text-charcoal/40 disabled:hover:bg-transparent";
const PRIMARY_BTN =
  "rounded-full bg-primary px-4 py-1.5 text-sm font-semibold text-white transition hover:bg-deep focus:outline-none focus-visible:ring-4 focus-visible:ring-primary/30 disabled:cursor-not-allowed disabled:bg-line";
const INPUT =
  "w-full rounded-lg border border-line bg-white px-3 py-2 text-sm text-charcoal focus:border-primary focus:outline-none focus:ring-4 focus:ring-primary/15";
const STATUS_TONE: Record<string, string> = {
  Pass: "bg-emerald-50 text-emerald-700",
  Fail: "bg-red-50 text-red-700",
  Refer: "bg-amber-50 text-amber-800",
  Unknown: "bg-surface text-charcoal/70",
  Eligible: "bg-primary/10 text-deep",
  "Refer to underwriter": "bg-amber-50 text-amber-800",
  "Not eligible": "bg-red-50 text-red-700",
};

function Pill({ text }: { text: string }) {
  return (
    <span className={"rounded-full px-2 py-0.5 text-xs font-semibold " + (STATUS_TONE[text] ?? "bg-surface text-charcoal")}>
      {text}
    </span>
  );
}

// ---------- table ----------
function TableBlock({ block }: BlockProps) {
  const statusCol: number | undefined = block.status_column;
  return (
    <div>
      {block.title && <p className="mb-1.5 text-sm font-semibold text-charcoal">{block.title}</p>}
      <div className="overflow-x-auto rounded-lg border border-line bg-white">
        <table className="w-full border-collapse text-left text-sm">
          <thead>
            <tr>
              {(block.columns as string[]).map((c) => (
                <th key={c} scope="col" className="border-b border-line bg-surface px-3 py-2 text-xs font-semibold text-charcoal/80">
                  {c}
                </th>
              ))}
            </tr>
          </thead>
          <tbody>
            {(block.rows as unknown[][]).map((row, i) => (
              <tr key={i} className="border-t border-line align-top">
                {row.map((cell, j) => (
                  <td key={j} className="px-3 py-2">
                    {j === statusCol ? <Pill text={String(cell)} /> : String(cell ?? "")}
                  </td>
                ))}
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <Why why={block.why} />
    </div>
  );
}

// ---------- buttons ----------
function ButtonsBlock({ block, active, act }: BlockProps) {
  return (
    <div className="flex flex-wrap gap-2">
      {(block.buttons as { label: string; action: Action }[]).map((b) => (
        <button key={b.label} type="button" disabled={!active} onClick={() => act(b.action)} className={BTN}>
          {b.label}
        </button>
      ))}
    </div>
  );
}

// ---------- status ----------
/** One line: a loader while busy, then a check (done) or an alert (error). */
function StatusBlock({ block }: BlockProps) {
  const state = block.state as "busy" | "done" | "error";
  return (
    <p role="status" className="flex items-center gap-2 px-1 text-sm text-charcoal/70">
      {state === "busy" && (
        <span aria-hidden className="h-4 w-4 shrink-0 animate-spin rounded-full border-2 border-primary border-t-transparent" />
      )}
      {state === "done" && <CheckCircleIcon width={18} height={18} className="shrink-0 text-emerald-600" aria-hidden />}
      {state === "error" && <AlertCircleIcon width={18} height={18} className="shrink-0 text-red-600" aria-hidden />}
      <span className={state === "done" ? "font-medium text-charcoal" : state === "error" ? "text-red-700" : ""}>
        {block.label}
        {state === "busy" && "..."}
      </span>
    </p>
  );
}

// ---------- upload ----------
function UploadBlock({ block, active, upload }: BlockProps) {
  const id = useId();
  const input = useRef<HTMLInputElement>(null);
  const [over, setOver] = useState(false);
  const accept = (block.accept as string[]).join(",");

  function onDrop(e: DragEvent) {
    e.preventDefault();
    setOver(false);
    if (active) upload(Array.from(e.dataTransfer.files));
  }

  return (
    <div
      onDragOver={(e) => {
        e.preventDefault();
        if (active) setOver(true);
      }}
      onDragLeave={() => setOver(false)}
      onDrop={onDrop}
      className={
        "flex flex-col items-center gap-2 rounded-xl border-2 border-dashed p-5 text-center text-sm transition " +
        (over ? "border-primary bg-primary/5" : "border-line bg-white")
      }
    >
      <UploadIcon className="text-primary" />
      <p>Drag files here, or</p>
      <label htmlFor={id} className={PRIMARY_BTN + (active ? " cursor-pointer" : " pointer-events-none opacity-50")}>
        Choose files
      </label>
      <input
        id={id}
        ref={input}
        type="file"
        className="sr-only"
        accept={accept}
        multiple={block.multiple}
        disabled={!active}
        onChange={(e) => {
          upload(Array.from(e.target.files ?? []));
          if (input.current) input.current.value = "";
        }}
      />
      <p className="text-xs text-charcoal/60">
        {(block.accept as string[]).map((a) => a.slice(1).toUpperCase()).join(", ")} · up to {block.max_mb} MB each
      </p>
    </div>
  );
}

// ---------- assignments ----------
function AssignmentsBlock({ block, active, act }: BlockProps) {
  const docs = block.documents as { doc_id: string; name: string }[];
  const names = Object.fromEntries(docs.map((d) => [d.doc_id, d.name]));
  return (
    <ul className="space-y-2">
      {(block.files as Record<string, any>[]).map((f) => {
        const pages: number[] = f.pages;
        const where = pages.length > 1 ? `pages ${pages[0]}-${pages[pages.length - 1]}` : `page ${pages[0]}`;
        const id = `${f.file_id}-${f.segment}`;
        const unassigned = !f.doc_id;
        return (
          <li key={id} className={CARD + " flex flex-wrap items-center gap-3 " + (unassigned ? "border-amber-300" : "")}>
            <FileIcon className="shrink-0 text-primary" />
            <div className="min-w-0 flex-1">
              <p className="truncate text-sm font-medium">{f.file_name}</p>
              <p className="text-xs text-charcoal/60">
                {where}
                {f.confidence != null && ` · ${pct(f.confidence)} sure`}
                {unassigned && " · please choose the document type"}
              </p>
            </div>
            <label htmlFor={id} className="sr-only">
              Document type for {f.file_name} {where}
            </label>
            <select
              id={id}
              disabled={!active}
              value={f.doc_id ?? ""}
              onChange={(e) =>
                act({
                  type: "assign",
                  file_id: f.file_id,
                  segment: f.segment,
                  doc_id: e.target.value || null,
                  label: `${f.file_name}: ${e.target.value ? names[e.target.value] : "not assigned"}`,
                })
              }
              className={INPUT + " w-auto max-w-64"}
            >
              <option value="">{f.suggested ? `Not assigned (maybe ${names[f.suggested]})` : "Not assigned"}</option>
              {docs.map((d) => (
                <option key={d.doc_id} value={d.doc_id}>
                  {d.name}
                </option>
              ))}
            </select>
          </li>
        );
      })}
    </ul>
  );
}

// ---------- editable table ----------
/** Confidence as a chip: green at or above the threshold, amber a little below, red well below. */
function ConfidenceChip({ value, threshold = 0.8 }: { value: number | null | undefined; threshold?: number }) {
  if (typeof value !== "number") return null;
  const tone =
    value >= threshold
      ? "bg-emerald-50 text-emerald-800 ring-emerald-200"
      : value >= threshold - 0.2
        ? "bg-amber-50 text-amber-800 ring-amber-200"
        : "bg-red-50 text-red-700 ring-red-200";
  return (
    <span className={"ml-2 inline-flex shrink-0 rounded-full px-2 py-0.5 text-xs font-semibold tabular-nums ring-1 " + tone}>
      <span className="sr-only">confidence </span>
      {pct(value)}
    </span>
  );
}

function EditableTableBlock({ block, active, act }: BlockProps) {
  const rows = block.rows as Record<string, any>[];
  const [edits, setEdits] = useState<Record<string, string>>({});
  const [open, setOpen] = useState<Set<string>>(new Set()); // found values the user chose to change
  const isFields = block.id === "verification";

  function submit(e: FormEvent) {
    e.preventDefault();
    const values = Object.fromEntries(Object.entries(edits).filter(([, v]) => v.trim() !== ""));
    const n = Object.keys(values).length;
    act({ type: block.submit.action, values, label: n ? `${block.submit.label} (${n} changed)` : block.submit.label });
  }

  return (
    <form onSubmit={submit} className="space-y-2">
      <div className="overflow-x-auto rounded-lg border border-line bg-white">
        <table className="w-full border-collapse text-left text-sm">
          <thead>
            <tr>
              {(block.columns as string[]).map((c) => (
                <th key={c} scope="col" className="border-b border-line bg-surface px-3 py-2 text-xs font-semibold text-charcoal/80">
                  {c}
                </th>
              ))}
            </tr>
          </thead>
          <tbody>
            {rows.map((r) => {
              const id = `${block.id}-${r.key}`;
              const current = edits[r.key] ?? "";
              const input =
                r.input_type === "select" && r.options ? (
                  <select id={id} disabled={!active} value={current} onChange={(e) => setEdits({ ...edits, [r.key]: e.target.value })} className={INPUT}>
                    <option value="">{isFields && r.missing ? "Choose..." : r.display}</option>
                    {(r.options as string[]).map((o) => (
                      <option key={o}>{o}</option>
                    ))}
                  </select>
                ) : (
                  <input
                    id={id}
                    disabled={!active}
                    type={r.input_type === "date" ? "date" : "text"}
                    placeholder={isFields && r.missing ? "Not found: enter it" : r.display}
                    value={current}
                    onChange={(e) => setEdits({ ...edits, [r.key]: e.target.value })}
                    className={INPUT}
                  />
                );
              // Values read from documents: only a missing value gets an input; a found one can be opened with Change.
              const editing = !isFields || r.missing || open.has(r.key);
              return (
                <tr key={r.key} className={"border-t border-line align-top " + (r.flagged ? "bg-amber-50/60" : "")}>
                  <td className="px-3 py-2">
                    {editing ? (
                      <label htmlFor={id} className="font-medium">
                        {r.label}
                      </label>
                    ) : (
                      <span className="font-medium">{r.label}</span>
                    )}
                    {r.flagged && (
                      <p className="text-xs text-amber-800">
                        {r.missing ? "Not found in the document" : r.low_confidence ? "Please check this value" : "Used in eligibility: please confirm"}
                      </p>
                    )}
                    {r.note && <p className="text-xs text-charcoal/60">{r.note}</p>}
                  </td>
                  {isFields ? (
                    <>
                      <td className="min-w-48 px-3 py-2">
                        {editing ? (
                          input
                        ) : (
                          <div className="flex flex-wrap items-center gap-y-1">
                            <span className="font-medium text-charcoal">{r.display}</span>
                            <ConfidenceChip value={r.confidence} threshold={block.threshold} />
                            {active && (
                              <button
                                type="button"
                                onClick={() => setOpen((s) => new Set(s).add(r.key))}
                                className="ml-2 rounded text-xs font-medium text-primary underline-offset-2 hover:text-deep hover:underline focus:outline-none focus-visible:ring-2 focus-visible:ring-primary/40"
                              >
                                Change<span className="sr-only"> {r.label}</span>
                              </button>
                            )}
                          </div>
                        )}
                      </td>
                      <td className="px-3 py-2 text-charcoal/80">
                        {r.document}
                        {r.page != null && <span className="text-charcoal/50"> (page {r.page})</span>}
                      </td>
                    </>
                  ) : (
                    <td className="min-w-48 px-3 py-2">{input}</td>
                  )}
                </tr>
              );
            })}
          </tbody>
        </table>
      </div>
      <p className="text-xs text-charcoal/60">
        {isFields
          ? "Enter the values that weren't found. To correct another value, click Change or tell me in the chat."
          : "Leave a field empty to keep the value shown."}
      </p>
      <button type="submit" disabled={!active} className={PRIMARY_BTN}>
        {block.submit.label}
      </button>
    </form>
  );
}

// ---------- meter ----------
function MeterBlock({ block }: BlockProps) {
  const value = Number(block.value);
  const limit = Number(block.limit);
  const max = Math.max(value, limit) * 1.25 || 1;
  const tone = block.status === "Pass" ? "bg-emerald-500" : block.status === "Fail" ? "bg-red-500" : "bg-amber-500";
  return (
    <div className={CARD}>
      <div className="mb-1.5 flex items-baseline justify-between gap-2 text-sm">
        <span className="font-medium">{block.label}</span>
        <Pill text={block.status} />
      </div>
      <div
        role="meter"
        aria-valuemin={0}
        aria-valuemax={max}
        aria-valuenow={value}
        aria-label={`${block.label}: ${block.value_display}, limit ${block.limit_display}`}
        className="relative h-2.5 rounded-full bg-surface"
      >
        <div className={"h-2.5 rounded-full " + tone} style={{ width: `${Math.min(100, (value / max) * 100)}%` }} />
        <div aria-hidden className="absolute -top-1 h-4.5 w-0.5 bg-charcoal" style={{ left: `${(limit / max) * 100}%` }} />
      </div>
      <p className="mt-1.5 text-xs text-charcoal/70">
        Yours: <span className="font-semibold text-charcoal">{block.value_display}</span> · Limit: {block.operator} {block.limit_display}
      </p>
      <Why why={block.why} />
    </div>
  );
}

// ---------- progress ----------
function ProgressBlock({ block }: BlockProps) {
  const total = Number(block.total) || 0;
  const done = Number(block.done) || 0;
  const items = block.items as { label: string; done: boolean }[] | undefined;
  return (
    <div className={CARD}>
      <div className="mb-1.5 flex justify-between text-xs text-charcoal/70">
        <span>{block.label}</span>
        <span>
          {done} of {total}
        </span>
      </div>
      <div
        role="progressbar"
        aria-label={block.label}
        aria-valuemin={0}
        aria-valuemax={total}
        aria-valuenow={done}
        className="h-2 overflow-hidden rounded-full bg-surface"
      >
        <div className="h-2 rounded-full bg-primary" style={{ width: `${total ? (done / total) * 100 : 0}%` }} />
      </div>
      {items && (
        <ul className="mt-2 grid gap-1 text-sm sm:grid-cols-2">
          {items.map((i) => (
            <li key={i.label} className="flex items-center gap-1.5">
              <CheckCircleIcon width={16} height={16} className={i.done ? "text-emerald-600" : "text-charcoal/30"} aria-hidden />
              <span className={i.done ? "" : "text-charcoal/70"}>{i.label}</span>
              <span className="sr-only">{i.done ? "provided" : "still needed"}</span>
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}

// ---------- cards ----------
function ResultCard({ block }: BlockProps) {
  return (
    <div className={CARD}>
      <div className="mb-2 flex items-center justify-between gap-2">
        <h3 className="font-semibold">{block.title}</h3>
        {block.outcome && <Pill text={block.outcome} />}
      </div>
      <dl className="grid gap-x-4 gap-y-1.5 text-sm sm:grid-cols-2">
        {(block.fields as { label: string; value: string }[]).map((f) => (
          <div key={f.label}>
            <dt className="text-xs text-charcoal/60">{f.label}</dt>
            <dd className="font-medium">{f.value}</dd>
          </div>
        ))}
      </dl>
    </div>
  );
}

function ApplicationCard({ block }: BlockProps) {
  const [copied, setCopied] = useState(false);
  const [downloading, setDownloading] = useState(false);
  const [reportError, setReportError] = useState("");
  async function getReport() {
    setDownloading(true);
    setReportError("");
    try {
      await downloadReport(block.number); // needs the sign-in token, so not a plain link
    } catch (err) {
      setReportError(err instanceof Error ? err.message : "Could not download the report.");
    } finally {
      setDownloading(false);
    }
  }
  async function copy() {
    try {
      await navigator.clipboard.writeText(block.number);
      setCopied(true);
      setTimeout(() => setCopied(false), 2000);
    } catch {
      setCopied(false);
    }
  }
  return (
    <div className="rounded-xl border border-primary/40 bg-gradient-to-br from-white to-primary/5 p-4">
      <p className="text-xs uppercase tracking-wide text-charcoal/60">Application number</p>
      <p className="mt-0.5 text-xl font-bold">
        <ApplicationLink number={block.number} className="text-deep" />
      </p>
      {block.status && <p className="mt-0.5 text-sm text-charcoal/70">{block.status}</p>}
      <div className="mt-3 flex flex-wrap gap-2">
        <button type="button" onClick={copy} className={BTN + " inline-flex items-center gap-1.5"}>
          <CopyIcon width={16} height={16} aria-hidden /> {copied ? "Copied" : "Copy"}
        </button>
        <button
          type="button"
          onClick={getReport}
          disabled={downloading}
          aria-busy={downloading || undefined}
          className={PRIMARY_BTN + " inline-flex items-center gap-1.5 disabled:cursor-wait disabled:opacity-70"}
        >
          <DownloadIcon width={16} height={16} aria-hidden /> {downloading ? "Preparing..." : "Download report"}
        </button>
      </div>
      {reportError && (
        <p role="alert" className="mt-2 text-sm text-red-700">
          {reportError}
        </p>
      )}
      <span role="status" className="sr-only">
        {copied ? "Application number copied" : ""}
      </span>
    </div>
  );
}

// ---------- decision (analytics chat) ----------
const DECISION_SOLID: Record<string, string> = {
  approve: "bg-emerald-700 hover:bg-emerald-800 focus-visible:ring-emerald-200",
  revert: "bg-amber-700 hover:bg-amber-800 focus-visible:ring-amber-200",
  reject: "bg-red-700 hover:bg-red-800 focus-visible:ring-red-200",
};
const DECISION_EDGE: Record<string, string> = { approve: "border-l-emerald-600", revert: "border-l-amber-500", reject: "border-l-red-600" };

/** Confirm an underwriter decision asked for in the chat: the reason is editable; nothing is recorded until Confirm. */
function DecisionBlock({ block, active, act }: BlockProps) {
  const id = useId();
  const [reason, setReason] = useState<string>(block.reason ?? "");
  const [error, setError] = useState("");
  const decision = block.decision as string;
  const label = block.label as string;

  function confirm(e: FormEvent) {
    e.preventDefault();
    if (block.reason_required && !reason.trim()) {
      setError("Please give a reason. The Relationship Manager will see it.");
      return;
    }
    act({ type: "confirm_decision", decision, reason: reason.trim(), label: `Confirm: ${label}` });
  }

  return (
    <form onSubmit={confirm} className={CARD + " space-y-3 border-l-4 " + (DECISION_EDGE[decision] ?? "")}>
      <label htmlFor={id} className="block text-sm font-semibold text-charcoal">
        {decision === "approve" ? "Approval summary" : decision === "revert" ? "Remark for the Relationship Manager" : "Reason for the Relationship Manager"}
        {block.reason_required && <span className="text-red-700"> *</span>}
      </label>
      <textarea
        id={id}
        value={reason}
        onChange={(e) => {
          setReason(e.target.value);
          setError("");
        }}
        disabled={!active}
        rows={Math.min(10, Math.max(4, reason.split("\n").length + 1))}
        maxLength={2000}
        className={INPUT + " resize-y leading-relaxed disabled:bg-surface/60 disabled:text-charcoal/70"}
      />
      {block.drafted && (
        <p className="text-xs text-charcoal/55">
          {block.generated
            ? "Generated from the open items of the application. Check it before you confirm."
            : "AI-drafted from the application and policy. Check it before you confirm."}
        </p>
      )}
      {error && (
        <p role="alert" className="text-sm text-red-700">
          {error}
        </p>
      )}
      <div className="flex flex-wrap gap-2">
        <button
          type="submit"
          disabled={!active}
          className={"rounded-full px-4 py-1.5 text-sm font-semibold text-white transition focus:outline-none focus-visible:ring-4 disabled:cursor-not-allowed disabled:bg-line " + (DECISION_SOLID[decision] ?? "bg-primary")}
        >
          Confirm: {label}
        </button>
        <button type="button" disabled={!active} onClick={() => act({ type: "cancel_decision", label: "Cancel" })} className={BTN}>
          Cancel
        </button>
      </div>
    </form>
  );
}

/** Confirm letting an open check pass, marked as allowed by the underwriter. The missing value is not filled in;
 *  the note (editable) is kept with the marker. Nothing changes until Confirm. */
function AllowanceBlock({ block, active, act }: BlockProps) {
  const id = useId();
  const [note, setNote] = useState<string>(block.note ?? "");
  const needs = (block.needs as string[] | undefined) ?? [];

  function confirm(e: FormEvent) {
    e.preventDefault();
    act({ type: "confirm_allow", rule_id: block.rule_id, note: note.trim(), label: `Confirm: allow ${block.rule_id}` });
  }

  return (
    <form onSubmit={confirm} className={CARD + " space-y-3 border-l-4 border-l-primary"}>
      <div className="flex flex-wrap items-center gap-2">
        <span className="font-mono text-xs font-semibold text-deep">{block.rule_id}</span>
        <span className="text-sm font-semibold text-charcoal">{block.text}</span>
        <Pill text={block.status} />
        <span aria-hidden className="text-charcoal/40">→</span>
        <Pill text="Pass" />
      </div>
      {needs.length > 0 && (
        <p className="text-xs text-charcoal/60">
          Stays empty in the application: <span className="font-mono">{needs.join(", ")}</span>
        </p>
      )}
      <label htmlFor={id} className="block text-sm font-semibold text-charcoal">
        Your note (kept with the "allowed by underwriter" marker)
      </label>
      <textarea
        id={id}
        value={note}
        onChange={(e) => setNote(e.target.value)}
        disabled={!active}
        rows={Math.min(6, Math.max(2, note.split("\n").length + 1))}
        maxLength={1000}
        className={INPUT + " resize-y leading-relaxed disabled:bg-surface/60 disabled:text-charcoal/70"}
      />
      <div className="flex flex-wrap gap-2">
        <button
          type="submit"
          disabled={!active}
          className="rounded-full bg-primary px-4 py-1.5 text-sm font-semibold text-white transition hover:bg-deep focus:outline-none focus-visible:ring-4 focus-visible:ring-primary/30 disabled:cursor-not-allowed disabled:bg-line"
        >
          Confirm: allow {block.rule_id}
        </button>
        <button type="button" disabled={!active} onClick={() => act({ type: "cancel_allow", label: "Cancel" })} className={BTN}>
          Cancel
        </button>
      </div>
    </form>
  );
}

function TextBlock({ block }: BlockProps) {
  return <p className="text-sm">{block.text}</p>;
}

const RENDERERS: Record<string, (p: BlockProps) => JSX.Element> = {
  text: TextBlock,
  table: TableBlock,
  buttons: ButtonsBlock,
  status: StatusBlock,
  upload: UploadBlock,
  assignments: AssignmentsBlock,
  editable_table: EditableTableBlock,
  meter: MeterBlock,
  progress: ProgressBlock,
  result_card: ResultCard,
  application_card: ApplicationCard,
  decision: DecisionBlock,
  allowance: AllowanceBlock,
};

export default function BlockView(props: BlockProps) {
  const Render = RENDERERS[props.block.type];
  return Render ? <Render {...props} /> : null;
}
