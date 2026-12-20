import { useEffect, useState } from "react";

export default function ConfirmDialog({
  open,
  title,
  message,
  confirmLabel = "Confirm",
  cancelLabel = "Cancel",
  variant = "danger",
  requireReason = false,
  reasonLabel = "Reason",
  reasonPlaceholder = "Provide a reason (min 5 characters)...",
  busy = false,
  onConfirm,
  onCancel,
}) {
  const [reason, setReason] = useState("");
  const [reasonError, setReasonError] = useState("");

  useEffect(() => {
    if (open) {
      setReason("");
      setReasonError("");
    }
  }, [open]);

  if (!open) return null;

  const handleConfirm = () => {
    if (requireReason && reason.trim().length < 5) {
      setReasonError("Please enter at least 5 characters.");
      return;
    }
    onConfirm(reason.trim());
  };

  return (
    <div className="modal-backdrop" role="dialog" aria-modal="true" aria-labelledby="confirm-title">
      <div className="modal-card">
        <h3 id="confirm-title" style={{ marginTop: 0, marginBottom: "0.45rem" }}>
          {title}
        </h3>
        <p className="muted-text" style={{ marginTop: 0, marginBottom: "1rem" }}>
          {message}
        </p>

        {requireReason && (
          <div className="form-group">
            <label className="form-label" htmlFor="confirm-reason">
              {reasonLabel}
            </label>
            <textarea
              id="confirm-reason"
              rows={3}
              className="form-textarea"
              placeholder={reasonPlaceholder}
              value={reason}
              onChange={(e) => {
                setReason(e.target.value);
                setReasonError("");
              }}
            />
            {reasonError && <span className="field-error">{reasonError}</span>}
          </div>
        )}

        <div className="modal-actions">
          <button
            type="button"
            className="btn btn-secondary"
            onClick={onCancel}
            disabled={busy}
          >
            {cancelLabel}
          </button>
          <button
            type="button"
            className={`btn ${variant === "danger" ? "btn-danger" : "btn-primary"}`}
            onClick={handleConfirm}
            disabled={busy}
          >
            {busy ? "Processing..." : confirmLabel}
          </button>
        </div>
      </div>
    </div>
  );
}
