import { useCallback, useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { extractApiError } from "../../api/client";
import { SegmentedBar } from "../../components/common/DataViz";
import { ErrorState, SkeletonStats } from "../../components/common/StateBlocks";
import { useAuth } from "../../context/AuthContext";
import { adminService } from "../../services/adminService";
import { bookingService } from "../../services/bookingService";
import { formatCurrency, formatDate, verificationBadgeClass } from "../../utils/formatters";

export default function AdminDashboardPage() {
  const { user } = useAuth();
  const [dashboard, setDashboard] = useState(null);
  const [recentVendors, setRecentVendors] = useState([]);
  const [allBookings, setAllBookings] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  const loadDashboard = useCallback(async () => {
    setLoading(true);
    setError("");
    try {
      const [dash, vendorsPage, bookingsList] = await Promise.all([
        adminService.getDashboard(),
        adminService.listVendors({ page: 1, page_size: 5 }),
        bookingService.listAllAdmin().catch(() => []),
      ]);
      setDashboard(dash);
      setRecentVendors(vendorsPage?.items || []);
      setAllBookings(bookingsList || []);
    } catch (err) {
      setError(extractApiError(err, "Failed to load admin dashboard."));
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    loadDashboard();
  }, [loadDashboard]);

  if (loading) {
    return (
      <div style={{ display: "grid", gap: "1.5rem" }}>
        <SkeletonStats count={4} />
      </div>
    );
  }
  if (error) return <ErrorState message={error} onRetry={loadDashboard} />;

  const stats = dashboard?.stats || {};
  const bookingCounts = {
    pending: allBookings.filter((b) => b.status === "pending" || b.status === "partially_accepted").length,
    confirmed: allBookings.filter((b) => b.status === "confirmed").length,
    completed: allBookings.filter((b) => b.status === "completed").length,
    cancelled_rejected: allBookings.filter((b) => b.status === "cancelled" || b.status === "rejected").length,
  };
  const confirmedVolume = allBookings
    .filter((b) => b.status === "confirmed" || b.status === "completed")
    .reduce((sum, b) => sum + Number(b.total_amount || 0), 0);

  return (
    <div style={{ display: "grid", gap: "1.5rem" }}>
      <section className="card" style={{ display: "flex", justifyContent: "space-between", alignItems: "center", gap: "1rem", flexWrap: "wrap" }}>
        <div>
          <span className="badge badge-role" style={{ marginBottom: "0.35rem" }}>
            Platform Administration
          </span>
          <h1 className="page-title">Admin Control Center</h1>
          <p className="page-subtitle">
            Signed in as {user?.full_name} &middot; Live metrics across users, verifications,
            bookings, and trust scores.
          </p>
        </div>
        <div className="inline-actions">
          <Link to="/admin/vendors" className="btn btn-primary">
            Verification Queue ({(stats.pending_vendor_verifications ?? 0) + (stats.under_review_vendors ?? 0)})
          </Link>
          <Link to="/admin/trust-scores" className="btn btn-secondary">
            Trust Monitor
          </Link>
          <Link to="/admin/reviews" className="btn btn-secondary">
            Review Moderation
          </Link>
        </div>
      </section>

      {/* Primary KPIs */}
      <div className="grid-4">
        <div className="stat-card">
          <div className="stat-label">Registered Customers</div>
          <div className="stat-value">{stats.total_customers ?? 0}</div>
          <div className="muted-text">{stats.active_customers ?? 0} active accounts</div>
        </div>
        <div className="stat-card">
          <div className="stat-label">Registered Vendors</div>
          <div className="stat-value">{stats.total_vendors ?? 0}</div>
          <div className="muted-text">{stats.approved_vendors ?? 0} approved</div>
        </div>
        <div className="stat-card">
          <div className="stat-label">Total Bookings</div>
          <div className="stat-value">{allBookings.length}</div>
          <div className="muted-text">{bookingCounts.confirmed + bookingCounts.completed} confirmed/done</div>
        </div>
        <div className="stat-card">
          <div className="stat-label">Confirmed Booking Volume</div>
          <div className="stat-value" style={{ fontSize: "1.4rem" }}>
            {formatCurrency(confirmedVolume)}
          </div>
          <div className="muted-text">Confirmed &amp; completed bookings</div>
        </div>
      </div>

      {/* Real-Data Distribution Visualizations */}
      <div className="grid-2">
        <SegmentedBar
          title="Vendor Verification Breakdown"
          segments={[
            { label: "Approved", value: stats.approved_vendors ?? 0, color: "#059669" },
            { label: "Pending", value: stats.pending_vendor_verifications ?? 0, color: "#d97706" },
            { label: "Under Review", value: stats.under_review_vendors ?? 0, color: "#4338ca" },
            { label: "Rejected", value: stats.rejected_vendors ?? 0, color: "#dc2626" },
          ]}
        />
        <SegmentedBar
          title="Booking Status Distribution"
          segments={[
            { label: "Confirmed", value: bookingCounts.confirmed, color: "#059669" },
            { label: "Completed", value: bookingCounts.completed, color: "#0284c7" },
            { label: "Pending / Partial", value: bookingCounts.pending, color: "#d97706" },
            { label: "Cancelled / Rejected", value: bookingCounts.cancelled_rejected, color: "#dc2626" },
          ]}
        />
      </div>

      {/* Recent Vendors & Recent Bookings */}
      <div className="grid-2">
        <section className="card">
          <div className="section-header">
            <h2 className="section-title">Recent Vendor Registrations</h2>
            <Link to="/admin/vendors" className="btn btn-secondary btn-sm">
              View All
            </Link>
          </div>
          {recentVendors.length === 0 ? (
            <p className="muted-text" style={{ marginBottom: 0 }}>
              No vendors registered yet.
            </p>
          ) : (
            <div style={{ display: "grid", gap: "0.7rem" }}>
              {recentVendors.map((v) => (
                <div
                  key={v.id}
                  style={{
                    border: "1px solid var(--border-color)",
                    borderRadius: "var(--radius-sm)",
                    padding: "0.8rem",
                    display: "flex",
                    justifyContent: "space-between",
                    alignItems: "center",
                    gap: "0.75rem",
                  }}
                >
                  <div>
                    <div className="inline-actions">
                      <strong>{v.vendor_profile.business_name}</strong>
                      <span
                        className={`badge ${verificationBadgeClass(
                          v.vendor_profile.verification_status
                        )}`}
                      >
                        {v.vendor_profile.verification_status.replace("_", " ")}
                      </span>
                    </div>
                    <div className="muted-text" style={{ fontSize: "0.8rem" }}>
                      {v.category?.name || v.vendor_profile.primary_category || "Uncategorized"} &middot;{" "}
                      {v.documents_count} doc(s)
                    </div>
                  </div>
                  <Link to={`/admin/vendors/${v.id}`} className="btn btn-secondary btn-sm">
                    Review
                  </Link>
                </div>
              ))}
            </div>
          )}
        </section>

        <section className="card">
          <div className="section-header">
            <h2 className="section-title">Recent Booking Activity</h2>
            <Link to="/admin/bookings" className="btn btn-secondary btn-sm">
              View All
            </Link>
          </div>
          {allBookings.length === 0 ? (
            <p className="muted-text" style={{ marginBottom: 0 }}>
              No bookings recorded yet.
            </p>
          ) : (
            <div style={{ display: "grid", gap: "0.7rem" }}>
              {allBookings.slice(0, 5).map((bk) => (
                <div
                  key={bk.id}
                  style={{
                    border: "1px solid var(--border-color)",
                    borderRadius: "var(--radius-sm)",
                    padding: "0.8rem",
                    display: "flex",
                    justifyContent: "space-between",
                    alignItems: "center",
                    gap: "0.75rem",
                  }}
                >
                  <div>
                    <div className="inline-actions">
                      <strong>{bk.customer_name}</strong>
                      <span className="badge badge-role">{bk.booking_type}</span>
                      <span className="badge badge-warning">{bk.status.replace("_", " ")}</span>
                    </div>
                    <div className="muted-text" style={{ fontSize: "0.8rem" }}>
                      {formatDate(bk.event_date)} &middot; {bk.items.length} vendor(s)
                    </div>
                  </div>
                  <strong className="tabular-nums">{formatCurrency(bk.total_amount)}</strong>
                </div>
              ))}
            </div>
          )}
        </section>
      </div>
    </div>
  );
}
