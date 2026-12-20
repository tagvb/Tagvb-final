import { useCallback, useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { extractApiError } from "../../api/client";
import { EmptyState, ErrorState, LoadingState } from "../../components/common/StateBlocks";
import { bookingService } from "../../services/bookingService";
import { formatCurrency, formatDate } from "../../utils/formatters";

function bookingBadgeClass(status) {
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

export default function CustomerBookingsPage() {
  const [bookings, setBookings] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  const loadBookings = useCallback(async () => {
    setLoading(true);
    setError("");
    try {
      setBookings(await bookingService.listMyBookings());
    } catch (err) {
      setError(extractApiError(err, "Failed to load your bookings."));
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    loadBookings();
  }, [loadBookings]);

  if (loading) return <LoadingState message="Loading booking history..." />;
  if (error) return <ErrorState message={error} onRetry={loadBookings} />;

  return (
    <div style={{ display: "grid", gap: "1.5rem" }}>
      <div className="page-header" style={{ marginBottom: 0 }}>
        <div>
          <h1 className="page-title">My Bookings</h1>
          <p className="page-subtitle">
            Track individual vendor bookings and multi-vendor optimized bundle requests.
          </p>
        </div>
        <Link to="/customer/events" className="btn btn-primary">
          Plan / Optimize Event
        </Link>
      </div>

      {bookings.length === 0 ? (
        <EmptyState
          title="No Bookings Yet"
          description="Book an individual service from a vendor page or book a complete optimized bundle from one of your events."
          action={
            <Link to="/customer/vendors" className="btn btn-secondary">
              Explore Vendors
            </Link>
          }
        />
      ) : (
        <div style={{ display: "grid", gap: "1rem" }}>
          {bookings.map((bk) => (
            <article key={bk.id} className="card">
              <div className="page-header" style={{ marginBottom: "0.5rem" }}>
                <div>
                  <div className="inline-actions">
                    <span className="badge badge-role">{bk.booking_type}</span>
                    <span className={`badge ${bookingBadgeClass(bk.status)}`}>
                      {bk.status.replace("_", " ")}
                    </span>
                  </div>
                  <h3 style={{ margin: "0.4rem 0 0" }}>
                    {bk.event_name || `Event on ${formatDate(bk.event_date)}`}
                  </h3>
                  <p className="muted-text" style={{ margin: 0 }}>
                    {formatDate(bk.event_date)} &middot; {bk.event_location} &middot;{" "}
                    {bk.guest_count} guests
                  </p>
                </div>
                <div style={{ textAlign: "right" }}>
                  <div style={{ fontSize: "1.15rem", fontWeight: 700 }}>
                    {formatCurrency(bk.total_amount)}
                  </div>
                  <div className="muted-text">
                    {bk.response_summary?.accepted ?? 0}/{bk.response_summary?.total ?? bk.items.length} accepted
                  </div>
                </div>
              </div>

              <div className="chip-list" style={{ marginBottom: "0.8rem" }}>
                {bk.items.map((item) => (
                  <span key={item.id} className="chip">
                    {item.vendor_name}: {item.item_status}
                  </span>
                ))}
              </div>

              <Link to={`/customer/bookings/${bk.id}`} className="btn btn-primary btn-sm">
                View Details &amp; Actions
              </Link>
            </article>
          ))}
        </div>
      )}
    </div>
  );
}
