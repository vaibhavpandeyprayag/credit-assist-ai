import { useCallback, useEffect, useRef, useState, type ReactNode } from "react";
import { Link, useParams } from "react-router-dom";
import { getApplication } from "../../api";
import AgentProgress from "../../components/application/AgentProgress";
import EligibilityPanel from "../../components/application/EligibilityPanel";
import ExtractionPanel from "../../components/application/ExtractionPanel";
import { DownloadIcon } from "../../components/icons";
import { STAFF_HOME } from "../../config/staffNav";
import { formatBytes, groupDocuments } from "../../lib/documents";
import { DECISION_PILL, saveApplicationPdf, statusLabel, when } from "../../lib/applications";
import type { ApplicationDocument, ApplicationInput, ApplicationRecord } from "../../types";

type Load = { state: "loading" } | { state: "error"; message: string } | { state: "ready"; data: ApplicationRecord };

const SECTIONS = [
  { id: "inputs", label: "Inputs" },
  { id: "documents", label: "Documents" },
  { id: "extraction", label: "Extracted information" },
  { id: "eligibility", label: "Eligibility" },
  { id: "history", label: "History" },
];

function Section({ id, title, subtitle, children }: { id: string; title: string; subtitle?: string; children: ReactNode }) {
  return (
    <section id={id} aria-labelledby={`${id}-title`} className="scroll-mt-4 space-y-3">
      <div>
        <h2 id={`${id}-title`} className="text-lg font-semibold text-charcoal">
          {title}
        </h2>
        {subtitle && <p className="text-sm text-charcoal/60">{subtitle}</p>}
      </div>
      {children}
    </section>
  );
}

const CARD = "rounded-2xl border border-line bg-white p-5 shadow-sm";

