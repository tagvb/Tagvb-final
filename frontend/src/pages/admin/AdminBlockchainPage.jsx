import { useCallback, useEffect, useState } from "react";
import { extractApiError } from "../../api/client";
import { EmptyState, LoadingState } from "../../components/common/StateBlocks";
import { blockchainService } from "../../services/blockchainService";
import { formatDateTime } from "../../utils/formatters";

function statusBadge(status) {
  switch (status) {
    case "verified":
      return { cls: "badge-success", label: "Verified" };
    case "tampered":
      return { cls: "badge-danger", label: "Verification Failed" };
    case "empty":
      return { cls: "badge-warning", label: "Pending (Empty Ledger)" };
    default:
      return { cls: "badge-danger", label: "Ledger Unavailable" };
  }
}

export default function AdminBlockchainPage() {
  const [verification, setVerification] = useState(null);
  const [blocksPage, setBlocksPage] = useState({ items: [], offset: 0, limit: 25, has_more: false });
  const [loading, setLoading] = useState(true);
  const [verifying, setVerifying] = useState(false);
  const [unavailableReason, setUnavailableReason] = useState("");
  const [selectedBlock, setSelectedBlock] = useState(null);

  const loadLedger = useCallback(async (offset = 0) => {
    setVerifying(true);
    setUnavailableReason("");
    try {
      const [verifyRes, pageRes] = await Promise.all([
        blockchainService.verifyChain(),
        blockchainService.listBlocks(offset, 25),
      ]);
      setVerification(verifyRes);
      setBlocksPage(pageRes);
    } catch (err) {
      setVerification(null);
      setUnavailableReason(extractApiError(err, "Blockchain ledger is currently unavailable."));
    } finally {
      setLoading(false);
      setVerifying(false);
    }
  }, []);

  useEffect(() => {
    loadLedger(0);
  }, [loadLedger]);

  if (loading) return <LoadingState message="Verifying GA audit ledger..." />;

  const badge = verification
    ? statusBadge(verification.status)
    : statusBadge("unavailable");
  const latest = verification?.latest_block || null;
  const latestGa = verification?.latest_ga_block || null;
  const latestGaData = latestGa?.data || null;

  return (
    <div style={{ display: "grid", gap: "1.5rem" }}>
      <div className="page-header" style={{ marginBottom: 0 }}>
        <div>
          <h1 className="page-title">GA Audit Blockchain Ledger</h1>
          <p className="page-subtitle">
            Dedicated second-Supabase append-only SHA-256 hash chain recording GA optimization runs.
          </p>
        </div>
        <button
          type="button"
          className="btn btn-primary"
          disabled={verifying}
          onClick={() => loadLedger(blocksPage.offset)}
        >
          {verifying ? "Verifying..." : "Verify Blockchain"}
        </button>
      </div>

      {/* Summary Metrics */}
      <div className="grid-4">
        <div className="stat-card">
          <div className="stat-label">Ledger Status</div>
          <div style={{ marginTop: "0.4rem" }}>
            <span className={`badge ${badge.cls}`}>{badge.label}</span>
          </div>
        </div>
        <div className="stat-card">
          <div className="stat-label">Total Blocks</div>
          <div className="stat-value tabular-nums">
            {verification ? verification.length : "—"}
          </div>
        </div>
        <div className="stat-card">
          <div className="stat-label">Latest Block Index</div>
          <div className="stat-value tabular-nums">
            {latest ? `#${latest.block_index}` : "—"}
          </div>
        </div>
        <div className="stat-card">
          <div className="stat-label">Verification Time</div>
          <div className="stat-value tabular-nums">
            {verification ? `${verification.verification_duration_ms} ms` : "—"}
          </div>
        </div>
      </div>

      {/* Verification Banner */}
      <section className="card">
        <h2 style={{ marginTop: 0, marginBottom: "0.65rem" }}>Chain Verification Result</h2>
        {unavailableReason ? (
          <div className="alert alert-error" style={{ marginBottom: 0 }}>
            <strong>Ledger Unavailable:</strong> {unavailableReason}
          </div>
        ) : (
          <div
            className={`alert ${verification?.valid ? "alert-success" : "alert-error"}`}
            style={{ marginBottom: "0.9rem" }}
          >
            <strong>{badge.label}:</strong> {verification?.reason}
            {verification?.tampered_block !== null &&
              verification?.tampered_block !== undefined && (
                <span> (First invalid block: #{verification.tampered_block})</span>
              )}
          </div>
        )}

        {latest && (
          <div className="grid-2" style={{ gap: "0.85rem" }}>
            <div className="stat-card">
              <div className="stat-label">Latest Block Hash</div>
              <div
                style={{
                  fontFamily: "monospace",
                  fontSize: "0.8rem",
                  wordBreak: "break-all",
                  marginTop: "0.25rem",
                }}
              >
                {latest.hash}
              </div>
            </div>
            <div className="stat-card">
              <div className="stat-label">Previous Block Hash</div>
              <div
                style={{
                  fontFamily: "monospace",
                  fontSize: "0.8rem",
                  wordBreak: "break-all",
                  marginTop: "0.25rem",
                }}
              >
                {latest.previous_hash}
              </div>
            </div>
          </div>
        )}
      </section>

      {/* Latest Recorded GA Optimization */}
      {latestGa && latestGaData && (
        <section className="card">
          <div className="page-header" style={{ marginBottom: "0.75rem" }}>
            <div>
              <span className="badge badge-role">Latest GA Optimization Block #{latestGa.block_index}</span>
              <h2 style={{ margin: "0.4rem 0 0" }}>
                Run {String(latestGaData.optimization_run_id || "").slice(0, 8)}...
              </h2>
            </div>
            <button
              type="button"
              className="btn btn-secondary btn-sm"
              onClick={() => setSelectedBlock(latestGa)}
            >
              Inspect Full Metadata
            </button>
          </div>
          <div className="grid-4">
            <div className="stat-card">
              <div className="stat-label">Best Fitness</div>
              <div className="tabular-nums" style={{ fontWeight: 700, marginTop: "0.25rem" }}>
                {latestGaData.output?.best_fitness_score ?? "—"}
              </div>
            </div>
            <div className="stat-card">
              <div className="stat-label">Trust Score</div>
              <div className="tabular-nums" style={{ fontWeight: 700, marginTop: "0.25rem" }}>
                {latestGaData.output?.trust_score ?? "—"}
              </div>
            </div>
            <div className="stat-card">
              <div className="stat-label">Algorithm Version</div>
              <div style={{ fontWeight: 700, marginTop: "0.25rem" }}>
                {latestGaData.algorithm_version || "—"}
              </div>
            </div>
            <div className="stat-card">
              <div className="stat-label">Recorded At</div>
              <div style={{ fontWeight: 700, marginTop: "0.25rem", fontSize: "0.86rem" }}>
                {formatDateTime(latestGa.timestamp)}
              </div>
            </div>
          </div>
        </section>
      )}

      {/* Paginated Block Table */}
      <section className="card">
        <div className="page-header" style={{ marginBottom: "0.75rem" }}>
          <h2 style={{ margin: 0 }}>Ledger Blocks</h2>
          <div className="inline-actions">
            <button
              type="button"
              className="btn btn-secondary btn-sm"
              disabled={blocksPage.offset === 0 || verifying}
              onClick={() => loadLedger(Math.max(0, blocksPage.offset - 25))}
            >
              &larr; Prev
            </button>
            <button
              type="button"
              className="btn btn-secondary btn-sm"
              disabled={!blocksPage.has_more || verifying}
              onClick={() => loadLedger(blocksPage.offset + 25)}
            >
              Next &rarr;
            </button>
          </div>
        </div>

        {blocksPage.items.length === 0 ? (
          <EmptyState
            title="No Blocks Recorded Yet"
            description="Run a GA event optimization to initialize the Genesis block and record the first GA audit block."
          />
        ) : (
          <div className="table-wrapper">
            <table className="data-table">
              <thead>
                <tr>
                  <th>Index</th>
                  <th>Type</th>
                  <th>Timestamp</th>
                  <th>Nonce</th>
                  <th>Hash</th>
                  <th>Previous Hash</th>
                  <th>Actions</th>
                </tr>
              </thead>
              <tbody>
                {blocksPage.items.map((blk) => (
                  <tr key={blk.block_index}>
                    <td>
                      <strong>#{blk.block_index}</strong>
                    </td>
                    <td>
                      <span className="badge badge-role">
                        {blk.data?.record_type || "BLOCK"}
                      </span>
                    </td>
                    <td className="muted-text">{formatDateTime(blk.timestamp)}</td>
                    <td className="tabular-nums">{blk.nonce}</td>
                    <td style={{ fontFamily: "monospace", fontSize: "0.78rem" }}>
                      {String(blk.hash).slice(0, 14)}...
                    </td>
                    <td style={{ fontFamily: "monospace", fontSize: "0.78rem" }}>
                      {blk.previous_hash === "0"
                        ? "0 (Genesis)"
                        : `${String(blk.previous_hash).slice(0, 14)}...`}
                    </td>
                    <td>
                      <button
                        type="button"
                        className="btn btn-secondary btn-sm"
                        onClick={() => setSelectedBlock(blk)}
                      >
                        Inspect
                      </button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </section>

      {/* Block Metadata Inspector Modal */}
      {selectedBlock && (
        <div
          className="modal-backdrop"
          role="dialog"
          aria-modal="true"
          aria-label={`Block #${selectedBlock.block_index} Metadata`}
          onClick={() => setSelectedBlock(null)}
        >
          <div className="modal-card" onClick={(e) => e.stopPropagation()} style={{ maxWidth: 680 }}>
            <div className="page-header" style={{ marginBottom: "0.75rem" }}>
              <div>
                <span className="badge badge-role">Block #{selectedBlock.block_index}</span>
                <h2 style={{ margin: "0.35rem 0 0" }}>
                  {selectedBlock.data?.record_type || "Ledger Block"}
                </h2>
              </div>
              <button
                type="button"
                className="btn btn-secondary btn-sm"
                onClick={() => setSelectedBlock(null)}
              >
                Close
              </button>
            </div>
            <pre
              style={{
                background: "var(--bg-surface-alt)",
                border: "1px solid var(--border-color)",
                borderRadius: "var(--radius-sm)",
                padding: "0.85rem",
                fontSize: "0.78rem",
                overflow: "auto",
                maxHeight: 420,
                margin: 0,
              }}
            >
              {JSON.stringify(selectedBlock, null, 2)}
            </pre>
          </div>
        </div>
      )}
    </div>
  );
}
