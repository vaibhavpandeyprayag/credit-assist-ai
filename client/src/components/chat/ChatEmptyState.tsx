import { SparkIcon } from "../icons";

// Answers come from the bank's policy documents, so suggest policy questions.
const SUGGESTIONS = [
  "What is the maximum FOIR for a home loan?",
  "Which documents are needed for a personal loan?",
  "How is the MSME working capital limit assessed?",
  "What collateral is required for MSME loans?",
];

interface ChatEmptyStateProps {
  name: string;
  onPick: (text: string) => void;
}

export default function ChatEmptyState({ name, onPick }: ChatEmptyStateProps) {
  return (
    <div className="mx-auto flex h-full max-w-3xl flex-col items-center justify-center px-4 text-center">
      <span className="flex h-14 w-14 items-center justify-center rounded-2xl bg-gradient-to-br from-primary to-deep text-white shadow-lg shadow-primary/30">
        <SparkIcon width={28} height={28} />
      </span>
      <h2 className="mt-5 text-2xl font-bold text-charcoal sm:text-3xl">Hi {name}, how can I help?</h2>
      <p className="mt-2 text-charcoal/70">Ask me about the bank's credit policies. Answers cite their sources.</p>

      <ul className="mt-8 grid w-full gap-3 sm:grid-cols-2">
        {SUGGESTIONS.map((s) => (
          <li key={s}>
            <button
              onClick={() => onPick(s)}
              className="h-full w-full rounded-2xl border border-line bg-white px-4 py-3 text-left text-sm text-charcoal transition hover:border-primary hover:shadow-md focus:outline-none focus:ring-4 focus:ring-primary/20"
            >
              {s}
            </button>
          </li>
        ))}
      </ul>
    </div>
  );
}
