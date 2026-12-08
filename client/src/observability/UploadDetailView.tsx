import { useCallback, useState, type ReactNode } from "react";
import { Link, useLocation, useParams } from "react-router-dom";
import { EyeIcon } from "../components/icons";
import { CARD, ErrorNotice, Skeleton, useLoad } from "../components/ui/common";
import { dateTime, pct } from "../lib/format";
import { getUpload } from "./api";
import { OutcomePill } from "./CallsTable";
import FileModal from "./FileModal";
import { callPath } from "./ObservabilityDashboard";
import type { UploadDetail } from "./types";
import { bytes } from "./UploadsView";
import ViewIconLink from "./ViewIconLink";

const TH = "px-5 py-2.5 text-[11px] font-semibold uppercase tracking-[0.12em] text-charcoal/50";
const TD = "px-5 py-3 text-sm text-charcoal";
const BY: Record<string, string> = { ai: "AI", user: "Set by hand" };

/** Admin: one uploaded file: its details, pages, classification, and the model calls that read it. */
export default function UploadDetailView() {
  const { id = "" } = useParams();
  const fetcher = useCallback((signal: AbortSignal) => getUpload(id, signal), [id]);
  const { load, reload } = useLoad(fetcher);

  return (
    <div className="mx-auto max-w-6xl space-y-6 px-5 py-8 sm:px-8 sm:py-10">
      <Link
        to="/admin/uploads"
        className="inline-flex items-center gap-1.5 rounded text-sm font-semibold text-deep hover:underline focus:outline-none focus-visible:ring-4 focus-visible:ring-primary/25"
      >
        <span aria-hidden>←</span> Uploads
      </Link>
      {load.state === "error" && <ErrorNotice message={load.message} onRetry={reload} />}
      {load.state === "loading" && <Skeleton className="h-96" />}
      {load.state === "ready" && <Detail f={load.data} />}
    </div>
  );
}

