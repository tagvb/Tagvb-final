import { useCallback, useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { extractApiError } from "../api/client";
import { EmptyState, ErrorState, LoadingState } from "../components/common/StateBlocks";
import { useToast } from "../context/ToastContext";
import { notificationService } from "../services/notificationService";
import { formatDateTime } from "../utils/formatters";

export default function NotificationsPage() {
  const { showSuccess, showError } = useToast();

  const [data, setData] = useState({ unread_count: 0, total: 0, items: [] });
  const [unreadOnly, setUnreadOnly] = useState(false);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  const loadNotifications = useCallback(async () => {
    setLoading(true);
    setError("");
    try {
      setData(await notificationService.list(unreadOnly));
    } catch (err) {
      setError(extractApiError(err, "Failed to load notifications."));
    } finally {
      setLoading(false);
    }
  }, [unreadOnly]);

  useEffect(() => {
    loadNotifications();
  }, [loadNotifications]);

  const handleMarkRead = async (id) => {
    try {
      await notificationService.markRead(id);
      await loadNotifications();
    } catch (err) {
      showError(extractApiError(err, "Could not mark notification as read."));
    }
  };

  const handleMarkAllRead = async () => {
    try {
      const res = await notificationService.markAllRead();
      showSuccess(`Marked ${res.marked_read} notification(s) as read.`);
      await loadNotifications();
    } catch (err) {
      showError(extractApiError(err, "Could not mark notifications as read."));
    }
  };

  if (loading) return <LoadingState message="Loading notifications..." />;
  if (error) return <ErrorState message={error} onRetry={loadNotifications} />;

  return (
    <div style={{ display: "grid", gap: "1.5rem" }}>
      <div className="page-header" style={{ marginBottom: 0 }}>
        <div>
          <h1 className="page-title">Notifications</h1>
          <p className="page-subtitle">
            {data.unread_count} unread &middot; {data.total} total
          </p>
        </div>
        <div className="inline-actions">
          <button
            type="button"
            className="btn btn-secondary"
            onClick={() => setUnreadOnly((prev) => !prev)}
          >
            {unreadOnly ? "Show All" : "Unread Only"}
          </button>
          {data.unread_count > 0 && (
            <button type="button" className="btn btn-primary" onClick={handleMarkAllRead}>
              Mark All Read
            </button>
          )}
        </div>
      </div>

      {data.items.length === 0 ? (
        <EmptyState
          title={unreadOnly ? "No Unread Notifications" : "No Notifications Yet"}
          description="Booking updates, verification notices, and account alerts will appear here."
        />
      ) : (
        <div style={{ display: "grid", gap: "0.85rem" }}>
          {data.items.map((n) => (
            <article
              key={n.id}
              className="card"
              style={{
                borderLeft: n.is_read ? "1px solid var(--border-color)" : "4px solid var(--primary)",
              }}
            >
              <div className="inline-actions" style={{ justifyContent: "space-between" }}>
                <div className="inline-actions">
                  <span className="badge badge-role">{n.notification_type}</span>
                  {!n.is_read && <span className="badge badge-warning">Unread</span>}
                </div>
                <span className="muted-text">{formatDateTime(n.created_at)}</span>
              </div>
              <h3 style={{ margin: "0.45rem 0 0.25rem" }}>{n.title}</h3>
              <p className="muted-text" style={{ marginTop: 0 }}>
                {n.message}
              </p>
              <div className="inline-actions">
                {n.link_path && (
                  <Link to={n.link_path} className="btn btn-secondary btn-sm">
                    Open Details
                  </Link>
                )}
                {!n.is_read && (
                  <button
                    type="button"
                    className="btn btn-primary btn-sm"
                    onClick={() => handleMarkRead(n.id)}
                  >
                    Mark as Read
                  </button>
                )}
              </div>
            </article>
          ))}
        </div>
      )}
    </div>
  );
}
