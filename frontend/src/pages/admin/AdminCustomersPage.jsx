import { useCallback, useEffect, useState } from "react";
import { extractApiError } from "../../api/client";
import ConfirmDialog from "../../components/common/ConfirmDialog";
import {
  EmptyState,
  ErrorState,
  LoadingState,
  PaginationBar,
} from "../../components/common/StateBlocks";
import { useToast } from "../../context/ToastContext";
import { adminService } from "../../services/adminService";
import { accountBadgeClass, formatCurrency, formatDateTime } from "../../utils/formatters";

export default function AdminCustomersPage() {
  const { showSuccess, showError } = useToast();

  const [searchInput, setSearchInput] = useState("");
  const [search, setSearch] = useState("");
  const [accountStatus, setAccountStatus] = useState("");
  const [page, setPage] = useState(1);

  const [result, setResult] = useState({ items: [], total: 0, page: 1, total_pages: 1 });
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  const [selectedCustomer, setSelectedCustomer] = useState(null);
  const [statusTarget, setStatusTarget] = useState(null);
  const [busy, setBusy] = useState(false);

  const fetchCustomers = useCallback(async () => {
    setLoading(true);
    setError("");
    try {
      const data = await adminService.listCustomers({
        page,
        page_size: 15,
        search,
        account_status: accountStatus,
      });
      setResult(data);
    } catch (err) {
      setError(extractApiError(err, "Failed to load customers."));
    } finally {
      setLoading(false);
    }
  }, [page, search, accountStatus]);

  useEffect(() => {
    fetchCustomers();
  }, [fetchCustomers]);

  const handleSearch = (e) => {
    e.preventDefault();
    setPage(1);
    setSearch(searchInput.trim());
  };

  const handleConfirmStatusChange = async () => {
    if (!statusTarget) return;
    setBusy(true);
    const nextStatus = statusTarget.account_status === "active" ? "deactivated" : "active";
    try {
      const updated = await adminService.updateCustomerStatus(statusTarget.id, nextStatus);
      showSuccess(`Customer account ${nextStatus}.`);
      setStatusTarget(null);
      if (selectedCustomer?.id === updated.id) {
        setSelectedCustomer(updated);
      }
      await fetchCustomers();
    } catch (err) {
      showError(extractApiError(err, "Failed to update customer status."));
    } finally {
      setBusy(false);
    }
  };

  return (
    <div style={{ display: "grid", gap: "1.5rem" }}>
      <div className="page-header" style={{ marginBottom: 0 }}>
        <div>
          <h1 className="page-title">Customer Management</h1>
          <p className="page-subtitle">
            Inspect registered customer accounts and manage account activation.
          </p>
        </div>
      </div>

      <section className="card">
        <form onSubmit={handleSearch} className="inline-actions" style={{ gap: "0.75rem" }}>
          <input
            aria-label="Search customers"
            className="form-input"
            style={{ maxWidth: "280px" }}
            placeholder="Search name, email, phone, city..."
            value={searchInput}
            onChange={(e) => setSearchInput(e.target.value)}
          />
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
              setAccountStatus("");
              setPage(1);
            }}
          >
            Reset
          </button>
        </form>
      </section>

      {loading ? (
        <LoadingState message="Loading customers..." />
      ) : error ? (
        <ErrorState message={error} onRetry={fetchCustomers} />
      ) : result.items.length === 0 ? (
        <EmptyState
          title="No Customers Found"
          description="No customer accounts match the current search or filter."
        />
      ) : (
        <section className="card">
          <div className="table-wrapper">
            <table className="data-table">
              <thead>
                <tr>
                  <th>Name</th>
                  <th>Email &amp; Phone</th>
                  <th>City</th>
                  <th>Status</th>
                  <th>Last Login</th>
                  <th>Registered</th>
                  <th>Actions</th>
                </tr>
              </thead>
              <tbody>
                {result.items.map((c) => (
                  <tr key={c.id}>
                    <td>
                      <strong>{c.full_name}</strong>
                    </td>
                    <td>
                      <div>{c.email}</div>
                      <div className="muted-text">{c.phone || "—"}</div>
                    </td>
                    <td>{c.customer_profile?.city || "—"}</td>
                    <td>
                      <span className={`badge ${accountBadgeClass(c.account_status)}`}>
                        {c.account_status}
                      </span>
                    </td>
                    <td className="muted-text">{formatDateTime(c.last_login_at)}</td>
                    <td className="muted-text">{formatDateTime(c.created_at)}</td>
                    <td>
                      <div className="inline-actions">
                        <button
                          type="button"
                          className="btn btn-secondary btn-sm"
                          onClick={() => setSelectedCustomer(c)}
                        >
                          Details
                        </button>
                        <button
                          type="button"
                          className={`btn btn-sm ${
                            c.account_status === "active" ? "btn-danger-outline" : "btn-primary"
                          }`}
                          onClick={() => setStatusTarget(c)}
                        >
                          {c.account_status === "active" ? "Deactivate" : "Activate"}
                        </button>
                      </div>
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

      {selectedCustomer && (
        <div
          className="modal-backdrop"
          role="dialog"
          aria-modal="true"
          aria-labelledby="customer-detail-title"
        >
          <div className="modal-card">
            <h3 id="customer-detail-title" style={{ marginTop: 0 }}>
              Customer Account Details
            </h3>
            <dl style={{ margin: 0, display: "grid", gap: "0.55rem" }}>
              <div>
                <dt className="muted-text">Full Name</dt>
                <dd style={{ margin: 0, fontWeight: 600 }}>{selectedCustomer.full_name}</dd>
              </div>
              <div>
                <dt className="muted-text">Email</dt>
                <dd style={{ margin: 0 }}>{selectedCustomer.email}</dd>
              </div>
              <div>
                <dt className="muted-text">Phone</dt>
                <dd style={{ margin: 0 }}>{selectedCustomer.phone || "—"}</dd>
              </div>
              <div>
                <dt className="muted-text">Location</dt>
                <dd style={{ margin: 0 }}>
                  {[
                    selectedCustomer.customer_profile?.address,
                    selectedCustomer.customer_profile?.city,
                    selectedCustomer.customer_profile?.state,
                    selectedCustomer.customer_profile?.country,
                  ]
                    .filter(Boolean)
                    .join(", ") || "—"}
                </dd>
              </div>
              <div>
                <dt className="muted-text">Budget Preference</dt>
                <dd style={{ margin: 0 }}>
                  {selectedCustomer.customer_profile?.preferred_budget_min ||
                  selectedCustomer.customer_profile?.preferred_budget_max
                    ? `${formatCurrency(
                        selectedCustomer.customer_profile?.preferred_budget_min
                      )} – ${formatCurrency(
                        selectedCustomer.customer_profile?.preferred_budget_max
                      )}`
                    : "Not set"}
                </dd>
              </div>
              <div>
                <dt className="muted-text">Account Activity</dt>
                <dd style={{ margin: 0 }}>
                  Registered: {formatDateTime(selectedCustomer.created_at)}
                  <br />
                  Last Login: {formatDateTime(selectedCustomer.last_login_at)}
                </dd>
              </div>
            </dl>
            <div className="modal-actions">
              <button
                type="button"
                className="btn btn-primary"
                onClick={() => setSelectedCustomer(null)}
              >
                Close
              </button>
            </div>
          </div>
        </div>
      )}

      <ConfirmDialog
        open={Boolean(statusTarget)}
        title={
          statusTarget?.account_status === "active"
            ? "Deactivate Customer Account?"
            : "Activate Customer Account?"
        }
        message={
          statusTarget?.account_status === "active"
            ? `Deactivating "${statusTarget?.full_name}" will prevent them from logging in.`
            : `Reactivate "${statusTarget?.full_name}" so they can access their customer account?`
        }
        confirmLabel={statusTarget?.account_status === "active" ? "Deactivate" : "Activate"}
        variant={statusTarget?.account_status === "active" ? "danger" : "primary"}
        busy={busy}
        onConfirm={handleConfirmStatusChange}
        onCancel={() => setStatusTarget(null)}
      />
    </div>
  );
}
