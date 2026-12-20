import { useCallback, useEffect, useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { extractApiError } from "../../api/client";
import ConfirmDialog from "../../components/common/ConfirmDialog";
import { EmptyState, ErrorState, LoadingState } from "../../components/common/StateBlocks";
import { useToast } from "../../context/ToastContext";
import { customerService } from "../../services/customerService";
import { eventService } from "../../services/eventService";
import { formatCurrency, formatDate } from "../../utils/formatters";

const EMPTY_FORM = {
  event_name: "",
  event_type: "",
  event_date: "",
  start_time: "",
  end_time: "",
  location: "",
  city: "",
  state: "",
  country: "India",
  guest_count: "",
  total_budget: "",
  additional_requirements: "",
};

export default function CustomerEventsPage() {
  const navigate = useNavigate();
  const { showSuccess, showError } = useToast();

  const [events, setEvents] = useState([]);
  const [categories, setCategories] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  const [showCreate, setShowCreate] = useState(false);
  const [form, setForm] = useState(EMPTY_FORM);
  const [selectedCategoryIds, setSelectedCategoryIds] = useState([]);
  const [submitting, setSubmitting] = useState(false);

  const [deleteTarget, setDeleteTarget] = useState(null);
  const [deleting, setDeleting] = useState(false);

  const loadData = useCallback(async () => {
    setLoading(true);
    setError("");
    try {
      const [evList, catList] = await Promise.all([
        eventService.listEvents(),
        customerService.getCategories(),
      ]);
      setEvents(evList);
      setCategories(catList);
    } catch (err) {
      setError(extractApiError(err, "Failed to load events."));
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    loadData();
  }, [loadData]);

  const toggleCategory = (catId) => {
    setSelectedCategoryIds((prev) =>
      prev.includes(catId) ? prev.filter((id) => id !== catId) : [...prev, catId]
    );
  };

  const handleCreate = async (e) => {
    e.preventDefault();
    if (selectedCategoryIds.length === 0) {
      showError("Please select at least one required vendor category.");
      return;
    }

    setSubmitting(true);
    try {
      const payload = {
        event_name: form.event_name.trim(),
        event_type: form.event_type.trim() || null,
        event_date: form.event_date,
        start_time: form.start_time ? `${form.start_time}:00` : null,
        end_time: form.end_time ? `${form.end_time}:00` : null,
        location: form.location.trim(),
        city: form.city.trim() || null,
        state: form.state.trim() || null,
        country: form.country.trim() || null,
        guest_count: Number(form.guest_count),
        total_budget: Number(form.total_budget),
        additional_requirements: form.additional_requirements.trim() || null,
        required_categories: selectedCategoryIds.map((category_id) => ({ category_id })),
      };
      const created = await eventService.createEvent(payload);
      showSuccess("Event created! You can now generate optimized vendor bundles.");
      setForm(EMPTY_FORM);
      setSelectedCategoryIds([]);
      setShowCreate(false);
      navigate(`/customer/events/${created.id}`);
    } catch (err) {
      showError(extractApiError(err, "Could not create event."));
    } finally {
      setSubmitting(false);
    }
  };

  const confirmDelete = async () => {
    if (!deleteTarget) return;
    setDeleting(true);
    try {
      await eventService.deleteEvent(deleteTarget.id);
      showSuccess("Event deleted.");
      setDeleteTarget(null);
      setEvents(await eventService.listEvents());
    } catch (err) {
      showError(extractApiError(err, "Could not delete event."));
    } finally {
      setDeleting(false);
    }
  };

  if (loading) return <LoadingState message="Loading your events..." />;
  if (error) return <ErrorState message={error} onRetry={loadData} />;

  return (
    <div style={{ display: "grid", gap: "1.5rem" }}>
      <div className="page-header" style={{ marginBottom: 0 }}>
        <div>
          <h1 className="page-title">My Events &amp; Planning</h1>
          <p className="page-subtitle">
            Define your event details, budget, guest count, and required vendor categories.
          </p>
        </div>
        <button
          type="button"
          className="btn btn-primary"
          onClick={() => setShowCreate((prev) => !prev)}
        >
          {showCreate ? "Close Form" : "+ Plan New Event"}
        </button>
      </div>

      {showCreate && (
        <section className="card">
          <h2 style={{ marginTop: 0 }}>Create New Event</h2>
          <form onSubmit={handleCreate}>
            <div className="form-grid">
              <div className="form-group">
                <label className="form-label" htmlFor="ev-name">
                  Event Name *
                </label>
                <input
                  id="ev-name"
                  className="form-input"
                  placeholder="e.g. Meera & Arjun Wedding Reception"
                  value={form.event_name}
                  onChange={(e) => setForm((p) => ({ ...p, event_name: e.target.value }))}
                  required
                  minLength={2}
                />
              </div>
              <div className="form-group">
                <label className="form-label" htmlFor="ev-type">
                  Event Type
                </label>
                <input
                  id="ev-type"
                  className="form-input"
                  placeholder="Wedding, Corporate, Birthday..."
                  value={form.event_type}
                  onChange={(e) => setForm((p) => ({ ...p, event_type: e.target.value }))}
                />
              </div>
              <div className="form-group">
                <label className="form-label" htmlFor="ev-date">
                  Event Date *
                </label>
                <input
                  id="ev-date"
                  type="date"
                  min={new Date().toISOString().slice(0, 10)}
                  className="form-input"
                  value={form.event_date}
                  onChange={(e) => setForm((p) => ({ ...p, event_date: e.target.value }))}
                  required
                />
              </div>
              <div className="form-group">
                <label className="form-label" htmlFor="ev-guests">
                  Guest Count *
                </label>
                <input
                  id="ev-guests"
                  type="number"
                  min={1}
                  className="form-input"
                  value={form.guest_count}
                  onChange={(e) => setForm((p) => ({ ...p, guest_count: e.target.value }))}
                  required
                />
              </div>
              <div className="form-group">
                <label className="form-label" htmlFor="ev-budget">
                  Total Budget (INR) *
                </label>
                <input
                  id="ev-budget"
                  type="number"
                  min={1}
                  step="0.01"
                  className="form-input"
                  value={form.total_budget}
                  onChange={(e) => setForm((p) => ({ ...p, total_budget: e.target.value }))}
                  required
                />
              </div>
              <div className="form-group">
                <label className="form-label" htmlFor="ev-location">
                  Venue / Location *
                </label>
                <input
                  id="ev-location"
                  className="form-input"
                  placeholder="Hall name or street address"
                  value={form.location}
                  onChange={(e) => setForm((p) => ({ ...p, location: e.target.value }))}
                  required
                />
              </div>
              <div className="form-group">
                <label className="form-label" htmlFor="ev-city">
                  City
                </label>
                <input
                  id="ev-city"
                  className="form-input"
                  value={form.city}
                  onChange={(e) => setForm((p) => ({ ...p, city: e.target.value }))}
                />
              </div>
              <div className="form-group">
                <label className="form-label" htmlFor="ev-state">
                  State
                </label>
                <input
                  id="ev-state"
                  className="form-input"
                  value={form.state}
                  onChange={(e) => setForm((p) => ({ ...p, state: e.target.value }))}
                />
              </div>
              <div className="form-group">
                <label className="form-label" htmlFor="ev-start">
                  Start Time (optional)
                </label>
                <input
                  id="ev-start"
                  type="time"
                  className="form-input"
                  value={form.start_time}
                  onChange={(e) => setForm((p) => ({ ...p, start_time: e.target.value }))}
                />
              </div>
              <div className="form-group">
                <label className="form-label" htmlFor="ev-end">
                  End Time (optional)
                </label>
                <input
                  id="ev-end"
                  type="time"
                  className="form-input"
                  value={form.end_time}
                  onChange={(e) => setForm((p) => ({ ...p, end_time: e.target.value }))}
                />
              </div>

              <div className="form-group full-width">
                <label className="form-label">
                  Required Vendor Categories * ({selectedCategoryIds.length} selected)
                </label>
                <div className="category-pills" style={{ marginBottom: 0 }}>
                  {categories.map((cat) => {
                    const active = selectedCategoryIds.includes(cat.id);
                    return (
                      <button
                        key={cat.id}
                        type="button"
                        className={`category-pill ${active ? "active" : ""}`}
                        onClick={() => toggleCategory(cat.id)}
                      >
                        {active ? "✓ " : ""}
                        {cat.name}
                      </button>
                    );
                  })}
                </div>
              </div>

              <div className="form-group full-width">
                <label className="form-label" htmlFor="ev-notes">
                  Additional Requirements
                </label>
                <textarea
                  id="ev-notes"
                  rows={2}
                  className="form-textarea"
                  placeholder="Theme, vegetarian catering, accessibility needs..."
                  value={form.additional_requirements}
                  onChange={(e) =>
                    setForm((p) => ({ ...p, additional_requirements: e.target.value }))
                  }
                />
              </div>
            </div>

            <button type="submit" className="btn btn-primary" disabled={submitting}>
              {submitting ? "Creating Event..." : "Save Event"}
            </button>
          </form>
        </section>
      )}

      {events.length === 0 ? (
        <EmptyState
          title="No Events Planned Yet"
          description="Create your first event to define vendor categories and run TAG-VB bundle optimization."
          action={
            <button type="button" className="btn btn-primary" onClick={() => setShowCreate(true)}>
              Plan Your First Event
            </button>
          }
        />
      ) : (
        <div className="grid-2">
          {events.map((ev) => (
            <article key={ev.id} className="card">
              <div className="inline-actions" style={{ justifyContent: "space-between" }}>
                <span className="badge badge-role">{ev.status}</span>
                <span className="muted-text">{formatDate(ev.event_date)}</span>
              </div>
              <h3 style={{ margin: "0.55rem 0 0.25rem" }}>{ev.event_name}</h3>
              <p className="muted-text" style={{ margin: 0 }}>
                {ev.location}
                {ev.city ? `, ${ev.city}` : ""} &middot; {ev.guest_count} guests
              </p>
              <p style={{ fontWeight: 700, margin: "0.5rem 0" }}>
                Budget: {formatCurrency(ev.total_budget)}
              </p>
              <div className="chip-list">
                {ev.requirements.map((req) => (
                  <span key={req.id} className="chip">
                    {req.category_name}
                  </span>
                ))}
              </div>
              <div className="inline-actions" style={{ marginTop: "0.9rem" }}>
                <Link to={`/customer/events/${ev.id}`} className="btn btn-primary btn-sm">
                  Open &amp; Optimize
                </Link>
                {ev.status !== "archived" && (
                  <button
                    type="button"
                    className="btn btn-danger-outline btn-sm"
                    onClick={() => setDeleteTarget(ev)}
                  >
                    Delete
                  </button>
                )}
              </div>
            </article>
          ))}
        </div>
      )}

      <ConfirmDialog
        open={Boolean(deleteTarget)}
        title="Delete Event?"
        message={`Are you sure you want to delete "${deleteTarget?.event_name}" and its optimization history?`}
        confirmLabel="Delete Event"
        busy={deleting}
        onConfirm={confirmDelete}
        onCancel={() => setDeleteTarget(null)}
      />
    </div>
  );
}
