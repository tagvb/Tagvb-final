import { Outlet } from "react-router-dom";
import {
  BookingsIcon,
  BriefcaseIcon,
  DashboardIcon,
  ShieldCheckIcon,
  StarOutlineIcon,
  UserIcon,
  UsersIcon,
} from "../../components/common/Icons";
import RoleWorkspaceLayout from "../../components/layout/RoleWorkspaceLayout";

const ADMIN_NAV = [
  { to: "/admin/dashboard", label: "Overview", end: true, icon: <DashboardIcon size={18} /> },
  { to: "/admin/bookings", label: "Bookings", icon: <BookingsIcon size={18} /> },
  { to: "/admin/vendors", label: "Vendor Management", icon: <BriefcaseIcon size={18} /> },
  { to: "/admin/customers", label: "Customer Management", icon: <UsersIcon size={18} /> },
  { to: "/admin/trust-scores", label: "Trust Scores", icon: <ShieldCheckIcon size={18} /> },
  { to: "/admin/reviews", label: "Review Moderation", icon: <StarOutlineIcon size={18} /> },
  { to: "/admin/blockchain", label: "Audit Ledger", icon: <ShieldCheckIcon size={18} /> },
  { to: "/admin/profile", label: "Admin Profile", icon: <UserIcon size={18} /> },
];

export default function AdminLayout() {
  return (
    <RoleWorkspaceLayout roleLabel="Admin" navItems={ADMIN_NAV}>
      <Outlet />
    </RoleWorkspaceLayout>
  );
}
