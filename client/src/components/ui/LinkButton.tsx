import type { ReactNode } from "react";
import { Link } from "react-router-dom";

interface LinkButtonProps {
  to: string;
  children: ReactNode;
  /** "primary" = solid blue, "ai" = gradient button for AI features */
  variant?: "primary" | "ai";
}

const STYLES = {
  primary:
    "bg-primary shadow-lg shadow-primary/30 hover:bg-deep focus:ring-primary/30",
  ai:
    "bg-gradient-to-r from-charcoal via-deep to-primary shadow-lg shadow-deep/30 " +
    "hover:brightness-110 focus:ring-deep/30",
};

/** Call-to-action styled link. */
export default function LinkButton({ to, children, variant = "primary" }: LinkButtonProps) {
  return (
    <Link
      to={to}
      className={
        "inline-flex items-center justify-center gap-2 rounded-xl px-5 py-2.5 font-semibold text-white " +
        "transition focus:outline-none focus:ring-4 " +
        STYLES[variant]
      }
    >
      {children}
    </Link>
  );
}
