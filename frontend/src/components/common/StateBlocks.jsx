export function LoadingState({ message = "Loading..." }) {
  return (
    <div className="loading-block" role="status" aria-live="polite">
      <div className="spinner-ring" aria-hidden="true" />
      <span>{message}</span>
    </div>
  );
}

export function SkeletonStats({ count = 4 }) {
  return (
    <div className={`grid-${count === 3 ? "3" : "4"}`}>
      {Array.from({ length: count }).map((_, idx) => (
        <div key={idx} className="stat-card">
          <div className="skeleton skeleton-line short" />
          <div className="skeleton skeleton-line tall" style={{ marginTop: "0.6rem" }} />
        </div>
      ))}
    </div>
  );
}

export function SkeletonCards({ count = 6 }) {
  return (
    <div className="grid-3">
      {Array.from({ length: count }).map((_, idx) => (
        <div key={idx} className="card" style={{ padding: 0, overflow: "hidden" }}>
          <div className="skeleton" style={{ height: "165px", borderRadius: 0 }} />
          <div style={{ padding: "1.15rem", display: "grid", gap: "0.6rem" }}>
            <div className="skeleton skeleton-line short" />
            <div className="skeleton skeleton-line" />
            <div className="skeleton skeleton-line short" />
          </div>
        </div>
      ))}
    </div>
  );
}

export function ErrorState({ message, onRetry }) {
  return (
    <div className="card state-card">
      <div className="alert alert-error" style={{ marginBottom: onRetry ? "1rem" : 0 }}>
        {message || "Something went wrong while loading data."}
      </div>
      {onRetry && (
        <button type="button" className="btn btn-secondary" onClick={onRetry}>
          Try Again
        </button>
      )}
    </div>
  );
}

export function EmptyState({ title, description, action, icon }) {
  return (
    <div className="card empty-state">
      {icon && <div className="empty-state-icon">{icon}</div>}
      <h3 style={{ marginTop: 0, marginBottom: "0.35rem" }}>{title}</h3>
      <p className="muted-text" style={{ marginTop: 0, marginBottom: action ? "1rem" : 0, maxWidth: "460px", marginInline: "auto" }}>
        {description}
      </p>
      {action}
    </div>
  );
}

export function PaginationBar({ page, totalPages, total, onPageChange }) {
  if (totalPages <= 1 && total <= 0) return null;

  return (
    <div className="pagination-bar">
      <span className="muted-text">
        Showing page <strong>{page}</strong> of <strong>{totalPages}</strong> ({total} total)
      </span>
      <div className="pagination-actions">
        <button
          type="button"
          className="btn btn-secondary btn-sm"
          disabled={page <= 1}
          onClick={() => onPageChange(page - 1)}
        >
          &larr; Previous
        </button>
        <button
          type="button"
          className="btn btn-secondary btn-sm"
          disabled={page >= totalPages}
          onClick={() => onPageChange(page + 1)}
        >
          Next &rarr;
        </button>
      </div>
    </div>
  );
}
