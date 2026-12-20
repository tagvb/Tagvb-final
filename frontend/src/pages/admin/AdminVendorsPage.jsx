import { useCallback, useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { extractApiError } from "../../api/client";
import {
  EmptyState,
  ErrorState,
  LoadingState,
  PaginationBar,
} from "../../components/common/StateBlocks";
import { adminService } from "../../services/adminService";
import {
  accountBadgeClass,
  formatDateTime,
  verificationBadgeClass,
} from "../../utils/formatters";

export default function AdminVendorsPage() {
  const [searchInput, setSearchInput] = useState("");
  const [search, setSearch] = useState("");
  const [verificationStatus, setVerificationStatus] = useState("");
  const [accountStatus, setAccountStatus] = useState("");
  const [page, setPage] = useState(1);

  const [result, setResult] = useState({ items: [], total: 0, page: 1, total_pages: 1 });
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  const fetchVendors = useCallback(async () => {
    setLoading(true);
    setError("");
    try {
      const data = await adminService.listVendors({
        page,
        page_size: 15,
        search,
        verification_status: verificationStatus,
        account_status: accountStatus,
      });
      setResult(data);
    } catch (err) {
      setError(extractApiError(err, "Failed to load vendors."));
    } finally {
      setLoading(false);
    }
  }, [page, search, verificationStatus, accountStatus]);

  useEffect(() => {
    fetchVendors();
  }, [fetchVendors]);

  const handleSearch = (e) => {
    e.preventDefault();
    setPage(1);
    setSearch(searchInput.trim());
  };

  return (
    <div style={{ display: "grid", gap: "1.5rem" }}>
      <div className="page-header" style={{ marginBottom: 0 }}>
        <div>
          <h1 className="page-title">Vendor Management &amp; Verification</h1>
          <p className="page-subtitle">
            Approve or reject vendor applications and control account activation separately.
          </p>
        </div>
      </div>

      <section className="card">
        <form onSubmit={handleSearch} className="inline-actions" style={{ gap: "0.75rem" }}>
          <input
            aria-label="Search vendors"
            className="form-input"
            style={{ maxWidth: "280px" }}
            placeholder="Search business, owner, email, city..."
            value={searchInput}
            onChange={(e) => setSearchInput(e.target.value)}
          />
          <select
            aria-label="Filter by verification status"
            className="form-select"
            style={{ maxWidth: "200px" }}
            value={verificationStatus}
            onChange={(e) => {
              setVerificationStatus(e.target.value);
              setPage(1);
            }}
          >
            <option value="">All Verification States</option>
            <option value="pending">Pending</option>
            <option value="under_review">Under Review</option>
            <option value="approved">Approved</option>
            <option value="rejected">Rejected</option>
          </select>
          <select
            aria-label="Filter by account status"
            className="form-select"
            style={{ maxWidth: "180px" }}
            value={accountStatus}
            onChange={(e) => {
              setAccountStatus(e.target.value);
              setPage(1);
            }}
          >
            <option value="">All Account States</option>
            <option value="active">Active</option>
            <option value="deactivated">Deactivated</option>
            <option value="suspended">Suspended</option>
          </select>
          <button type="submit" className="btn btn-primary">
            Search
          </button>
          <button
            type="button"
            className="btn btn-secondary"
            onClick={() => {
              setSearchInput("");
              setSearch("");
              setVerificationStatus("");
              setAccountStatus("");
              setPage(1);
            }}
          >
            Reset
          </button>
        </form>
      </section>

      {loading ? (
        <LoadingState message="Loading vendors..." />
      ) : error ? (
        <ErrorState message={error} onRetry={fetchVendors} />
      ) : result.items.length === 0 ? (
        <EmptyState
          title="No Vendors Match Filters"
          description="Try clearing the search or status filters."
        />
      ) : (
        <section className="card">
          <div className="table-wrapper">
            <table className="data-table">
              <thead>
                <tr>
                  <th>Business</th>
                  <th>Owner &amp; Email</th>
                  <th>Category / City</th>
                  <th>Verification</th>
                  <th>Account</th>
                  <th>Docs / Catalog</th>
                  <th>Registered</th>
                  <th>Action</th>
                </tr>
              </thead>
              <tbody>
                {result.items.map((v) => (
                  <tr key={v.id}>
                    <td>
                      <strong>{v.vendor_profile.business_name}</strong>
                    </td>
                    <td>
                      <div>{v.full_name}</div>
                      <div className="muted-text">{v.email}</div>
                    </td>
                    <td>
                      <div>{v.category?.name || v.vendor_profile.primary_category || "—"}</div>
                      <div className="muted-text">{v.vendor_profile.city || "—"}</div>
                    </td>
                    <td>
                      <span
                        className={`badge ${verificationBadgeClass(
                          v.vendor_profile.verification_status
                        )}`}
                      >
                        {v.vendor_profile.verification_status.replace("_", " ")}
                      </span>
                    </td>
                    <td>
                      <span className={`badge ${accountBadgeClass(v.account_status)}`}>
                        {v.account_status}
                      </span>
                    </td>
                    <td className="muted-text">
                      {v.documents_count} docs &middot; {v.services_count} svc &middot;{" "}
                      {v.packages_count} pkg
                    </td>
                    <td className="muted-text">{formatDateTime(v.created_at)}</td>
                    <td>
                      <Link to={`/admin/vendors/${v.id}`} className="btn btn-primary btn-sm">
                        Review
                      </Link>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          <PaginationBar
            page={result.page}
            totalPages={result.total_pages}
            total={result.total}
            onPageChange={setPage}
          />
        </section>
      )}
    </div>
  );
}
