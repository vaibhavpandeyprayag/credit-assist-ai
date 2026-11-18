import { useEffect, useState, type ReactNode } from "react";
import { Outlet, useLocation, useOutletContext } from "react-router-dom";
import type { NavItem } from "../../config/rmNav";
import type { Session } from "../../types";
import Navbar from "./Navbar";
import Sidebar from "./Sidebar";

interface AppShellProps {
  session: Session;
  navItems: NavItem[];
  sidebarContent?: ReactNode;
  sidebarFooter?: ReactNode;
  onSignOut: () => void;
}

interface ShellContext {
  session: Session;
}

/** Layout used by every signed-in page: sidebar + navbar + page content. */
export default function AppShell({
  session,
  navItems,
  sidebarContent,
  sidebarFooter,
  onSignOut,
}: AppShellProps) {
  const [menuOpen, setMenuOpen] = useState(false);
  const { pathname } = useLocation();

  // Close the mobile drawer after any navigation (menu items, saved chats...).
  useEffect(() => setMenuOpen(false), [pathname]);

  return (
    <div className="flex min-h-screen">
      <Sidebar
        items={navItems}
        content={sidebarContent}
        footer={sidebarFooter}
        open={menuOpen}
        onClose={() => setMenuOpen(false)}
      />
      <div className="flex min-w-0 flex-1 flex-col">
        <Navbar session={session} onMenuClick={() => setMenuOpen(true)} onSignOut={onSignOut} />
        <main className="flex-1 p-4 sm:p-6 lg:p-8">
          <Outlet context={{ session } satisfies ShellContext} />
        </main>
      </div>
    </div>
  );
}

/** Pages rendered inside AppShell can read the signed-in user with this. */
export const useSession = () => useOutletContext<ShellContext>().session;
