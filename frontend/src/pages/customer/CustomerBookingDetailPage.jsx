import { useCallback, useEffect, useState } from "react";
import { Link, useParams } from "react-router-dom";
import { extractApiError } from "../../api/client";
import ConfirmDialog from "../../components/common/ConfirmDialog";
import { ErrorState, LoadingState } from "../../components/common/StateBlocks";
import { useToast } from "../../context/ToastContext";
import { bookingService } from "../../services/bookingService";
import { reviewService } from "../../services/reviewService";
import { formatCurrency, formatDate } from "../../utils/formatters";

function statusClass(status) {
  switch (status) {
    case "confirmed":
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

export default function CustomerBookingDetailPage() {
  const { bookingId } = useParams();
  const { showSuccess, showError } = useToast();

  const [booking, setBooking] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [cancelOpen, setCancelOpen] = useState(false);
  const [busy, setBusy] = useState(false);

  // Review modal state
  const [reviewItem, setReviewItem] = useState(null);
  const [rating, setRating] = useState(5);
  const [reviewTitle, setReviewTitle] = useState("");
  const [reviewComment, setReviewComment] = useState("");
  const [submittingReview, setSubmittingReview] = useState(false);

  const loadBooking = useCallback(async () => {
    setLoading(true);
    setError("");
    try {
      setBooking(await bookingService.getMyBooking(bookingId));
    } catch (err) {
      setError(extractApiError(err, "Failed to load booking details."));
    } finally {
      setLoading(false);
    }
  }, [bookingId]);

  useEffect(() => {
    loadBooking();
  }, [loadBooking]);

  const handleCancel = async (reason) => {
    setBusy(true);
    try {
      const updated = await bookingService.cancelMyBooking(bookingId, reason);
      setBooking(updated);
      setCancelOpen(false);
      showSuccess("Booking cancelled and reserved slots released.");
    } catch (err) {
      showError(extractApiError(err, "Could not cancel booking."));
    } finally {
      setBusy(false);
    }
  };

  const handleSubmitReview = async (e) => {
    e.preventDefault();
    if (!reviewItem) return;
    setSubmittingReview(true);
    try {
      await reviewService.submitReview({
        booking_item_id: reviewItem.id,
        rating: Number(rating),
        title: reviewTitle.trim() || null,
        comment: reviewComment.trim(),
      });
      showSuccess("Thank you! Your review has been submitted and vendor trust updated.");
      setReviewItem(null);
      setRating(5);
      setReviewTitle("");
      setReviewComment("");
      await loadBooking();
    } catch (err) {
      showError(extractApiError(err, "Could not submit review."));
    } finally {
      setSubmittingReview(false);
    }
  };

  if (loading) return <LoadingState message="Loading booking details..." />;
  if (error) return <ErrorState message={error} onRetry={loadBooking} />;
  if (!booking) return null;

  const canCancel = !["completed", "cancelled", "rejected"].includes(booking.status);

  return (
    <div style={{ display: "grid", gap: "1.5rem" }}>
      <div className="inline-actions" style={{ justifyContent: "space-between" }}>
        <Link to="/customer/bookings" className="btn btn-secondary">
          &larr; Back to Bookings
        </Link>
        {canCancel && (
          <button
            type="button"
            className="btn btn-danger-outline"
            onClick={() => setCancelOpen(true)}
          >
            Cancel Booking
          </button>
        )}
      </div>

      <section className="card">
        <div className="page-header" style={{ marginBottom: "0.75rem" }}>
          <div>
            <div className="inline-actions">
              <span className="badge badge-role">{booking.booking_type}</span>
              <span className={`badge ${statusClass(booking.status)}`}>
                {booking.status.replace("_", " ")}
              </span>
            </div>
            <h1 className="page-title" style={{ marginTop: "0.4rem" }}>
              {booking.event_name || `Booking for ${formatDate(booking.event_date)}`}
            </h1>
            <p className="page-subtitle">
              {booking.event_location} &middot; {formatDate(booking.event_date)} &middot;{" "}
              {booking.guest_count} guests
            </p>
          </div>
          <div style={{ textAlign: "right" }}>
            <div className="muted-text">Total Amount</div>
            <div style={{ fontSize: "1.5rem", fontWeight: 700 }}>
              {formatCurrency(booking.total_amount)}
            </div>
          </div>
        </div>

        {booking.cancellation_reason && (
          <div className="alert alert-error">
            <strong>Cancellation Reason:</strong> {booking.cancellation_reason}
          </div>
        )}

        <div className="table-wrapper">
          <table className="data-table">
            <thead>
              <tr>
                <th>Category</th>
                <th>Vendor</th>
                <th>Offering</th>
                <th>Agreed Price</th>
                <th>Status</th>
                <th>Vendor Notes</th>
                <th>Review</th>
              </tr>
            </thead>
            <tbody>
              {booking.items.map((item) => (
                <tr key={item.id}>
                  <td>
                    <span className="badge badge-role">{item.category_name}</span>
                  </td>
                  <td>
                    <strong>{item.vendor_name}</strong>
                  </td>
                  <td>{item.offering_title}</td>
                  <td>
                    <strong>{formatCurrency(item.agreed_price)}</strong>
                  </td>
                  <td>
                    <span className={`badge ${statusClass(item.item_status)}`}>
                      {item.item_status}
                    </span>
                  </td>
                  <td className="muted-text">{item.vendor_response_notes || "—"}</td>
                  <td>
                    {item.item_status === "completed" && !item.has_review ? (
                      <button
                        type="button"
                        className="btn btn-primary btn-sm"
                        onClick={() => setReviewItem(item)}
                      >
                        Write Review
                      </button>
                    ) : item.has_review ? (
                      <span className="badge badge-success">Reviewed</span>
                    ) : (
                      <span className="muted-text">After completion</span>
                    )}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </section>

      {reviewItem && (
        <div className="modal-backdrop" role="dialog" aria-modal="true">
          <div className="modal-card">
            <h3 style={{ marginTop: 0 }}>Review {reviewItem.vendor_name}</h3>
            <p className="muted-text" style={{ marginTop: 0 }}>
              Service: {reviewItem.offering_title}
            </p>
            <form onSubmit={handleSubmitReview}>
              <div className="form-group">
                <label className="form-label" htmlFor="rev-rating">
                  Rating (1–5) *
                </label>
                <select
                  id="rev-rating"
                  className="form-select"
                  value={rating}
                  onChange={(e) => setRating(e.target.value)}
                >
                  <option value={5}>5 — Excellent</option>
                  <option value={4}>4 — Good</option>
                  <option value={3}>3 — Satisfactory</option>
                  <option value={2}>2 — Below Expectations</option>
                  <option value={1}>1 — Poor</option>
                </select>
              </div>
              <div className="form-group">
                <label className="form-label" htmlFor="rev-title">
                  Title (optional)
                </label>
                <input
                  id="rev-title"
                  className="form-input"
                  value={reviewTitle}
                  onChange={(e) => setReviewTitle(e.target.value)}
                />
              </div>
              <div className="form-group">
                <label className="form-label" htmlFor="rev-comment">
                  Feedback *
                </label>
                <textarea
                  id="rev-comment"
                  rows={3}
                  className="form-textarea"
                  value={reviewComment}
                  onChange={(e) => setReviewComment(e.target.value)}
                  required
                  minLength={5}
                />
              </div>
              <div className="modal-actions">
                <button
                  type="button"
                  className="btn btn-secondary"
                  onClick={() => setReviewItem(null)}
                  disabled={submittingReview}
                >
                  Cancel
                </button>
                <button type="submit" className="btn btn-primary" disabled={submittingReview}>
                  {submittingReview ? "Submitting..." : "Submit Review"}
                </button>
              </div>
            </form>
          </div>
        </div>
      )}

      <ConfirmDialog
        open={cancelOpen}
        title="Cancel Booking"
        message="Please provide a cancellation reason. Any confirmed vendor time slots will be released."
        confirmLabel="Cancel Booking"
        requireReason
        reasonLabel="Cancellation Reason *"
        busy={busy}
        onConfirm={handleCancel}
        onCancel={() => setCancelOpen(false)}
      />
    </div>
  );
}
