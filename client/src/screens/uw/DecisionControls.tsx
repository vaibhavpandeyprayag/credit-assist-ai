// The underwriter's decision buttons, shown on an application awaiting review. Interface only: they are not
// connected to anything yet, so clicking them records nothing (aria-disabled tells assistive technology so).
const BUTTONS = [
  { label: "Approve", tone: "border-emerald-300 text-emerald-800 hover:bg-emerald-50 focus-visible:ring-emerald-200" },
  { label: "Revert to RM", tone: "border-amber-300 text-amber-800 hover:bg-amber-50 focus-visible:ring-amber-200" },
  { label: "Reject", tone: "border-red-300 text-red-700 hover:bg-red-50 focus-visible:ring-red-200" },
];

export default function DecisionControls() {
  return (
    <div role="group" aria-label="Underwriter decision" className="flex flex-wrap gap-2">
      {BUTTONS.map((b) => (
        <button
          key={b.label}
          type="button"
          aria-disabled="true"
          title="Not available yet"
          className={"inline-flex items-center rounded-xl border bg-white px-3.5 py-2 text-sm font-semibold transition focus:outline-none focus-visible:ring-4 " + b.tone}
        >
          {b.label}
        </button>
      ))}
    </div>
  );
}
