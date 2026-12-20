import { useCallback, useEffect, useState } from "react";
import { extractApiError } from "../../api/client";
import ConfirmDialog from "../../components/common/ConfirmDialog";
import { EmptyState, ErrorState, LoadingState } from "../../components/common/StateBlocks";
import { useToast } from "../../context/ToastContext";
import { vendorService } from "../../services/vendorService";
import { formatCurrency, formatPricingUnit } from "../../utils/formatters";

const EMPTY_SERVICE = {
  category_id: "",
  title: "",
  description: "",
  price: "",
  pricing_unit: "per_event",
  min_capacity: "",
  max_capacity: "",
  duration_hours: "",
  is_active: true,
};

const EMPTY_PACKAGE = {
  category_id: "",
  title: "",
  description: "",
  price: "",
  included_items_text: "",
  min_guests: "",
  max_guests: "",
  duration_hours: "",
  is_active: true,
};

export default function VendorServicesPage() {
  const { showSuccess, showError } = useToast();

  const [tab, setTab] = useState("services");
  const [categories, setCategories] = useState([]);
  const [services, setServices] = useState([]);
  const [packages, setPackages] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  // Service form state
  const [serviceForm, setServiceForm] = useState(EMPTY_SERVICE);
  const [editingServiceId, setEditingServiceId] = useState(null);
  const [savingService, setSavingService] = useState(false);

  // Package form state
  const [packageForm, setPackageForm] = useState(EMPTY_PACKAGE);
  const [editingPackageId, setEditingPackageId] = useState(null);
  const [savingPackage, setSavingPackage] = useState(false);

  // Delete confirmation
  const [deleteTarget, setDeleteTarget] = useState(null);
  const [deleting, setDeleting] = useState(false);

  const loadAll = useCallback(async () => {
    setLoading(true);
    setError("");
    try {
      const [cats, svcList, pkgList] = await Promise.all([
        vendorService.getCategories(),
        vendorService.listServices(),
        vendorService.listPackages(),
      ]);
      setCategories(cats);
      setServices(svcList);
      setPackages(pkgList);
      if (cats.length > 0) {
        setServiceForm((prev) => ({ ...prev, category_id: prev.category_id || cats[0].id }));
        setPackageForm((prev) => ({ ...prev, category_id: prev.category_id || cats[0].id }));
      }
    } catch (err) {
      setError(extractApiError(err, "Failed to load services and packages."));
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    loadAll();
  }, [loadAll]);

  const handleServiceSubmit = async (e) => {
    e.preventDefault();
    setSavingService(true);
    try {
      const payload = {
        category_id: serviceForm.category_id,
        title: serviceForm.title.trim(),
        description: serviceForm.description.trim() || null,
        price: Number(serviceForm.price),
        pricing_unit: serviceForm.pricing_unit,
        min_capacity: serviceForm.min_capacity !== "" ? Number(serviceForm.min_capacity) : null,
        max_capacity: serviceForm.max_capacity !== "" ? Number(serviceForm.max_capacity) : null,
        duration_hours:
          serviceForm.duration_hours !== "" ? Number(serviceForm.duration_hours) : null,
        is_active: serviceForm.is_active,
      };
      if (editingServiceId) {
        await vendorService.updateService(editingServiceId, payload);
        showSuccess("Service updated.");
      } else {
        await vendorService.createService(payload);
        showSuccess("Service added.");
      }
      setEditingServiceId(null);
      setServiceForm({ ...EMPTY_SERVICE, category_id: categories[0]?.id || "" });
      setServices(await vendorService.listServices());
    } catch (err) {
      showError(extractApiError(err, "Failed to save service."));
    } finally {
      setSavingService(false);
    }
  };

  const startEditService = (svc) => {
    setEditingServiceId(svc.id);
    setServiceForm({
      category_id: svc.category_id,
      title: svc.title,
      description: svc.description || "",
      price: svc.price,
      pricing_unit: svc.pricing_unit,
      min_capacity: svc.min_capacity ?? "",
      max_capacity: svc.max_capacity ?? "",
      duration_hours: svc.duration_hours ?? "",
      is_active: svc.is_active,
    });
  };

  const handlePackageSubmit = async (e) => {
    e.preventDefault();
    setSavingPackage(true);
    try {
      const items = packageForm.included_items_text
        .split("\n")
        .map((line) => line.trim())
        .filter(Boolean);
      const payload = {
        category_id: packageForm.category_id,
        title: packageForm.title.trim(),
        description: packageForm.description.trim() || null,
        price: Number(packageForm.price),
        included_items: items,
        min_guests: packageForm.min_guests !== "" ? Number(packageForm.min_guests) : null,
        max_guests: packageForm.max_guests !== "" ? Number(packageForm.max_guests) : null,
        duration_hours:
          packageForm.duration_hours !== "" ? Number(packageForm.duration_hours) : null,
        is_active: packageForm.is_active,
      };
      if (editingPackageId) {
        await vendorService.updatePackage(editingPackageId, payload);
        showSuccess("Package updated.");
      } else {
        await vendorService.createPackage(payload);
        showSuccess("Package created.");
      }
      setEditingPackageId(null);
      setPackageForm({ ...EMPTY_PACKAGE, category_id: categories[0]?.id || "" });
      setPackages(await vendorService.listPackages());
    } catch (err) {
      showError(extractApiError(err, "Failed to save package."));
    } finally {
      setSavingPackage(false);
    }
  };

  const startEditPackage = (pkg) => {
    setEditingPackageId(pkg.id);
    setPackageForm({
      category_id: pkg.category_id,
      title: pkg.title,
      description: pkg.description || "",
      price: pkg.price,
      included_items_text: (pkg.included_items || []).join("\n"),
      min_guests: pkg.min_guests ?? "",
      max_guests: pkg.max_guests ?? "",
      duration_hours: pkg.duration_hours ?? "",
      is_active: pkg.is_active,
    });
  };

  const confirmDelete = async () => {
    if (!deleteTarget) return;
    setDeleting(true);
    try {
      if (deleteTarget.kind === "service") {
        await vendorService.deleteService(deleteTarget.item.id);
        setServices(await vendorService.listServices());
        showSuccess("Service deleted.");
      } else {
        await vendorService.deletePackage(deleteTarget.item.id);
        setPackages(await vendorService.listPackages());
        showSuccess("Package deleted.");
      }
      setDeleteTarget(null);
    } catch (err) {
      showError(extractApiError(err, "Delete failed."));
    } finally {
      setDeleting(false);
    }
  };

  if (loading) return <LoadingState message="Loading services & packages..." />;
  if (error) return <ErrorState message={error} onRetry={loadAll} />;

  return (
    <div style={{ display: "grid", gap: "1.5rem" }}>
      <div className="page-header" style={{ marginBottom: 0 }}>
        <div>
          <h1 className="page-title">Services &amp; Packages</h1>
          <p className="page-subtitle">
            Manage your individual services, bundled packages, categories, and pricing.
          </p>
        </div>
      </div>

      <div className="role-tabs" style={{ maxWidth: "360px", marginBottom: 0 }}>
        <button
          type="button"
          className={`role-tab ${tab === "services" ? "active" : ""}`}
          onClick={() => setTab("services")}
        >
          Services ({services.length})
        </button>
        <button
          type="button"
          className={`role-tab ${tab === "packages" ? "active" : ""}`}
          onClick={() => setTab("packages")}
        >
          Packages ({packages.length})
        </button>
      </div>

      {tab === "services" ? (
        <>
          <section className="card">
            <h2 style={{ marginTop: 0 }}>
              {editingServiceId ? "Edit Service" : "Add New Service"}
            </h2>
            <form onSubmit={handleServiceSubmit}>
              <div className="form-grid">
                <div className="form-group">
                  <label className="form-label" htmlFor="svc-title">
                    Service Title *
                  </label>
                  <input
                    id="svc-title"
                    className="form-input"
                    value={serviceForm.title}
                    onChange={(e) => setServiceForm((p) => ({ ...p, title: e.target.value }))}
                    required
                    minLength={2}
                  />
                </div>
                <div className="form-group">
                  <label className="form-label" htmlFor="svc-cat">
                    Category *
                  </label>
                  <select
                    id="svc-cat"
                    className="form-select"
                    value={serviceForm.category_id}
                    onChange={(e) => setServiceForm((p) => ({ ...p, category_id: e.target.value }))}
                    required
                  >
                    {categories.map((cat) => (
                      <option key={cat.id} value={cat.id}>
                        {cat.name}
                      </option>
                    ))}
                  </select>
                </div>
                <div className="form-group">
                  <label className="form-label" htmlFor="svc-price">
                    Price (INR) *
                  </label>
                  <input
                    id="svc-price"
                    type="number"
                    min={0}
                    step="0.01"
                    className="form-input"
                    value={serviceForm.price}
                    onChange={(e) => setServiceForm((p) => ({ ...p, price: e.target.value }))}
                    required
                  />
                </div>
                <div className="form-group">
                  <label className="form-label" htmlFor="svc-unit">
                    Pricing Unit
                  </label>
                  <select
                    id="svc-unit"
                    className="form-select"
                    value={serviceForm.pricing_unit}
                    onChange={(e) =>
                      setServiceForm((p) => ({ ...p, pricing_unit: e.target.value }))
                    }
                  >
                    <option value="per_event">Per Event</option>
                    <option value="per_guest">Per Guest</option>
                    <option value="per_hour">Per Hour</option>
                    <option value="custom">Custom</option>
                  </select>
                </div>
                <div className="form-group">
                  <label className="form-label" htmlFor="svc-min-cap">
                    Min Capacity
                  </label>
                  <input
                    id="svc-min-cap"
                    type="number"
                    min={1}
                    className="form-input"
                    value={serviceForm.min_capacity}
                    onChange={(e) =>
                      setServiceForm((p) => ({ ...p, min_capacity: e.target.value }))
                    }
                  />
                </div>
                <div className="form-group">
                  <label className="form-label" htmlFor="svc-max-cap">
                    Max Capacity
                  </label>
                  <input
                    id="svc-max-cap"
                    type="number"
                    min={1}
                    className="form-input"
                    value={serviceForm.max_capacity}
                    onChange={(e) =>
                      setServiceForm((p) => ({ ...p, max_capacity: e.target.value }))
                    }
                  />
                </div>
                <div className="form-group">
                  <label className="form-label" htmlFor="svc-dur">
                    Duration (hours)
                  </label>
                  <input
                    id="svc-dur"
                    type="number"
                    min={0.5}
                    step="0.5"
                    className="form-input"
                    value={serviceForm.duration_hours}
                    onChange={(e) =>
                      setServiceForm((p) => ({ ...p, duration_hours: e.target.value }))
                    }
                  />
                </div>
                <div className="form-group" style={{ justifyContent: "center" }}>
                  <label className="inline-actions" style={{ cursor: "pointer", marginTop: "1rem" }}>
                    <input
                      type="checkbox"
                      checked={serviceForm.is_active}
                      onChange={(e) =>
                        setServiceForm((p) => ({ ...p, is_active: e.target.checked }))
                      }
                    />
                    <span>Active &amp; visible to customers</span>
                  </label>
                </div>
                <div className="form-group full-width">
                  <label className="form-label" htmlFor="svc-desc">
                    Description
                  </label>
                  <textarea
                    id="svc-desc"
                    rows={2}
                    className="form-textarea"
                    value={serviceForm.description}
                    onChange={(e) =>
                      setServiceForm((p) => ({ ...p, description: e.target.value }))
                    }
                  />
                </div>
              </div>
              <div className="inline-actions">
                <button type="submit" className="btn btn-primary" disabled={savingService}>
                  {savingService
                    ? "Saving..."
                    : editingServiceId
                    ? "Update Service"
                    : "Add Service"}
                </button>
                {editingServiceId && (
                  <button
                    type="button"
                    className="btn btn-secondary"
                    onClick={() => {
                      setEditingServiceId(null);
                      setServiceForm({ ...EMPTY_SERVICE, category_id: categories[0]?.id || "" });
                    }}
                  >
                    Cancel Edit
                  </button>
                )}
              </div>
            </form>
          </section>

          <section className="card">
            <h2 style={{ marginTop: 0 }}>Your Services</h2>
            {services.length === 0 ? (
              <EmptyState
                title="No Services Listed Yet"
                description="Add your first service above so customers can view your offerings and pricing."
              />
            ) : (
              <div className="table-wrapper">
                <table className="data-table">
                  <thead>
                    <tr>
                      <th>Title</th>
                      <th>Category</th>
                      <th>Price</th>
                      <th>Status</th>
                      <th>Actions</th>
                    </tr>
                  </thead>
                  <tbody>
                    {services.map((svc) => (
                      <tr key={svc.id}>
                        <td>
                          <strong>{svc.title}</strong>
                          {svc.description && (
                            <div className="muted-text">{svc.description}</div>
                          )}
                        </td>
                        <td>{svc.category_name || "—"}</td>
                        <td>
                          {formatCurrency(svc.price)} ({formatPricingUnit(svc.pricing_unit)})
                        </td>
                        <td>
                          <span
                            className={`badge ${svc.is_active ? "badge-success" : "badge-warning"}`}
                          >
                            {svc.is_active ? "Active" : "Inactive"}
                          </span>
                        </td>
                        <td>
                          <div className="inline-actions">
                            <button
                              type="button"
                              className="btn btn-secondary btn-sm"
                              onClick={() => startEditService(svc)}
                            >
                              Edit
                            </button>
                            <button
                              type="button"
                              className="btn btn-danger-outline btn-sm"
                              onClick={() => setDeleteTarget({ kind: "service", item: svc })}
                            >
                              Delete
                            </button>
                          </div>
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </section>
        </>
      ) : (
        <>
          <section className="card">
            <h2 style={{ marginTop: 0 }}>
              {editingPackageId ? "Edit Package" : "Create New Package"}
            </h2>
            <form onSubmit={handlePackageSubmit}>
              <div className="form-grid">
                <div className="form-group">
                  <label className="form-label" htmlFor="pkg-title">
                    Package Title *
                  </label>
                  <input
                    id="pkg-title"
                    className="form-input"
                    value={packageForm.title}
                    onChange={(e) => setPackageForm((p) => ({ ...p, title: e.target.value }))}
                    required
                    minLength={2}
                  />
                </div>
                <div className="form-group">
                  <label className="form-label" htmlFor="pkg-cat">
                    Category *
                  </label>
                  <select
                    id="pkg-cat"
                    className="form-select"
                    value={packageForm.category_id}
                    onChange={(e) => setPackageForm((p) => ({ ...p, category_id: e.target.value }))}
                    required
                  >
                    {categories.map((cat) => (
                      <option key={cat.id} value={cat.id}>
                        {cat.name}
                      </option>
                    ))}
                  </select>
                </div>
                <div className="form-group">
                  <label className="form-label" htmlFor="pkg-price">
                    Package Price (INR) *
                  </label>
                  <input
                    id="pkg-price"
                    type="number"
                    min={0}
                    step="0.01"
                    className="form-input"
                    value={packageForm.price}
                    onChange={(e) => setPackageForm((p) => ({ ...p, price: e.target.value }))}
                    required
                  />
                </div>
                <div className="form-group">
                  <label className="form-label" htmlFor="pkg-dur">
                    Duration (hours)
                  </label>
                  <input
                    id="pkg-dur"
                    type="number"
                    min={0.5}
                    step="0.5"
                    className="form-input"
                    value={packageForm.duration_hours}
                    onChange={(e) =>
                      setPackageForm((p) => ({ ...p, duration_hours: e.target.value }))
                    }
                  />
                </div>
                <div className="form-group">
                  <label className="form-label" htmlFor="pkg-min-g">
                    Min Guests
                  </label>
                  <input
                    id="pkg-min-g"
                    type="number"
                    min={1}
                    className="form-input"
                    value={packageForm.min_guests}
                    onChange={(e) => setPackageForm((p) => ({ ...p, min_guests: e.target.value }))}
                  />
                </div>
                <div className="form-group">
                  <label className="form-label" htmlFor="pkg-max-g">
                    Max Guests
                  </label>
                  <input
                    id="pkg-max-g"
                    type="number"
                    min={1}
                    className="form-input"
                    value={packageForm.max_guests}
                    onChange={(e) => setPackageForm((p) => ({ ...p, max_guests: e.target.value }))}
                  />
                </div>
                <div className="form-group full-width">
                  <label className="form-label" htmlFor="pkg-items">
                    Included Deliverables (one per line)
                  </label>
                  <textarea
                    id="pkg-items"
                    rows={3}
                    className="form-textarea"
                    placeholder={"Welcome Drinks\nMain Course Buffet (12 dishes)\nLive Dessert Counter"}
                    value={packageForm.included_items_text}
                    onChange={(e) =>
                      setPackageForm((p) => ({ ...p, included_items_text: e.target.value }))
                    }
                  />
                </div>
                <div className="form-group full-width">
                  <label className="form-label" htmlFor="pkg-desc">
                    Description
                  </label>
                  <textarea
                    id="pkg-desc"
                    rows={2}
                    className="form-textarea"
                    value={packageForm.description}
                    onChange={(e) => setPackageForm((p) => ({ ...p, description: e.target.value }))}
                  />
                </div>
                <div className="form-group full-width">
                  <label className="inline-actions" style={{ cursor: "pointer" }}>
                    <input
                      type="checkbox"
                      checked={packageForm.is_active}
                      onChange={(e) =>
                        setPackageForm((p) => ({ ...p, is_active: e.target.checked }))
                      }
                    />
                    <span>Active &amp; visible to customers</span>
                  </label>
                </div>
              </div>
              <div className="inline-actions">
                <button type="submit" className="btn btn-primary" disabled={savingPackage}>
                  {savingPackage
                    ? "Saving..."
                    : editingPackageId
                    ? "Update Package"
                    : "Create Package"}
                </button>
                {editingPackageId && (
                  <button
                    type="button"
                    className="btn btn-secondary"
                    onClick={() => {
                      setEditingPackageId(null);
                      setPackageForm({ ...EMPTY_PACKAGE, category_id: categories[0]?.id || "" });
                    }}
                  >
                    Cancel Edit
                  </button>
                )}
              </div>
            </form>
          </section>

          <section className="card">
            <h2 style={{ marginTop: 0 }}>Your Packages</h2>
            {packages.length === 0 ? (
              <EmptyState
                title="No Packages Created Yet"
                description="Bundle multiple deliverables into a fixed-price package above."
              />
            ) : (
              <div className="grid-2">
                {packages.map((pkg) => (
                  <div key={pkg.id} className="card" style={{ padding: "1.1rem" }}>
                    <div className="inline-actions" style={{ justifyContent: "space-between" }}>
                      <strong>{pkg.title}</strong>
                      <strong>{formatCurrency(pkg.price)}</strong>
                    </div>
                    <div className="chip-list">
                      <span className="chip">{pkg.category_name}</span>
                      <span className={`badge ${pkg.is_active ? "badge-success" : "badge-warning"}`}>
                        {pkg.is_active ? "Active" : "Inactive"}
                      </span>
                    </div>
                    {pkg.description && <p className="muted-text">{pkg.description}</p>}
                    {pkg.included_items?.length > 0 && (
                      <ul className="module-list">
                        {pkg.included_items.map((item, idx) => (
                          <li key={`${pkg.id}-${idx}`}>{item}</li>
                        ))}
                      </ul>
                    )}
                    <div className="inline-actions" style={{ marginTop: "0.75rem" }}>
                      <button
                        type="button"
                        className="btn btn-secondary btn-sm"
                        onClick={() => startEditPackage(pkg)}
                      >
                        Edit
                      </button>
                      <button
                        type="button"
                        className="btn btn-danger-outline btn-sm"
                        onClick={() => setDeleteTarget({ kind: "package", item: pkg })}
                      >
                        Delete
                      </button>
                    </div>
                  </div>
                ))}
              </div>
            )}
          </section>
        </>
      )}

      <ConfirmDialog
        open={Boolean(deleteTarget)}
        title={`Delete ${deleteTarget?.kind === "package" ? "Package" : "Service"}?`}
        message={`Are you sure you want to permanently delete "${deleteTarget?.item?.title}"?`}
        confirmLabel="Delete"
        busy={deleting}
        onConfirm={confirmDelete}
        onCancel={() => setDeleteTarget(null)}
      />
    </div>
  );
}
