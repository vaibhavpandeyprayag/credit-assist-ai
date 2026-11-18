import type { Session } from "../../types";
import { BellIcon, LogoutIcon, MenuIcon } from "../icons";

interface NavbarProps {
  session: Session;
  onMenuClick: () => void;
  onSignOut: () => void;
}

const WORKSPACE: Record<string, string> = {
  RM: "Relationship Manager workspace",
  Underwriter: "Underwriter workspace",
  Admin: "Admin workspace",
};

const initials = (name: string) =>
  name
    .split(" ")
    .map((p) => p[0])
    .slice(0, 2)
    .join("")
    .toUpperCase();

export default function Navbar({ session, onMenuClick, onSignOut }: NavbarProps) {
  const iconBtn =
    "rounded-lg p-2 text-charcoal/70 hover:bg-surface focus:outline-none focus:ring-2 focus:ring-primary/40";

  return (
    <header className="flex h-16 items-center justify-between border-b border-line bg-white px-4 sm:px-6">
      <button onClick={onMenuClick} aria-label="Open menu" className={iconBtn + " lg:hidden"}>
        <MenuIcon />
      </button>
      <p className="hidden text-sm text-charcoal/60 lg:block">{WORKSPACE[session.role] ?? "Workspace"}</p>

      <div className="flex items-center gap-2 sm:gap-3">
        <button aria-label="Notifications" className={iconBtn}>
          <BellIcon />
        </button>

        <div className="flex items-center gap-3 border-l border-line pl-3">
          <span
            aria-hidden
            className="flex h-9 w-9 items-center justify-center rounded-full bg-primary text-sm font-semibold text-white"
          >
            {initials(session.name)}
          </span>
          <div className="hidden leading-tight sm:block">
            <p className="text-sm font-semibold">{session.name}</p>
            <p className="text-xs text-charcoal/60">{session.role}</p>
          </div>
          <button onClick={onSignOut} aria-label="Sign out" title="Sign out" className={iconBtn}>
            <LogoutIcon />
          </button>
        </div>
      </div>
    </header>
  );
}
