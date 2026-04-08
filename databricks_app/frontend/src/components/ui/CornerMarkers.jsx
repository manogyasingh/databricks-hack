export default function CornerMarkers({ children, className = "" }) {
  return (
    <div className={`corner-wrap ${className}`}>
      {children}
      <span className="corner-bl" />
      <span className="corner-br" />
    </div>
  );
}