/** One submitted application, shown as the RM saw it: inputs, documents, extraction and eligibility. */
export default function ApplicationView({ backTo = STAFF_HOME }: { backTo?: string }) {
  const { applicationNo = "" } = useParams();
  const [load, setLoad] = useState<Load>({ state: "loading" });
  const [download, setDownload] = useState<"idle" | "loading" | string>("idle"); // string = error message
  const sentinel = useRef<HTMLDivElement>(null);
  const [stuck, setStuck] = useState(false); // the section bar is pinned to the top of the window

  const ready = load.state === "ready";
  useEffect(() => {
    const el = sentinel.current;
    if (!ready || !el) return;
    const observer = new IntersectionObserver(([entry]) => setStuck(!entry.isIntersecting && entry.boundingClientRect.top < 0));
    observer.observe(el);
    return () => observer.disconnect();
  }, [ready]);

  const fetchIt = useCallback(
    (signal?: AbortSignal) => {
      setLoad({ state: "loading" });
      getApplication(applicationNo, signal)
        .then((data) => setLoad({ state: "ready", data }))
        .catch((err) => {
          if (err instanceof DOMException && err.name === "AbortError") return;
          setLoad({ state: "error", message: err instanceof Error ? err.message : "Could not open this application." });
        });
    },
    [applicationNo],
  );

  useEffect(() => {
    const ctrl = new AbortController();
    fetchIt(ctrl.signal);
    return () => ctrl.abort();
  }, [fetchIt]);

  useEffect(() => {
    document.title = `${applicationNo} · Credit Assist AI`;
  }, [applicationNo]);

  const back = (
    <Link to={backTo} className="text-sm font-semibold text-primary hover:text-deep hover:underline">
      ← Back to dashboard
    </Link>
  );

  if (load.state === "loading") {
    return (
      <div className="mx-auto max-w-5xl space-y-4">
        {back}
        <p role="status" className="flex items-center gap-2 text-sm text-charcoal/70">
          <span aria-hidden className="h-4 w-4 animate-spin rounded-full border-2 border-primary border-t-transparent" />
          Opening application {applicationNo}...
        </p>
      </div>
    );
  }
  if (load.state === "error") {
    return (
      <div className="mx-auto max-w-5xl space-y-4">
        {back}
        <p role="alert" className="rounded-xl border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-700">
          {load.message}{" "}
          <button type="button" onClick={() => fetchIt()} className="font-semibold underline">
            Retry
          </button>
        </p>
      </div>
    );
  }

  const app = load.data;
  const pill = DECISION_PILL[app.decision];
  const input = (key: string) => app.inputs.find((i) => i.key === key)?.display || "-";
  const extracted = app.documents.filter((d) => d.extraction);
  const totalMs = app.eligibility_steps.reduce((t, s) => t + (s.ms ?? 0), 0);

  async function downloadPdf() {
    setDownload("loading");
    try {
      await saveApplicationPdf(app.application_no);
      setDownload("idle");
    } catch (err) {
      setDownload(err instanceof Error ? err.message : "Could not download the summary.");
    }
  }

  const facts: [string, ReactNode][] = [
    ["Applicant", app.applicant.name || input("applicant_name")],
    ["Phone", app.applicant.phone || input("applicant_phone")],
    ["Product", app.product.name],
    ["Loan amount", input("loan_amount")],
    ["Tenure", input("loan_tenure_years")],
    ["Submitted", when(app.created_at)],
    ["Submitted by", `${app.created_by.name} (${app.created_by.role})`],
    ["Status", statusLabel(app.status)],
  ];

  return (
    <div className="mx-auto max-w-5xl space-y-6">
      {back}

      {/* Header */}
      <div className="overflow-hidden rounded-2xl border border-line bg-white shadow-sm">
        <div className="flex flex-col gap-3 bg-gradient-to-r from-charcoal via-deep to-primary px-6 py-5 text-white sm:flex-row sm:items-center sm:justify-between">
          <div>
            <p className="text-xs font-semibold uppercase tracking-wide text-white/75">Application no.</p>
            <h1 className="font-mono text-2xl font-bold tracking-wide">{app.application_no}</h1>
          </div>
          <div className="flex flex-wrap items-center gap-3">
            <span className={"rounded-full px-3 py-1 text-sm font-semibold " + pill.tone}>
              <span className="sr-only">Eligibility: </span>
              {pill.label}
            </span>
            <button
              type="button"
              onClick={downloadPdf}
              disabled={download === "loading"}
              aria-busy={download === "loading" || undefined}
              className="inline-flex items-center gap-2 rounded-xl bg-white px-4 py-2 text-sm font-semibold text-deep shadow transition hover:bg-surface focus:outline-none focus:ring-4 focus:ring-white/40 disabled:cursor-wait disabled:opacity-70"
            >
              <DownloadIcon className="h-4 w-4" />
              {download === "loading" ? "Preparing PDF..." : "Download summary (PDF)"}
            </button>
          </div>
        </div>
        <dl className="grid gap-px bg-line sm:grid-cols-2 lg:grid-cols-4">
          {facts.map(([k, v]) => (
            <div key={k} className="bg-white px-5 py-3">
              <dt className="text-xs text-charcoal/60">{k}</dt>
              <dd className="mt-0.5 font-semibold text-charcoal">{v}</dd>
            </div>
          ))}
        </dl>
        {download !== "idle" && download !== "loading" && (
          <p role="alert" className="border-t border-line px-5 py-2 text-sm text-red-700">
            {download}
          </p>
        )}
      </div>

      {/* In-page navigation. The sentinel just above it scrolls out of view exactly when the bar sticks. */}
      <div ref={sentinel} aria-hidden className="h-px" />
      <nav
        aria-label="Application sections"
        className={
          "sticky top-0 z-10 -mx-1 -mt-6 overflow-x-auto px-1 py-2 backdrop-blur transition-[box-shadow,border-color,background-color] duration-200 " +
          (stuck
            ? "rounded-b-xl border-x border-b border-line bg-white/95 px-3 shadow-lg shadow-charcoal/10"
            : "border-x border-b border-transparent bg-surface/95")
        }
      >
        <ul className="flex min-w-max gap-2">
          {SECTIONS.map((s) => (
            <li key={s.id}>
              <a
                href={`#${s.id}`}
                className="inline-block rounded-full border border-line bg-white px-3 py-1.5 text-sm font-medium text-charcoal transition hover:border-primary hover:text-primary focus:outline-none focus-visible:ring-4 focus-visible:ring-primary/30"
              >
                {s.label}
              </a>
            </li>
          ))}
        </ul>
      </nav>

      <Section id="inputs" title="Application inputs" subtitle="Entered by the RM.">
        <Inputs inputs={app.inputs} />
      </Section>

      <Section
        id="documents"
        title="Documents checklist"
        subtitle={`${app.documents.filter((d) => d.provided).length} of ${app.documents.length} provided. Files were read for extraction; only their names and sizes are kept.`}
      >
        <Checklist documents={app.documents} />
      </Section>

      <Section id="extraction" title="Extracted information" subtitle="What the Document Agent read from each document, as shown to the RM.">
        {extracted.length ? (
          groupDocuments(extracted).map(([group, docs]) => (
            <div key={group} className={CARD}>
              <h3 className="text-sm font-semibold uppercase tracking-wide text-charcoal/60">{group}</h3>
              <div className="mt-3 space-y-4 divide-y divide-line/70">
                {docs.map((d) => (
                  <div key={d.key} className="pt-4 first:pt-0">
                    <p className="text-sm font-semibold text-charcoal">{d.label}</p>
                    <FileChips doc={d} />
                    <ExtractionPanel state={{ status: "result", result: d.extraction! }} />
                  </div>
                ))}
              </div>
            </div>
          ))
        ) : (
          <p className={CARD + " text-sm text-charcoal/60"}>No extraction results were recorded.</p>
        )}
      </Section>

      <Section id="eligibility" title="Eligibility report" subtitle="The Policy Agent's check at submission, exactly as the RM saw it.">
        {app.eligibility_steps.length > 0 && (
          <AgentProgress agent="Policy Agent" steps={app.eligibility_steps} running={false} failed={false} startedAt={1} finishedAt={1 + totalMs} />
        )}
        <EligibilityPanel result={app.eligibility} />
      </Section>

      <Section id="history" title="History">
        <ol className={CARD + " space-y-3"}>
          {app.events.map((e, i) => (
            <li key={i} className="flex gap-3 text-sm">
              <span aria-hidden className="mt-1.5 h-2 w-2 shrink-0 rounded-full bg-primary" />
              <div>
                <p className="font-medium text-charcoal">
                  {e.action.charAt(0).toUpperCase() + e.action.slice(1).replace(/_/g, " ")} by {e.by.name} ({e.by.role})
                </p>
                <p className="text-xs text-charcoal/60">
                  {when(e.at)} · {e.detail}
                </p>
              </div>
            </li>
          ))}
        </ol>
      </Section>
    </div>
  );
}

