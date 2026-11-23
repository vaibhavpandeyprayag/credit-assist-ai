import { useEffect, useId, useRef, useState, type ComponentType, type SVGProps } from "react";
import { NavLink, Outlet, useLocation, useNavigate } from "react-router-dom";
import { useAuth } from "../../auth/AuthContext";
import { BrandMark } from "../../screens/LoginScreen";
import { ChevronDownIcon, CloseIcon, LogoutIcon, MenuIcon, SidebarIcon } from "../icons";

export interface NavItem {
  to: string;
  label: string;
  Icon: ComponentType<SVGProps<SVGSVGElement>>;
  end?: boolean; // active only on this exact path
  onClick?: () => void; // runs before navigating (e.g. start a fresh chat)
  accent?: boolean; // shown as the primary action
}

const COLLAPSED_KEY = "credit-assist-sidebar-collapsed";

const initials = (name: string) =>
  name
    .split(/\s+/)
    .filter(Boolean)
    .slice(0, 2)
    .map((w) => w[0]!.toUpperCase())
    .join("");

/** A tool in the menu that opens from the signed-in user's name (e.g. re-indexing a policy corpus). */
export interface AccountAction {
  label: string;
  busyLabel: string; // shown while it runs
  Icon: ComponentType<SVGProps<SVGSVGElement>>;
  confirm?: string; // asked before it runs
  run: () => Promise<string>; // resolves to a short result line
}

