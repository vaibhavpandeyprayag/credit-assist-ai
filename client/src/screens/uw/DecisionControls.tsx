import { useEffect, useId, useRef, useState, type FormEvent } from "react";
import { decideApplication, draftDecisionReason, type ReviewItem } from "../../api";
import { CheckCircleIcon, CloseIcon, SparkIcon } from "../../components/icons";
import type { ApplicationReport, DecisionKind } from "../../types";

const KINDS: {
  id: DecisionKind;
  button: string;
  title: string;
  confirm: string;
  explain: string;
  reasonLabel: string;
  reasonRequired: boolean;
  tone: string;
  solid: string;
}[] = [
  {
    id: "approve",
    button: "Approve",
    title: "Approve this application",
    confirm: "Approve application",
    explain: "The application is marked Approved and the approval is added to its history. Open items the policy lets you waive are passed on your authority, with your name.",
    reasonLabel: "Approval summary",
    reasonRequired: false,
    tone: "border-emerald-300 text-emerald-800 hover:bg-emerald-50 focus-visible:ring-emerald-200",
    solid: "bg-emerald-700 hover:bg-emerald-800 focus-visible:ring-emerald-200",
  },
  {
    id: "revert",
    button: "Revert to RM",
    title: "Revert to the Relationship Manager",
    confirm: "Revert application",
    explain: "The Relationship Manager who submitted it sees the status and this remark, and is asked for each item in it.",
    reasonLabel: "Remark for the Relationship Manager",
    reasonRequired: true,
    tone: "border-amber-300 text-amber-800 hover:bg-amber-50 focus-visible:ring-amber-200",
    solid: "bg-amber-700 hover:bg-amber-800 focus-visible:ring-amber-200",
  },
  {
    id: "reject",
    button: "Reject",
    title: "Reject this application",
    confirm: "Reject application",
    explain: "The Relationship Manager who submitted it sees the status and your reason. Cite the policy grounds.",
    reasonLabel: "Reason for the Relationship Manager",
    reasonRequired: true,
    tone: "border-red-300 text-red-700 hover:bg-red-50 focus-visible:ring-red-200",
    solid: "bg-red-700 hover:bg-red-800 focus-visible:ring-red-200",
  },
];

/** Approve / Revert to RM / Reject for an application awaiting review. Each opens a dialog with the reason,
 *  an optional AI draft of it, and a confirm button. The decision is the underwriter's: the AI only drafts. */
export default function DecisionControls({ number, onDecided }: { number: string; onDecided: (r: ApplicationReport) => void }) {
  const [kind, setKind] = useState<DecisionKind | null>(null);
  return (
    <>
      <div role="group" aria-label="Underwriter decision" className="flex flex-wrap gap-2">
        {KINDS.map((k) => (
          <button
            key={k.id}
            type="button"
            onClick={() => setKind(k.id)}
            className={"inline-flex items-center rounded-xl border bg-white px-3.5 py-2 text-sm font-semibold transition focus:outline-none focus-visible:ring-4 " + k.tone}
          >
            {k.button}
          </button>
        ))}
      </div>
      {/* key: switching from a blocked approval to a revert opens a fresh dialog with its own summary */}
      {kind && <DecisionDialog key={kind} number={number} kind={kind} onClose={() => setKind(null)} onDecided={onDecided} onSwitch={setKind} />}
    </>
  );
}

// Approve and revert open with a summary generated from the open items; reject is drafted only on request (AI).
const GENERATED: DecisionKind[] = ["approve", "revert"];