function Inputs({ inputs }: { inputs: ApplicationInput[] }) {
  const groups = new Map<string, ApplicationInput[]>();
  for (const i of inputs) groups.set(i.group, [...(groups.get(i.group) ?? []), i]);
  return (
    <div className="grid gap-4 md:grid-cols-2">
      {[...groups.entries()].map(([group, items]) => (
        <div key={group} className={CARD}>
          <h3 className="text-sm font-semibold uppercase tracking-wide text-charcoal/60">{group}</h3>
          <dl className="mt-2 divide-y divide-line/70">
            {items.map((i) => (
              <div key={i.key} className="grid grid-cols-[minmax(8rem,12rem)_1fr] gap-3 py-1.5 text-sm">
                <dt className="text-charcoal/60">{i.label}</dt>
                <dd className="font-medium text-charcoal">{i.display || <span className="italic text-charcoal/40">Not given</span>}</dd>
              </div>
            ))}
          </dl>
        </div>
      ))}
    </div>
  );
}

const EXTRACTION_PILL: Record<string, { label: string; tone: string }> = {
  extracted: { label: "Extracted", tone: "bg-emerald-100 text-emerald-900" },
  needs_review: { label: "Needs review", tone: "bg-amber-100 text-amber-900" },
  error: { label: "Error", tone: "bg-red-100 text-red-800" },
  missing: { label: "Missing", tone: "bg-amber-100 text-amber-900" },
  skipped: { label: "Skipped", tone: "bg-surface text-charcoal/60" },
  not_configured: { label: "Not configured", tone: "bg-surface text-charcoal/60" },
};

function Checklist({ documents }: { documents: ApplicationDocument[] }) {
  return (
    <div className="overflow-x-auto rounded-2xl border border-line bg-white shadow-sm">
      <table className="w-full min-w-[40rem] text-left text-sm">
        <caption className="sr-only">Documents checklist</caption>
        <thead className="bg-surface/70 text-xs uppercase tracking-wide text-charcoal/60">
          <tr>
            <th scope="col" className="px-4 py-2.5 font-semibold">Document</th>
            <th scope="col" className="px-4 py-2.5 font-semibold">Provided</th>
            <th scope="col" className="px-4 py-2.5 font-semibold">Files / value</th>
            <th scope="col" className="px-4 py-2.5 font-semibold">Extraction</th>
          </tr>
        </thead>
        <tbody className="divide-y divide-line">
          {documents.map((d) => {
            const x = d.extraction ? EXTRACTION_PILL[d.extraction.status] : null;
            return (
              <tr key={d.key} className="align-top">
                <th scope="row" className="px-4 py-2.5 font-medium text-charcoal">
                  {d.label}
                  <p className="text-xs font-normal text-charcoal/50">
                    {d.group} · {d.required ? "Required" : "Optional"}
                  </p>
                </th>
                <td className="px-4 py-2.5">
                  {d.provided ? (
                    <span className="font-semibold text-emerald-700">✓ Yes</span>
                  ) : (
                    <span className="text-charcoal/50">No</span>
                  )}
                </td>
                <td className="px-4 py-2.5">
                  {d.files.length ? (
                    <ul className="space-y-0.5">
                      {d.files.map((f, i) => (
                        <li key={i}>
                          {f.name} <span className="text-xs text-charcoal/50">· {formatBytes(f.size)}</span>
                        </li>
                      ))}
                    </ul>
                  ) : d.value ? (
                    String(d.value)
                  ) : (
                    <span className="text-charcoal/40">-</span>
                  )}
                </td>
                <td className="px-4 py-2.5">
                  {x ? <span className={"rounded-full px-2 py-0.5 text-xs font-semibold " + x.tone}>{x.label}</span> : <span className="text-charcoal/40">-</span>}
                </td>
              </tr>
            );
          })}
        </tbody>
      </table>
    </div>
  );
}

function FileChips({ doc }: { doc: ApplicationDocument }) {
  if (!doc.files.length) return doc.value ? <p className="mt-1 text-xs text-charcoal/60">Entered value: {String(doc.value)}</p> : null;
  return (
    <ul className="mt-1 flex flex-wrap gap-1.5">
      {doc.files.map((f, i) => (
        <li key={i} className="rounded-full bg-surface px-2.5 py-0.5 text-xs text-charcoal/70">
          {f.name} · {formatBytes(f.size)}
        </li>
      ))}
    </ul>
  );
}
