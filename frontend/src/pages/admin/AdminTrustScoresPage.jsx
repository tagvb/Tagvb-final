import { useCallback, useEffect, useState } from "react";
import { extractApiError } from "../../api/client";
import { EmptyState, ErrorState, LoadingState } from "../../components/common/StateBlocks";
import { useToast } from "../../context/ToastContext";
import { intelligenceService } from "../../services/intelligenceService";
import { formatDateTime, verificationBadgeClass } from "../../utils/formatters";

export default function AdminTrustScoresPage() {
  const { showSuccess, showError } = useToast();

  const [scores, setScores] = useState([]);
  const [loading, setLoading] = useState(true);
  const [recalculating, setRecalculating] = useState(false);
  const [error, setError] = useState("");

  const loadScores = useCallback(async () => {
    setLoading(true);
    setError("");
    try {
      setScores(await intelligenceService.listAdminTrustScores());
    } catch (err) {
      setError(extractApiError(err, "Failed to load trust scores."));
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    loadScores();
  }, [loadScores]);

  const handleRecalculateAll = async () => {
    setRecalculating(true);
    try {
      const updated = await intelligenceService.recalculateAllTrustScores();
      setScores(updated);
      showSuccess(`Recalculated trust scores for ${updated.length} vendor(s).`);
    } catch (err) {
      showError(extractApiError(err, "Failed to recalculate trust scores."));
    } finally {
      setRecalculating(false);
    }
  };

  if (loading) return <LoadingState message="Loading vendor trust scores..." />;
  if (error) return <ErrorState message={error} onRetry={loadScores} />;

  return (
    <div style={{ display: "grid", gap: "1.5rem" }}>
      <div className="page-header" style={{ marginBottom: 0 }}>
        <div>
          <h1 className="page-title">Vendor Trust Score Monitoring</h1>
          <p className="page-subtitle">
            Six-factor trust evaluation across all registered vendors (optimization threshold: 0.60).
          </p>
        </div>
        <button
          type="button"
          className="btn btn-primary"
          disabled={recalculating}
          onClick={handleRecalculateAll}
        >
          {recalculating ? "Recalculating..." : "Recalculate All Scores"}
        </button>
      </div>

      {scores.length === 0 ? (
        <EmptyState
          title="No Vendors Registered Yet"
          description="Trust scores will appear here once vendors register on the platform."
        />
      ) : (
        <section className="card">
          <div className="table-wrapper">
            <table className="data-table">
              <thead>
                <tr>
                  <th>Vendor</th>
                  <th>Verification</th>
                  <th>Trust Score</th>
                  <th>Eligible (&ge;0.60)</th>
                  <th>Verif.</th>
                  <th>Perf.</th>
                  <th>Quality</th>
                  <th>Rep.</th>
                  <th>Reliab.</th>
                  <th>Past</th>
                  <th>Updated</th>
                </tr>
              </thead>
              <tbody>
                {scores.map((s) => (
                  <tr key={s.vendor_id}>
                    <td>
                      <strong>{s.business_name}</strong>
                    </td>
                    <td>
                      <span className={`badge ${verificationBadgeClass(s.verification_status)}`}>
                        {s.verification_status.replace("_", " ")}
                      </span>
                    </td>
                    <td>
                      <strong>{Number(s.composite_trust_score).toFixed(3)}</strong>
                    </td>
                    <td>
                      <span
                        className={`badge ${
                          s.meets_min_threshold ? "badge-success" : "badge-warning"
                        }`}
                      >
                        {s.meets_min_threshold ? "Yes" : "No"}
                      </span>
                    </td>
                    <td>{Number(s.verification_proof_score).toFixed(2)}</td>
                    <td>{Number(s.past_performance_score).toFixed(2)}</td>
                    <td>{Number(s.service_quality_score).toFixed(2)}</td>
                    <td>{Number(s.reputation_score).toFixed(2)}</td>
                    <td>{Number(s.reliability_score).toFixed(2)}</td>
                    <td>{Number(s.past_event_results_score).toFixed(2)}</td>
                    <td className="muted-text">{formatDateTime(s.calculated_at)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </section>
      )}
    </div>
  );
}
