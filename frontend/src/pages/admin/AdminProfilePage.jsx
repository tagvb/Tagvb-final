import { useEffect, useState } from "react";
import { extractApiError } from "../../api/client";
import { useAuth } from "../../context/AuthContext";
import { useToast } from "../../context/ToastContext";
import { adminService } from "../../services/adminService";

export default function AdminProfilePage() {
  const { user, refreshProfile } = useAuth();
  const { showSuccess, showError } = useToast();

  const [fullName, setFullName] = useState("");
  const [phone, setPhone] = useState("");
  const [saving, setSaving] = useState(false);

  useEffect(() => {
    if (!user) return;
    setFullName(user.full_name || "");
    setPhone(user.phone || "");
  }, [user]);

  const handleSubmit = async (e) => {
    e.preventDefault();
    setSaving(true);
    try {
      await adminService.updateProfile({
        full_name: fullName.trim(),
        phone: phone.trim(),
      });
      await refreshProfile();
      showSuccess("Admin profile updated.");
    } catch (err) {
      showError(extractApiError(err, "Failed to update admin profile."));
    } finally {
      setSaving(false);
    }
  };

  return (
    <div>
      <div className="page-header">
        <div>
          <h1 className="page-title">Admin Account Profile</h1>
          <p className="page-subtitle">Update your administrator display name and phone.</p>
        </div>
      </div>

      <section className="card" style={{ maxWidth: "620px" }}>
        <p className="muted-text" style={{ marginTop: 0 }}>
          Administrator Email: <strong>{user?.email}</strong>
        </p>

        <form onSubmit={handleSubmit}>
          <div className="form-group">
            <label className="form-label" htmlFor="adm-name">
              Full Name *
            </label>
            <input
              id="adm-name"
              className="form-input"
              value={fullName}
              onChange={(e) => setFullName(e.target.value)}
              required
              minLength={2}
            />
          </div>

          <div className="form-group">
            <label className="form-label" htmlFor="adm-phone">
              Phone Number
            </label>
            <input
              id="adm-phone"
              className="form-input"
              value={phone}
              onChange={(e) => setPhone(e.target.value)}
            />
          </div>

          <button type="submit" className="btn btn-primary" disabled={saving}>
            {saving ? "Saving..." : "Save Profile"}
          </button>
        </form>
      </section>
    </div>
  );
}
