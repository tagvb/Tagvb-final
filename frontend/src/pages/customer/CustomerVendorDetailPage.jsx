import { useCallback, useEffect, useState } from "react";
import { Link, useNavigate, useParams } from "react-router-dom";
import { extractApiError } from "../../api/client";
import { EmptyState, ErrorState, LoadingState } from "../../components/common/StateBlocks";
import { useToast } from "../../context/ToastContext";
import { bookingService } from "../../services/bookingService";
import { customerService } from "../../services/customerService";
import { reviewService } from "../../services/reviewService";
import { formatCurrency, formatDate, formatDateTime, formatPricingUnit } from "../../utils/formatters";
import { getVendorImageSrc, handleMediaError } from "../../utils/media";

export default function CustomerVendorDetailPage() {
  const { vendorId } = useParams();
  const navigate = useNavigate();
  const { showSuccess, showError } = useToast();
  const [vendor, setVendor] = useState(null);
  const [reviewsData, setReviewsData] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  // Individual booking modal state
  const [bookTarget, setBookTarget] = useState(null); // { type: 'service'|'package', item }
  const [bookDate, setBookDate] = useState("");
  const [bookLocation, setBookLocation] = useState("");
  const [bookGuests, setBookGuests] = useState(100);
  const [bookNotes, setBookNotes] = useState("");
  const [bookingBusy, setBookingBusy] = useState(false);

  const loadVendor = useCallback(async () => {
    setLoading(true);
    setError("");
    try {
      const [data, rev] = await Promise.all([
        customerService.getVendorDetail(vendorId),
        reviewService.getVendorReviews(vendorId).catch(() => null),
      ]);
      setVendor(data);
      setReviewsData(rev);
    } catch (err) {
      setError(extractApiError(err, "Unable to load vendor details."));
    } finally {
      setLoading(false);
    }
  }, [vendorId]);

  const handleBookOffering = async (e) => {
    e.preventDefault();
    if (!bookTarget) return;
    setBookingBusy(true);
    try {
      const created = await bookingService.createIndividual({
        vendor_id: vendor.id,
        offering_type: bookTarget.type,
        offering_id: bookTarget.item.id,
        event_date: bookDate,
        event_location: bookLocation.trim(),
        guest_count: Number(bookGuests),
        notes: bookNotes.trim() || null,
      });
      showSuccess("Booking request sent to vendor!");
      setBookTarget(null);
      navigate(`/customer/bookings/${created.id}`);
    } catch (err) {
      showError(extractApiError(err, "Could not create booking request."));
    } finally {
      setBookingBusy(false);
    }
  };

  useEffect(() => {
    loadVendor();
  }, [loadVendor]);

  if (loading) return <LoadingState message="Loading vendor profile..." />;
  if (error) {
    return (
      <div>
        <div style={{ marginBottom: "1rem" }}>
          <Link to="/customer/vendors" className="btn btn-secondary">
            &larr; Back to Vendors
          </Link>
        </div>
        <ErrorState message={error} onRetry={loadVendor} />
      </div>
    );
  }
  if (!vendor) return null;

  return (
    <div style={{ display: "grid", gap: "1.5rem" }}>
      <div className="inline-actions" style={{ justifyContent: "space-between" }}>
        <Link to="/customer/vendors" className="btn btn-secondary">
          &larr; Back to Vendor Exploration
        </Link>
        <div className="inline-actions">
          <span className="badge badge-success">Verified Vendor</span>
          {!vendor.is_accepting_bookings && (
            <span className="badge badge-warning">Not Accepting Bookings</span>
          )}
        </div>
      </div>

      {/* Business Overview */}
      <section className="card">
        <div className="page-header" style={{ marginBottom: "0.75rem" }}>
          <div>
            <span className="badge badge-role" style={{ marginBottom: "0.5rem" }}>
              {vendor.category?.name || vendor.primary_category || "Event Vendor"}
            </span>
            <h1 className="page-title">{vendor.business_name}</h1>
            <p className="page-subtitle">
              {[vendor.address, vendor.city, vendor.state, vendor.country]
                .filter(Boolean)
                .join(", ") || "Location not specified"}
            </p>
          </div>
          <div style={{ textAlign: "right" }}>
            <div className="muted-text">Customer Rating</div>
            <strong>
              {vendor.total_reviews > 0
                ? `★ ${Number(vendor.average_rating).toFixed(1)} (${vendor.total_reviews} reviews)`
                : "No reviews yet"}
            </strong>
          </div>
        </div>

        <p style={{ marginTop: 0 }}>
          {vendor.business_description || "No business description provided yet."}
        </p>

        <div className="grid-4" style={{ marginTop: "1rem" }}>
          <div className="stat-card">
            <div className="stat-label">Contact Email</div>
            <div style={{ fontWeight: 600, wordBreak: "break-word", marginTop: "0.25rem" }}>
              {vendor.business_email || "Not listed"}
            </div>
          </div>
          <div className="stat-card">
            <div className="stat-label">Contact Phone</div>
            <div style={{ fontWeight: 600, marginTop: "0.25rem" }}>
              {vendor.business_phone || "Not listed"}
            </div>
          </div>
          <div className="stat-card">
            <div className="stat-label">Experience</div>
            <div style={{ fontWeight: 600, marginTop: "0.25rem" }}>
              {vendor.years_experience !== null ? `${vendor.years_experience} years` : "Not listed"}
            </div>
          </div>
          <div className="stat-card">
            <div className="stat-label">Service Radius</div>
            <div style={{ fontWeight: 600, marginTop: "0.25rem" }}>
              {vendor.service_radius_km !== null ? `${vendor.service_radius_km} km` : "Not listed"}
            </div>
          </div>
        </div>
      </section>

      {/* Portfolio Gallery */}
      <section className="card">
        <h2 style={{ marginTop: 0 }}>Portfolio Gallery</h2>
        {vendor.portfolio_images.length === 0 ? (
          <p className="muted-text" style={{ marginBottom: 0 }}>
            This vendor has not uploaded portfolio photos yet.
          </p>
        ) : (
          <div className="gallery-grid">
            {vendor.portfolio_images.map((img) => (
              <div key={img.id} className="gallery-item">
                <img
                  src={getVendorImageSrc(img.image_url, vendor.category?.name || vendor.primary_category)}
                  alt={img.title || vendor.business_name}
                  onError={(e) => handleMediaError(e, vendor.category?.name || vendor.primary_category)}
                />
                {(img.title || img.caption) && (
                  <div className="gallery-item-body">
                    {img.title && <strong>{img.title}</strong>}
                    {img.caption && <span className="muted-text">{img.caption}</span>}
                  </div>
                )}
              </div>
            ))}
          </div>
        )}
      </section>

      {/* Services & Packages */}
      <div className="grid-2">
        <section className="card">
          <h2 style={{ marginTop: 0 }}>Services ({vendor.services.length})</h2>
          {vendor.services.length === 0 ? (
            <p className="muted-text" style={{ marginBottom: 0 }}>
              No individual services published yet.
            </p>
          ) : (
            <div style={{ display: "grid", gap: "0.85rem" }}>
              {vendor.services.map((svc) => (
                <div
                  key={svc.id}
                  style={{
                    border: "1px solid var(--border-color)",
                    borderRadius: "var(--radius-sm)",
                    padding: "0.9rem",
                  }}
                >
                  <div className="inline-actions" style={{ justifyContent: "space-between" }}>
                    <strong>{svc.title}</strong>
                    <strong>
                      {formatCurrency(svc.price)}{" "}
                      <span className="muted-text">({formatPricingUnit(svc.pricing_unit)})</span>
                    </strong>
                  </div>
                  {svc.category_name && (
                    <span className="chip" style={{ marginTop: "0.35rem", display: "inline-block" }}>
                      {svc.category_name}
                    </span>
                  )}
                  {svc.description && (
                    <p className="muted-text" style={{ margin: "0.45rem 0 0" }}>
                      {svc.description}
                    </p>
                  )}
                  {(svc.min_capacity || svc.max_capacity || svc.duration_hours) && (
                    <div className="chip-list" style={{ marginTop: "0.5rem" }}>
                      {(svc.min_capacity || svc.max_capacity) && (
                        <span className="chip">
                          Capacity: {svc.min_capacity ?? 1}–{svc.max_capacity ?? "∞"}
                        </span>
                      )}
                      {svc.duration_hours && (
                        <span className="chip">Duration: {svc.duration_hours} hrs</span>
                      )}
                    </div>
                  )}
                  <div style={{ marginTop: "0.65rem" }}>
                    <button
                      type="button"
                      className="btn btn-primary btn-sm"
                      disabled={!vendor.is_accepting_bookings}
                      onClick={() => setBookTarget({ type: "service", item: svc })}
                    >
                      {vendor.is_accepting_bookings ? "Book This Service" : "Bookings Paused"}
                    </button>
                  </div>
                </div>
              ))}
            </div>
          )}
        </section>

        <section className="card">
          <h2 style={{ marginTop: 0 }}>Packages ({vendor.packages.length})</h2>
          {vendor.packages.length === 0 ? (
            <p className="muted-text" style={{ marginBottom: 0 }}>
              No service packages published yet.
            </p>
          ) : (
            <div style={{ display: "grid", gap: "0.85rem" }}>
              {vendor.packages.map((pkg) => (
                <div
                  key={pkg.id}
                  style={{
                    border: "1px solid var(--border-color)",
                    borderRadius: "var(--radius-sm)",
                    padding: "0.9rem",
                  }}
                >
                  <div className="inline-actions" style={{ justifyContent: "space-between" }}>
                    <strong>{pkg.title}</strong>
                    <strong>{formatCurrency(pkg.price)}</strong>
                  </div>
                  {pkg.description && (
                    <p className="muted-text" style={{ margin: "0.4rem 0" }}>
                      {pkg.description}
                    </p>
                  )}
                  {pkg.included_items?.length > 0 && (
                    <ul className="module-list" style={{ marginTop: "0.35rem" }}>
                      {pkg.included_items.map((item, idx) => (
                        <li key={`${pkg.id}-${idx}`}>{item}</li>
                      ))}
                    </ul>
                  )}
                  <div style={{ marginTop: "0.65rem" }}>
                    <button
                      type="button"
                      className="btn btn-primary btn-sm"
                      disabled={!vendor.is_accepting_bookings}
                      onClick={() => setBookTarget({ type: "package", item: pkg })}
                    >
                      {vendor.is_accepting_bookings ? "Book This Package" : "Bookings Paused"}
                    </button>
                  </div>
                </div>
              ))}
            </div>
          )}
        </section>
      </div>

      {/* Availability & Reviews */}
      <div className="grid-2">
        <section className="card">
          <h2 style={{ marginTop: 0 }}>Upcoming Available Dates</h2>
          {vendor.upcoming_availability.length === 0 ? (
            <p className="muted-text" style={{ marginBottom: 0 }}>
              No upcoming available dates published yet.
            </p>
          ) : (
            <div className="table-wrapper">
              <table className="data-table">
                <thead>
                  <tr>
                    <th>Date</th>
                    <th>Time Window</th>
                    <th>Notes</th>
                  </tr>
                </thead>
                <tbody>
                  {vendor.upcoming_availability.map((slot) => (
                    <tr key={slot.id}>
                      <td>{formatDate(slot.available_date)}</td>
                      <td>
                        {slot.start_time.slice(0, 5)} – {slot.end_time.slice(0, 5)}
                      </td>
                      <td className="muted-text">{slot.notes || "Available"}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </section>

        <section className="card">
          <h2 style={{ marginTop: 0 }}>Customer Reviews &amp; Ratings</h2>
          {!reviewsData || reviewsData.total_published_reviews === 0 ? (
            <EmptyState
              title="No Reviews Yet"
              description="Verified customer reviews and ratings will appear here once completed event bookings are reviewed."
            />
          ) : (
            <div style={{ display: "grid", gap: "0.85rem" }}>
              <p style={{ margin: 0 }}>
                Average rating:{" "}
                <strong>{Number(reviewsData.average_rating).toFixed(2)} / 5.00</strong> across{" "}
                {reviewsData.total_published_reviews} published review(s).
              </p>
              {reviewsData.reviews.map((rev) => (
                <div
                  key={rev.id}
                  style={{
                    border: "1px solid var(--border-color)",
                    borderRadius: "var(--radius-sm)",
                    padding: "0.85rem",
                  }}
                >
                  <div className="inline-actions" style={{ justifyContent: "space-between" }}>
                    <strong>{rev.customer_name}</strong>
                    <span className="chip">★ {rev.rating}/5</span>
                  </div>
                  {rev.title && <div style={{ fontWeight: 600, marginTop: "0.25rem" }}>{rev.title}</div>}
                  <p className="muted-text" style={{ margin: "0.25rem 0 0" }}>
                    {rev.comment}
                  </p>
                  <div className="muted-text" style={{ fontSize: "0.78rem", marginTop: "0.35rem" }}>
                    {formatDateTime(rev.created_at)}
                  </div>
                </div>
              ))}
            </div>
          )}
        </section>
      </div>

      {bookTarget && (
        <div className="modal-backdrop" role="dialog" aria-modal="true">
          <div className="modal-card">
            <h3 style={{ marginTop: 0 }}>Book {bookTarget.item.title}</h3>
            <p className="muted-text" style={{ marginTop: 0 }}>
              {vendor.business_name} &middot; {formatCurrency(bookTarget.item.price)}
            </p>
            <form onSubmit={handleBookOffering}>
              <div className="form-group">
                <label className="form-label" htmlFor="bk-date">Event Date *</label>
                <input
                  id="bk-date"
                  type="date"
                  min={new Date().toISOString().slice(0, 10)}
                  className="form-input"
                  value={bookDate}
                  onChange={(e) => setBookDate(e.target.value)}
                  required
                />
              </div>
              <div className="form-group">
                <label className="form-label" htmlFor="bk-location">Event Location *</label>
                <input
                  id="bk-location"
                  className="form-input"
                  placeholder="Venue name or address"
                  value={bookLocation}
                  onChange={(e) => setBookLocation(e.target.value)}
                  required
                />
              </div>
              <div className="form-group">
                <label className="form-label" htmlFor="bk-guests">Guest Count *</label>
                <input
                  id="bk-guests"
                  type="number"
                  min={1}
                  max={5000}
                  className="form-input"
                  value={bookGuests}
                  onChange={(e) => setBookGuests(e.target.value)}
                  required
                />
              </div>
              <div className="form-group">
                <label className="form-label" htmlFor="bk-notes">Notes (optional)</label>
                <textarea
                  id="bk-notes"
                  rows={2}
                  className="form-textarea"
                  value={bookNotes}
                  onChange={(e) => setBookNotes(e.target.value)}
                />
              </div>
              <div className="modal-actions">
                <button
                  type="button"
                  className="btn btn-secondary"
                  onClick={() => setBookTarget(null)}
                  disabled={bookingBusy}
                >
                  Cancel
                </button>
                <button type="submit" className="btn btn-primary" disabled={bookingBusy}>
                  {bookingBusy ? "Submitting..." : "Send Booking Request"}
                </button>
              </div>
            </form>
          </div>
        </div>
      )}
    </div>
  );
}
