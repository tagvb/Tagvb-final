import { useCallback, useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { extractApiError } from "../../api/client";
import {
  CalendarIcon,
  MapPinIcon,
  ShieldCheckIcon,
  SparklesIcon,
} from "../../components/common/Icons";
import {
  EmptyState,
  ErrorState,
  SkeletonStats,
} from "../../components/common/StateBlocks";
import { useAuth } from "../../context/AuthContext";
import { bookingService } from "../../services/bookingService";
import { customerService } from "../../services/customerService";
import { eventService } from "../../services/eventService";
import { notificationService } from "../../services/notificationService";
import {
  accountBadgeClass,
  formatCurrency,
  formatDate,
  formatDateTime,
} from "../../utils/formatters";

function bookingBadge(status) {
  switch (status) {
    case "confirmed":
    case "completed":
      return "badge-success";
    case "rejected":
    case "cancelled":
      return "badge-danger";
    default:
      return "badge-warning";
  }
}

export default function CustomerDashboardPage() {
  const { user } = useAuth();
  const [dashboard, setDashboard] = useState(null);
  const [events, setEvents] = useState([]);
  const [bookings, setBookings] = useState([]);
  const [topVendors, setTopVendors] = useState([]);
  const [recentActivity, setRecentActivity] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  const loadDashboard = useCallback(async () => {
    setLoading(true);
    setError("");
    try {
      const [dash, evList, bkList, vendorPage, notifs] = await Promise.all([
        customerService.getDashboard(),
        eventService.listEvents(),
        bookingService.listMyBookings(),
        customerService.listVendors({ page: 1, page_size: 3, sort_by: "trust_desc" }),
        notificationService.list(false).catch(() => ({ items: [] })),
      ]);
      setDashboard(dash);
      setEvents(evList || []);
      setBookings(bkList || []);
      setTopVendors(vendorPage?.items || []);
      setRecentActivity((notifs?.items || []).slice(0, 4));
    } catch (err) {
      setError(extractApiError(err, "Could not load customer workspace."));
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

  const activeBookings = bookings.filter((b) =>
    ["pending", "partially_accepted", "confirmed"].includes(b.status)
  );
  const committedBudget = bookings
    .filter((b) => !["cancelled", "rejected"].includes(b.status))
    .reduce((sum, b) => sum + Number(b.total_amount || 0), 0);

  return (
    <div style={{ display: "grid", gap: "1.5rem" }}>
      {/* Welcome & Quick Actions */}
      <section className="card" style={{ display: "flex", justifyContent: "space-between", alignItems: "center", gap: "1.25rem", flexWrap: "wrap" }}>
        <div>
          <div className="inline-actions" style={{ marginBottom: "0.35rem" }}>
            <span className={`badge ${accountBadgeClass(user?.account_status)}`}>
              Account: {user?.account_status}
            </span>
            {dashboard?.profile?.city && (
              <span className="chip">
                <MapPinIcon size={12} /> {dashboard.profile.city}
              </span>
            )}
          </div>
          <h1 className="page-title">Welcome back, {user?.full_name}</h1>
          <p className="page-subtitle">
            Plan your upcoming events, generate GA-optimized vendor bundles, and track bookings.
          </p>
        </div>
        <div className="inline-actions">
          <Link to="/customer/events" className="btn btn-primary">
            <SparklesIcon size={16} /> Plan &amp; Optimize Event
          </Link>
          <Link to="/customer/vendors" className="btn btn-secondary">
            Explore Vendors
          </Link>
          <Link to="/customer/bookings" className="btn btn-secondary">
            My Bookings
          </Link>
        </div>
      </section>

      {/* Real KPI Summary */}
      <div className="grid-4">
        <div className="stat-card">
          <div className="stat-label">Planned Events</div>
          <div className="stat-value">{events.length}</div>
          <div className="muted-text">Ready for GA optimization</div>
        </div>
        <div className="stat-card">
          <div className="stat-label">Active Bookings</div>
          <div className="stat-value">{activeBookings.length}</div>
          <div className="muted-text">{bookings.length} total bookings</div>
        </div>
        <div className="stat-card">
          <div className="stat-label">Booking Spend</div>
          <div className="stat-value" style={{ fontSize: "1.4rem" }}>
            {formatCurrency(committedBudget)}
          </div>
          <div className="muted-text">Non-cancelled bookings</div>
        </div>
        <div className="stat-card">
          <div className="stat-label">Verified Vendors</div>
          <div className="stat-value">{dashboard?.approved_vendors_count ?? 0}</div>
          <div className="muted-text">Across {dashboard?.categories_count ?? 0} categories</div>
        </div>
      </div>

      {/* Upcoming Events & Active Bookings */}
      <div className="grid-2">
        <section className="card">
          <div className="section-header">
            <h2 className="section-title">Upcoming Events</h2>
            <Link to="/customer/events" className="btn btn-secondary btn-sm">
              View All
            </Link>
          </div>
          {events.length === 0 ? (
            <EmptyState
              icon={<CalendarIcon size={20} />}
              title="No Events Planned Yet"
              description="Create an event with your date, budget, and required vendor categories to run TAG-VB optimization."
              action={
                <Link to="/customer/events" className="btn btn-primary btn-sm">
                  Create First Event
                </Link>
              }
            />
          ) : (
            <div style={{ display: "grid", gap: "0.75rem" }}>
              {events.slice(0, 3).map((ev) => (
                <div
                  key={ev.id}
                  style={{
                    border: "1px solid var(--border-color)",
                    borderRadius: "var(--radius-sm)",
                    padding: "0.9rem",
                    display: "flex",
                    justifyContent: "space-between",
                    alignItems: "center",
                    gap: "0.75rem",
                    flexWrap: "wrap",
                  }}
                >
                  <div>
                    <div className="inline-actions" style={{ marginBottom: "0.2rem" }}>
                      <strong>{ev.event_name}</strong>
                      <span className="badge badge-role">{ev.status}</span>
                    </div>
                    <div className="muted-text" style={{ fontSize: "0.82rem" }}>
                      {formatDate(ev.event_date)} &middot; {ev.guest_count} guests &middot; Budget{" "}
                      <strong>{formatCurrency(ev.total_budget)}</strong>
                    </div>
                  </div>
                  <Link to={`/customer/events/${ev.id}`} className="btn btn-primary btn-sm">
                    Optimize
                  </Link>
                </div>
              ))}
            </div>
          )}
        </section>

        <section className="card">
          <div className="section-header">
            <h2 className="section-title">Recent Bookings</h2>
            <Link to="/customer/bookings" className="btn btn-secondary btn-sm">
              View All
            </Link>
          </div>
          {bookings.length === 0 ? (
            <EmptyState
              title="No Bookings Yet"
              description="Book a service directly from a vendor page or book a complete GA-optimized bundle."
              action={
                <Link to="/customer/vendors" className="btn btn-secondary btn-sm">
                  Browse Vendors
                </Link>
              }
            />
          ) : (
            <div style={{ display: "grid", gap: "0.75rem" }}>
              {bookings.slice(0, 3).map((bk) => (
                <div
                  key={bk.id}
                  style={{
                    border: "1px solid var(--border-color)",
                    borderRadius: "var(--radius-sm)",
                    padding: "0.9rem",
                    display: "flex",
                    justifyContent: "space-between",
                    alignItems: "center",
                    gap: "0.75rem",
                    flexWrap: "wrap",
                  }}
                >
                  <div>
                    <div className="inline-actions" style={{ marginBottom: "0.2rem" }}>
                      <strong>{bk.event_name || `Event (${formatDate(bk.event_date)})`}</strong>
                      <span className={`badge ${bookingBadge(bk.status)}`}>
                        {bk.status.replace("_", " ")}
                      </span>
                    </div>
                    <div className="muted-text" style={{ fontSize: "0.82rem" }}>
                      {bk.booking_type} &middot; {formatCurrency(bk.total_amount)} &middot;{" "}
                      {bk.response_summary?.accepted ?? 0}/{bk.items.length} accepted
                    </div>
                  </div>
                  <Link to={`/customer/bookings/${bk.id}`} className="btn btn-secondary btn-sm">
                    Details
                  </Link>
                </div>
              ))}
            </div>
          )}
        </section>
      </div>

      {/* Top Trusted Vendors + Recent Activity */}
      <div className="grid-2">
        <section className="card">
          <div className="section-header">
            <h2 className="section-title">Top Trusted Verified Vendors</h2>
            <Link to="/customer/vendors" className="btn btn-secondary btn-sm">
              Explore Directory
            </Link>
          </div>
          {topVendors.length === 0 ? (
            <p className="muted-text" style={{ marginBottom: 0 }}>
              No approved vendors are available yet.
            </p>
          ) : (
            <div style={{ display: "grid", gap: "0.75rem" }}>
              {topVendors.map((v) => (
                <div
                  key={v.id}
                  style={{
                    border: "1px solid var(--border-color)",
                    borderRadius: "var(--radius-sm)",
                    padding: "0.85rem",
                    display: "flex",
                    justifyContent: "space-between",
                    alignItems: "center",
                    gap: "0.75rem",
                  }}
                >
                  <div>
                    <div className="inline-actions">
                      <strong>{v.business_name}</strong>
                      <span className="badge badge-role">
                        {v.category?.name || v.primary_category || "Vendor"}
                      </span>
                    </div>
                    <div className="muted-text" style={{ fontSize: "0.82rem" }}>
                      {v.city || "Location N/A"} &middot;{" "}
                      <ShieldCheckIcon size={13} /> Trust{" "}
                      <strong>{Number(v.trust_score ?? 0.5).toFixed(2)}</strong>
                      {v.min_price ? ` · From ${formatCurrency(v.min_price)}` : ""}
                    </div>
                  </div>
                  <Link to={`/customer/vendors/${v.id}`} className="btn btn-secondary btn-sm">
                    View
                  </Link>
                </div>
              ))}
            </div>
          )}
        </section>

        <section className="card">
          <div className="section-header">
            <h2 className="section-title">Recent Activity</h2>
            <Link to="/notifications" className="btn btn-secondary btn-sm">
              All Notifications
            </Link>
          </div>
          {recentActivity.length === 0 ? (
            <p className="muted-text" style={{ marginBottom: 0 }}>
              No recent activity recorded yet.
            </p>
          ) : (
            <div style={{ display: "grid", gap: "0.65rem" }}>
              {recentActivity.map((n) => (
                <div
                  key={n.id}
                  style={{
                    borderBottom: "1px solid var(--border-color)",
                    paddingBottom: "0.6rem",
                  }}
                >
                  <div className="inline-actions" style={{ justifyContent: "space-between" }}>
                    <strong style={{ fontSize: "0.88rem" }}>{n.title}</strong>
                    <span className="muted-text" style={{ fontSize: "0.75rem" }}>
                      {formatDateTime(n.created_at)}
                    </span>
                  </div>
                  <div className="muted-text" style={{ fontSize: "0.82rem" }}>
                    {n.message}
                  </div>
                </div>
              ))}
            </div>
          )}
        </section>
      </div>
    </div>
  );
}
