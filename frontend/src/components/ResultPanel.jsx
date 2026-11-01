import { StatusBadge } from "./Tags.jsx";
import { displayName, formatTimestamp, pct, recordId } from "../classes.js";

export function Candidates({ topK, health }) {
  return (
    <div>
      <div className="label">Top predictions</div>
      <ul className="candidates">
        {topK.map((s) => (
          <li key={s.label}>
            <span>{displayName(health, s.label)}</span>
            <span className="bar"><span style={{ width: pct(s.confidence) }} /></span>
            <span className="num">{pct(s.confidence)}</span>
          </li>
        ))}
      </ul>
    </div>
  );
}

function Empty({ phase, error }) {
  if (phase === "processing") {
    return <div className="result-empty"><div className="spinner" /><strong>Classifying…</strong></div>;
  }
  if (phase === "error") {
    return <div className="result-empty"><strong>Classification failed</strong><span>{error}</span></div>;
  }
  return (
    <div className="result-empty">
      <strong>No result yet</strong>
      <span>Upload an image to classify it.</span>
    </div>
  );
}

export default function ResultPanel({ result, phase, error, health }) {
  const threshold = health?.review_threshold ?? 0.6;

  return (
    <section className="panel">
      <div className="panel-head">
        <h2 className="panel-title">Result</h2>
        {result && phase === "done" && (
          <span className="panel-sub num">{recordId(result.id)} · {formatTimestamp(result.created_at)}</span>
        )}
      </div>

      {!(result && phase === "done") ? (
        <Empty phase={phase} error={error} />
      ) : (
        <>
          <div>
            <StatusBadge needsReview={result.needs_review} />
            <div className="material-name" style={{ marginTop: 10 }}>
              {result.info.display_name}
              <span className="code">{result.info.code}</span>
            </div>
          </div>

          <div className="confidence">
            <div className="confidence-row">
              <span className="label">Confidence</span>
              <span className="confidence-value num">{pct(result.confidence)}</span>
            </div>
            <div className={`bar ${result.needs_review ? "warn" : ""}`}>
              <span style={{ width: pct(result.confidence) }} />
            </div>
          </div>

          {result.needs_review && (
            <div className="notice notice-warn">
              Below the {pct(threshold, 0)} review threshold. Verify this item manually.
            </div>
          )}

          <dl className="fields">
            <div>
              <dt className="label">Target stream</dt>
              <dd>{result.info.stream}</dd>
            </div>
            <div>
              <dt className="label">Recyclable</dt>
              <dd>{result.info.recyclable ? "Yes" : "No"}</dd>
            </div>
            <div className="full">
              <dt className="label">Handling</dt>
              <dd>{result.info.handling}</dd>
            </div>
          </dl>

          <Candidates topK={result.top_k} health={health} />
        </>
      )}
    </section>
  );
}
