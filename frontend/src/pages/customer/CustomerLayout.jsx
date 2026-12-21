import { Outlet } from "react-router-dom";
import {
  DashboardIcon,
  SearchIcon,
  SparklesIcon,
  UserIcon,
} from "../../components/common/Icons";
import RoleWorkspaceLayout from "../../components/layout/RoleWorkspaceLayout";

const CUSTOMER_NAV = [
  { to: "/customer/dashboard", label: "Dashboard", end: true, icon: <DashboardIcon size={18} /> },
  { to: "/customer/events", label: "My Events", icon: <SparklesIcon size={18} /> },
  { to: "/customer/vendors", label: "Explore Vendors", icon: <SearchIcon size={18} /> },
  { to: "/customer/profile", label: "My Profile", icon: <UserIcon size={18} /> },
];

export default function CustomerLayout() {
  return (
    <RoleWorkspaceLayout roleLabel="Customer" navItems={CUSTOMER_NAV}>
      <Outlet />
    </RoleWorkspaceLayout>
  );
}
