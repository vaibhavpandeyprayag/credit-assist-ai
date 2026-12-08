import { useCallback, useState } from "react";
import { useSearchParams } from "react-router-dom";
import { AlertCircleIcon, CheckCircleIcon, FileIcon, RefreshIcon, UploadIcon } from "../components/icons";
import { CARD, ErrorNotice, PageHeader, Skeleton, StatCard, useLoad } from "../components/ui/common";
import { dateTime } from "../lib/format";
import { getUploads } from "./api";
import FileModal from "./FileModal";
import { RangePicker, RANGES } from "./ObservabilityDashboard";
import type { UploadedFileRow, UploadsSummary } from "./types";
import ViewIconLink from "./ViewIconLink";

const TH = "px-5 py-2.5 text-[11px] font-semibold uppercase tracking-[0.12em] text-charcoal/50";
const TD = "px-5 py-3 text-sm text-charcoal";
const SUB = "block text-[11px] font-normal text-charcoal/50";
const int = (n: number) => n.toLocaleString("en-IN");
// The two summary boxes stop at 235 px; their title stays put and the rest scrolls.
const BOX = " flex max-h-[235px] flex-col overflow-hidden";
const SCROLL = "min-h-0 flex-1 overflow-y-auto focus:outline-none focus-visible:ring-4 focus-visible:ring-inset focus-visible:ring-primary/25";

/** 512 -> "512 B", 20_480 -> "20 KB", 3_250_000 -> "3.1 MB". */
export function bytes(n: number | null | undefined): string {
  if (n === null || n === undefined) return "-";
  if (n < 1024) return `${n} B`;
  if (n < 1024 * 1024) return `${Math.round(n / 1024)} KB`;
  return `${(n / (1024 * 1024)).toFixed(1)} MB`;
}

/** Admin: statistics of the files uploaded across sessions, and the newest files. */
export default function UploadsView() {
  const [params, setParams] = useSearchParams();
  const days = RANGES.find((r) => String(r.days) === params.get("days"))?.days ?? 7;
  const setDays = (d: number) => setParams(d === 7 ? {} : { days: String(d) }, { replace: true });
  const fetcher = useCallback((signal: AbortSignal) => getUploads(days, signal), [days]);
  const { load, reload } = useLoad(fetcher);

  return (
    <div className="mx-auto max-w-6xl space-y-6 px-5 py-8 sm:px-8 sm:py-10">
      <PageHeader
        eyebrow="Documents"
        title="Uploads"
        subtitle="Files uploaded across sessions: how many, how large, how they were read and what they were classified as."
        actions={
          <>
            <RangePicker days={days} onChange={setDays} />
            <button
              type="button"
              onClick={reload}
              className="inline-flex items-center gap-2 rounded-xl border border-line bg-white px-4 py-2.5 text-sm font-semibold text-charcoal transition hover:border-primary hover:text-deep focus:outline-none focus-visible:ring-4 focus-visible:ring-primary/25"
            >
              <RefreshIcon width={16} height={16} /> Refresh
            </button>
          </>
        }
      />

      {load.state === "error" && <ErrorNotice message={load.message} onRetry={reload} />}
      {load.state === "loading" && <Skeleton className="h-72" />}
      {load.state === "ready" && load.data.totals.files === 0 && (
        <div className={CARD + " flex flex-col items-center px-6 py-16 text-center"}>
          <span className="flex h-12 w-12 items-center justify-center rounded-2xl bg-primary/10 text-deep">
            <UploadIcon width={22} height={22} aria-hidden />
          </span>
          <h2 className="mt-4 text-base font-semibold text-charcoal">No uploads in this period</h2>
          <p className="mt-1 max-w-sm text-sm text-charcoal/60">Files uploaded in conversations appear here. Deleting a conversation deletes its files.</p>
        </div>
      )}
      {load.state === "ready" && load.data.totals.files > 0 && <Summary data={load.data} />}
    </div>
  );
}

