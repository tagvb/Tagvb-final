import { Outlet } from "react-router-dom";
import RoleWorkspaceLayout from "../../components/layout/RoleWorkspaceLayout";

const ADMIN_NAV = [
  { to: "/admin/dashboard", label: "Overview", end: true },
  { to: "/admin/bookings", label: "Bookings" },
  { to: "/admin/vendors", label: "Vendor Management" },
  { to: "/admin/customers", label: "Customer Management" },
  { to: "/admin/trust-scores", label: "Trust Scores" },
  { to: "/admin/reviews", label: "Review Moderation" },
  { to: "/admin/profile", label: "Admin Profile" },
];

export default function AdminLayout() {
  return (
    <RoleWorkspaceLayout roleLabel="Admin" navItems={ADMIN_NAV}>
      <Outlet />
    </RoleWorkspaceLayout>
  );
}