/** Signed-in layout: a collapsible sidebar (a drawer on small screens) and the page. */
export default function AppShell({ nav, accountActions = [] }: { nav: NavItem[]; accountActions?: AccountAction[] }) {
  const { user, logout } = useAuth();
  const navigate = useNavigate();
  const location = useLocation();
  const [collapsed, setCollapsed] = useState(() => localStorage.getItem(COLLAPSED_KEY) === "1");
  const [drawer, setDrawer] = useState(false);

  useEffect(() => localStorage.setItem(COLLAPSED_KEY, collapsed ? "1" : "0"), [collapsed]);
  useEffect(() => setDrawer(false), [location.pathname, location.key]);
  useEffect(() => {
    if (!drawer) return;
    const onKey = (e: KeyboardEvent) => e.key === "Escape" && setDrawer(false);
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [drawer]);

  if (!user) return null;

  const signOut = () => {
    logout();
    navigate("/login", { replace: true });
  };

  const sidebar = (mini: boolean, inDrawer: boolean) => (
    <div className="flex h-full flex-col bg-charcoal text-white">
      {/* brand + collapse */}
      <div className={"flex items-center gap-3 px-4 pb-4 pt-5 " + (mini ? "flex-col" : "")}>
        <BrandMark small />
        {!mini && (
          <div className="min-w-0 flex-1">
            <p className="truncate text-[15px] font-semibold tracking-tight">Credit Assist</p>
            <p className="truncate text-xs text-white/50">{user.role_label}</p>
          </div>
        )}
        {inDrawer ? (
          <button type="button" onClick={() => setDrawer(false)} aria-label="Close menu" className={ICON_BTN}>
            <CloseIcon width={18} height={18} />
          </button>
        ) : (
          <button
            type="button"
            onClick={() => setCollapsed((c) => !c)}
            aria-label={mini ? "Expand sidebar" : "Collapse sidebar"}
            aria-expanded={!mini}
            aria-controls="app-sidebar"
            title={mini ? "Expand sidebar" : "Collapse sidebar"}
            className={ICON_BTN}
          >
            <SidebarIcon width={18} height={18} />
          </button>
        )}
      </div>

      <div className="mx-4 h-px bg-white/10" />

      {/* navigation */}
      <nav aria-label="Main" className={"flex-1 px-3 py-4 " + (mini ? "" : "overflow-y-auto")}>
        {!mini && <p className="px-3 pb-2 text-[11px] font-semibold uppercase tracking-[0.14em] text-white/40">Workspace</p>}
        <ul className="space-y-1">
          {nav.map((item) => (
            <li key={item.label}>
              <NavLink
                to={item.to}
                end={item.end}
                state={item.onClick ? { fresh: Date.now() } : undefined}
                onClick={item.onClick}
                aria-label={mini ? item.label : undefined}
                className={({ isActive }) =>
                  "group relative flex items-center gap-3 rounded-xl px-3 py-2.5 text-sm font-medium transition focus:outline-none focus-visible:ring-2 focus-visible:ring-primary " +
                  (mini ? "justify-center " : "") +
                  (item.accent && !isActive
                    ? "bg-primary text-white shadow-md shadow-black/20 hover:bg-deep"
                    : isActive
                      ? "bg-white/10 text-white"
                      : "text-white/70 hover:bg-white/5 hover:text-white")
                }
              >
                {({ isActive }) => (
                  <>
                    {isActive && <span aria-hidden className="absolute -left-3 top-2 bottom-2 w-1 rounded-r-full bg-primary" />}
                    <item.Icon width={19} height={19} className="shrink-0" />
                    {!mini && <span className="truncate">{item.label}</span>}
                    {mini && <Tooltip text={item.label} />}
                  </>
                )}
              </NavLink>
            </li>
          ))}
        </ul>
      </nav>

      {/* account */}
      <div className="border-t border-white/10 p-3">
        <AccountMenu name={user.name} username={user.username} mini={mini} actions={accountActions} />
        <button
          type="button"
          onClick={signOut}
          aria-label={mini ? "Log out" : undefined}
          className={
            "group relative mt-1 flex w-full items-center gap-3 rounded-xl px-3 py-2.5 text-sm font-medium text-white/70 transition hover:bg-red-500/15 hover:text-red-200 focus:outline-none focus-visible:ring-2 focus-visible:ring-primary " +
            (mini ? "justify-center" : "")
          }
        >
          <LogoutIcon width={19} height={19} className="shrink-0" />
          {!mini && "Log out"}
          {mini && <Tooltip text="Log out" />}
        </button>
      </div>
    </div>
  );

  return (
    <div className="flex h-dvh overflow-hidden bg-surface">
      {/* desktop sidebar */}
      <aside
        id="app-sidebar"
        className={"hidden shrink-0 transition-[width] duration-200 ease-out lg:block " + (collapsed ? "w-[76px]" : "w-64")}
      >
        {sidebar(collapsed, false)}
      </aside>

      {/* mobile drawer */}
      {drawer && (
        <div className="fixed inset-0 z-50 lg:hidden" role="dialog" aria-modal="true" aria-label="Menu">
          <button type="button" aria-label="Close menu" className="absolute inset-0 bg-charcoal/50 backdrop-blur-sm" onClick={() => setDrawer(false)} />
          <aside className="relative h-full w-72 shadow-2xl">{sidebar(false, true)}</aside>
        </div>
      )}

      <div className="flex min-w-0 flex-1 flex-col">
        <header className="flex items-center gap-3 border-b border-line/70 bg-white px-4 py-3 lg:hidden">
          <button type="button" onClick={() => setDrawer(true)} aria-label="Open menu" className="rounded-lg p-1.5 text-charcoal hover:bg-surface focus:outline-none focus-visible:ring-4 focus-visible:ring-primary/30">
            <MenuIcon width={20} height={20} />
          </button>
          <BrandMark small />
          <span className="font-semibold text-charcoal">Credit Assist</span>
        </header>
        {/* relative: screen-reader-only labels (positioned absolute) stay inside this scroll area, so they
            can't make the window itself taller and scroll into blank space. */}
        <main className="relative min-h-0 flex-1 overflow-y-auto">
          <Outlet />
        </main>
      </div>
    </div>
  );
}

type Result = { kind: "ok" | "error"; text: string } | null;

/** The user's name and avatar. With actions it is a button that opens a menu of them, above the name
 *  (beside it when the sidebar is collapsed). The menu stays open while an action runs and shows its result. */
function AccountMenu({ name, username, mini, actions }: { name: string; username: string; mini: boolean; actions: AccountAction[] }) {
  const [open, setOpen] = useState(false);
  const [running, setRunning] = useState<string | null>(null);
  const [result, setResult] = useState<Result>(null);
  const root = useRef<HTMLDivElement>(null);
  const trigger = useRef<HTMLButtonElement>(null);
  const menuId = useId();

  useEffect(() => {
    if (!open) return;
    root.current?.querySelector<HTMLElement>('[role="menuitem"]')?.focus();
    const onDown = (e: MouseEvent) => {
      if (!root.current?.contains(e.target as Node)) setOpen(false);
    };
    const onKey = (e: KeyboardEvent) => {
      if (e.key !== "Escape") return;
      e.stopPropagation(); // close only this menu, not the mobile drawer around it
      setOpen(false);
      trigger.current?.focus();
    };
    document.addEventListener("mousedown", onDown);
    document.addEventListener("keydown", onKey);
    return () => {
      document.removeEventListener("mousedown", onDown);
      document.removeEventListener("keydown", onKey);
    };
  }, [open]);

  async function runAction(a: AccountAction) {
    if (a.confirm && !window.confirm(a.confirm)) return;
    setRunning(a.label);
    setResult(null);
    try {
      setResult({ kind: "ok", text: await a.run() });
    } catch (err) {
      setResult({ kind: "error", text: err instanceof Error ? err.message : "That didn't work. Please try again." });
    } finally {
      setRunning(null);
    }
  }

  const identity = (
    <>
      <span
        aria-hidden
        className="flex h-9 w-9 shrink-0 items-center justify-center rounded-full bg-gradient-to-br from-white/25 to-white/5 text-xs font-semibold ring-1 ring-white/20"
      >
        {initials(name)}
      </span>
      {!mini && (
        <div className="min-w-0 flex-1">
          <p className="truncate text-sm font-semibold">{name}</p>
          <p className="truncate text-xs text-white/50">@{username}</p>
        </div>
      )}
    </>
  );

  if (!actions.length) {
    return <div className={"flex items-center gap-3 rounded-xl px-2 py-2 " + (mini ? "flex-col" : "")}>{identity}</div>;
  }

  return (
    <div ref={root} className="relative">
      <button
        ref={trigger}
        type="button"
        onClick={() => setOpen((o) => !o)}
        aria-haspopup="menu"
        aria-expanded={open}
        aria-controls={open ? menuId : undefined}
        aria-label={mini ? `${name}: open menu` : undefined}
        className={
          "group relative flex w-full items-center gap-3 rounded-xl px-2 py-2 text-left transition hover:bg-white/5 focus:outline-none focus-visible:ring-2 focus-visible:ring-primary " +
          (open ? "bg-white/10 " : "") +
          (mini ? "flex-col" : "")
        }
      >
        {identity}
        {!mini && <ChevronDownIcon width={16} height={16} aria-hidden className={"shrink-0 text-white/50 transition " + (open ? "" : "rotate-180")} />}
        {mini && !open && <Tooltip text={name} />}
      </button>

      {open && (
        <div
          id={menuId}
          role="menu"
          aria-label={`${name} menu`}
          className={
            "absolute z-40 rounded-xl bg-white p-1.5 text-charcoal shadow-xl ring-1 ring-black/10 " +
            (mini ? "bottom-0 left-full ml-3 w-64" : "inset-x-0 bottom-full mb-2")
          }
        >
          <p className="px-3 pb-1 pt-1.5 text-[11px] font-semibold uppercase tracking-[0.14em] text-charcoal/50">Tools</p>
          {actions.map((a) => {
            const busy = running === a.label;
            return (
              <button
                key={a.label}
                type="button"
                role="menuitem"
                onClick={() => runAction(a)}
                disabled={running !== null}
                aria-busy={busy || undefined}
                className="flex w-full items-center gap-2.5 rounded-lg px-3 py-2 text-left text-sm font-medium transition hover:bg-surface focus:bg-surface focus:outline-none disabled:cursor-not-allowed disabled:opacity-60"
              >
                <a.Icon width={16} height={16} aria-hidden className={"shrink-0 text-deep " + (busy ? "animate-spin" : "")} />
                {busy ? a.busyLabel : a.label}
              </button>
            );
          })}
          <p role="status" className={"px-3 text-xs " + (result ? "pb-1.5 pt-1 " : "") + (result?.kind === "error" ? "text-red-700" : "text-charcoal/60")}>
            {result?.text ?? ""}
          </p>
        </div>
      )}
    </div>
  );
}

const ICON_BTN =
  "rounded-lg p-1.5 text-white/60 transition hover:bg-white/10 hover:text-white focus:outline-none focus-visible:ring-2 focus-visible:ring-primary";

/** Label shown beside an icon-only item (hover or keyboard focus). */
function Tooltip({ text }: { text: string }) {
  return (
    <span
      aria-hidden
      className="pointer-events-none absolute left-full top-1/2 z-20 ml-3 -translate-y-1/2 whitespace-nowrap rounded-lg bg-charcoal px-2.5 py-1.5 text-xs font-medium text-white opacity-0 shadow-lg ring-1 ring-white/10 transition group-hover:opacity-100 group-focus-visible:opacity-100"
    >
      {text}
    </span>
  );
}
