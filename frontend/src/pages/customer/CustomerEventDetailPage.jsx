import { useCallback, useEffect, useState } from "react";
import { Link, useNavigate, useParams } from "react-router-dom";
import { extractApiError } from "../../api/client";
import { ScoreBar } from "../../components/common/DataViz";
import { CheckCircleIcon, SparklesIcon } from "../../components/common/Icons";
import { EmptyState, ErrorState, LoadingState } from "../../components/common/StateBlocks";
import { useToast } from "../../context/ToastContext";
import { bookingService } from "../../services/bookingService";
import { customerService } from "../../services/customerService";
import { eventService } from "../../services/eventService";
import {
  formatCurrency,
  formatDate,
  formatDateTime,
  formatPricingUnit,
} from "../../utils/formatters";

export default function CustomerEventDetailPage() {
  const { eventId } = useParams();
  const navigate = useNavigate();
  const { showSuccess, showError } = useToast();

  const [event, setEvent] = useState(null);
  const [categories, setCategories] = useState([]);
  const [runs, setRuns] = useState([]);
  const [selectedRunId, setSelectedRunId] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  // Edit state
  const [editing, setEditing] = useState(false);
  const [editForm, setEditForm] = useState({});
  const [editCatIds, setEditCatIds] = useState([]);
  const [saving, setSaving] = useState(false);

  // Optimization & Booking state
  const [optimizing, setOptimizing] = useState(false);
  const [optimizingMode, setOptimizingMode] = useState("baseline");
  const [bookingBundleId, setBookingBundleId] = useState(null);

  const loadAll = useCallback(async () => {
    setLoading(true);
    setError("");
    try {
      const [evData, catList, runList] = await Promise.all([
        eventService.getEvent(eventId),
        customerService.getCategories(),
        eventService.listOptimizationRuns(eventId),
      ]);
      setEvent(evData);
      setCategories(catList);
      setRuns(runList);
      if (runList.length > 0) {
        setSelectedRunId((prev) => prev || runList[0].id);
      }
      setEditForm({
        event_name: evData.event_name,
        event_type: evData.event_type || "",
        event_date: evData.event_date,
        location: evData.location,
        city: evData.city || "",
        state: evData.state || "",
        guest_count: evData.guest_count,
        total_budget: evData.total_budget,
        additional_requirements: evData.additional_requirements || "",
      });
      setEditCatIds(evData.requirements.map((r) => r.category_id));
    } catch (err) {
      setError(extractApiError(err, "Failed to load event."));
    } finally {
      setLoading(false);
    }
  }, [eventId]);

  useEffect(() => {
    loadAll();
  }, [loadAll]);

  const handleSaveEdit = async (e) => {
    e.preventDefault();
    if (editCatIds.length === 0) {
      showError("Select at least one required vendor category.");
      return;
    }
    setSaving(true);
    try {
      const updated = await eventService.updateEvent(eventId, {
        event_name: editForm.event_name.trim(),
        event_type: editForm.event_type.trim() || null,
        event_date: editForm.event_date,
        location: editForm.location.trim(),
        city: editForm.city.trim() || null,
        state: editForm.state.trim() || null,
        guest_count: Number(editForm.guest_count),
        total_budget: Number(editForm.total_budget),
        additional_requirements: editForm.additional_requirements.trim() || null,
        required_categories: editCatIds.map((category_id) => ({ category_id })),
      });
      setEvent(updated);
      setEditing(false);
      showSuccess("Event details updated.");
    } catch (err) {
      showError(extractApiError(err, "Could not update event."));
    } finally {
      setSaving(false);
    }
  };

  const handleOptimize = async (fastMode = false) => {
    setOptimizing(true);
    setOptimizingMode(fastMode ? "fast" : "baseline");
    try {
      const run = await eventService.optimizeEvent(eventId, {
        force_rerun: true,
        use_optimizations: fastMode,
        early_stopping: fastMode,
      });
      setRuns((prev) => [run, ...prev]);
      setSelectedRunId(run.id);
      if (run.status === "completed") {
        showSuccess(
          `${fastMode ? "Fast GA" : "Baseline GA"} complete in ${run.execution_time_ms} ms — ${run.feasible_bundles_found} bundle(s) found.`
        );
      } else {
        showError(run.diagnostic_message || "No feasible bundle found.");
      }
      const updatedEv = await eventService.getEvent(eventId);
      setEvent(updatedEv);
    } catch (err) {
      showError(extractApiError(err, "Optimization request failed."));
    } finally {
      setOptimizing(false);
    }
  };

  const handleBookBundle = async (bundleId) => {
    setBookingBundleId(bundleId);
    try {
      const created = await bookingService.createBundle({
        event_id: eventId,
        bundle_id: bundleId,
      });
      showSuccess("Bundle booking requests sent to all selected vendors!");
      navigate(`/customer/bookings/${created.id}`);
    } catch (err) {
      showError(extractApiError(err, "Could not create bundle booking."));
    } finally {
      setBookingBundleId(null);
    }
  };

  if (loading) return <LoadingState message="Loading event & bundle workspace..." />;
  if (error) return <ErrorState message={error} onRetry={loadAll} />;
  if (!event) return null;

  const activeRun = runs.find((r) => r.id === selectedRunId) || runs[0] || null;

  return (
    <div style={{ display: "grid", gap: "1.5rem" }}>
      <div className="inline-actions" style={{ justifyContent: "space-between" }}>
        <Link to="/customer/events" className="btn btn-secondary">
          &larr; Back to My Events
        </Link>
        <button
          type="button"
          className="btn btn-secondary"
          onClick={() => setEditing((prev) => !prev)}
        >
          {editing ? "Cancel Edit" : "Edit Requirements"}
        </button>
      </div>

      {/* Event Summary / Edit */}
      <section className="card">
        {editing ? (
          <form onSubmit={handleSaveEdit}>
            <h2 style={{ marginTop: 0 }}>Edit Event Details</h2>
            <div className="form-grid">
              <div className="form-group">
                <label className="form-label">Event Name *</label>
                <input
                  className="form-input"
                  value={editForm.event_name}
                  onChange={(e) => setEditForm((p) => ({ ...p, event_name: e.target.value }))}
                  required
                />
              </div>
              <div className="form-group">
                <label className="form-label">Event Date *</label>
                <input
                  type="date"
                  className="form-input"
                  value={editForm.event_date}
                  onChange={(e) => setEditForm((p) => ({ ...p, event_date: e.target.value }))}
                  required
                />
              </div>
              <div className="form-group">
                <label className="form-label">Guest Count *</label>
                <input
                  type="number"
                  min={1}
                  className="form-input"
                  value={editForm.guest_count}
                  onChange={(e) => setEditForm((p) => ({ ...p, guest_count: e.target.value }))}
                  required
                />
              </div>
              <div className="form-group">
                <label className="form-label">Total Budget (INR) *</label>
                <input
                  type="number"
                  min={1}
                  step="0.01"
                  className="form-input"
                  value={editForm.total_budget}
                  onChange={(e) => setEditForm((p) => ({ ...p, total_budget: e.target.value }))}
                  required
                />
              </div>
              <div className="form-group">
                <label className="form-label">Location *</label>
                <input
                  className="form-input"
                  value={editForm.location}
                  onChange={(e) => setEditForm((p) => ({ ...p, location: e.target.value }))}
                  required
                />
              </div>
              <div className="form-group">
                <label className="form-label">City</label>
                <input
                  className="form-input"
                  value={editForm.city}
                  onChange={(e) => setEditForm((p) => ({ ...p, city: e.target.value }))}
                />
              </div>
              <div className="form-group full-width">
                <label className="form-label">Required Vendor Categories *</label>
                <div className="category-pills" style={{ marginBottom: 0 }}>
                  {categories.map((cat) => {
                    const selected = editCatIds.includes(cat.id);
                    return (
                      <button
                        key={cat.id}
                        type="button"
                        className={`category-pill ${selected ? "active" : ""}`}
                        onClick={() =>
                          setEditCatIds((prev) =>
                            prev.includes(cat.id)
                              ? prev.filter((id) => id !== cat.id)
                              : [...prev, cat.id]
                          )
                        }
                      >
                        {selected ? "✓ " : ""}
                        {cat.name}
                      </button>
                    );
                  })}
                </div>
              </div>
              <div className="form-group full-width">
                <label className="form-label">Additional Requirements</label>
                <textarea
                  rows={2}
                  className="form-textarea"
                  value={editForm.additional_requirements}
                  onChange={(e) =>
                    setEditForm((p) => ({ ...p, additional_requirements: e.target.value }))
                  }
                />
              </div>
            </div>
            <button type="submit" className="btn btn-primary" disabled={saving}>
              {saving ? "Saving..." : "Save Changes"}
            </button>
          </form>
        ) : (
          <>
            <div className="page-header" style={{ marginBottom: "0.75rem" }}>
              <div>
                <h1 className="page-title">{event.event_name}</h1>
                <p className="page-subtitle">
                  {event.location}
                  {event.city ? `, ${event.city}` : ""}
                  {event.state ? `, ${event.state}` : ""}
                </p>
              </div>
              <span className="badge badge-role">{event.status}</span>
            </div>

            <div className="grid-4" style={{ marginBottom: "1rem" }}>
              <div className="stat-card">
                <div className="stat-label">Event Date</div>
                <div style={{ fontWeight: 700, marginTop: "0.25rem" }}>
                  {formatDate(event.event_date)}
                </div>
              </div>
              <div className="stat-card">
                <div className="stat-label">Guest Count</div>
                <div className="tabular-nums" style={{ fontWeight: 700, marginTop: "0.25rem" }}>
                  {event.guest_count}
                </div>
              </div>
              <div className="stat-card">
                <div className="stat-label">Total Budget</div>
                <div className="tabular-nums" style={{ fontWeight: 700, marginTop: "0.25rem" }}>
                  {formatCurrency(event.total_budget)}
                </div>
              </div>
              <div className="stat-card">
                <div className="stat-label">Required Categories</div>
                <div className="tabular-nums" style={{ fontWeight: 700, marginTop: "0.25rem" }}>
                  {event.requirements.length}
                </div>
              </div>
            </div>

            <div className="event-categories-actions-row">
              <div className="chip-list">
                {event.requirements.map((req) => (
                  <span key={req.id} className="badge badge-role">
                    {req.category_name}
                  </span>
                ))}
              </div>
              <div className="inline-actions">
                <button
                  type="button"
                  className="btn btn-secondary"
                  disabled={optimizing}
                  onClick={() => handleOptimize(false)}
                >
                  <SparklesIcon size={16} />
                  {optimizing && optimizingMode === "baseline"
                    ? "Running Baseline GA..."
                    : "Generate Recommendations (Baseline GA)"}
                </button>
                <button
                  type="button"
                  className="btn btn-primary"
                  disabled={optimizing}
                  onClick={() => handleOptimize(true)}
                >
                  <SparklesIcon size={16} />
                  {optimizing && optimizingMode === "fast"
                    ? "Running Fast GA..."
                    : "Fast Optimized GA"}
                </button>
              </div>
            </div>
          </>
        )}
      </section>

      {/* Standout GA Bundle Generation & Side-by-Side Comparison */}
      <section className="card">
        <div className="page-header" style={{ marginBottom: "1rem" }}>
          <div>
            <h2 style={{ margin: 0 }}>TAG-VB Bundle Optimizer &amp; Side-by-Side Comparison</h2>
            <p className="muted-text" style={{ margin: "0.2rem 0 0" }}>
              Evaluates complete multi-vendor bundles using F(B) = wT·T + wQ·Q + wC·C − wP·P − wR·R
              with a 0.60 minimum trust gate.
            </p>
          </div>
          {runs.length > 1 && (
            <select
              aria-label="Select optimization run"
              className="form-select"
              style={{ maxWidth: "250px" }}
              value={activeRun?.id || ""}
              onChange={(e) => setSelectedRunId(e.target.value)}
            >
              {runs.map((r) => (
                <option key={r.id} value={r.id}>
                  {formatDateTime(r.created_at)} ({r.feasible_bundles_found} bundles)
                </option>
              ))}
            </select>
          )}
        </div>

        {optimizing ? (
          <div className="optimizer-loading-box" role="status" aria-live="polite">
            <div className="spinner-ring" aria-hidden="true" />
            <div>
              <strong style={{ fontSize: "1.02rem", display: "block" }}>
                {optimizingMode === "fast"
                  ? "Generating Bundles (Fast Optimized GA)..."
                  : "Generating Optimized Vendor Bundles (Baseline GA)..."}
              </strong>
              <p className="muted-text" style={{ margin: "0.3rem 0 0" }}>
                {optimizingMode === "fast"
                  ? "Using preloaded trust & compatibility data, fitness memoization, and convergence early-stopping (pop=50, max_gen=100)."
                  : "Running Genetic Algorithm (50 chromosomes × 100 generations) across trust scores, pairwise compatibility, budget, capacity, and availability."}
              </p>
            </div>
            <div className="progress-indeterminate" aria-hidden="true" />
          </div>
        ) : !activeRun ? (
          <EmptyState
            icon={<SparklesIcon size={22} />}
            title="Ready to Generate Optimized Vendor Bundles"
            description="Run the TAG-VB Genetic Algorithm to discover and compare feasible, verified vendor combinations tailored to your event budget and guest count."
            action={
              <div className="inline-actions">
                <button
                  type="button"
                  className="btn btn-secondary"
                  disabled={optimizing}
                  onClick={() => handleOptimize(false)}
                >
                  <SparklesIcon size={16} /> Baseline GA
                </button>
                <button
                  type="button"
                  className="btn btn-primary"
                  disabled={optimizing}
                  onClick={() => handleOptimize(true)}
                >
                  <SparklesIcon size={16} /> Fast Optimized GA
                </button>
              </div>
            }
          />
        ) : (
          <div style={{ display: "grid", gap: "1.25rem" }}>
            <div className="grid-4">
              <div className="stat-card">
                <div className="stat-label">Eligible Vendors</div>
                <div className="stat-value" style={{ fontSize: "1.35rem" }}>
                  {activeRun.eligible_vendors_count}
                </div>
              </div>
              <div className="stat-card">
                <div className="stat-label">Excluded (Trust &lt; 0.60)</div>
                <div className="stat-value" style={{ fontSize: "1.35rem" }}>
                  {activeRun.filtered_out_trust_count}
                </div>
              </div>
              <div className="stat-card">
                <div className="stat-label">Feasible Bundles</div>
                <div className="stat-value" style={{ fontSize: "1.35rem" }}>
                  {activeRun.feasible_bundles_found}
                </div>
              </div>
              <div className="stat-card">
                <div className="stat-label">GA Execution Time</div>
                <div className="stat-value" style={{ fontSize: "1.35rem" }}>
                  {activeRun.execution_time_ms} ms
                </div>
              </div>
            </div>

            {activeRun.blockchain && (
              <div
                className="stat-card"
                style={{
                  display: "flex",
                  justifyContent: "space-between",
                  alignItems: "center",
                  flexWrap: "wrap",
                  gap: "0.5rem",
                  padding: "0.65rem 0.9rem",
                }}
              >
                <div className="inline-actions" style={{ gap: "0.5rem" }}>
                  <span
                    className={`badge ${
                      activeRun.blockchain.recorded
                        ? "badge-success"
                        : activeRun.blockchain.status === "pending"
                        ? "badge-warning"
                        : "badge-danger"
                    }`}
                  >
                    Audit Ledger:{" "}
                    {activeRun.blockchain.recorded
                      ? `Recorded (Block #${activeRun.blockchain.block_index})`
                      : activeRun.blockchain.status === "pending"
                      ? "Pending"
                      : "Failed"}
                  </span>
                  {activeRun.blockchain.hash && (
                    <span style={{ fontFamily: "monospace", fontSize: "0.78rem" }} className="muted-text">
                      Hash: {String(activeRun.blockchain.hash).slice(0, 16)}...
                    </span>
                  )}
                </div>
                {activeRun.blockchain.mining_duration_ms !== undefined &&
                  activeRun.blockchain.mining_duration_ms !== null && (
                    <span className="muted-text" style={{ fontSize: "0.78rem" }}>
                      PoW: {activeRun.blockchain.mining_duration_ms} ms ({activeRun.blockchain.mining_attempts} attempts)
                    </span>
                  )}
              </div>
            )}

            {activeRun.status !== "completed" || activeRun.bundles.length === 0 ? (
              <div className="alert alert-error" style={{ marginBottom: 0 }}>
                <strong>No Feasible Bundle Found:</strong> {activeRun.diagnostic_message}
              </div>
            ) : (
              <div className="bundle-compare-grid">
                {activeRun.bundles.map((bundle) => {
                  const cr = bundle.constraint_results || {};
                  const conflicts = cr.compatibility_conflicts || [];
                  return (
                    <article
                      key={bundle.id}
                      className={`bundle-card ${bundle.rank === 1 ? "recommended" : ""}`}
                    >
                      <div style={{ display: "flex", justifyContent: "space-between", alignItems: "flex-start", gap: "0.75rem" }}>
                        <div>
                          <div className="inline-actions">
                            <span className="badge badge-role">Option #{bundle.rank}</span>
                            {bundle.rank === 1 && (
                              <span className="badge badge-success">Best Overall Fitness</span>
                            )}
                          </div>
                          <h3 style={{ margin: "0.45rem 0 0", fontSize: "1.15rem" }} className="tabular-nums">
                            Fitness: {Number(bundle.fitness_score).toFixed(4)}
                          </h3>
                        </div>
                        <div style={{ textAlign: "right" }}>
                          <div className="tabular-nums" style={{ fontSize: "1.25rem", fontWeight: 800 }}>
                            {formatCurrency(bundle.total_cost)}
                          </div>
                          <div className="muted-text tabular-nums" style={{ fontSize: "0.78rem" }}>
                            {formatCurrency(bundle.remaining_budget)} under budget
                          </div>
                        </div>
                      </div>

                      {/* Visual Score Meters */}
                      <div style={{ display: "grid", gap: "0.5rem", padding: "0.75rem", background: "var(--bg-page)", borderRadius: "var(--radius-sm)" }}>
                        <ScoreBar label="Trust T(B)" value={bundle.trust_score} color="var(--accent)" />
                        <ScoreBar label="Quality Q(B)" value={bundle.quality_score} color="var(--primary)" />
                        <ScoreBar label="Compatibility C(B)" value={bundle.compatibility_score} color="#0284c7" />
                        <ScoreBar label="Budget Used P(B)" value={bundle.normalized_cost} color="#d97706" />
                        <ScoreBar label="Operational Risk R(B)" value={bundle.operational_risk} color="#dc2626" />
                      </div>

                      {/* Constraint Verification */}
                      <div className="chip-list">
                        <span className="badge badge-success">
                          <CheckCircleIcon size={12} /> Budget OK
                        </span>
                        <span className="badge badge-success">
                          <CheckCircleIcon size={12} /> All Categories
                        </span>
                        <span className="badge badge-success">
                          <CheckCircleIcon size={12} /> Trust &ge; 0.60
                        </span>
                      </div>

                      {conflicts.length > 0 && (
                        <div className="alert alert-warning" style={{ marginBottom: 0, padding: "0.55rem 0.75rem", fontSize: "0.8rem" }}>
                          <strong>Notes:</strong> {conflicts.join(" ")}
                        </div>
                      )}

                      {/* Included Vendors */}
                      <div style={{ display: "grid", gap: "0.45rem" }}>
                        <div className="stat-label">Selected Vendors &amp; Pricing</div>
                        {bundle.items.map((item) => (
                          <div
                            key={item.id}
                            style={{
                              display: "flex",
                              justifyContent: "space-between",
                              alignItems: "center",
                              gap: "0.5rem",
                              padding: "0.5rem 0.65rem",
                              border: "1px solid var(--border-color)",
                              borderRadius: "6px",
                              fontSize: "0.84rem",
                            }}
                          >
                            <div>
                              <span className="chip" style={{ marginRight: "0.4rem" }}>
                                {item.category_name}
                              </span>
                              <strong>{item.vendor_name}</strong>
                              <div className="muted-text" style={{ fontSize: "0.76rem" }}>
                                {item.offering_title} ({formatPricingUnit(item.pricing_unit)})
                              </div>
                            </div>
                            <strong className="tabular-nums">
                              {formatCurrency(item.estimated_price)}
                            </strong>
                          </div>
                        ))}
                      </div>

                      <button
                        type="button"
                        className="btn btn-primary btn-block"
                        style={{ marginTop: "auto" }}
                        disabled={bookingBundleId === bundle.id}
                        onClick={() => handleBookBundle(bundle.id)}
                      >
                        {bookingBundleId === bundle.id
                          ? "Submitting Bundle Booking..."
                          : `Book Option #${bundle.rank} (${formatCurrency(bundle.total_cost)})`}
                      </button>
                    </article>
                  );
                })}
              </div>
            )}
          </div>
        )}
      </section>
    </div>
  );
}