/** The upload figures shown on the Dashboard: files, AI classification, total size. */
export function UploadStatCards({ t }: { t: UploadsSummary["totals"] }) {
  return (
    <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
      <StatCard compact label="Files uploaded" value={int(t.files)} hint={t.duplicates ? `${int(t.duplicates)} uploaded again (same file)` : "No repeated files"} Icon={UploadIcon} />
      <StatCard
        compact
        label="Classified successfully"
        value={int(t.ai_classified_files)}
        hint="Document type identified by AI"
        Icon={CheckCircleIcon}
        tone="emerald"
      />
      <StatCard
        compact
        label="Could not be classified"
        value={int(t.not_ai_classified_files)}
        hint={
          t.not_ai_classified_files === 0
            ? "AI classified every file"
            : `AI could not classify these${t.set_by_hand_files ? ` · ${int(t.set_by_hand_files)} later set by hand` : ""}`
        }
        Icon={AlertCircleIcon}
        tone={t.not_ai_classified_files ? "amber" : "emerald"}
      />
      <StatCard
        compact
        label="Total size"
        value={bytes(t.bytes)}
        hint={
          t.largest ? (
            <span className="block truncate" title={t.largest.name}>
              Largest: {t.largest.name} ({bytes(t.largest.bytes)})
            </span>
          ) : (
            "-"
          )
        }
        Icon={FileIcon}
      />
    </div>
  );
}

// "Classified" means the AI set the document type, as on the Dashboard's cards.
const FILTERS: { id: string; label: string; match: (f: UploadedFileRow) => boolean }[] = [
  { id: "all", label: "All", match: () => true },
  { id: "classified", label: "Classified", match: (f) => f.ai_classified },
  { id: "unclassified", label: "Could not be classified", match: (f) => !f.ai_classified },
];

