export function ClassTag({ label, info }) {
  return (
    <span className="class-tag">
      {info?.display_name ?? label}
      {info?.code && <span className="code">{info.code}</span>}
    </span>
  );
}

export function StatusBadge({ needsReview }) {
  return (
    <span className={`status ${needsReview ? "status-warn" : "status-ok"}`}>
      <span className="dot" />
      {needsReview ? "Review" : "Accepted"}
    </span>
  );
}
