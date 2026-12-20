import { useEffect, useState } from "react";
import { extractApiError } from "../../api/client";
import { useAuth } from "../../context/AuthContext";
import { useToast } from "../../context/ToastContext";
import { customerService } from "../../services/customerService";

export default function CustomerProfilePage() {
  const { user, refreshProfile } = useAuth();
  const { showSuccess, showError } = useToast();

  const [form, setForm] = useState({
    full_name: "",
    phone: "",
    city: "",
    state: "",
    country: "",
    address: "",
    preferred_budget_min: "",
    preferred_budget_max: "",
    preferences_notes: "",
  });
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState("");

  useEffect(() => {
    if (!user) return;
    const p = user.customer_profile;
    setForm({
      full_name: user.full_name || "",
      phone: user.phone || "",
      city: p?.city || "",
      state: p?.state || "",
      country: p?.country || "",
      address: p?.address || "",
      preferred_budget_min: p?.preferred_budget_min ?? "",
      preferred_budget_max: p?.preferred_budget_max ?? "",
      preferences_notes: p?.preferences_notes || "",
    });
  }, [user]);

  const handleChange = (e) => {
    const { name, value } = e.target;
    setForm((prev) => ({ ...prev, [name]: value }));
  };

  const handleSubmit = async (e) => {
    e.preventDefault();
    setError("");

    if (
      form.preferred_budget_min !== "" &&
      form.preferred_budget_max !== "" &&
      Number(form.preferred_budget_min) > Number(form.preferred_budget_max)
    ) {
      const msg = "Minimum budget cannot exceed maximum budget.";
      setError(msg);
      showError(msg);
      return;
    }

    setSaving(true);
    try {
      await customerService.updateProfile({
        full_name: form.full_name.trim(),
        phone: form.phone.trim(),
        city: form.city.trim(),
        state: form.state.trim(),
        country: form.country.trim(),
        address: form.address.trim(),
        preferred_budget_min:
          form.preferred_budget_min !== "" ? Number(form.preferred_budget_min) : null,
        preferred_budget_max:
          form.preferred_budget_max !== "" ? Number(form.preferred_budget_max) : null,
        preferences_notes: form.preferences_notes.trim(),
      });
      await refreshProfile();
      showSuccess("Customer profile updated successfully.");
    } catch (err) {
      const msg = extractApiError(err, "Failed to update customer profile.");
      setError(msg);
      showError(msg);
    } finally {
      setSaving(false);
    }
  };

  return (
    <div>
      <div className="page-header">
        <div>
          <h1 className="page-title">Customer Profile</h1>
          <p className="page-subtitle">Manage your personal details and planning preferences.</p>
        </div>
      </div>

      <section className="card">
        {error && <div className="alert alert-error">{error}</div>}

        <form onSubmit={handleSubmit}>
          <div className="form-grid">
            <div className="form-group">
              <label className="form-label" htmlFor="cust-full-name">
                Full Name *
              </label>
              <input
                id="cust-full-name"
                name="full_name"
                className="form-input"
                value={form.full_name}
                onChange={handleChange}
                required
                minLength={2}
              />
            </div>

            <div className="form-group">
              <label className="form-label" htmlFor="cust-phone">
                Phone Number
              </label>
              <input
                id="cust-phone"
                name="phone"
                className="form-input"
                value={form.phone}
                onChange={handleChange}
              />
            </div>

            <div className="form-group">
              <label className="form-label" htmlFor="cust-city">
                City
              </label>
              <input
                id="cust-city"
                name="city"
                className="form-input"
                value={form.city}
                onChange={handleChange}
              />
            </div>

            <div className="form-group">
              <label className="form-label" htmlFor="cust-state">
                State
              </label>
              <input
                id="cust-state"
                name="state"
                className="form-input"
                value={form.state}
                onChange={handleChange}
              />
            </div>

            <div className="form-group">
              <label className="form-label" htmlFor="cust-country">
                Country
              </label>
              <input
                id="cust-country"
                name="country"
                className="form-input"
                value={form.country}
                onChange={handleChange}
              />
            </div>

            <div className="form-group">
              <label className="form-label" htmlFor="cust-address">
                Address
              </label>
              <input
                id="cust-address"
                name="address"
                className="form-input"
                value={form.address}
                onChange={handleChange}
              />
            </div>

            <div className="form-group">
              <label className="form-label" htmlFor="cust-bmin">
                Preferred Min Budget (INR)
              </label>
              <input
                id="cust-bmin"
                name="preferred_budget_min"
                type="number"
                min={0}
                className="form-input"
                value={form.preferred_budget_min}
                onChange={handleChange}
              />
            </div>

            <div className="form-group">
              <label className="form-label" htmlFor="cust-bmax">
                Preferred Max Budget (INR)
              </label>
              <input
                id="cust-bmax"
                name="preferred_budget_max"
                type="number"
                min={0}
                className="form-input"
                value={form.preferred_budget_max}
                onChange={handleChange}
              />
            </div>

            <div className="form-group full-width">
              <label className="form-label" htmlFor="cust-notes">
                Event Preferences Notes
              </label>
              <textarea
                id="cust-notes"
                name="preferences_notes"
                rows={3}
                className="form-textarea"
                placeholder="Dietary preferences, style themes, preferred cities..."
                value={form.preferences_notes}
                onChange={handleChange}
              />
            </div>
          </div>

          <button type="submit" className="btn btn-primary" disabled={saving}>
            {saving ? "Saving..." : "Save Profile"}
          </button>
        </form>
      </section>
    </div>
  );
}
