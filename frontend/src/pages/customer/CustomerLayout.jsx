import { Outlet } from "react-router-dom";
import RoleWorkspaceLayout from "../../components/layout/RoleWorkspaceLayout";

const CUSTOMER_NAV = [
  { to: "/customer/dashboard", label: "Dashboard", end: true },
  { to: "/customer/events", label: "My Events & GA" },
  { to: "/customer/bookings", label: "My Bookings" },
  { to: "/customer/vendors", label: "Explore Vendors" },
  { to: "/customer/profile", label: "My Profile" },
];

export default function CustomerLayout() {
  return (
    <RoleWorkspaceLayout roleLabel="Customer" navItems={CUSTOMER_NAV}>
      <Outlet />
    </RoleWorkspaceLayout>
  );
}
