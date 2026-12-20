import { useCallback, useEffect, useState } from "react";
import { extractApiError } from "../../api/client";
import ConfirmDialog from "../../components/common/ConfirmDialog";
import { EmptyState, ErrorState, LoadingState } from "../../components/common/StateBlocks";
import { useToast } from "../../context/ToastContext";
import { bookingService } from "../../services/bookingService";
import { formatCurrency, formatDate } from "../../utils/formatters";

function statusClass(status) {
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

export default function AdminBookingsPage() {
  const { showSuccess, showError } = useToast();

  const [bookings, setBookings] = useState([]);
  const [statusFilter, setStatusFilter] = useState("");
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [cancelTarget, setCancelTarget] = useState(null);
  const [busy, setBusy] = useState(false);

  const loadBookings = useCallback(async () => {
    setLoading(true);
    setError("");
    try {
      setBookings(await bookingService.listAllAdmin(statusFilter));
    } catch (err) {
      setError(extractApiError(err, "Failed to load platform bookings."));
    } finally {
      setLoading(false);
    }
  }, [statusFilter]);

  useEffect(() => {
    loadBookings();
  }, [loadBookings]);

  const handleCancel = async (reason) => {
    if (!cancelTarget) return;
    setBusy(true);
    try {
      await bookingService.cancelAdmin(cancelTarget.id, reason);
      showSuccess("Booking cancelled by administrator.");
      setCancelTarget(null);
      await loadBookings();
    } catch (err) {
      showError(extractApiError(err, "Failed to cancel booking."));
    } finally {
      setBusy(false);
    }
  };

  if (loading) return <LoadingState message="Loading all bookings..." />;
  if (error) return <ErrorState message={error} onRetry={loadBookings} />;

  return (
    <div style={{ display: "grid", gap: "1.5rem" }}>
      <div className="page-header" style={{ marginBottom: 0 }}>
        <div>
          <h1 className="page-title">Booking Management</h1>
          <p className="page-subtitle">Monitor individual and bundle bookings across TAG-VB.</p>
        </div>
        <select
          className="form-select"
          style={{ maxWidth: "200px" }}
          value={statusFilter}
          onChange={(e) => setStatusFilter(e.target.value)}
        >
          <option value="">All Statuses</option>
          <option value="pending">Pending</option>
          <option value="partially_accepted">Partially Accepted</option>
          <option value="confirmed">Confirmed</option>
          <option value="completed">Completed</option>
          <option value="rejected">Rejected</option>
          <option value="cancelled">Cancelled</option>
        </select>
      </div>

      {bookings.length === 0 ? (
        <EmptyState
          title="No Bookings Found"
          description="No customer bookings match the selected status filter."
        />
      ) : (
        <section className="card">
          <div className="table-wrapper">
            <table className="data-table">
              <thead>
                <tr>
                  <th>Date</th>
                  <th>Customer</th>
                  <th>Type</th>
                  <th>Vendors / Responses</th>
                  <th>Total</th>
                  <th>Status</th>
                  <th>Action</th>
                </tr>
              </thead>
              <tbody>
                {bookings.map((bk) => (
                  <tr key={bk.id}>
                    <td>{formatDate(bk.event_date)}</td>
                    <td>
                      <strong>{bk.customer_name}</strong>
                      <div className="muted-text">{bk.customer_email}</div>
                    </td>
                    <td>
                      <span className="badge badge-role">{bk.booking_type}</span>
                    </td>
                    <td className="muted-text">
                      {bk.items.map((it) => `${it.vendor_name} (${it.item_status})`).join(", ")}
                    </td>
                    <td>
                      <strong>{formatCurrency(bk.total_amount)}</strong>
                    </td>
                    <td>
                      <span className={`badge ${statusClass(bk.status)}`}>
                        {bk.status.replace("_", " ")}
                      </span>
                    </td>
                    <td>
                      {!["completed", "cancelled", "rejected"].includes(bk.status) && (
                        <button
                          type="button"
                          className="btn btn-danger-outline btn-sm"
                          onClick={() => setCancelTarget(bk)}
                        >
                          Cancel
                        </button>
                      )}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </section>
      )}

      <ConfirmDialog
        open={Boolean(cancelTarget)}
        title="Admin Cancel Booking"
        message={`Cancel booking for ${cancelTarget?.customer_name} on ${formatDate(
          cancelTarget?.event_date
        )}?`}
        confirmLabel="Cancel Booking"
        requireReason
        reasonLabel="Cancellation Reason *"
        busy={busy}
        onConfirm={handleCancel}
        onCancel={() => setCancelTarget(null)}
      />
    </div>
  );
}
