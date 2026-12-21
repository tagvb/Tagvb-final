import { useCallback, useEffect, useState } from "react";
import { extractApiError } from "../../api/client";
import { EmptyState, ErrorState, LoadingState } from "../../components/common/StateBlocks";
import { useAuth } from "../../context/AuthContext";
import { useToast } from "../../context/ToastContext";
import { vendorService } from "../../services/vendorService";
import { formatDateTime, openBlobInNewTab, verificationBadgeClass } from "../../utils/formatters";
import { validateFileMaxSize } from "../../utils/media";

const DOC_TYPES = [
  { value: "business_license", label: "Business / Trade License" },
  { value: "tax_id", label: "GST / Tax Registration" },
  { value: "identity_proof", label: "Owner Identity Proof" },
  { value: "insurance", label: "Liability Insurance" },
  { value: "other", label: "Other Supporting Document" },
];

export default function VendorVerificationPage() {
  const { refreshProfile } = useAuth();
  const { showSuccess, showError } = useToast();

  const [data, setData] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  const [docType, setDocType] = useState("business_license");
  const [docName, setDocName] = useState("");
  const [file, setFile] = useState(null);
  const [uploading, setUploading] = useState(false);

  const loadVerification = useCallback(async () => {
    setLoading(true);
    setError("");
    try {
      const res = await vendorService.getVerification();
      setData(res);
    } catch (err) {
      setError(extractApiError(err, "Could not load verification status."));
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    loadVerification();
  }, [loadVerification]);

  const handleUpload = async (e) => {
    e.preventDefault();
    if (!file) {
      showError("Please select a PDF, JPEG, or PNG document.");
      return;
    }
    const sizeError = validateFileMaxSize(file);
    if (sizeError) {
      showError(sizeError);
      return;
    }
    setUploading(true);
    try {
      const fd = new FormData();
      fd.append("file", file);
      fd.append("document_type", docType);
      if (docName.trim()) fd.append("document_name", docName.trim());

      await vendorService.uploadVerificationDocument(fd);
      setFile(null);
      setDocName("");
      e.target.reset();
      showSuccess("Verification document uploaded securely.");
      await Promise.all([loadVerification(), refreshProfile()]);
    } catch (err) {
      showError(extractApiError(err, "Failed to upload document."));
    } finally {
      setUploading(false);
    }
  };

  const handlePreviewDocument = async (doc) => {
    try {
      const blob = await vendorService.downloadOwnDocument(doc.id);
      openBlobInNewTab(blob, doc.document_name);
    } catch (err) {
      showError(extractApiError(err, "Unable to open document."));
    }
  };

  if (loading) return <LoadingState message="Loading verification status..." />;
  if (error) return <ErrorState message={error} onRetry={loadVerification} />;

  return (
    <div style={{ display: "grid", gap: "1.5rem" }}>
      <div className="page-header" style={{ marginBottom: 0 }}>
        <div>
          <h1 className="page-title">Business Verification</h1>
          <p className="page-subtitle">
            Submit official business documents for administrator review and marketplace approval.
          </p>
        </div>
        <span className={`badge ${verificationBadgeClass(data.verification_status)}`}>
          Status: {data.verification_status.replace("_", " ")}
        </span>
      </div>

      {data.verification_notes && (
        <div
          className={`alert ${data.verification_status === "rejected" ? "alert-error" : "alert-success"}`}
          style={{ marginBottom: 0 }}
        >
          <strong>Admin Review Notes:</strong> {data.verification_notes}
        </div>
      )}

      <section className="card">
        <h2 style={{ marginTop: 0 }}>Submit Verification Document</h2>
        <p className="muted-text" style={{ marginTop: 0 }}>
          Accepted formats: PDF, JPEG, PNG (max 10 MB). Documents are stored privately and visible
          only to you and platform administrators.
        </p>

        <form onSubmit={handleUpload}>
          <div className="form-grid">
            <div className="form-group">
              <label className="form-label" htmlFor="doc-type">
                Document Type *
              </label>
              <select
                id="doc-type"
                className="form-select"
                value={docType}
                onChange={(e) => setDocType(e.target.value)}
              >
                {DOC_TYPES.map((item) => (
                  <option key={item.value} value={item.value}>
                    {item.label}
                  </option>
                ))}
              </select>
            </div>
            <div className="form-group">
              <label className="form-label" htmlFor="doc-name">
                Document Label (optional)
              </label>
              <input
                id="doc-name"
                className="form-input"
                placeholder="e.g. Trade License 2026"
                value={docName}
                onChange={(e) => setDocName(e.target.value)}
              />
            </div>
            <div className="form-group full-width">
              <label className="form-label" htmlFor="doc-file">
                Document File *
              </label>
              <input
                id="doc-file"
                type="file"
                accept="application/pdf,image/jpeg,image/png"
                className="form-input"
                onChange={(e) => {
                  const picked = e.target.files?.[0] || null;
                  const sizeError = validateFileMaxSize(picked);
                  if (sizeError) {
                    showError(sizeError);
                    e.target.value = "";
                    setFile(null);
                    return;
                  }
                  setFile(picked);
                }}
                required
              />
            </div>
          </div>
          <button type="submit" className="btn btn-primary" disabled={uploading}>
            {uploading ? "Uploading..." : "Upload Document"}
          </button>
        </form>
      </section>

      <section className="card">
        <h2 style={{ marginTop: 0 }}>Submitted Documents ({data.documents_count})</h2>
        {data.documents.length === 0 ? (
          <EmptyState
            title="No Documents Uploaded Yet"
            description="Upload your business license, tax ID, or identity proof above to begin verification."
          />
        ) : (
          <div className="table-wrapper">
            <table className="data-table">
              <thead>
                <tr>
                  <th>Document</th>
                  <th>Type</th>
                  <th>Review Status</th>
                  <th>Uploaded</th>
                  <th>Notes</th>
                  <th>Action</th>
                </tr>
              </thead>
              <tbody>
                {data.documents.map((doc) => (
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
                    <td className="muted-text">{doc.reviewer_notes || "—"}</td>
                    <td>
                      <button
                        type="button"
                        className="btn btn-secondary btn-sm"
                        onClick={() => handlePreviewDocument(doc)}
                      >
                        View File
                      </button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </section>
    </div>
  );
}
