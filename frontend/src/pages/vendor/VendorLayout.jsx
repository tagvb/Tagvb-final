import { Outlet } from "react-router-dom";
import {
  BookingsIcon,
  BriefcaseIcon,
  CalendarIcon,
  DashboardIcon,
  FileCheckIcon,
  LayersIcon,
  ShieldCheckIcon,
} from "../../components/common/Icons";
import RoleWorkspaceLayout from "../../components/layout/RoleWorkspaceLayout";

const VENDOR_NAV = [
  { to: "/vendor/dashboard", label: "Dashboard", end: true, icon: <DashboardIcon size={18} /> },
  { to: "/vendor/bookings", label: "Booking Requests", icon: <BookingsIcon size={18} /> },
  { to: "/vendor/profile", label: "Business & Portfolio", icon: <BriefcaseIcon size={18} /> },
  { to: "/vendor/services", label: "Services & Packages", icon: <LayersIcon size={18} /> },
  { to: "/vendor/availability", label: "Availability Calendar", icon: <CalendarIcon size={18} /> },
  { to: "/vendor/verification", label: "Verification Docs", icon: <FileCheckIcon size={18} /> },
  { to: "/vendor/trust-score", label: "Trust Score", icon: <ShieldCheckIcon size={18} /> },
];

export default function VendorLayout() {
  return (
    <RoleWorkspaceLayout roleLabel="Vendor" navItems={VENDOR_NAV}>
      <Outlet />
    </RoleWorkspaceLayout>
  );
}
