import { HomeIcon } from "../components/icons";
import type { NavItem } from "./rmNav";

export const STAFF_HOME = "/staff/dashboard";
export const staffApplicationPath = (applicationNo: string) => `/staff/applications/${encodeURIComponent(applicationNo)}`;

export const STAFF_NAV: NavItem[] = [{ label: "Dashboard", to: STAFF_HOME, icon: HomeIcon }];
