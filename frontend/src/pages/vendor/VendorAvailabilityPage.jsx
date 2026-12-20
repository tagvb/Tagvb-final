import { useCallback, useEffect, useMemo, useState } from "react";
import { extractApiError } from "../../api/client";
import ConfirmDialog from "../../components/common/ConfirmDialog";
import { EmptyState, ErrorState, LoadingState } from "../../components/common/StateBlocks";
import { useToast } from "../../context/ToastContext";
import { vendorService } from "../../services/vendorService";
import { formatDate } from "../../utils/formatters";

const WEEKDAYS = ["Sun", "Mon", "Tue", "Wed", "Thu", "Fri", "Sat"];

export default function VendorAvailabilityPage() {
  const { showSuccess, showError } = useToast();

  const [slots, setSlots] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [submitting, setSubmitting] = useState(false);

  const now = new Date();
  const [viewYear, setViewYear] = useState(now.getFullYear());
  const [viewMonth, setViewMonth] = useState(now.getMonth()); // 0-indexed

  const [form, setForm] = useState({
    available_date: new Date().toISOString().slice(0, 10),
    start_time: "00:00",
    end_time: "23:59",
    status: "available",
    notes: "",
  });

  const [deleteTarget, setDeleteTarget] = useState(null);
  const [deleting, setDeleting] = useState(false);

  const loadSlots = useCallback(async () => {
    setLoading(true);
    setError("");
    try {
      const data = await vendorService.listAvailability();
      setSlots(data);
    } catch (err) {
      setError(extractApiError(err, "Failed to load availability schedule."));
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    loadSlots();
  }, [loadSlots]);

  const handleAddSlot = async (e) => {
    e.preventDefault();
    setSubmitting(true);
    try {
      await vendorService.createAvailability({
        available_date: form.available_date,
        start_time: form.start_time.length === 5 ? `${form.start_time}:00` : form.start_time,
        end_time:
          form.end_time === "23:59"
            ? "23:59:59"
            : form.end_time.length === 5
            ? `${form.end_time}:00`
            : form.end_time,
        status: form.status,
        notes: form.notes.trim() || null,
      });
      showSuccess("Availability entry saved.");
      setForm((prev) => ({ ...prev, notes: "" }));
      setSlots(await vendorService.listAvailability());
    } catch (err) {
      showError(extractApiError(err, "Could not save availability slot."));
    } finally {
      setSubmitting(false);
    }
  };

  const handleToggleStatus = async (slot) => {
    const nextStatus = slot.status === "available" ? "unavailable" : "available";
    try {
      await vendorService.updateAvailability(slot.id, { status: nextStatus });
      showSuccess(`Date marked as ${nextStatus}.`);
      setSlots(await vendorService.listAvailability());
    } catch (err) {
      showError(extractApiError(err, "Could not update availability."));
    }
  };

  const confirmDelete = async () => {
    if (!deleteTarget) return;
    setDeleting(true);
    try {
      await vendorService.deleteAvailability(deleteTarget.id);
      showSuccess("Availability slot removed.");
      setDeleteTarget(null);
      setSlots(await vendorService.listAvailability());
    } catch (err) {
      showError(extractApiError(err, "Could not delete availability slot."));
    } finally {
      setDeleting(false);
    }
  };

  const calendarCells = useMemo(() => {
    const firstDay = new Date(viewYear, viewMonth, 1).getDay();
    const daysInMonth = new Date(viewYear, viewMonth + 1, 0).getDate();
    const slotsByDate = new Map();
    for (const s of slots) {
      if (!slotsByDate.has(s.available_date)) slotsByDate.set(s.available_date, []);
      slotsByDate.get(s.available_date).push(s);
    }

    const cells = [];
    for (let i = 0; i < firstDay; i += 1) {
      cells.push({ empty: true, key: `empty-${i}` });
    }
    for (let day = 1; day <= daysInMonth; day += 1) {
      const mm = String(viewMonth + 1).padStart(2, "0");
      const dd = String(day).padStart(2, "0");
      const iso = `${viewYear}-${mm}-${dd}`;
      cells.push({ empty: false, day, iso, daySlots: slotsByDate.get(iso) || [] });
    }
    return cells;
  }, [slots, viewYear, viewMonth]);

  const monthTitle = new Date(viewYear, viewMonth, 1).toLocaleString("en-IN", {
    month: "long",
    year: "numeric",
  });

  const shiftMonth = (delta) => {
    const next = new Date(viewYear, viewMonth + delta, 1);
    setViewYear(next.getFullYear());
    setViewMonth(next.getMonth());
  };

  if (loading) return <LoadingState message="Loading availability calendar..." />;
  if (error) return <ErrorState message={error} onRetry={loadSlots} />;

  return (
    <div style={{ display: "grid", gap: "1.5rem" }}>
      <div className="page-header" style={{ marginBottom: 0 }}>
        <div>
          <h1 className="page-title">Availability Management</h1>
          <p className="page-subtitle">
            Publish available dates or block unavailable dates. Overlapping slots are automatically
            prevented.
          </p>
        </div>
      </div>

      {/* Add Availability Form */}
      <section className="card">
        <h2 style={{ marginTop: 0 }}>Add Date / Time Slot</h2>
        <form onSubmit={handleAddSlot}>
          <div className="form-grid">
            <div className="form-group">
              <label className="form-label" htmlFor="av-date">
                Date *
              </label>
              <input
                id="av-date"
                type="date"
                className="form-input"
                value={form.available_date}
                onChange={(e) => setForm((p) => ({ ...p, available_date: e.target.value }))}
                required
              />
            </div>
            <div className="form-group">
              <label className="form-label" htmlFor="av-status">
                Status *
              </label>
              <select
                id="av-status"
                className="form-select"
                value={form.status}
                onChange={(e) => setForm((p) => ({ ...p, status: e.target.value }))}
              >
                <option value="available">Available</option>
                <option value="unavailable">Unavailable / Blocked</option>
              </select>
            </div>
            <div className="form-group">
              <label className="form-label" htmlFor="av-start">
                Start Time
              </label>
              <input
                id="av-start"
                type="time"
                className="form-input"
                value={form.start_time}
                onChange={(e) => setForm((p) => ({ ...p, start_time: e.target.value }))}
                required
              />
            </div>
            <div className="form-group">
              <label className="form-label" htmlFor="av-end">
                End Time
              </label>
              <input
                id="av-end"
                type="time"
                className="form-input"
                value={form.end_time}
                onChange={(e) => setForm((p) => ({ ...p, end_time: e.target.value }))}
                required
              />
            </div>
            <div className="form-group full-width">
              <label className="form-label" htmlFor="av-notes">
                Notes (optional)
              </label>
              <input
                id="av-notes"
                className="form-input"
                placeholder="e.g. Full day open, Morning slot only..."
                value={form.notes}
                onChange={(e) => setForm((p) => ({ ...p, notes: e.target.value }))}
              />
            </div>
          </div>
          <button type="submit" className="btn btn-primary" disabled={submitting}>
            {submitting ? "Saving..." : "Save Availability"}
          </button>
        </form>
      </section>

      {/* Monthly Calendar View */}
      <section className="card">
        <div className="calendar-header">
          <h2 style={{ margin: 0 }}>{monthTitle}</h2>
          <div className="inline-actions">
            <button type="button" className="btn btn-secondary btn-sm" onClick={() => shiftMonth(-1)}>
              &larr; Prev
            </button>
            <button type="button" className="btn btn-secondary btn-sm" onClick={() => shiftMonth(1)}>
              Next &rarr;
            </button>
          </div>
        </div>

        <div className="calendar-grid">
          {WEEKDAYS.map((dayName) => (
            <div key={dayName} className="calendar-weekday">
              {dayName}
            </div>
          ))}
          {calendarCells.map((cell) => {
            if (cell.empty) {
              return <div key={cell.key} className="calendar-cell empty" />;
            }
            const primaryStatus = cell.daySlots[0]?.status;
            const statusClass = primaryStatus ? `status-${primaryStatus}` : "";
            return (
              <div
                key={cell.iso}
                className={`calendar-cell ${statusClass}`}
                onClick={() => setForm((p) => ({ ...p, available_date: cell.iso }))}
                style={{ cursor: "pointer" }}
              >
                <strong>{cell.day}</strong>
                {cell.daySlots.map((s) => (
                  <span key={s.id} style={{ fontSize: "0.7rem", textTransform: "capitalize" }}>
                    {s.status} ({s.start_time.slice(0, 5)})
                  </span>
                ))}
              </div>
            );
          })}
        </div>
      </section>

      {/* Schedule Table */}
      <section className="card">
        <h2 style={{ marginTop: 0 }}>Scheduled Dates ({slots.length})</h2>
        {slots.length === 0 ? (
          <EmptyState
            title="No Availability Dates Published"
            description="Select a date in the calendar or form above to mark when you are available or blocked."
          />
        ) : (
          <div className="table-wrapper">
            <table className="data-table">
              <thead>
                <tr>
                  <th>Date</th>
                  <th>Time Window</th>
                  <th>Status</th>
                  <th>Notes</th>
                  <th>Actions</th>
                </tr>
              </thead>
              <tbody>
                {slots.map((slot) => (
                  <tr key={slot.id}>
                    <td>{formatDate(slot.available_date)}</td>
                    <td>
                      {slot.start_time.slice(0, 5)} – {slot.end_time.slice(0, 5)}
                    </td>
                    <td>
                      <span
                        className={`badge ${
                          slot.status === "available"
                            ? "badge-success"
                            : slot.status === "booked"
                            ? "badge-role"
                            : "badge-warning"
                        }`}
                      >
                        {slot.status}
                      </span>
                    </td>
                    <td className="muted-text">{slot.notes || "—"}</td>
                    <td>
                      {slot.status !== "booked" && (
                        <div className="inline-actions">
                          <button
                            type="button"
                            className="btn btn-secondary btn-sm"
                            onClick={() => handleToggleStatus(slot)}
                          >
                            Mark {slot.status === "available" ? "Unavailable" : "Available"}
                          </button>
                          <button
                            type="button"
                            className="btn btn-danger-outline btn-sm"
                            onClick={() => setDeleteTarget(slot)}
                          >
                            Remove
                          </button>
                        </div>
                      )}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </section>

      <ConfirmDialog
        open={Boolean(deleteTarget)}
        title="Remove Availability Slot?"
        message={`Remove availability entry on ${formatDate(deleteTarget?.available_date)}?`}
        confirmLabel="Remove"
        busy={deleting}
        onConfirm={confirmDelete}
        onCancel={() => setDeleteTarget(null)}
      />
    </div>
  );
}
