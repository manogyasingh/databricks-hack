export default function StatusBadge({ status = "ok", label }) {
  return (
    <span className={`status-badge ${status}`}>
      <span className="dot" />
      {label}
    </span>
  );
}
