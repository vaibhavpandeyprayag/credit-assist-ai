import type { ComponentType, SVGProps } from "react";
import { ChatIcon, HomeIcon, PlusIcon } from "../components/icons";
import { RM_CHAT_PATH } from "./chat";

export interface NavItem {
  label: string;
  to: string;
  icon: ComponentType<SVGProps<SVGSVGElement>>;
}

export const RM_HOME = "/rm/dashboard";
export const rmApplicationPath = (applicationNo: string) => `/rm/applications/${encodeURIComponent(applicationNo)}`;

export const RM_NAV: NavItem[] = [
  { label: "Dashboard", to: "/rm/dashboard", icon: HomeIcon },
  { label: "New Application", to: "/rm/applications/new", icon: PlusIcon },
  { label: "Chat with AI", to: RM_CHAT_PATH, icon: ChatIcon },
];
