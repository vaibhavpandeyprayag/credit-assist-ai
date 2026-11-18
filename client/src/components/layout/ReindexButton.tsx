import { useState } from "react";
import { reindexCorpus } from "../../api";
import { CORPUS_REINDEXED_EVENT } from "../../events";
import { RefreshIcon } from "../icons";

type Status = { kind: "ok" | "error"; text: string } | null;

/** Sidebar button: wipes chunks and chats, then re-indexes the policy PDFs. */
export default function ReindexButton() {
  const [loading, setLoading] = useState(false);
  const [status, setStatus] = useState<Status>(null);

  async function handleClick() {
    const sure = window.confirm(
      "Re-index corpus?\n\nThis deletes ALL indexed chunks and ALL chats, then re-indexes the policy PDFs. It cannot be undone.",
    );
    if (!sure) return;

    setLoading(true);
    setStatus(null);
    try {
      const r = await reindexCorpus();
      window.dispatchEvent(new Event(CORPUS_REINDEXED_EVENT)); // lets open chats reset
      setStatus({
        kind: "ok",
        text: `${r.files.length} PDFs found, ${r.chunks_ingested} chunks indexed.`,
      });
    } catch (err) {
      setStatus({ kind: "error", text: err instanceof Error ? err.message : "Re-index failed." });
    } finally {
      setLoading(false);
    }
  }

  return (
    <div>
      <button
        onClick={handleClick}
        disabled={loading}
        className="flex w-full items-center justify-center gap-2 rounded-lg border border-white/25 px-3 py-2 text-sm font-medium text-white/85 transition hover:bg-white/10 hover:text-white focus:outline-none focus:ring-2 focus:ring-primary disabled:cursor-not-allowed disabled:opacity-60"
      >
        <RefreshIcon className={loading ? "animate-spin" : ""} width={18} height={18} />
        {loading ? "Re-indexing..." : "Re-index corpus"}
      </button>
      {status && (
        <p
          role="status"
          className={"mt-2 text-xs " + (status.kind === "ok" ? "text-white/70" : "text-red-300")}
        >
          {status.text}
        </p>
      )}
    </div>
  );
}
