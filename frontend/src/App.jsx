import { Navigate, Route, Routes } from "react-router-dom";
import AppLayout from "./components/layout/AppLayout";
import ProtectedRoute from "./components/routing/ProtectedRoute";
import PublicOnlyRoute from "./components/routing/PublicOnlyRoute";
import { AuthProvider } from "./context/AuthContext";
import { ThemeProvider } from "./context/ThemeContext";
import { ToastProvider } from "./context/ToastContext";
import HomePage from "./pages/HomePage";
import LoginPage from "./pages/LoginPage";
import NotificationsPage from "./pages/NotificationsPage";
import RegisterPage from "./pages/RegisterPage";
import UnauthorizedPage from "./pages/UnauthorizedPage";
import AdminBookingsPage from "./pages/admin/AdminBookingsPage";
import AdminBlockchainPage from "./pages/admin/AdminBlockchainPage";
import AdminCustomersPage from "./pages/admin/AdminCustomersPage";
import AdminDashboardPage from "./pages/admin/AdminDashboardPage";
import AdminLayout from "./pages/admin/AdminLayout";
import AdminProfilePage from "./pages/admin/AdminProfilePage";
import AdminReviewsPage from "./pages/admin/AdminReviewsPage";
import AdminTrustScoresPage from "./pages/admin/AdminTrustScoresPage";
import AdminVendorDetailPage from "./pages/admin/AdminVendorDetailPage";
import AdminVendorsPage from "./pages/admin/AdminVendorsPage";
import CustomerBookingDetailPage from "./pages/customer/CustomerBookingDetailPage";
import CustomerBookingsPage from "./pages/customer/CustomerBookingsPage";
import CustomerDashboardPage from "./pages/customer/CustomerDashboardPage";
import CustomerEventDetailPage from "./pages/customer/CustomerEventDetailPage";
import CustomerEventsPage from "./pages/customer/CustomerEventsPage";
import CustomerExploreVendorsPage from "./pages/customer/CustomerExploreVendorsPage";
import CustomerLayout from "./pages/customer/CustomerLayout";
import CustomerProfilePage from "./pages/customer/CustomerProfilePage";
import CustomerVendorDetailPage from "./pages/customer/CustomerVendorDetailPage";
import VendorAvailabilityPage from "./pages/vendor/VendorAvailabilityPage";
import VendorBookingsPage from "./pages/vendor/VendorBookingsPage";
import VendorDashboardPage from "./pages/vendor/VendorDashboardPage";
import VendorLayout from "./pages/vendor/VendorLayout";
import VendorProfilePage from "./pages/vendor/VendorProfilePage";
import VendorServicesPage from "./pages/vendor/VendorServicesPage";
import VendorTrustScorePage from "./pages/vendor/VendorTrustScorePage";
import VendorVerificationPage from "./pages/vendor/VendorVerificationPage";

export default function App() {
  return (
    <ThemeProvider>
      <ToastProvider>
        <AuthProvider>
          <AppLayout>
            <Routes>
              <Route path="/" element={<HomePage />} />
              <Route path="/unauthorized" element={<UnauthorizedPage />} />

              <Route element={<PublicOnlyRoute />}>
                <Route path="/login" element={<LoginPage />} />
                <Route path="/register" element={<RegisterPage />} />
              </Route>

              {/* Shared Authenticated Notifications */}
              <Route element={<ProtectedRoute allowedRoles={["customer", "vendor", "admin"]} />}>
                <Route path="/notifications" element={<NotificationsPage />} />
              </Route>

              {/* Customer Workspace */}
              <Route element={<ProtectedRoute allowedRoles={["customer"]} />}>
                <Route path="/customer" element={<CustomerLayout />}>
                  <Route index element={<Navigate to="dashboard" replace />} />
                  <Route path="dashboard" element={<CustomerDashboardPage />} />
                  <Route path="events" element={<CustomerEventsPage initialTab="events" />} />
                  <Route path="events/:eventId" element={<CustomerEventDetailPage />} />
                  <Route path="bookings" element={<CustomerEventsPage initialTab="bookings" />} />
                  <Route path="bookings/:bookingId" element={<CustomerBookingDetailPage />} />
                  <Route path="vendors" element={<CustomerExploreVendorsPage />} />
                  <Route path="vendors/:vendorId" element={<CustomerVendorDetailPage />} />
                  <Route path="profile" element={<CustomerProfilePage />} />
                </Route>
              </Route>

            {/* Vendor Workspace */}
            <Route element={<ProtectedRoute allowedRoles={["vendor"]} />}>
              <Route path="/vendor" element={<VendorLayout />}>
                <Route index element={<Navigate to="dashboard" replace />} />
                <Route path="dashboard" element={<VendorDashboardPage />} />
                <Route path="bookings" element={<VendorBookingsPage />} />
                <Route path="profile" element={<VendorProfilePage />} />
                <Route path="services" element={<VendorServicesPage />} />
                <Route path="availability" element={<VendorAvailabilityPage />} />
                <Route path="verification" element={<VendorVerificationPage />} />
                <Route path="trust-score" element={<VendorTrustScorePage />} />
              </Route>
            </Route>

            {/* Admin Workspace */}
            <Route element={<ProtectedRoute allowedRoles={["admin"]} />}>
              <Route path="/admin" element={<AdminLayout />}>
                <Route index element={<Navigate to="dashboard" replace />} />
                <Route path="dashboard" element={<AdminDashboardPage />} />
                <Route path="bookings" element={<AdminBookingsPage />} />
                <Route path="vendors" element={<AdminVendorsPage />} />
                <Route path="vendors/:vendorUserId" element={<AdminVendorDetailPage />} />
                <Route path="customers" element={<AdminCustomersPage />} />
                <Route path="trust-scores" element={<AdminTrustScoresPage />} />
                <Route path="reviews" element={<AdminReviewsPage />} />
                <Route path="blockchain" element={<AdminBlockchainPage />} />
                <Route path="profile" element={<AdminProfilePage />} />
              </Route>
            </Route>

            <Route path="*" element={<Navigate to="/" replace />} />
          </Routes>
        </AppLayout>
      </AuthProvider>
    </ToastProvider>
    </ThemeProvider>
  );
}
