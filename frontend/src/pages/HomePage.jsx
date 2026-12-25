import { Link } from "react-router-dom";
import {
  CalendarIcon,
  ShieldCheckIcon,
  SparklesIcon,
} from "../components/common/Icons";
import { useAuth } from "../context/AuthContext";

export default function HomePage() {
  const { isAuthenticated, user, getRoleDashboardPath } = useAuth();

  return (
    <div style={{ display: "grid", gap: "1.5rem" }}>
      <section className="landing-hero">
        <div>
          <span className="landing-eyebrow">
            <SparklesIcon size={14} /> TAG-VB Event Platform
          </span>
          <h1>Plan Multi-Vendor Events with Confidence</h1>
          <p>
            Set your budget, guest count, and categories—get verified vendor bundles ready to book.
          </p>
          <div className="inline-actions">
            {isAuthenticated && user ? (
              <Link to={getRoleDashboardPath(user.role)} className="btn btn-primary">
                Open {user.role.charAt(0).toUpperCase() + user.role.slice(1)} Workspace
              </Link>
            ) : (
              <>
                <Link to="/register" className="btn btn-primary">
                  Create Free Account
                </Link>
                <Link to="/login" className="btn btn-secondary">
                  Sign In
                </Link>
              </>
            )}
          </div>
        </div>

        <div className="landing-metrics-panel">
          <div className="stat-card" style={{ display: "flex", gap: "0.85rem", alignItems: "center" }}>
            <div className="empty-state-icon" style={{ marginBottom: 0, flexShrink: 0 }}>
              <ShieldCheckIcon size={20} />
            </div>
            <div>
              <strong style={{ display: "block" }}>Verified Trust</strong>
              <span className="muted-text">6-factor scoring with a 0.60 minimum gate.</span>
            </div>
          </div>

          <div className="stat-card" style={{ display: "flex", gap: "0.85rem", alignItems: "center" }}>
            <div className="empty-state-icon" style={{ marginBottom: 0, flexShrink: 0 }}>
              <SparklesIcon size={20} />
            </div>
            <div>
              <strong style={{ display: "block" }}>Smart Bundles</strong>
              <span className="muted-text">Balanced for trust, compatibility, and budget.</span>
            </div>
          </div>

          <div className="stat-card" style={{ display: "flex", gap: "0.85rem", alignItems: "center" }}>
            <div className="empty-state-icon" style={{ marginBottom: 0, flexShrink: 0 }}>
              <CalendarIcon size={20} />
            </div>
            <div>
              <strong style={{ display: "block" }}>Conflict-Free Booking</strong>
              <span className="muted-text">Real-time availability across every vendor.</span>
            </div>
          </div>
        </div>
      </section>

      <section className="grid-3">
        <article className="card card-interactive">
          <span className="badge badge-role">Customers</span>
          <h3 style={{ marginTop: "0.55rem", marginBottom: "0.25rem" }}>Plan &amp; Book</h3>
          <p className="muted-text" style={{ margin: 0 }}>
            Explore verified vendors and book optimized event bundles.
          </p>
        </article>

        <article className="card card-interactive">
          <span className="badge badge-role">Vendors</span>
          <h3 style={{ marginTop: "0.55rem", marginBottom: "0.25rem" }}>Showcase &amp; Deliver</h3>
          <p className="muted-text" style={{ margin: 0 }}>
            List services, manage availability, and accept bookings.
          </p>
        </article>

        <article className="card card-interactive">
          <span className="badge badge-role">Admins</span>
          <h3 style={{ marginTop: "0.55rem", marginBottom: "0.25rem" }}>Verify &amp; Govern</h3>
          <p className="muted-text" style={{ margin: 0 }}>
            Approve vendors, moderate reviews, and monitor trust.
          </p>
        </article>
      </section>
    </div>
  );
}
