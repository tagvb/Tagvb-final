import { Outlet } from "react-router-dom";
import RoleWorkspaceLayout from "../../components/layout/RoleWorkspaceLayout";

const VENDOR_NAV = [
  { to: "/vendor/dashboard", label: "Dashboard", end: true },
  { to: "/vendor/bookings", label: "Booking Requests" },
  { to: "/vendor/profile", label: "Business & Portfolio" },
  { to: "/vendor/services", label: "Services & Packages" },
  { to: "/vendor/availability", label: "Availability Calendar" },
  { to: "/vendor/verification", label: "Verification Docs" },
  { to: "/vendor/trust-score", label: "Trust Score" },
];

export default function VendorLayout() {
  return (
    <RoleWorkspaceLayout roleLabel="Vendor" navItems={VENDOR_NAV}>
      <Outlet />
    </RoleWorkspaceLayout>
  );
}