function DecisionDialog({ number, kind, onClose, onDecided, onSwitch }: {
  number: string;
  kind: DecisionKind;
  onClose: () => void;
  onDecided: (r: ApplicationReport) => void;
  onSwitch: (kind: DecisionKind) => void;
}) {
  const k = KINDS.find((x) => x.id === kind)!;
  const ref = useRef<HTMLDialogElement>(null);
  const titleId = useId();
  const reasonId = useId();
  const hintId = useId();
  const [reason, setReason] = useState("");
  const [drafted, setDrafted] = useState(false);
  const [busy, setBusy] = useState<"draft" | "save" | null>(null);
  const [error, setError] = useState("");
  const [items, setItems] = useState<ReviewItem[]>([]); // passed on authority (approve) or asked from the RM (revert)
  const [blocked, setBlocked] = useState(""); // why approve can't go ahead (items the policy doesn't let you waive)

  // A native modal dialog: focus moves into it, the page behind is inert, Escape closes it.
  useEffect(() => {
    const d = ref.current;
    d?.showModal();
    return () => d?.close();
  }, []);

  async function draft() {
    setBusy("draft");
    setError("");
    try {
      const r = await draftDecisionReason(number, kind, reason);
      setReason(r.reason);
      setItems(r.items);
      setBlocked(r.blocked_message);
      setDrafted(true);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not draft a reason.");
    } finally {
      setBusy(null);
    }
  }

  // Approve and revert: check the open items and fill in the summary as soon as the dialog opens.
  useEffect(() => {
    if (GENERATED.includes(kind)) void draft();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  async function submit(e: FormEvent) {
    e.preventDefault();
    if (k.reasonRequired && !reason.trim()) {
      setError("Please give a reason. The Relationship Manager will see it.");
      return;
    }
    setBusy("save");
    setError("");
    try {
      onDecided(await decideApplication(number, kind, reason));
      onClose();
    } catch (err) {
      setError(err instanceof Error ? err.message : "The decision could not be saved.");
      setBusy(null);
    }
  }

  return (
    <dialog
      ref={ref}
      aria-labelledby={titleId}
      onCancel={(e) => {
        if (busy) e.preventDefault();
        else onClose();
      }}
      className="m-auto w-[min(36rem,calc(100vw-2rem))] rounded-2xl bg-white p-0 text-charcoal shadow-2xl backdrop:bg-charcoal/50 backdrop:backdrop-blur-sm"
    >
      <form onSubmit={submit} className="space-y-4 p-6">
        <div className="flex items-start justify-between gap-3">
          <div>
            <h2 id={titleId} className="text-lg font-semibold">{k.title}</h2>
            <p className="mt-1 font-mono text-xs text-charcoal/60">{number}</p>
          </div>
          <button type="button" onClick={onClose} disabled={!!busy} aria-label="Close" className="rounded-lg p-1.5 text-charcoal/60 hover:bg-surface focus:outline-none focus-visible:ring-4 focus-visible:ring-primary/25">
            <CloseIcon width={18} height={18} />
          </button>
        </div>
        <p className="text-sm text-charcoal/70">{k.explain}</p>

        {/* Approve blocked by items the policy doesn't let the underwriter waive: say why, offer the revert. */}
        {blocked && (
          <div role="alert" className="space-y-3 rounded-xl border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-800">
            <p className="whitespace-pre-line">{blocked}</p>
            <button
              type="button"
              onClick={() => onSwitch("revert")}
              className="rounded-xl bg-amber-700 px-3.5 py-2 text-sm font-semibold text-white transition hover:bg-amber-800 focus:outline-none focus-visible:ring-4 focus-visible:ring-amber-200"
            >
              Revert to RM with the list of issues
            </button>
          </div>
        )}

        {items.length > 0 && <ItemsTable kind={kind} items={items} />}

        {!blocked && (
        <div>
          <div className="mb-1.5 flex items-end justify-between gap-3">
            <label htmlFor={reasonId} className="text-sm font-semibold">
              {k.reasonLabel}
              {k.reasonRequired && <span className="text-red-700"> *</span>}
            </label>
            <button
              type="button"
              onClick={draft}
              disabled={!!busy}
              aria-busy={busy === "draft" || undefined}
              className="inline-flex items-center gap-1.5 rounded-full border border-primary/30 bg-primary/5 px-3 py-1 text-xs font-semibold text-deep transition hover:border-primary hover:bg-primary/10 focus:outline-none focus-visible:ring-4 focus-visible:ring-primary/25 disabled:cursor-not-allowed disabled:opacity-60"
            >
              <SparkIcon width={13} height={13} aria-hidden className={busy === "draft" ? "animate-spin" : ""} />
              {busy === "draft"
                ? "Preparing..."
                : GENERATED.includes(kind)
                  ? "Regenerate summary (keeps your notes)"
                  : reason.trim()
                    ? "Draft with AI (uses your notes)"
                    : "Draft with AI"}
            </button>
          </div>
          <textarea
            id={reasonId}
            value={reason}
            onChange={(e) => setReason(e.target.value)}
            rows={7}
            maxLength={2000}
            required={k.reasonRequired}
            aria-describedby={hintId}
            placeholder={kind === "approve" ? "Conditions or notes for the credit file" : "What the Relationship Manager needs to know"}
            className="w-full resize-y rounded-xl border border-line px-3 py-2.5 text-sm leading-relaxed placeholder:text-charcoal/40 focus:border-primary focus:outline-none focus:ring-4 focus:ring-primary/15"
          />
          <p id={hintId} className="mt-1 text-xs text-charcoal/55">
            {GENERATED.includes(kind)
              ? "Generated from the open items of the application. Add your own notes above the list; check it before you confirm."
              : drafted
                ? "AI-drafted from the application and policy. Check and edit it before you confirm."
                : "The AI can draft this from the application data and the policy; you review it."}
            <span className="float-right tabular-nums">{reason.length}/2000</span>
          </p>
        </div>
        )}

        {error && (
          <p role="alert" className="rounded-lg border border-red-200 bg-red-50 px-3 py-2 text-sm text-red-700">
            {error}
          </p>
        )}

        <div className="flex justify-end gap-2 pt-1">
          <button type="button" onClick={onClose} disabled={!!busy} className="rounded-xl border border-line px-4 py-2.5 text-sm font-semibold text-charcoal transition hover:border-primary focus:outline-none focus-visible:ring-4 focus-visible:ring-primary/25 disabled:opacity-60">
            Cancel
          </button>
          <button
            type="submit"
            disabled={!!busy || !!blocked}
            aria-busy={busy === "save" || undefined}
            className={"inline-flex items-center gap-2 rounded-xl px-4 py-2.5 text-sm font-semibold text-white transition focus:outline-none focus-visible:ring-4 disabled:opacity-60 " + k.solid}
          >
            <CheckCircleIcon width={16} height={16} aria-hidden />
            {busy === "save" ? "Saving..." : kind === "approve" && items.length ? "Approve on my authority" : k.confirm}
          </button>
        </div>
      </form>
    </dialog>
  );
}

/** The open items behind the decision: for approve, what is passed on the underwriter's authority and why it
 *  may be; for revert, what the Relationship Manager must do for each. */
function ItemsTable({ kind, items }: { kind: DecisionKind; items: ReviewItem[] }) {
  return (
    <div>
      <p className="mb-1.5 text-sm font-semibold">{kind === "approve" ? "Passed on your authority" : "Issues for the Relationship Manager"}</p>
      <div className="max-h-56 overflow-auto rounded-xl border border-line">
        <table className="w-full text-left text-xs">
          <thead className="bg-surface text-charcoal/70">
            <tr>
              <th scope="col" className="px-3 py-2 font-semibold">Item</th>
              <th scope="col" className="px-3 py-2 font-semibold">Status</th>
              <th scope="col" className="px-3 py-2 font-semibold">{kind === "approve" ? "Why you may pass it" : "What the RM must do"}</th>
            </tr>
          </thead>
          <tbody>
            {items.map((i) => (
              <tr key={i.id} className="border-t border-line align-top">
                <td className="px-3 py-2 font-medium">{i.item}</td>
                <td className="px-3 py-2">{i.status}</td>
                <td className="px-3 py-2 text-charcoal/75">{kind === "approve" ? i.waiver : i.todo}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}
