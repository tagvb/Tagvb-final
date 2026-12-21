import { useCallback, useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { extractApiError } from "../../api/client";
import { ScoreBar } from "../../components/common/DataViz";
import {
  CalendarIcon,
  ShieldCheckIcon,
  StarIcon,
} from "../../components/common/Icons";
import {
  EmptyState,
  ErrorState,
  SkeletonStats,
} from "../../components/common/StateBlocks";
import { useAuth } from "../../context/AuthContext";
import { bookingService } from "../../services/bookingService";
import { intelligenceService } from "../../services/intelligenceService";
import { reviewService } from "../../services/reviewService";
import { vendorService } from "../../services/vendorService";
import {
  formatCurrency,
  formatDate,
  verificationBadgeClass,
} from "../../utils/formatters";

export default function VendorDashboardPage() {
  const { user } = useAuth();
  const [dashboard, setDashboard] = useState(null);
  const [bookingItems, setBookingItems] = useState([]);
  const [trust, setTrust] = useState(null);
  const [reviewsSummary, setReviewsSummary] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  const loadDashboard = useCallback(async () => {
    setLoading(true);
    setError("");
    try {
      const [dash, items, trustRes] = await Promise.all([
        vendorService.getDashboard(),
        bookingService.listVendorRequests().catch(() => []),
        intelligenceService.getOwnVendorTrustScore().catch(() => null),
      ]);
      setDashboard(dash);
      setBookingItems(items || []);
      setTrust(trustRes);
      if (dash?.profile?.id) {
        const rev = await reviewService.getVendorReviews(dash.profile.id).catch(() => null);
        setReviewsSummary(rev);
      }
    } catch (err) {
      setError(extractApiError(err, "Could not load vendor workspace."));
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    loadDashboard();
  }, [loadDashboard]);

  if (loading) {
    return (
      <div style={{ display: "grid", gap: "1.5rem" }}>
        <SkeletonStats count={4} />
      </div>
    );
  }
  if (error) return <ErrorState message={error} onRetry={loadDashboard} />;

  const profile = dashboard?.profile || user?.vendor_profile;
  const verificationStatus = profile?.verification_status || "pending";
  const pendingRequests = bookingItems.filter((i) => i.item_status === "pending");
  const upcomingAccepted = bookingItems.filter((i) => i.item_status === "accepted");

  return (
    <div style={{ display: "grid", gap: "1.5rem" }}>
      {/* Business Header */}
      <section className="card" style={{ display: "flex", justifyContent: "space-between", alignItems: "center", gap: "1rem", flexWrap: "wrap" }}>
        <div>
          <div className="inline-actions" style={{ marginBottom: "0.35rem" }}>
            <span className={`badge ${verificationBadgeClass(verificationStatus)}`}>
              Verification: {verificationStatus.replace("_", " ")}
            </span>
            <span className="badge badge-role">
              {profile?.primary_category || "Uncategorized"}
            </span>
          </div>
          <h1 className="page-title">{profile?.business_name || "Vendor Workspace"}</h1>
          <p className="page-subtitle">
            Manage incoming booking requests, services, packages, availability, and trust profile.
          </p>
        </div>
        <div className="inline-actions">
          <Link to="/vendor/bookings" className="btn btn-primary">
            Booking Requests ({pendingRequests.length})
          </Link>
          <Link to="/vendor/services" className="btn btn-secondary">
            Manage Catalog
          </Link>
        </div>
      </section>

      {verificationStatus !== "approved" && (
        <div className={`alert ${verificationStatus === "rejected" ? "alert-error" : "alert-warning"}`} style={{ marginBottom: 0 }}>
          <strong>
            {verificationStatus === "rejected"
              ? "Verification Application Rejected"
              : "Verification Pending Admin Review"}
          </strong>
          <div style={{ marginTop: "0.25rem" }}>
            {profile?.verification_notes
              ? `Admin feedback: ${profile.verification_notes}`
              : "Upload your business verification documents so an administrator can approve your profile for customer discovery."}
          </div>
          <div style={{ marginTop: "0.65rem" }}>
            <Link to="/vendor/verification" className="btn btn-secondary btn-sm">
              Upload / View Verification Docs
            </Link>
          </div>
        </div>
      )}

      {/* Real KPI Cards */}
      <div className="grid-4">
        <div className="stat-card">
          <div className="stat-label">Pending Requests</div>
          <div className="stat-value">{pendingRequests.length}</div>
          <div className="muted-text">{upcomingAccepted.length} upcoming accepted</div>
        </div>
        <div className="stat-card">
          <div className="stat-label">Trust Score</div>
          <div className="stat-value">
            {trust ? Number(trust.composite_trust_score).toFixed(2) : Number(profile?.trust_score ?? 0.5).toFixed(2)}
          </div>
          <div className="muted-text">
            {trust?.meets_min_threshold ? "Eligible for recommendations (>= 0.60)" : "Below 0.60 threshold"}
          </div>
        </div>
        <div className="stat-card">
          <div className="stat-label">Services &amp; Packages</div>
          <div className="stat-value">
            {(dashboard?.services_count ?? 0) + (dashboard?.packages_count ?? 0)}
          </div>
          <div className="muted-text">
            {dashboard?.services_count ?? 0} services &middot; {dashboard?.packages_count ?? 0} packages
          </div>
        </div>
        <div className="stat-card">
          <div className="stat-label">Open Dates</div>
          <div className="stat-value">{dashboard?.upcoming_available_dates_count ?? 0}</div>
          <div className="muted-text">{dashboard?.portfolio_images_count ?? 0} portfolio photos</div>
        </div>
      </div>

      {/* Incoming Requests & Trust Score Summary */}
      <div className="grid-2">
        <section className="card">
          <div className="section-header">
            <h2 className="section-title">New &amp; Upcoming Booking Requests</h2>
            <Link to="/vendor/bookings" className="btn btn-secondary btn-sm">
              Manage All
            </Link>
          </div>
          {bookingItems.length === 0 ? (
            <EmptyState
              icon={<CalendarIcon size={20} />}
              title="No Booking Requests Yet"
              description="Once your business is approved and customers book your services or bundles, requests will appear here."
            />
          ) : (
            <div style={{ display: "grid", gap: "0.75rem" }}>
              {bookingItems.slice(0, 4).map((item) => (
                <div
                  key={item.id}
                  style={{
                    border: "1px solid var(--border-color)",
                    borderRadius: "var(--radius-sm)",
                    padding: "0.85rem",
                    display: "flex",
                    justifyContent: "space-between",
                    alignItems: "center",
                    gap: "0.75rem",
                    flexWrap: "wrap",
                  }}
                >
                  <div>
                    <div className="inline-actions">
                      <strong>{item.offering_title}</strong>
                      <span
                        className={`badge ${
                          item.item_status === "accepted" || item.item_status === "completed"
                            ? "badge-success"
                            : item.item_status === "rejected" || item.item_status === "cancelled"
                            ? "badge-danger"
                            : "badge-warning"
                        }`}
                      >
                        {item.item_status}
                      </span>
                    </div>
                    <div className="muted-text" style={{ fontSize: "0.82rem" }}>
                      {item.customer_name || "Customer"} &middot; {formatDate(item.service_date)}{" "}
                      &middot; <strong>{formatCurrency(item.agreed_price)}</strong>
                    </div>
                  </div>
                  <Link to="/vendor/bookings" className="btn btn-secondary btn-sm">
                    Review
                  </Link>
                </div>
              ))}
            </div>
          )}
        </section>

        <section className="card">
          <div className="section-header">
            <h2 className="section-title">
              <ShieldCheckIcon size={17} /> Trust &amp; Rating Summary
            </h2>
            <Link to="/vendor/trust-score" className="btn btn-secondary btn-sm">
              Full Breakdown
            </Link>
          </div>
          {trust ? (
            <div style={{ display: "grid", gap: "0.65rem" }}>
              <ScoreBar label="Verification Proof" value={trust.verification_proof_score} color="var(--accent)" />
              <ScoreBar label="Service Quality" value={trust.service_quality_score} color="var(--primary)" />
              <ScoreBar label="Reliability" value={trust.reliability_score} color="#0284c7" />
              <ScoreBar label="Reputation" value={trust.reputation_score} color="#d97706" />
            </div>
          ) : (
            <p className="muted-text">Trust score breakdown will load once calculated.</p>
          )}
        </section>
      </div>

      {/* Recent Reviews */}
      <section className="card">
        <div className="section-header">
          <h2 className="section-title">Recent Customer Reviews</h2>
          <span className="muted-text">
            {reviewsSummary && reviewsSummary.total_published_reviews > 0
              ? `Average ${Number(reviewsSummary.average_rating).toFixed(2)} / 5.00 (${reviewsSummary.total_published_reviews} reviews)`
              : "No published reviews yet"}
          </span>
        </div>
        {!reviewsSummary || reviewsSummary.reviews.length === 0 ? (
          <p className="muted-text" style={{ marginBottom: 0 }}>
            Customer ratings and feedback will appear here after completed bookings are reviewed.
          </p>
        ) : (
          <div className="grid-2">
            {reviewsSummary.reviews.slice(0, 4).map((r) => (
              <div
                key={r.id}
                style={{
                  border: "1px solid var(--border-color)",
                  borderRadius: "var(--radius-sm)",
                  padding: "0.9rem",
                }}
              >
                <div className="inline-actions" style={{ justifyContent: "space-between" }}>
                  <strong>{r.customer_name}</strong>
                  <span className="chip">
                    <StarIcon size={12} /> {r.rating}/5
                  </span>
                </div>
                {r.title && <div style={{ fontWeight: 600, marginTop: "0.25rem" }}>{r.title}</div>}
                <p className="muted-text" style={{ margin: "0.25rem 0 0" }}>
                  {r.comment}
                </p>
              </div>
            ))}
          </div>
        )}
      </section>
    </div>
  );
}
