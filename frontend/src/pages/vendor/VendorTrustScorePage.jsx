import { useCallback, useEffect, useState } from "react";
import { extractApiError } from "../../api/client";
import { ErrorState, LoadingState } from "../../components/common/StateBlocks";
import { intelligenceService } from "../../services/intelligenceService";
import { formatDateTime } from "../../utils/formatters";

export default function VendorTrustScorePage() {
  const [trust, setTrust] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  const loadTrust = useCallback(async () => {
    setLoading(true);
    setError("");
    try {
      setTrust(await intelligenceService.getOwnVendorTrustScore());
    } catch (err) {
      setError(extractApiError(err, "Unable to load trust score."));
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    loadTrust();
  }, [loadTrust]);

  if (loading) return <LoadingState message="Calculating your trust score..." />;
  if (error) return <ErrorState message={error} onRetry={loadTrust} />;
  if (!trust) return null;

  return (
    <div style={{ display: "grid", gap: "1.5rem" }}>
      <div className="page-header" style={{ marginBottom: 0 }}>
        <div>
          <h1 className="page-title">My Trust Score Breakdown</h1>
          <p className="page-subtitle">
            Read-only multidimensional trust assessment used in TAG-VB optimization.
          </p>
        </div>
        <span
          className={`badge ${trust.meets_min_threshold ? "badge-success" : "badge-warning"}`}
        >
          {trust.meets_min_threshold
            ? "Eligible for Optimization (>= 0.60)"
            : "Below 0.60 Optimization Threshold"}
        </span>
      </div>

      <div className="grid-3">
        <div className="stat-card">
          <div className="stat-label">Composite Trust Score</div>
          <div className="stat-value">{Number(trust.composite_trust_score).toFixed(3)}</div>
        </div>
        <div className="stat-card">
          <div className="stat-label">Data Completeness</div>
          <div className="stat-value">
            {Math.round(Number(trust.data_completeness_ratio) * 100)}%
          </div>
        </div>
        <div className="stat-card">
          <div className="stat-label">Last Calculated</div>
          <div style={{ fontWeight: 600, marginTop: "0.45rem" }}>
            {formatDateTime(trust.calculated_at)}
          </div>
        </div>
      </div>

      <section className="card">
        <h2 style={{ marginTop: 0 }}>Six-Factor Evaluation</h2>
        <div className="table-wrapper">
          <table className="data-table">
            <thead>
              <tr>
                <th>Factor</th>
                <th>Normalized Score [0–1]</th>
                <th>Weight</th>
                <th>Contribution</th>
                <th>Data Source</th>
                <th>Basis</th>
              </tr>
            </thead>
            <tbody>
              {trust.factors.map((f) => (
                <tr key={f.factor}>
                  <td style={{ textTransform: "capitalize" }}>
                    <strong>{f.factor.replace(/_/g, " ")}</strong>
                  </td>
                  <td>{Number(f.score).toFixed(3)}</td>
                  <td>{Math.round(f.weight * 100)}%</td>
                  <td>{Number(f.weighted_contribution).toFixed(4)}</td>
                  <td>
                    <span className={`badge ${f.has_real_data ? "badge-success" : "badge-warning"}`}>
                      {f.has_real_data ? "Platform Data" : "Baseline Prior"}
                    </span>
                  </td>
                  <td className="muted-text">{f.basis}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </section>
    </div>
  );
}
