import { useCallback, useEffect, useState } from "react";
import { extractApiError } from "../../api/client";
import ConfirmDialog from "../../components/common/ConfirmDialog";
import { EmptyState, ErrorState, LoadingState } from "../../components/common/StateBlocks";
import { useToast } from "../../context/ToastContext";
import { bookingService } from "../../services/bookingService";
import { formatCurrency, formatDate } from "../../utils/formatters";

function itemBadge(status) {
  switch (status) {
    case "accepted":
    case "completed":
      return "badge-success";
    case "rejected":
    case "cancelled":
      return "badge-danger";
    default:
      return "badge-warning";
  }
}

export default function VendorBookingsPage() {
  const { showSuccess, showError } = useToast();

  const [items, setItems] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [modalState, setModalState] = useState(null); // { mode: 'accept'|'reject'|'complete', item }
  const [busy, setBusy] = useState(false);

  const loadItems = useCallback(async () => {
    setLoading(true);
    setError("");
    try {
      setItems(await bookingService.listVendorRequests());
    } catch (err) {
      setError(extractApiError(err, "Failed to load booking requests."));
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    loadItems();
  }, [loadItems]);

  const handleConfirm = async (notes) => {
    if (!modalState) return;
    setBusy(true);
    try {
      if (modalState.mode === "accept") {
        await bookingService.acceptVendorRequest(modalState.item.id, notes || null);
        showSuccess("Booking request accepted and date reserved.");
      } else if (modalState.mode === "reject") {
        await bookingService.rejectVendorRequest(modalState.item.id, notes || null);
        showSuccess("Booking request rejected.");
      } else if (modalState.mode === "complete") {
        await bookingService.completeVendorRequest(modalState.item.id);
        showSuccess("Booking marked completed. Customer can now leave a review.");
      }
      setModalState(null);
      await loadItems();
    } catch (err) {
      showError(extractApiError(err, "Action failed."));
    } finally {
      setBusy(false);
    }
  };

  if (loading) return <LoadingState message="Loading booking requests..." />;
  if (error) return <ErrorState message={error} onRetry={loadItems} />;

  return (
    <div style={{ display: "grid", gap: "1.5rem" }}>
      <div className="page-header" style={{ marginBottom: 0 }}>
        <div>
          <h1 className="page-title">Booking Requests &amp; Schedule</h1>
          <p className="page-subtitle">
            Accept or reject incoming requests and mark fulfilled services as completed.
          </p>
        </div>
      </div>

      {items.length === 0 ? (
        <EmptyState
          title="No Booking Requests Yet"
          description="Incoming customer booking requests for your services and packages will appear here."
        />
      ) : (
        <section className="card">
          <div className="table-wrapper">
            <table className="data-table">
              <thead>
                <tr>
                  <th>Event Date</th>
                  <th>Customer</th>
                  <th>Offering</th>
                  <th>Location / Guests</th>
                  <th>Agreed Price</th>
                  <th>Status</th>
                  <th>Actions</th>
                </tr>
              </thead>
              <tbody>
                {items.map((item) => (
                  <tr key={item.id}>
                    <td>
                      <strong>{formatDate(item.service_date)}</strong>
                      <div className="muted-text">
                        {item.start_time.slice(0, 5)}–{item.end_time.slice(0, 5)}
                      </div>
                    </td>
                    <td>{item.customer_name || "Customer"}</td>
                    <td>
                      <strong>{item.offering_title}</strong>
                      <div className="muted-text">{item.category_name}</div>
                    </td>
                    <td className="muted-text">
                      {item.event_location || "—"} &middot; {item.guest_count ?? "—"} guests
                    </td>
                    <td>
                      <strong>{formatCurrency(item.agreed_price)}</strong>
                    </td>
                    <td>
                      <span className={`badge ${itemBadge(item.item_status)}`}>
                        {item.item_status}
                      </span>
                    </td>
                    <td>
                      <div className="inline-actions">
                        {item.item_status === "pending" && (
                          <>
                            <button
                              type="button"
                              className="btn btn-primary btn-sm"
                              onClick={() => setModalState({ mode: "accept", item })}
                            >
                              Accept
                            </button>
                            <button
                              type="button"
                              className="btn btn-danger-outline btn-sm"
                              onClick={() => setModalState({ mode: "reject", item })}
                            >
                              Reject
                            </button>
                          </>
                        )}
                        {item.item_status === "accepted" && (
                          <button
                            type="button"
                            className="btn btn-secondary btn-sm"
                            onClick={() => setModalState({ mode: "complete", item })}
                          >
                            Mark Completed
                          </button>
                        )}
                      </div>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </section>
      )}

      <ConfirmDialog
        open={Boolean(modalState)}
        title={
          modalState?.mode === "accept"
            ? "Accept Booking Request?"
            : modalState?.mode === "reject"
            ? "Reject Booking Request?"
            : "Mark Service Completed?"
        }
        message={
          modalState?.mode === "accept"
            ? `Accept '${modalState?.item?.offering_title}' on ${formatDate(
                modalState?.item?.service_date
              )}? This date will be marked booked to prevent double bookings.`
            : modalState?.mode === "reject"
            ? `Reject '${modalState?.item?.offering_title}' on ${formatDate(
                modalState?.item?.service_date
              )}?`
            : `Mark '${modalState?.item?.offering_title}' as completed so the customer can submit a review?`
        }
        confirmLabel={
          modalState?.mode === "accept"
            ? "Accept Request"
            : modalState?.mode === "reject"
            ? "Reject Request"
            : "Mark Completed"
        }
        variant={modalState?.mode === "reject" ? "danger" : "primary"}
        requireReason={modalState?.mode === "reject"}
        reasonLabel="Rejection Note *"
        busy={busy}
        onConfirm={handleConfirm}
        onCancel={() => setModalState(null)}
      />
    </div>
  );
}
