import { Link } from "react-router-dom";
import { EyeIcon } from "../components/icons";

/** The "view" link used in every observability list: the eye icon only, no border. */
export default function ViewIconLink({ to, label }: { to: string; label: string }) {
  return (
    <Link
      to={to}
      aria-label={label}
      title={label}
      className="inline-flex items-center justify-center rounded-lg p-2 text-charcoal/60 transition hover:bg-surface hover:text-deep focus:outline-none focus-visible:ring-4 focus-visible:ring-primary/25"
    >
      <EyeIcon width={18} height={18} aria-hidden />
    </Link>
  );
}
