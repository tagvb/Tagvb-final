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
    <div style={{ display: "grid", gap: "2rem" }}>
      <section className="landing-hero">
        <div>
          <span className="landing-eyebrow">
            <SparklesIcon size={14} /> Trust-Aware Genetic Vendor Bundling
          </span>
          <h1>Plan Multi-Vendor Events Without Scheduling Conflicts or Guesswork</h1>
          <p>
            TAG-VB replaces fragmented vendor searches with a unified event planning workspace.
            Define your budget, guest count, and service categories—our trust engine, pairwise
            compatibility matrix, and Genetic Algorithm assemble verified vendor bundles ready to
            book.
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
                  Sign In to Workspace
                </Link>
              </>
            )}
          </div>
        </div>

        <div className="landing-metrics-panel">
          <div className="stat-card" style={{ display: "flex", gap: "0.85rem", alignItems: "flex-start" }}>
            <div className="empty-state-icon" style={{ marginBottom: 0, flexShrink: 0 }}>
              <ShieldCheckIcon size={20} />
            </div>
            <div>
              <strong style={{ display: "block" }}>6-Factor Trust Scoring</strong>
              <span className="muted-text">
                Evaluates verification proof, quality, reliability, and review reputation with a
                strict 0.60 eligibility gate.
              </span>
            </div>
          </div>

          <div className="stat-card" style={{ display: "flex", gap: "0.85rem", alignItems: "flex-start" }}>
            <div className="empty-state-icon" style={{ marginBottom: 0, flexShrink: 0 }}>
              <SparklesIcon size={20} />
            </div>
            <div>
              <strong style={{ display: "block" }}>Genetic Bundle Optimizer</strong>
              <span className="muted-text">
                Jointly optimizes trust, service quality, pairwise compatibility, budget, and
                operational risk across categories.
              </span>
            </div>
          </div>

          <div className="stat-card" style={{ display: "flex", gap: "0.85rem", alignItems: "flex-start" }}>
            <div className="empty-state-icon" style={{ marginBottom: 0, flexShrink: 0 }}>
              <CalendarIcon size={20} />
            </div>
            <div>
              <strong style={{ display: "block" }}>Conflict-Free Bookings</strong>
              <span className="muted-text">
                Validates real-time vendor availability, supports partial bundle acceptance, and
                tracks every reservation.
              </span>
            </div>
          </div>
        </div>
      </section>

      <section className="grid-3">
        <article className="card card-interactive">
          <span className="badge badge-role">For Customers</span>
          <h3 style={{ marginTop: "0.65rem", marginBottom: "0.4rem" }}>
            Plan, Optimize &amp; Book
          </h3>
          <p className="muted-text" style={{ margin: 0 }}>
            Explore admin-verified vendors, create events with budget &amp; guest constraints,
            compare GA-generated bundles side by side, and review completed services.
          </p>
        </article>

        <article className="card card-interactive">
          <span className="badge badge-role">For Vendors</span>
          <h3 style={{ marginTop: "0.65rem", marginBottom: "0.4rem" }}>
            Showcase, Verify &amp; Deliver
          </h3>
          <p className="muted-text" style={{ margin: 0 }}>
            Publish services, packages, portfolio galleries, and availability calendars. Submit
            verification documents, monitor your trust score, and manage incoming bookings.
          </p>
        </article>

        <article className="card card-interactive">
          <span className="badge badge-role">For Administrators</span>
          <h3 style={{ marginTop: "0.65rem", marginBottom: "0.4rem" }}>
            Govern Trust &amp; Quality
          </h3>
          <p className="muted-text" style={{ margin: 0 }}>
            Review vendor verification applications, moderate customer reviews with audit trails,
            monitor trust scores, and oversee platform bookings.
          </p>
        </article>
      </section>
    </div>
  );
}
