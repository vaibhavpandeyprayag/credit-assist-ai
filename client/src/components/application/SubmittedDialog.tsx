import { useEffect, useId, useRef, useState } from "react";
import { createPortal } from "react-dom";
import { saveApplicationPdf } from "../../lib/applications";
import type { SubmittedApplication } from "../../types";
import { CheckCircleIcon, CloseIcon, CopyIcon, DownloadIcon } from "../icons";

interface SubmittedDialogProps {
  app: SubmittedApplication;
  applicantName: string;
  productName: string;
  onClose: () => void;
  onStartNew: () => void;
}

const DECISION = {
  eligible: { label: "Eligible", tone: "bg-emerald-100 text-emerald-900" },
  refer: { label: "Refer", tone: "bg-amber-100 text-amber-900" },
  not_eligible: { label: "Not eligible", tone: "bg-red-100 text-red-800" },
} as const;

const FOCUSABLE = 'button:not([disabled]), [href], input, select, textarea, [tabindex]:not([tabindex="-1"])';

/**
 * Centred modal over a dimmed page, shown after a successful submission: the application
 * number with a copy button, and the PDF summary download.
 * The page behind is inert (no focus, no clicks, hidden from screen readers); Tab stays in the
 * modal, Escape closes it, and focus goes back where it was.
 */
export default function SubmittedDialog({ app, applicantName, productName, onClose, onStartNew }: SubmittedDialogProps) {
  const titleId = useId();
  const descId = useId();
  const panel = useRef<HTMLDivElement>(null);
  const copyButton = useRef<HTMLButtonElement>(null);
  const [copied, setCopied] = useState(false);
  const [download, setDownload] = useState<{ state: "idle" | "loading" } | { state: "error"; message: string }>({ state: "idle" });

  useEffect(() => {
    const previous = document.activeElement as HTMLElement | null;
    const root = document.getElementById("root");
    root?.setAttribute("inert", "");
    const overflow = document.body.style.overflow;
    document.body.style.overflow = "hidden"; // no page scrolling behind the modal
    copyButton.current?.focus();
    return () => {
      root?.removeAttribute("inert");
      document.body.style.overflow = overflow;
      previous?.focus?.();
    };
  }, []);

  function onKeyDown(e: React.KeyboardEvent) {
    if (e.key === "Escape") {
      e.preventDefault();
      onClose();
    } else if (e.key === "Tab" && panel.current) {
      const items = [...panel.current.querySelectorAll<HTMLElement>(FOCUSABLE)];
      if (!items.length) return;
      const first = items[0];
      const last = items[items.length - 1];
      if (e.shiftKey && document.activeElement === first) {
        e.preventDefault();
        last.focus();
      } else if (!e.shiftKey && document.activeElement === last) {
        e.preventDefault();
        first.focus();
      }
    }
  }

  async function copy() {
    try {
      await navigator.clipboard.writeText(app.application_no);
      setCopied(true);
      window.setTimeout(() => setCopied(false), 2000);
    } catch {
      // Clipboard blocked (e.g. not a secure context): select the number so Ctrl+C works.
      const el = document.getElementById("submitted-application-no");
      if (el) window.getSelection()?.selectAllChildren(el);
    }
  }

  async function downloadPdf() {
    setDownload({ state: "loading" });
    try {
      await saveApplicationPdf(app.application_no);
      setDownload({ state: "idle" });
    } catch (err) {
      setDownload({ state: "error", message: err instanceof Error ? err.message : "Could not download the summary." });
    }
  }

  const decision = DECISION[app.decision];

  return createPortal(
    <div className="fixed inset-0 z-[100] flex items-center justify-center bg-charcoal/60 p-4 backdrop-blur-sm" onKeyDown={onKeyDown}>
      <div
        ref={panel}
        role="dialog"
        aria-modal="true"
        aria-labelledby={titleId}
        aria-describedby={descId}
        className="w-full max-w-md overflow-hidden rounded-2xl bg-white text-charcoal shadow-2xl shadow-charcoal/40"
      >
        <div className="flex items-start gap-3 bg-gradient-to-r from-charcoal via-deep to-primary px-6 py-5 text-white">
          <CheckCircleIcon className="mt-0.5 h-7 w-7 shrink-0" />
          <div className="min-w-0 flex-1">
            <h2 id={titleId} className="text-lg font-semibold">
              Application submitted
            </h2>
            <p id={descId} className="mt-0.5 text-sm text-white/85">
              {applicantName ? `${applicantName} · ` : ""}
              {productName}
            </p>
          </div>
          <button
            type="button"
            onClick={onClose}
            aria-label="Close"
            className="rounded-lg p-1 text-white/80 transition hover:bg-white/15 hover:text-white focus:outline-none focus-visible:ring-4 focus-visible:ring-white/40"
          >
            <CloseIcon className="h-5 w-5" />
          </button>
        </div>

        <div className="space-y-5 p-6">
          <div className="text-center">
            <p className="text-xs font-semibold uppercase tracking-wide text-charcoal/60">Application no.</p>
            <div className="mt-2 flex items-center justify-center gap-2">
              <span id="submitted-application-no" className="select-all font-mono text-3xl font-bold tracking-wide text-deep">
                {app.application_no}
              </span>
              <button
                ref={copyButton}
                type="button"
                onClick={copy}
                aria-label={copied ? "Copied" : `Copy application number ${app.application_no}`}
                title={copied ? "Copied" : "Copy"}
                className="rounded-lg border border-line bg-white p-2 text-charcoal transition hover:border-primary hover:text-primary focus:outline-none focus-visible:ring-4 focus-visible:ring-primary/30"
              >
                {copied ? <CheckCircleIcon className="h-5 w-5 text-emerald-600" /> : <CopyIcon className="h-5 w-5" />}
              </button>
            </div>
            <p className="mt-1 h-4 text-xs font-medium text-emerald-700" aria-live="polite">
              {copied ? "Copied to clipboard" : ""}
            </p>
            <p className="mt-2 text-sm text-charcoal/70">
              Eligibility <span className={"rounded-full px-2 py-0.5 text-xs font-semibold " + decision.tone}>{decision.label}</span>{" "}
              · submitted {new Date(app.created_at).toLocaleString("en-IN")}
            </p>
          </div>

          {download.state === "error" && (
            <p role="alert" className="rounded-xl border border-red-200 bg-red-50 px-3 py-2 text-sm text-red-700">
              {download.message}
            </p>
          )}

          <div className="space-y-2">
            <button
              type="button"
              onClick={downloadPdf}
              disabled={download.state === "loading"}
              aria-busy={download.state === "loading" || undefined}
              className="inline-flex w-full items-center justify-center gap-2 rounded-xl bg-primary px-4 py-3 font-semibold text-white shadow-lg shadow-primary/30 transition hover:bg-deep focus:outline-none focus:ring-4 focus:ring-primary/30 disabled:cursor-wait disabled:opacity-70"
            >
              <DownloadIcon className="h-5 w-5" />
              {download.state === "loading" ? "Preparing PDF..." : "Download application summary (PDF)"}
            </button>
            <button
              type="button"
              onClick={onStartNew}
              className="w-full rounded-xl border border-line bg-white px-4 py-2.5 text-sm font-semibold text-charcoal transition hover:border-primary focus:outline-none focus:ring-4 focus:ring-primary/30"
            >
              Start a new application
            </button>
          </div>
        </div>
      </div>
    </div>,
    document.body,
  );
}
