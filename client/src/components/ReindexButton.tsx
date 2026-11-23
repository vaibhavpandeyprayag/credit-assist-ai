import { useState } from "react";
import { reindexCorpus } from "../api";
import { RefreshIcon } from "./icons";

type Status = { kind: "ok" | "error"; text: string } | null;

/** Deletes every policy chunk, then indexes all PDFs in the policy folder again. */
export default function ReindexButton() {
  const [loading, setLoading] = useState(false);
  const [status, setStatus] = useState<Status>(null);

  async function handleClick() {
    const sure = window.confirm(
      "Re-index the policy documents?\n\nThis deletes ALL indexed policy chunks, then reads and indexes every PDF in the policy folder again. It takes a minute or two.",
    );
    if (!sure) return;
    setLoading(true);
    setStatus(null);
    try {
      const r = await reindexCorpus();
      setStatus({ kind: "ok", text: `${r.files.length} PDFs, ${r.chunks_ingested} chunks indexed.` });
    } catch (err) {
      setStatus({ kind: "error", text: err instanceof Error ? err.message : "Re-index failed." });
    } finally {
      setLoading(false);
    }
  }

  return (
    <div className="flex flex-col items-end gap-1">
      <button
        type="button"
        onClick={handleClick}
        disabled={loading}
        className="inline-flex items-center gap-1.5 rounded-full border border-line px-3 py-1.5 text-xs font-medium text-charcoal transition hover:border-primary hover:text-deep focus:outline-none focus-visible:ring-4 focus-visible:ring-primary/30 disabled:cursor-not-allowed disabled:opacity-60"
      >
        <RefreshIcon className={loading ? "animate-spin" : ""} width={16} height={16} aria-hidden />
        {loading ? "Re-indexing..." : "Re-index policies"}
      </button>
      <p role="status" className={"max-w-64 text-right text-xs " + (status?.kind === "error" ? "text-red-700" : "text-charcoal/60")}>
        {status?.text ?? ""}
      </p>
    </div>
  );
}
