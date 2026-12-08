import { Link } from "react-router-dom";
import { LongArrowRightIcon } from "../components/icons";

/** The "open details" link used in every observability list: a long right arrow only, no border. */
export default function ViewIconLink({ to, label }: { to: string; label: string }) {
  return (
    <Link
      to={to}
      aria-label={label}
      title={label}
      className="inline-flex items-center justify-center rounded-lg p-2 text-charcoal/60 transition hover:bg-surface hover:text-deep focus:outline-none focus-visible:ring-4 focus-visible:ring-primary/25"
    >
      <LongArrowRightIcon width={20} height={20} aria-hidden />
    </Link>
  );
}