function Summary({ data }: { data: UploadsSummary }) {
  const t = data.totals;
  const [filter, setFilter] = useState("all");
  const shown = data.files.filter(FILTERS.find((f) => f.id === filter)!.match);
  const [viewing, setViewing] = useState<UploadedFileRow | null>(null);
  const closeViewer = useCallback(() => setViewing(null), []);
  const classifiedTypes = data.by_document.map((d) => d.document).filter((name) => name !== "Not classified");
  return (
    <>
      {data.truncated && (
        <p role="note" className="rounded-xl border border-amber-200 bg-amber-50 px-4 py-2.5 text-sm text-amber-800">
          Only the newest files in this period are counted. Choose a shorter range for exact figures.
        </p>
      )}

      <div className="grid gap-4 lg:grid-cols-2">
        <section aria-label="By file type" className={CARD + BOX}>
          <h2 className="shrink-0 border-b border-line/60 px-5 py-3 text-base font-semibold text-charcoal">By file type</h2>
          <div className={SCROLL} tabIndex={0} aria-label="By file type, scrollable">
          <table className="w-full">
            <caption className="sr-only">Uploads by file type</caption>
            <thead className="sticky top-0 border-b border-line/60 bg-surface">
              <tr>
                <th scope="col" className={TH + " text-left"}>Type</th>
                <th scope="col" className={TH + " text-right"}>Files</th>
                <th scope="col" className={TH + " text-right"}>Pages</th>
                <th scope="col" className={TH + " text-right"}>Size</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-line/50">
              {data.by_type.map((r) => (
                <tr key={r.type}>
                  <th scope="row" className={TD + " text-left font-medium"}>{r.type}</th>
                  <td className={TD + " text-right tabular-nums"}>{int(r.files)}</td>
                  <td className={TD + " text-right tabular-nums"}>{int(r.pages)}</td>
                  <td className={TD + " text-right tabular-nums"}>{bytes(r.bytes)}</td>
                </tr>
              ))}
            </tbody>
          </table>
          </div>
        </section>

        <section aria-label="Classified as" className={CARD + BOX}>
          <header className="shrink-0 border-b border-line/60 px-5 py-3">
            <h2 className="text-base font-semibold text-charcoal">Classified as</h2>
            <p className="mt-0.5 text-xs text-charcoal/55">Document types the uploaded files were classified as.</p>
          </header>
          {classifiedTypes.length === 0 ? (
            <p className="px-5 py-4 text-sm text-charcoal/60">No file has been classified yet.</p>
          ) : (
            <ul className={SCROLL + " divide-y divide-line/50"} tabIndex={0} aria-label="Classified as, scrollable">
              {classifiedTypes.map((name) => (
                <li key={name} className="px-5 py-2.5 text-sm font-medium text-charcoal">
                  {name}
                </li>
              ))}
            </ul>
          )}
        </section>
      </div>

      <section aria-label="Uploaded files" className={CARD + " overflow-hidden"}>
        <header className="flex flex-wrap items-end justify-between gap-3 border-b border-line/60 px-5 py-3">
          <div>
            <h2 className="text-base font-semibold text-charcoal">Uploaded files</h2>
            <p className="mt-0.5 text-xs text-charcoal/55">
              {data.files.length < t.files ? `Newest ${data.files.length} of ${int(t.files)}.` : "Newest first."} Open a file to see its
              classification and the model calls that read it.
            </p>
          </div>
          <div role="radiogroup" aria-label="Show files" className="inline-flex rounded-xl bg-surface p-1 ring-1 ring-line/70">
            {FILTERS.map((f) => {
              const on = f.id === filter;
              const n = data.files.filter(f.match).length;
              return (
                <button
                  key={f.id}
                  type="button"
                  role="radio"
                  aria-checked={on}
                  onClick={() => setFilter(f.id)}
                  className={
                    "rounded-lg px-3 py-1.5 text-xs font-semibold transition focus:outline-none focus-visible:ring-4 focus-visible:ring-primary/30 " +
                    (on ? "bg-charcoal text-white" : "text-charcoal/70 hover:bg-white hover:text-charcoal")
                  }
                >
                  {f.label} <span className={on ? "text-white/70" : "text-charcoal/45"}>{n}</span>
                </button>
              );
            })}
          </div>
        </header>
        <div className="overflow-x-auto">
          <table className="w-full min-w-[960px]">
            <caption className="sr-only">Uploaded files, newest first</caption>
            <thead className="border-b border-line/60 bg-surface/60">
              <tr>
                <th scope="col" className={TH + " text-left"}>File</th>
                <th scope="col" className={TH + " text-left"}>User (Role)</th>
                <th scope="col" className={TH + " text-left"}>Classified as</th>
                <th scope="col" className={TH + " text-right"}>Pages</th>
                <th scope="col" className={TH + " text-right"}>Size</th>
                <th scope="col" className={TH + " text-right"}>Uploaded</th>
                <th scope="col" className={TH}>
                  <span className="sr-only">Details</span>
                </th>
              </tr>
            </thead>
            <tbody className="divide-y divide-line/50">
              {shown.length === 0 && (
                <tr>
                  <td colSpan={7} className="px-5 py-8 text-center text-sm text-charcoal/60">No files match this filter.</td>
                </tr>
              )}
              {shown.map((f) => (
                <tr key={f.file_id} className="align-top">
                  <th scope="row" className={TD + " max-w-xs text-left font-medium"}>
                    <button
                      type="button"
                      onClick={() => setViewing(f)}
                      aria-haspopup="dialog"
                      title={`View ${f.name}`}
                      className="block max-w-full truncate rounded text-left font-medium text-charcoal underline-offset-2 transition hover:text-deep hover:underline focus:outline-none focus-visible:ring-4 focus-visible:ring-primary/25"
                    >
                      {f.name}
                    </button>
                    <span className={SUB}>
                      {f.type}
                      {f.duplicate && <span className="ml-2 font-semibold text-amber-700">Uploaded more than once</span>}
                    </span>
                  </th>
                  <td className={TD + " whitespace-nowrap"}>
                    {f.owner ?? "-"}
                    {f.owner_role && <span className="text-charcoal/55"> ({f.owner_role.toUpperCase()})</span>}
                  </td>
                  <td className={TD}>
                    {f.documents.length ? f.documents.join(", ") : <span className="text-charcoal/50">Not classified</span>}
                  </td>
                  <td className={TD + " whitespace-nowrap text-right tabular-nums"}>
                    {f.page_count > f.pages_read ? `${f.pages_read} of ${f.page_count}` : f.pages_read}
                    <span className={SUB}>
                      {f.text_pages} text · {f.image_pages} image
                    </span>
                  </td>
                  <td className={TD + " text-right tabular-nums"}>{bytes(f.size)}</td>
                  <td className={TD + " whitespace-nowrap text-right text-xs text-charcoal/60"}>{dateTime(f.uploaded_at)}</td>
                  <td className="px-5 py-3 text-right">
                    <ViewIconLink to={`/admin/uploads/${encodeURIComponent(f.file_id)}`} label={`View details of ${f.name}`} />
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </section>
      {viewing && <FileModal f={viewing} onClose={closeViewer} />}
    </>
  );
}
