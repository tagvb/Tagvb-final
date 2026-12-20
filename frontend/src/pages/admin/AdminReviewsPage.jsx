import { useCallback, useEffect, useState } from "react";
import { extractApiError } from "../../api/client";
import ConfirmDialog from "../../components/common/ConfirmDialog";
import { EmptyState, ErrorState, LoadingState } from "../../components/common/StateBlocks";
import { useToast } from "../../context/ToastContext";
import { reviewService } from "../../services/reviewService";
import { formatDateTime } from "../../utils/formatters";

function modBadge(status) {
  switch (status) {
    case "published":
      return "badge-success";
    case "hidden":
      return "badge-danger";
    default:
      return "badge-warning";
  }
}

export default function AdminReviewsPage() {
  const { showSuccess, showError } = useToast();

  const [reviews, setReviews] = useState([]);
  const [filter, setFilter] = useState("");
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [modalTarget, setModalTarget] = useState(null); // { review, nextStatus }
  const [busy, setBusy] = useState(false);

  const loadReviews = useCallback(async () => {
    setLoading(true);
    setError("");
    try {
      setReviews(await reviewService.listAllAdmin(filter));
    } catch (err) {
      setError(extractApiError(err, "Failed to load reviews."));
    } finally {
      setLoading(false);
    }
  }, [filter]);

  useEffect(() => {
    loadReviews();
  }, [loadReviews]);

  const handleModerate = async (reason) => {
    if (!modalTarget) return;
    setBusy(true);
    try {
      await reviewService.moderateReview(modalTarget.review.id, modalTarget.nextStatus, reason);
      showSuccess(`Review marked as ${modalTarget.nextStatus}. Vendor trust score recalculated.`);
      setModalTarget(null);
      await loadReviews();
    } catch (err) {
      showError(extractApiError(err, "Moderation update failed."));
    } finally {
      setBusy(false);
    }
  };

  if (loading) return <LoadingState message="Loading reviews..." />;
  if (error) return <ErrorState message={error} onRetry={loadReviews} />;

  return (
    <div style={{ display: "grid", gap: "1.5rem" }}>
      <div className="page-header" style={{ marginBottom: 0 }}>
        <div>
          <h1 className="page-title">Review Moderation</h1>
          <p className="page-subtitle">
            Investigate suspicious reviews and moderate content with full audit history.
          </p>
        </div>
        <select
          className="form-select"
          style={{ maxWidth: "180px" }}
          value={filter}
          onChange={(e) => setFilter(e.target.value)}
        >
          <option value="">All Statuses</option>
          <option value="published">Published</option>
          <option value="flagged">Flagged</option>
          <option value="hidden">Hidden</option>
        </select>
      </div>

      {reviews.length === 0 ? (
        <EmptyState
          title="No Reviews Found"
          description="Customer reviews from completed bookings will appear here for oversight."
        />
      ) : (
        <div style={{ display: "grid", gap: "1rem" }}>
          {reviews.map((r) => (
            <article key={r.id} className="card">
              <div className="inline-actions" style={{ justifyContent: "space-between" }}>
                <div className="inline-actions">
                  <strong>{r.vendor_name}</strong>
                  <span className="chip">★ {r.rating}/5</span>
                  <span className={`badge ${modBadge(r.moderation_status)}`}>
                    {r.moderation_status}
                  </span>
                </div>
                <span className="muted-text">{formatDateTime(r.created_at)}</span>
              </div>
              <p className="muted-text" style={{ margin: "0.35rem 0 0" }}>
                By {r.customer_name}
              </p>
              {r.title && <h4 style={{ margin: "0.45rem 0 0.15rem" }}>{r.title}</h4>}
              <p style={{ margin: "0.25rem 0 0.75rem" }}>{r.comment}</p>
              {r.moderation_notes && (
                <p className="muted-text" style={{ marginTop: 0 }}>
                  <strong>Moderation note:</strong> {r.moderation_notes} (
                  {r.moderation_logs?.length || 0} log entries)
                </p>
              )}
              <div className="inline-actions">
                {r.moderation_status !== "published" && (
                  <button
                    type="button"
                    className="btn btn-primary btn-sm"
                    onClick={() => setModalTarget({ review: r, nextStatus: "published" })}
                  >
                    Publish
                  </button>
                )}
                {r.moderation_status !== "flagged" && (
                  <button
                    type="button"
                    className="btn btn-secondary btn-sm"
                    onClick={() => setModalTarget({ review: r, nextStatus: "flagged" })}
                  >
                    Flag
                  </button>
                )}
                {r.moderation_status !== "hidden" && (
                  <button
                    type="button"
                    className="btn btn-danger-outline btn-sm"
                    onClick={() => setModalTarget({ review: r, nextStatus: "hidden" })}
                  >
                    Hide
                  </button>
                )}
              </div>
            </article>
          ))}
        </div>
      )}

      <ConfirmDialog
        open={Boolean(modalTarget)}
        title={`Mark Review as ${modalTarget?.nextStatus}?`}
        message="Provide a moderation reason. This action is logged permanently and recalculates the vendor's public rating and trust score."
        confirmLabel="Apply Moderation"
        variant={modalTarget?.nextStatus === "hidden" ? "danger" : "primary"}
        requireReason
        reasonLabel="Moderation Reason *"
        busy={busy}
        onConfirm={handleModerate}
        onCancel={() => setModalTarget(null)}
      />
    </div>
  );
}
