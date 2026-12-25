import { useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { extractApiError } from "../api/client";
import { BrandLogoIcon, CheckCircleIcon, EyeIcon, EyeOffIcon } from "../components/common/Icons";
import { useAuth } from "../context/AuthContext";
import { INDIAN_CITIES, INDIAN_CITY_TO_STATE } from "../data/indianCities";

const INITIAL_FORM = {
  full_name: "",
  email: "",
  phone: "",
  password: "",
  confirm_password: "",
  city: "",
  state: "",
  country: "India",
  business_name: "",
  primary_category: "Catering",
  business_description: "",
  years_experience: "",
};

const VENDOR_CATEGORIES = [
  "Catering",
  "Photography",
  "Decoration",
  "Venue",
  "Music & DJ",
  "Lighting & Sound",
  "Security",
  "Transportation",
  "Makeup & Styling",
  "Florist",
];

export default function RegisterPage() {
  const { registerCustomer, registerVendor, getRoleDashboardPath } = useAuth();
  const navigate = useNavigate();

  const [role, setRole] = useState("customer");
  const [form, setForm] = useState(INITIAL_FORM);
  const [showPassword, setShowPassword] = useState(false);
  const [showConfirmPassword, setShowConfirmPassword] = useState(false);
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState("");

  const handleChange = (e) => {
    const { name, value } = e.target;
    if (name === "city") {
      const matchedState = INDIAN_CITY_TO_STATE[value.trim().toLowerCase()];
      setForm((prev) => ({
        ...prev,
        city: value,
        ...(matchedState ? { state: matchedState } : {}),
      }));
      return;
    }
    setForm((prev) => ({ ...prev, [name]: value }));
  };

  const handleSubmit = async (e) => {
    e.preventDefault();
    setError("");

    if (form.password !== form.confirm_password) {
      setError("Passwords do not match.");
      return;
    }

    setSubmitting(true);
    try {
      let user;
      if (role === "customer") {
        user = await registerCustomer({
          full_name: form.full_name.trim(),
          email: form.email.trim(),
          phone: form.phone.trim(),
          password: form.password,
          city: form.city.trim() || null,
          state: form.state.trim() || null,
          country: form.country.trim() || null,
        });
      } else {
        user = await registerVendor({
          full_name: form.full_name.trim(),
          email: form.email.trim(),
          phone: form.phone.trim(),
          password: form.password,
          business_name: form.business_name.trim(),
          primary_category: form.primary_category,
          business_description: form.business_description.trim() || null,
          city: form.city.trim() || null,
          state: form.state.trim() || null,
          country: form.country.trim() || null,
          years_experience:
            form.years_experience !== "" ? Number(form.years_experience) : null,
        });
      }

      navigate(getRoleDashboardPath(user.role), { replace: true });
    } catch (err) {
      setError(extractApiError(err, "Registration failed. Please verify your details."));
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
          <h2>
            {role === "customer"
              ? "Plan events with intelligent vendor bundles"
              : "Grow your event business with verified trust"}
          </h2>
          <p>
            {role === "customer"
              ? "Discover verified vendors, optimize complete multi-vendor packages within budget, and track every booking."
              : "Create your business profile, publish services and availability, and get matched into high-compatibility event bundles."}
          </p>
          <ul className="auth-feature-list">
            <li>
              <CheckCircleIcon size={16} />{" "}
              {role === "customer"
                ? "Smart multi-vendor bundle recommendations"
                : "Dedicated portfolio, packages & availability calendar"}
            </li>
            <li>
              <CheckCircleIcon size={16} />{" "}
              {role === "customer"
                ? "Transparent pricing & zero double-booking conflicts"
                : "Admin verification badge & 6-factor trust breakdown"}
            </li>
            <li>
              <CheckCircleIcon size={16} /> Real-time in-app notifications &amp; status tracking
            </li>
          </ul>
        </div>
        <div style={{ fontSize: "0.78rem", color: "#94a3b8" }}>
          Admin accounts are provisioned securely by platform operators.
        </div>
      </aside>

      <div className="auth-main">
        <h1 className="page-title" style={{ marginBottom: "0.25rem" }}>
          Create Account
        </h1>
        <p className="page-subtitle" style={{ marginBottom: "1.15rem" }}>
          Choose your role to get started.
        </p>

        <div className="role-tabs" role="tablist" aria-label="Account role">
          <button
            type="button"
            role="tab"
            aria-selected={role === "customer"}
            className={`role-tab ${role === "customer" ? "active" : ""}`}
            onClick={() => {
              setRole("customer");
              setError("");
            }}
          >
            Event Customer
          </button>
          <button
            type="button"
            role="tab"
            aria-selected={role === "vendor"}
            className={`role-tab ${role === "vendor" ? "active" : ""}`}
            onClick={() => {
              setRole("vendor");
              setError("");
            }}
          >
            Service Vendor
          </button>
        </div>

        {error && <div className="alert alert-error">{error}</div>}

        <form onSubmit={handleSubmit}>
          <div className="form-grid">
            <div className="form-group">
              <label className="form-label" htmlFor="reg-full-name">
                Full Name *
              </label>
              <input
                id="reg-full-name"
                name="full_name"
                className="form-input"
                value={form.full_name}
                onChange={handleChange}
                required
                minLength={2}
              />
            </div>

            <div className="form-group">
              <label className="form-label" htmlFor="reg-phone">
                Phone Number *
              </label>
              <input
                id="reg-phone"
                name="phone"
                className="form-input"
                placeholder="+919876543210"
                value={form.phone}
                onChange={handleChange}
                required
                minLength={7}
              />
            </div>

            <div className="form-group full-width">
              <label className="form-label" htmlFor="reg-email">
                Email Address *
              </label>
              <input
                id="reg-email"
                name="email"
                type="email"
                className="form-input"
                placeholder="you@example.com"
                value={form.email}
                onChange={handleChange}
                required
              />
            </div>

            {role === "vendor" && (
              <>
                <div className="form-group">
                  <label className="form-label" htmlFor="reg-business-name">
                    Business Name *
                  </label>
                  <input
                    id="reg-business-name"
                    name="business_name"
                    className="form-input"
                    value={form.business_name}
                    onChange={handleChange}
                    required
                    minLength={2}
                  />
                </div>

                <div className="form-group">
                  <label className="form-label" htmlFor="reg-category">
                    Service Category *
                  </label>
                  <select
                    id="reg-category"
                    name="primary_category"
                    className="form-select"
                    value={form.primary_category}
                    onChange={handleChange}
                  >
                    {VENDOR_CATEGORIES.map((category) => (
                      <option key={category} value={category}>
                        {category}
                      </option>
                    ))}
                  </select>
                </div>

                <div className="form-group">
                  <label className="form-label" htmlFor="reg-experience">
                    Years of Experience
                  </label>
                  <input
                    id="reg-experience"
                    name="years_experience"
                    type="number"
                    min={0}
                    max={100}
                    className="form-input"
                    value={form.years_experience}
                    onChange={handleChange}
                  />
                </div>

                <div className="form-group">
                  <label className="form-label" htmlFor="reg-city-vendor">
                    City
                  </label>
                  <input
                    id="reg-city-vendor"
                    name="city"
                    list="reg-city-options"
                    className="form-input"
                    placeholder="Type to choose city..."
                    value={form.city}
                    onChange={handleChange}
                    autoComplete="address-level2"
                  />
                </div>

                <div className="form-group full-width">
                  <label className="form-label" htmlFor="reg-desc">
                    Business Description
                  </label>
                  <textarea
                    id="reg-desc"
                    name="business_description"
                    rows={2}
                    className="form-textarea"
                    placeholder="Briefly describe your services and event experience"
                    value={form.business_description}
                    onChange={handleChange}
                  />
                </div>
              </>
            )}

            {role === "customer" && (
              <>
                <div className="form-group">
                  <label className="form-label" htmlFor="reg-city">
                    City
                  </label>
                  <input
                    id="reg-city"
                    name="city"
                    list="reg-city-options"
                    className="form-input"
                    placeholder="Type to choose city..."
                    value={form.city}
                    onChange={handleChange}
                    autoComplete="address-level2"
                  />
                </div>

                <div className="form-group">
                  <label className="form-label" htmlFor="reg-state">
                    State
                  </label>
                  <input
                    id="reg-state"
                    name="state"
                    className="form-input"
                    placeholder="Auto-filled from city"
                    value={form.state}
                    onChange={handleChange}
                  />
                </div>
              </>
            )}

            <datalist id="reg-city-options">
              {INDIAN_CITIES.map((item) => (
                <option key={`${item.city}-${item.state}`} value={item.city}>
                  {item.city}, {item.state}
                </option>
              ))}
            </datalist>

            <div className="form-group">
              <label className="form-label" htmlFor="reg-password">
                Password *
              </label>
              <div style={{ position: "relative" }}>
                <input
                  id="reg-password"
                  name="password"
                  type={showPassword ? "text" : "password"}
                  className="form-input"
                  style={{ paddingRight: "2.75rem" }}
                  placeholder="Min 8 chars, letters + numbers"
                  value={form.password}
                  onChange={handleChange}
                  required
                  minLength={8}
                  autoComplete="new-password"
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

            <div className="form-group">
              <label className="form-label" htmlFor="reg-confirm-password">
                Confirm Password *
              </label>
              <div style={{ position: "relative" }}>
                <input
                  id="reg-confirm-password"
                  name="confirm_password"
                  type={showConfirmPassword ? "text" : "password"}
                  className="form-input"
                  style={{ paddingRight: "2.75rem" }}
                  value={form.confirm_password}
                  onChange={handleChange}
                  required
                  minLength={8}
                  autoComplete="new-password"
                />
                <button
                  type="button"
                  aria-label={showConfirmPassword ? "Hide confirm password" : "Show confirm password"}
                  title={showConfirmPassword ? "Hide confirm password" : "Show confirm password"}
                  onClick={() => setShowConfirmPassword((prev) => !prev)}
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
                  {showConfirmPassword ? <EyeOffIcon size={18} /> : <EyeIcon size={18} />}
                </button>
              </div>
            </div>
          </div>

          <button type="submit" className="btn btn-primary btn-block" disabled={submitting}>
            {submitting
              ? "Creating account..."
              : `Create ${role === "customer" ? "Customer" : "Vendor"} Account`}
          </button>
        </form>

        <p className="muted-text" style={{ marginTop: "1.25rem", textAlign: "center" }}>
          Already have an account? <Link to="/login">Sign in</Link>
        </p>
      </div>
    </div>
  );
}
