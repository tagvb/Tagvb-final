import { useCallback, useEffect, useState } from "react";
import { Link, useParams } from "react-router-dom";
import { extractApiError } from "../../api/client";
import ConfirmDialog from "../../components/common/ConfirmDialog";
import { ErrorState, LoadingState } from "../../components/common/StateBlocks";
import { useToast } from "../../context/ToastContext";
import { adminService } from "../../services/adminService";
import {
  accountBadgeClass,
  formatCurrency,
  formatDateTime,
  openBlobInNewTab,
  verificationBadgeClass,
} from "../../utils/formatters";
import { getVendorImageSrc, handleMediaError } from "../../utils/media";

export default function AdminVendorDetailPage() {
  const { vendorUserId } = useParams();
  const { showSuccess, showError } = useToast();

  const [vendor, setVendor] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [actionBusy, setActionBusy] = useState(false);

  const [modalMode, setModalMode] = useState(null); // "approve" | "reject" | "toggle_status" | null

  const loadVendor = useCallback(async () => {
    setLoading(true);
    setError("");
    try {
      const data = await adminService.getVendorDetail(vendorUserId);
      setVendor(data);
    } catch (err) {
      setError(extractApiError(err, "Failed to load vendor details."));
    } finally {
      setLoading(false);
    }
  }, [vendorUserId]);

  useEffect(() => {
    loadVendor();
  }, [loadVendor]);

  const handleOpenDocument = async (doc) => {
    try {
      const blob = await adminService.downloadVendorDocument(vendorUserId, doc.id);
      openBlobInNewTab(blob, doc.document_name);
    } catch (err) {
      showError(extractApiError(err, "Failed to open verification document."));
    }
  };

  const handleDocReview = async (doc, reviewStatus) => {
    try {
      const updated = await adminService.reviewVendorDocument(
        vendorUserId,
        doc.id,
        reviewStatus
      );
      setVendor(updated);
      showSuccess(`Document marked as ${reviewStatus}.`);
    } catch (err) {
      showError(extractApiError(err, "Failed to update document review status."));
    }
  };

  const handleModalConfirm = async (reason) => {
    if (!vendor) return;
    setActionBusy(true);
    try {
      let updated;
      if (modalMode === "approve") {
        updated = await adminService.approveVendor(vendorUserId, reason || null);
        showSuccess("Vendor application approved.");
      } else if (modalMode === "reject") {
        updated = await adminService.rejectVendor(vendorUserId, reason);
        showSuccess("Vendor application rejected.");
      } else if (modalMode === "toggle_status") {
        const nextStatus = vendor.account_status === "active" ? "deactivated" : "active";
        updated = await adminService.updateVendorStatus(vendorUserId, nextStatus);
        showSuccess(`Vendor account ${nextStatus}.`);
      }
      if (updated) setVendor(updated);
      setModalMode(null);
    } catch (err) {
      showError(extractApiError(err, "Action failed."));
    } finally {
      setActionBusy(false);
    }
  };

  if (loading) return <LoadingState message="Loading vendor review details..." />;
  if (error) return <ErrorState message={error} onRetry={loadVendor} />;
  if (!vendor) return null;

  const vp = vendor.vendor_profile;
  const isAccountActive = vendor.account_status === "active";

  return (
    <div style={{ display: "grid", gap: "1.5rem" }}>
      <div className="inline-actions" style={{ justifyContent: "space-between" }}>
        <Link to="/admin/vendors" className="btn btn-secondary">
          &larr; Back to Vendors
        </Link>
        <div className="inline-actions">
          <span className={`badge ${verificationBadgeClass(vp.verification_status)}`}>
            Verification: {vp.verification_status.replace("_", " ")}
          </span>
          <span className={`badge ${accountBadgeClass(vendor.account_status)}`}>
            Account: {vendor.account_status}
          </span>
        </div>
      </div>

      {/* Header & Admin Controls */}
      <section className="card">
        <div className="page-header" style={{ marginBottom: "0.75rem" }}>
          <div>
            <h1 className="page-title">{vp.business_name}</h1>
            <p className="page-subtitle">
              Owner: {vendor.full_name} ({vendor.email}) &middot;{" "}
              {vendor.category?.name || vp.primary_category || "Uncategorized"}
            </p>
          </div>
          <div className="inline-actions">
            {vp.verification_status !== "approved" && (
              <button
                type="button"
                className="btn btn-primary"
                onClick={() => setModalMode("approve")}
              >
                Approve Vendor
              </button>
            )}
            {vp.verification_status !== "rejected" && (
              <button
                type="button"
                className="btn btn-danger-outline"
                onClick={() => setModalMode("reject")}
              >
                Reject Application
              </button>
            )}
            <button
              type="button"
              className={`btn ${isAccountActive ? "btn-danger-outline" : "btn-secondary"}`}
              onClick={() => setModalMode("toggle_status")}
            >
              {isAccountActive ? "Deactivate Account" : "Activate Account"}
            </button>
          </div>
        </div>

        {vp.verification_notes && (
          <div className="alert alert-error" style={{ marginBottom: "1rem" }}>
            <strong>Latest Verification Notes:</strong> {vp.verification_notes}
          </div>
        )}

        <div className="grid-4">
          <div className="stat-card">
            <div className="stat-label">Location</div>
            <div style={{ fontWeight: 600, marginTop: "0.25rem" }}>
              {[vp.city, vp.state, vp.country].filter(Boolean).join(", ") || "—"}
            </div>
          </div>
          <div className="stat-card">
            <div className="stat-label">Business Phone</div>
            <div style={{ fontWeight: 600, marginTop: "0.25rem" }}>
              {vp.business_phone || vendor.phone || "—"}
            </div>
          </div>
          <div className="stat-card">
            <div className="stat-label">Experience / Radius</div>
            <div style={{ fontWeight: 600, marginTop: "0.25rem" }}>
              {vp.years_experience ?? "—"} yrs &middot; {vp.service_radius_km ?? "—"} km
            </div>
          </div>
          <div className="stat-card">
            <div className="stat-label">Registered</div>
            <div style={{ fontWeight: 600, marginTop: "0.25rem" }}>
              {formatDateTime(vendor.created_at)}
            </div>
          </div>
        </div>

        {vp.business_description && (
          <p style={{ marginTop: "1rem", marginBottom: 0 }}>{vp.business_description}</p>
        )}
      </section>

      {/* Submitted Verification Documents */}
      <section className="card">
        <h2 style={{ marginTop: 0 }}>
          Submitted Verification Documents ({vendor.verification_documents.length})
        </h2>
        {vendor.verification_documents.length === 0 ? (
          <p className="muted-text" style={{ marginBottom: 0 }}>
            No verification documents uploaded by this vendor yet.
          </p>
        ) : (
          <div className="table-wrapper">
            <table className="data-table">
              <thead>
                <tr>
                  <th>Document</th>
                  <th>Type</th>
                  <th>Status</th>
                  <th>Uploaded</th>
                  <th>Actions</th>
                </tr>
              </thead>
              <tbody>
                {vendor.verification_documents.map((doc) => (
                  <tr key={doc.id}>
                    <td>
                      <strong>{doc.document_name}</strong>
                    </td>
                    <td style={{ textTransform: "capitalize" }}>
                      {doc.document_type.replace("_", " ")}
                    </td>
                    <td>
                      <span className={`badge ${verificationBadgeClass(doc.review_status)}`}>
                        {doc.review_status}
                      </span>
                    </td>
                    <td>{formatDateTime(doc.created_at)}</td>
                    <td>
                      <div className="inline-actions">
                        <button
                          type="button"
                          className="btn btn-secondary btn-sm"
                          onClick={() => handleOpenDocument(doc)}
                        >
                          Inspect File
                        </button>
                        {doc.review_status !== "approved" && (
                          <button
                            type="button"
                            className="btn btn-primary btn-sm"
                            onClick={() => handleDocReview(doc, "approved")}
                          >
                            Mark Approved
                          </button>
                        )}
                        {doc.review_status !== "rejected" && (
                          <button
                            type="button"
                            className="btn btn-danger-outline btn-sm"
                            onClick={() => handleDocReview(doc, "rejected")}
                          >
                            Mark Rejected
                          </button>
                        )}
                      </div>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </section>

      {/* Catalog & Portfolio Summary */}
      <div className="grid-2">
        <section className="card">
          <h2 style={{ marginTop: 0 }}>
            Services ({vendor.services.length}) &amp; Packages ({vendor.packages.length})
          </h2>
          {vendor.services.length === 0 && vendor.packages.length === 0 ? (
            <p className="muted-text">No services or packages created yet.</p>
          ) : (
            <ul className="module-list">
              {vendor.services.map((s) => (
                <li key={s.id}>
                  <strong>Service:</strong> {s.title} — {formatCurrency(s.price)}
                </li>
              ))}
              {vendor.packages.map((p) => (
                <li key={p.id}>
                  <strong>Package:</strong> {p.title} — {formatCurrency(p.price)}
                </li>
              ))}
            </ul>
          )}
        </section>

        <section className="card">
          <h2 style={{ marginTop: 0 }}>Portfolio ({vendor.portfolio_images.length})</h2>
          {vendor.portfolio_images.length === 0 ? (
            <p className="muted-text">No portfolio images uploaded.</p>
          ) : (
            <div className="gallery-grid">
              {vendor.portfolio_images.map((img) => (
                <div key={img.id} className="gallery-item">
                  <img
                    src={getVendorImageSrc(img.image_url, vp.primary_category)}
                    alt={img.title || vp.business_name}
                    onError={(e) => handleMediaError(e, vp.primary_category)}
                  />
                </div>
              ))}
            </div>
          )}
        </section>
      </div>

      <ConfirmDialog
        open={modalMode === "approve"}
        title="Approve Vendor Application?"
        message={`Approve "${vp.business_name}"? Approved and active vendors become visible in Customer vendor exploration.`}
        confirmLabel="Approve Vendor"
        variant="primary"
        busy={actionBusy}
        onConfirm={handleModalConfirm}
        onCancel={() => setModalMode(null)}
      />

      <ConfirmDialog
        open={modalMode === "reject"}
        title="Reject Vendor Application"
        message={`Provide a clear rejection reason for "${vp.business_name}". The vendor will see this feedback.`}
        confirmLabel="Reject Application"
        variant="danger"
        requireReason
        reasonLabel="Rejection Reason *"
        busy={actionBusy}
        onConfirm={handleModalConfirm}
        onCancel={() => setModalMode(null)}
      />

      <ConfirmDialog
        open={modalMode === "toggle_status"}
        title={isAccountActive ? "Deactivate Vendor Account?" : "Activate Vendor Account?"}
        message={
          isAccountActive
            ? `Deactivating "${vp.business_name}" will block vendor login and hide them from Customer discovery without deleting their data.`
            : `Reactivate "${vp.business_name}" so the vendor can sign in again?`
        }
        confirmLabel={isAccountActive ? "Deactivate" : "Activate"}
        variant={isAccountActive ? "danger" : "primary"}
        busy={actionBusy}
        onConfirm={handleModalConfirm}
        onCancel={() => setModalMode(null)}
      />
    </div>
  );
}
