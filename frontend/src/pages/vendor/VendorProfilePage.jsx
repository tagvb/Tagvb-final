import { useCallback, useEffect, useState } from "react";
import { extractApiError } from "../../api/client";
import ConfirmDialog from "../../components/common/ConfirmDialog";
import { EmptyState, ErrorState, LoadingState } from "../../components/common/StateBlocks";
import { useAuth } from "../../context/AuthContext";
import { useToast } from "../../context/ToastContext";
import { vendorService } from "../../services/vendorService";
import { getVendorImageSrc, handleMediaError, validateFileMaxSize } from "../../utils/media";

export default function VendorProfilePage() {
  const { refreshProfile } = useAuth();
  const { showSuccess, showError } = useToast();

  const [categories, setCategories] = useState([]);
  const [images, setImages] = useState([]);
  const [hasProfile, setHasProfile] = useState(true);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [saving, setSaving] = useState(false);

  const [form, setForm] = useState({
    full_name: "",
    phone: "",
    business_name: "",
    category_id: "",
    primary_category: "",
    business_description: "",
    business_email: "",
    business_phone: "",
    address: "",
    city: "",
    state: "",
    country: "India",
    service_radius_km: "",
    years_experience: "",
    is_accepting_bookings: true,
  });

  // Portfolio upload state
  const [selectedFile, setSelectedFile] = useState(null);
  const [imgTitle, setImgTitle] = useState("");
  const [imgCaption, setImgCaption] = useState("");
  const [imgIsCover, setImgIsCover] = useState(false);
  const [uploading, setUploading] = useState(false);

  // Confirm delete modal
  const [deleteTarget, setDeleteTarget] = useState(null);
  const [deleting, setDeleting] = useState(false);

  const loadData = useCallback(async () => {
    setLoading(true);
    setError("");
    try {
      const cats = await vendorService.getCategories();
      setCategories(cats);

      try {
        const [profileUser, portfolio] = await Promise.all([
          vendorService.getProfile(),
          vendorService.listPortfolio(),
        ]);
        const vp = profileUser.vendor_profile;
        setHasProfile(true);
        setForm({
          full_name: profileUser.full_name || "",
          phone: profileUser.phone || "",
          business_name: vp.business_name || "",
          category_id: vp.category_id || "",
          primary_category: vp.primary_category || "",
          business_description: vp.business_description || "",
          business_email: vp.business_email || "",
          business_phone: vp.business_phone || "",
          address: vp.address || "",
          city: vp.city || "",
          state: vp.state || "",
          country: vp.country || "India",
          service_radius_km: vp.service_radius_km ?? "",
          years_experience: vp.years_experience ?? "",
          is_accepting_bookings: vp.is_accepting_bookings ?? true,
        });
        setImages(portfolio);
      } catch (err) {
        if (err?.response?.status === 404) {
          setHasProfile(false);
        } else {
          throw err;
        }
      }
    } catch (err) {
      setError(extractApiError(err, "Failed to load business profile."));
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    loadData();
  }, [loadData]);

  const handleChange = (e) => {
    const { name, value, type, checked } = e.target;
    setForm((prev) => ({
      ...prev,
      [name]: type === "checkbox" ? checked : value,
    }));
  };

  const handleSaveProfile = async (e) => {
    e.preventDefault();
    setSaving(true);
    try {
      const payload = {
        full_name: form.full_name.trim(),
        phone: form.phone.trim(),
        business_name: form.business_name.trim(),
        category_id: form.category_id || null,
        primary_category: form.primary_category.trim() || null,
        business_description: form.business_description.trim(),
        business_email: form.business_email.trim() || null,
        business_phone: form.business_phone.trim(),
        address: form.address.trim(),
        city: form.city.trim(),
        state: form.state.trim(),
        country: form.country.trim(),
        service_radius_km:
          form.service_radius_km !== "" ? Number(form.service_radius_km) : null,
        years_experience:
          form.years_experience !== "" ? Number(form.years_experience) : null,
        is_accepting_bookings: form.is_accepting_bookings,
      };

      if (hasProfile) {
        await vendorService.updateProfile(payload);
        showSuccess("Business profile updated.");
      } else {
        await vendorService.createProfile(payload);
        setHasProfile(true);
        showSuccess("Business profile created.");
      }
      await refreshProfile();
      await loadData();
    } catch (err) {
      showError(extractApiError(err, "Could not save business profile."));
    } finally {
      setSaving(false);
    }
  };

  const handleUploadImage = async (e) => {
    e.preventDefault();
    if (!selectedFile) {
      showError("Please choose an image file (JPEG, PNG, or WebP).");
      return;
    }
    const sizeError = validateFileMaxSize(selectedFile);
    if (sizeError) {
      showError(sizeError);
      return;
    }
    setUploading(true);
    try {
      const fd = new FormData();
      fd.append("file", selectedFile);
      if (imgTitle.trim()) fd.append("title", imgTitle.trim());
      if (imgCaption.trim()) fd.append("caption", imgCaption.trim());
      fd.append("is_cover", String(imgIsCover));

      await vendorService.uploadPortfolioImage(fd);
      setSelectedFile(null);
      setImgTitle("");
      setImgCaption("");
      setImgIsCover(false);
      e.target.reset();
      showSuccess("Portfolio image uploaded.");
      const refreshed = await vendorService.listPortfolio();
      setImages(refreshed);
    } catch (err) {
      showError(extractApiError(err, "Failed to upload portfolio image."));
    } finally {
      setUploading(false);
    }
  };

  const handleSetCover = async (imageId) => {
    try {
      await vendorService.setCoverImage(imageId);
      showSuccess("Cover image updated.");
      setImages(await vendorService.listPortfolio());
    } catch (err) {
      showError(extractApiError(err, "Failed to update cover image."));
    }
  };

  const confirmDeleteImage = async () => {
    if (!deleteTarget) return;
    setDeleting(true);
    try {
      await vendorService.deletePortfolioImage(deleteTarget.id);
      showSuccess("Portfolio image removed.");
      setDeleteTarget(null);
      setImages(await vendorService.listPortfolio());
    } catch (err) {
      showError(extractApiError(err, "Failed to delete image."));
    } finally {
      setDeleting(false);
    }
  };

  if (loading) return <LoadingState message="Loading business profile..." />;
  if (error) return <ErrorState message={error} onRetry={loadData} />;

  return (
    <div style={{ display: "grid", gap: "1.5rem" }}>
      <div className="page-header" style={{ marginBottom: 0 }}>
        <div>
          <h1 className="page-title">Business Profile &amp; Portfolio</h1>
          <p className="page-subtitle">
            Manage your business details, service category, and portfolio images.
          </p>
        </div>
      </div>

      {/* Business Profile Form */}
      <section className="card">
        <h2 style={{ marginTop: 0 }}>
          {hasProfile ? "Update Business Profile" : "Create Business Profile"}
        </h2>
        <form onSubmit={handleSaveProfile}>
          <div className="form-grid">
            {hasProfile && (
              <>
                <div className="form-group">
                  <label className="form-label" htmlFor="vp-full-name">
                    Owner Full Name *
                  </label>
                  <input
                    id="vp-full-name"
                    name="full_name"
                    className="form-input"
                    value={form.full_name}
                    onChange={handleChange}
                    required
                  />
                </div>
                <div className="form-group">
                  <label className="form-label" htmlFor="vp-phone">
                    Owner Phone
                  </label>
                  <input
                    id="vp-phone"
                    name="phone"
                    className="form-input"
                    value={form.phone}
                    onChange={handleChange}
                  />
                </div>
              </>
            )}

            <div className="form-group">
              <label className="form-label" htmlFor="vp-biz-name">
                Business Name *
              </label>
              <input
                id="vp-biz-name"
                name="business_name"
                className="form-input"
                value={form.business_name}
                onChange={handleChange}
                required
                minLength={2}
              />
            </div>

            <div className="form-group">
              <label className="form-label" htmlFor="vp-category">
                Primary Service Category
              </label>
              <select
                id="vp-category"
                name="category_id"
                className="form-select"
                value={form.category_id}
                onChange={handleChange}
              >
                <option value="">Select Category</option>
                {categories.map((cat) => (
                  <option key={cat.id} value={cat.id}>
                    {cat.name}
                  </option>
                ))}
              </select>
            </div>

            <div className="form-group">
              <label className="form-label" htmlFor="vp-biz-email">
                Business Contact Email
              </label>
              <input
                id="vp-biz-email"
                name="business_email"
                type="email"
                className="form-input"
                value={form.business_email}
                onChange={handleChange}
              />
            </div>

            <div className="form-group">
              <label className="form-label" htmlFor="vp-biz-phone">
                Business Contact Phone
              </label>
              <input
                id="vp-biz-phone"
                name="business_phone"
                className="form-input"
                value={form.business_phone}
                onChange={handleChange}
              />
            </div>

            <div className="form-group">
              <label className="form-label" htmlFor="vp-city">
                City
              </label>
              <input
                id="vp-city"
                name="city"
                className="form-input"
                value={form.city}
                onChange={handleChange}
              />
            </div>

            <div className="form-group">
              <label className="form-label" htmlFor="vp-state">
                State
              </label>
              <input
                id="vp-state"
                name="state"
                className="form-input"
                value={form.state}
                onChange={handleChange}
              />
            </div>

            <div className="form-group">
              <label className="form-label" htmlFor="vp-country">
                Country
              </label>
              <input
                id="vp-country"
                name="country"
                className="form-input"
                value={form.country}
                onChange={handleChange}
              />
            </div>

            <div className="form-group">
              <label className="form-label" htmlFor="vp-address">
                Street Address
              </label>
              <input
                id="vp-address"
                name="address"
                className="form-input"
                value={form.address}
                onChange={handleChange}
              />
            </div>

            <div className="form-group">
              <label className="form-label" htmlFor="vp-exp">
                Years of Experience
              </label>
              <input
                id="vp-exp"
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
              <label className="form-label" htmlFor="vp-radius">
                Service Radius (km)
              </label>
              <input
                id="vp-radius"
                name="service_radius_km"
                type="number"
                min={0}
                max={5000}
                className="form-input"
                value={form.service_radius_km}
                onChange={handleChange}
              />
            </div>

            <div className="form-group full-width">
              <label className="form-label" htmlFor="vp-desc">
                Business Description
              </label>
              <textarea
                id="vp-desc"
                name="business_description"
                rows={3}
                className="form-textarea"
                value={form.business_description}
                onChange={handleChange}
              />
            </div>

            <div className="form-group full-width">
              <label className="inline-actions" style={{ cursor: "pointer" }}>
                <input
                  type="checkbox"
                  name="is_accepting_bookings"
                  checked={form.is_accepting_bookings}
                  onChange={handleChange}
                />
                <span>Currently accepting new event inquiries</span>
              </label>
            </div>
          </div>

          <button type="submit" className="btn btn-primary" disabled={saving}>
            {saving ? "Saving..." : hasProfile ? "Save Business Profile" : "Create Profile"}
          </button>
        </form>
      </section>

      {/* Portfolio Upload & Gallery */}
      {hasProfile && (
        <section className="card">
          <h2 style={{ marginTop: 0 }}>Portfolio Images ({images.length})</h2>
          <p className="muted-text" style={{ marginTop: 0 }}>
            Upload JPEG, PNG, or WebP photos (max 10 MB each) to showcase your past events.
          </p>

          <form onSubmit={handleUploadImage} style={{ marginBottom: "1.5rem" }}>
            <div className="form-grid">
              <div className="form-group">
                <label className="form-label" htmlFor="portfolio-file">
                  Image File *
                </label>
                <input
                  id="portfolio-file"
                  type="file"
                  accept="image/jpeg,image/png,image/webp"
                  className="form-input"
                  onChange={(e) => {
                    const picked = e.target.files?.[0] || null;
                    const sizeError = validateFileMaxSize(picked);
                    if (sizeError) {
                      showError(sizeError);
                      e.target.value = "";
                      setSelectedFile(null);
                      return;
                    }
                    setSelectedFile(picked);
                  }}
                  required
                />
              </div>
              <div className="form-group">
                <label className="form-label" htmlFor="portfolio-title">
                  Title (optional)
                </label>
                <input
                  id="portfolio-title"
                  className="form-input"
                  placeholder="e.g. Grand Mandap Setup"
                  value={imgTitle}
                  onChange={(e) => setImgTitle(e.target.value)}
                />
              </div>
              <div className="form-group full-width">
                <label className="form-label" htmlFor="portfolio-caption">
                  Caption (optional)
                </label>
                <input
                  id="portfolio-caption"
                  className="form-input"
                  value={imgCaption}
                  onChange={(e) => setImgCaption(e.target.value)}
                />
              </div>
              <div className="form-group full-width">
                <label className="inline-actions" style={{ cursor: "pointer" }}>
                  <input
                    type="checkbox"
                    checked={imgIsCover}
                    onChange={(e) => setImgIsCover(e.target.checked)}
                  />
                  <span>Set as primary cover photo</span>
                </label>
              </div>
            </div>
            <button type="submit" className="btn btn-primary" disabled={uploading}>
              {uploading ? "Uploading..." : "Upload Portfolio Image"}
            </button>
          </form>

          {images.length === 0 ? (
            <EmptyState
              title="No Portfolio Images Yet"
              description="Upload photos of your work to help customers evaluate your style and quality."
            />
          ) : (
            <div className="gallery-grid">
              {images.map((img) => (
                <div key={img.id} className="gallery-item">
                  <img
                    src={getVendorImageSrc(img.image_url, form.primary_category)}
                    alt={img.title || "Portfolio item"}
                    onError={(e) => handleMediaError(e, form.primary_category)}
                  />
                  <div className="gallery-item-body">
                    <div className="inline-actions" style={{ justifyContent: "space-between" }}>
                      <strong>{img.title || "Untitled"}</strong>
                      {img.is_cover && <span className="badge badge-success">Cover</span>}
                    </div>
                    {img.caption && <span className="muted-text">{img.caption}</span>}
                    <div className="inline-actions" style={{ marginTop: "0.35rem" }}>
                      {!img.is_cover && (
                        <button
                          type="button"
                          className="btn btn-secondary btn-sm"
                          onClick={() => handleSetCover(img.id)}
                        >
                          Set Cover
                        </button>
                      )}
                      <button
                        type="button"
                        className="btn btn-danger-outline btn-sm"
                        onClick={() => setDeleteTarget(img)}
                      >
                        Delete
                      </button>
                    </div>
                  </div>
                </div>
              ))}
            </div>
          )}
        </section>
      )}

      <ConfirmDialog
        open={Boolean(deleteTarget)}
        title="Delete Portfolio Image?"
        message={`Are you sure you want to remove "${deleteTarget?.title || "this image"}" from your portfolio?`}
        confirmLabel="Delete Image"
        busy={deleting}
        onConfirm={confirmDeleteImage}
        onCancel={() => setDeleteTarget(null)}
      />
    </div>
  );
}
