export default function MetricCard({ label, value, accent = "" }) {
  return (
    <div className={`metric-card ${accent}`}>
      <div className="metric-label">{label}</div>
      <div className="metric-value">{value ?? "—"}</div>
    </div>
  );
}
