import { NavLink } from "react-router-dom";
import type { ReactNode } from "react";
import type { NavItem } from "../../config/rmNav";
import { CloseIcon } from "../icons";

interface SidebarProps {
  items: NavItem[];
  content?: ReactNode; // extra sections under the menu (scrolls with it)
  footer?: ReactNode; // pinned at the bottom, above the tagline
  open: boolean; // mobile drawer state
  onClose: () => void;
}

export default function Sidebar({ items, content, footer, open, onClose }: SidebarProps) {
  return (
    <>
      {/* Mobile backdrop */}
      {open && (
        <div className="fixed inset-0 z-30 bg-charcoal/50 lg:hidden" onClick={onClose} aria-hidden />
      )}

      <aside
        className={
          "fixed inset-y-0 left-0 z-40 flex w-64 flex-col bg-charcoal text-white transition-transform " +
          "lg:sticky lg:top-0 lg:h-screen lg:translate-x-0 " +
          (open ? "translate-x-0" : "-translate-x-full")
        }
      >
        <div className="flex h-16 shrink-0 items-center justify-between px-5">
          <div className="flex items-center gap-3">
            <span className="flex h-9 w-9 items-center justify-center rounded-lg bg-primary font-black">C</span>
            <span className="font-bold tracking-tight">Credit Assist AI</span>
          </div>
          <button
            onClick={onClose}
            aria-label="Close menu"
            className="rounded-md p-1 hover:bg-white/10 lg:hidden"
          >
            <CloseIcon />
          </button>
        </div>

        <div className="min-h-0 flex-1 overflow-y-auto px-3 py-4">
          <nav aria-label="Main" className="space-y-1">
            {items.map(({ label, to, icon: Icon }) => (
              <NavLink
                key={to}
                to={to}
                onClick={onClose}
                className={({ isActive }) =>
                  "flex items-center gap-3 rounded-lg px-3 py-2.5 text-sm font-medium transition " +
                  (isActive ? "bg-primary text-white" : "text-white/75 hover:bg-white/10 hover:text-white")
                }
              >
                <Icon />
                {label}
              </NavLink>
            ))}
          </nav>
          {content}
        </div>

        {footer && <div className="shrink-0 px-3 pb-2 pt-2">{footer}</div>}
        <p className="shrink-0 px-5 py-4 text-xs text-white/50">AI-assisted, human decides</p>
      </aside>
    </>
  );
}