function Detail({ f }: { f: UploadDetail }) {
  const location = useLocation();
  const here = location.pathname + location.search; // where a call's Back link returns
  const textPages = f.pages.filter((p) => p.source === "text").length;
  const [viewing, setViewing] = useState(false);
  const closeViewer = useCallback(() => setViewing(false), []);

  return (
    <>
      {/* Not the shared PageHeader: the title is smaller on small screens and the View button stays beside it. */}
      <div className="flex items-start justify-between gap-3">
        <div className="min-w-0">
          <p className="text-xs font-semibold uppercase tracking-[0.16em] text-primary">Uploaded file · {f.type}</p>
          <h1 className="mt-1 break-words text-lg font-semibold tracking-tight text-charcoal sm:text-2xl lg:text-[28px]">{f.name}</h1>
          <p className="mt-1.5 text-sm text-charcoal/60">
            <span
              className={
                "inline-flex items-center gap-1.5 rounded-full px-2.5 py-1 text-xs font-semibold ring-1 " +
                (f.ai_classified ? "bg-emerald-50 text-emerald-800 ring-emerald-200" : "bg-amber-50 text-amber-800 ring-amber-200")
              }
            >
              {f.ai_classified ? "Classified by AI" : "Could not be classified by AI"}
            </span>
          </p>
        </div>
        <button
          type="button"
          onClick={() => setViewing(true)}
          aria-haspopup="dialog"
          className="mt-5 inline-flex shrink-0 items-center gap-1.5 rounded-lg border border-line bg-white px-3 py-1.5 text-sm font-semibold text-charcoal transition hover:border-primary hover:text-deep focus:outline-none focus-visible:ring-4 focus-visible:ring-primary/25"
        >
          <EyeIcon width={16} height={16} aria-hidden /> View
          <span className="sr-only"> {f.name}</span>
        </button>
      </div>
      {viewing && <FileModal f={f} onClose={closeViewer} />}

      <section aria-label="File details" className={CARD + " grid gap-x-8 gap-y-4 p-5 sm:grid-cols-2 lg:grid-cols-4"}>
        <Field label="Uploaded by" value={f.owner ? `${f.owner}${f.owner_role ? ` (${f.owner_role.toUpperCase()})` : ""}` : "-"} />
        <Field label="Uploaded" value={dateTime(f.uploaded_at)} />
        <Field label="Size" value={bytes(f.size)} />
        <Field label="Content type" value={<span className="font-mono text-[13px]">{f.content_type ?? "-"}</span>} />
        <Field
          label="Pages"
          value={
            <>
              {f.page_count > f.pages_read ? `${f.pages_read} read of ${f.page_count}` : f.pages_read}
              <span className="block text-xs text-charcoal/55">
                {textPages} with text · {f.pages.length - textPages} as images
              </span>
            </>
          }
        />
        <Field
          label="Session"
          value={
            f.session_id ? (
              <Link to={`/admin/sessions/${encodeURIComponent(f.session_id)}`} className="font-mono text-[13px] text-deep hover:underline">
                {f.session_id.slice(0, 12)}
              </Link>
            ) : (
              "-"
            )
          }
        />
        <Field label="Same file uploaded elsewhere" value={f.copies ? `${f.copies} other upload${f.copies === 1 ? "" : "s"}` : "No"} />
        <Field label="SHA-256" value={<span className="break-all font-mono text-[11px] text-charcoal/70">{f.sha256 ?? "-"}</span>} />
      </section>

      <section aria-label="Classification" className={CARD + " overflow-hidden"}>
        <header className="border-b border-line/60 px-5 py-3">
          <h2 className="text-base font-semibold text-charcoal">Classification</h2>
          <p className="mt-0.5 text-xs text-charcoal/55">
            How the file's pages were assigned to document types. The AI sets a type only above its confidence threshold.
          </p>
        </header>
        {f.segments.length === 0 ? (
          <p className="px-5 py-4 text-sm text-charcoal/60">The file has not been classified.</p>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full min-w-[640px]">
              <caption className="sr-only">Classification of the file's pages</caption>
              <thead className="border-b border-line/60 bg-surface/60">
                <tr>
                  <th scope="col" className={TH + " text-left"}>Pages</th>
                  <th scope="col" className={TH + " text-left"}>Document type</th>
                  <th scope="col" className={TH + " text-left"}>Set by</th>
                  <th scope="col" className={TH + " text-left"}>AI suggestion</th>
                  <th scope="col" className={TH + " text-right"}>AI confidence</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-line/50">
                {f.segments.map((s, i) => (
                  <tr key={i}>
                    <td className={TD + " tabular-nums"}>{s.pages.length ? s.pages.join(", ") : "-"}</td>
                    <td className={TD + " font-medium"}>{s.document ?? <span className="font-normal text-charcoal/50">Not classified</span>}</td>
                    <td className={TD}>{s.by ? BY[s.by] ?? s.by : "-"}</td>
                    <td className={TD}>{s.suggested ?? <span className="text-charcoal/50">None</span>}</td>
                    <td className={TD + " text-right tabular-nums"}>{s.confidence === null ? "-" : pct(s.confidence)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </section>

      <section aria-label="Model calls that read this file" className={CARD + " overflow-hidden"}>
        <header className="border-b border-line/60 px-5 py-3">
          <h2 className="text-base font-semibold text-charcoal">Model calls</h2>
          <p className="mt-0.5 text-xs text-charcoal/55">The classification and extraction calls that read this file, oldest first.</p>
        </header>
        {f.calls.length === 0 ? (
          <p className="px-5 py-4 text-sm text-charcoal/60">No model call has read this file yet.</p>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full min-w-[640px] table-fixed">
              <caption className="sr-only">Model calls that read {f.name}, oldest first</caption>
              <colgroup>
                <col className="w-48" />
                <col />
                <col className="w-20" />
              </colgroup>
              <thead className="border-b border-line/60 bg-surface/60">
                <tr>
                  <th scope="col" className={TH + " text-left"}>Time</th>
                  <th scope="col" className={TH + " text-left"}>Prompt and response</th>
                  <th scope="col" className={TH}>
                    <span className="sr-only">Details</span>
                  </th>
                </tr>
              </thead>
              <tbody className="divide-y divide-line/50">
                {f.calls.map((c) => {
                  const to = callPath(c.id, here);
                  return (
                    <tr key={c.id} className="align-top">
                      <td className={TD + " whitespace-nowrap"}>{dateTime(c.at)}</td>
                      <td className="min-w-0 px-5 py-3">
                        <Link
                          to={to}
                          title={c.prompt_preview ?? undefined}
                          className="block truncate rounded text-sm text-charcoal underline-offset-2 transition hover:text-deep hover:underline focus:outline-none focus-visible:ring-4 focus-visible:ring-primary/25"
                        >
                          {c.prompt_preview ?? <span className="text-charcoal/45">Prompt not recorded</span>}
                        </Link>
                        <div className="mt-1.5">
                          <OutcomePill status={c.status} name={c.response_name} code={c.status_code} />
                        </div>
                      </td>
                      <td className="px-5 py-3 text-right">
                        <ViewIconLink to={to} label={`View call of ${dateTime(c.at)}`} />
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        )}
      </section>
    </>
  );
}

function Field({ label, value }: { label: string; value: ReactNode }) {
  return (
    <div className="min-w-0">
      <p className="text-[11px] font-semibold uppercase tracking-[0.12em] text-charcoal/50">{label}</p>
      <div className="mt-1 text-sm text-charcoal">{value}</div>
    </div>
  );
}
