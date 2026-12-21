import { useState } from "react";
import { Link, useLocation, useNavigate } from "react-router-dom";
import { extractApiError } from "../api/client";
import { BrandLogoIcon, CheckCircleIcon, EyeIcon, EyeOffIcon } from "../components/common/Icons";
import { useAuth } from "../context/AuthContext";

export default function LoginPage() {
  const { login, getRoleDashboardPath } = useAuth();
  const navigate = useNavigate();
  const location = useLocation();

  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [showPassword, setShowPassword] = useState(false);
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState("");

  const handleSubmit = async (e) => {
    e.preventDefault();
    setError("");
    setSubmitting(true);

    try {
      const authenticatedUser = await login({ email: email.trim(), password });
      const targetPath =
        location.state?.from?.pathname || getRoleDashboardPath(authenticatedUser.role);
      navigate(targetPath, { replace: true });
    } catch (err) {
      setError(extractApiError(err, "Unable to sign in. Please check your credentials."));
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="auth-split">
      <aside className="auth-aside">
        <div>
          <div style={{ display: "inline-flex", alignItems: "center", gap: "0.55rem", marginBottom: "1.5rem" }}>
            <span className="brand-mark">
              <BrandLogoIcon size={20} />
            </span>
            <strong style={{ fontSize: "1.1rem", color: "#fff" }}>TAG-VB</strong>
          </div>
          <h2>Welcome back to your event workspace</h2>
          <p>
            Sign in to manage events, generate trust-aware vendor bundles, respond to booking
            requests, or oversee platform verification.
          </p>
          <ul className="auth-feature-list">
            <li>
              <CheckCircleIcon size={16} /> Role-based dashboards for Customer, Vendor &amp; Admin
            </li>
            <li>
              <CheckCircleIcon size={16} /> Real-time availability &amp; conflict prevention
            </li>
            <li>
              <CheckCircleIcon size={16} /> Transparent 6-factor trust &amp; compatibility scoring
            </li>
          </ul>
        </div>
        <div style={{ fontSize: "0.78rem", color: "#94a3b8" }}>
          Protected by JWT authentication &amp; strict server-side RBAC.
        </div>
      </aside>

      <div className="auth-main">
        <h1 className="page-title" style={{ marginBottom: "0.25rem" }}>
          Sign In
        </h1>
        <p className="page-subtitle" style={{ marginBottom: "1.5rem" }}>
          Enter your credentials to continue.
        </p>

        {error && <div className="alert alert-error">{error}</div>}

        <form onSubmit={handleSubmit}>
          <div className="form-group">
            <label className="form-label" htmlFor="login-email">
              Email Address
            </label>
            <input
              id="login-email"
              type="email"
              className="form-input"
              placeholder="you@example.com"
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              required
              autoComplete="email"
            />
          </div>

          <div className="form-group">
            <label className="form-label" htmlFor="login-password">
              Password
            </label>
            <div style={{ position: "relative" }}>
              <input
                id="login-password"
                type={showPassword ? "text" : "password"}
                className="form-input"
                style={{ paddingRight: "2.75rem" }}
                placeholder="Enter your password"
                value={password}
                onChange={(e) => setPassword(e.target.value)}
                required
                autoComplete="current-password"
              />
              <button
                type="button"
                aria-label={showPassword ? "Hide password" : "Show password"}
                title={showPassword ? "Hide password" : "Show password"}
                onClick={() => setShowPassword((prev) => !prev)}
                style={{
                  position: "absolute",
                  right: "0.55rem",
                  top: "50%",
                  transform: "translateY(-50%)",
                  background: "transparent",
                  border: "none",
                  cursor: "pointer",
                  padding: "0.25rem",
                  display: "inline-flex",
                  alignItems: "center",
                  color: "var(--text-muted)",
                }}
              >
                {showPassword ? <EyeOffIcon size={18} /> : <EyeIcon size={18} />}
              </button>
            </div>
          </div>

          <button type="submit" className="btn btn-primary btn-block" disabled={submitting}>
            {submitting ? "Signing in..." : "Sign In"}
          </button>
        </form>

        <p className="muted-text" style={{ marginTop: "1.35rem", textAlign: "center" }}>
          New to TAG-VB? <Link to="/register">Create a Customer or Vendor account</Link>
        </p>
      </div>
    </div>
  );
}
