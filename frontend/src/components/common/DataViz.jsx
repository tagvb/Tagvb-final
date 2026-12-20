export function ScoreBar({ label, value, max = 1, color = "var(--primary)", hint }) {
  const numeric = Number(value ?? 0);
  const pct = Math.max(0, Math.min(100, (numeric / max) * 100));

  return (
    <div className="score-bar-row">
      <div className="score-bar-header">
        <span className="score-bar-label">{label}</span>
        <span className="score-bar-value tabular-nums">
          {max === 1 ? numeric.toFixed(2) : `${Math.round(pct)}%`}
          {hint ? <span className="muted-text"> ({hint})</span> : null}
        </span>
      </div>
      <div className="score-bar-track" role="progressbar" aria-valuenow={Math.round(pct)} aria-valuemin={0} aria-valuemax={100}>
        <div className="score-bar-fill" style={{ width: `${pct}%`, backgroundColor: color }} />
      </div>
    </div>
  );
}

export function SegmentedBar({ title, segments }) {
  const total = segments.reduce((acc, s) => acc + (Number(s.value) || 0), 0);

  return (
    <div className="segmented-card">
      {title && <div className="segmented-title">{title}</div>}
      {total === 0 ? (
        <div className="muted-text" style={{ fontSize: "0.85rem" }}>
          No records yet.
        </div>
      ) : (
        <>
          <div className="segmented-track" aria-label={title || "Distribution"}>
            {segments.map((seg) => {
              const pct = ((Number(seg.value) || 0) / total) * 100;
              if (pct <= 0) return null;
              return (
                <div
                  key={seg.label}
                  className="segmented-slice"
                  style={{ width: `${pct}%`, backgroundColor: seg.color }}
                  title={`${seg.label}: ${seg.value}`}
                />
              );
            })}
          </div>
          <div className="segmented-legend">
            {segments.map((seg) => (
              <div key={seg.label} className="legend-item">
                <span className="legend-dot" style={{ backgroundColor: seg.color }} />
                <span className="muted-text">{seg.label}:</span>
                <strong className="tabular-nums">{seg.value}</strong>
              </div>
            ))}
          </div>
        </>
      )}
    </div>
  );
}
