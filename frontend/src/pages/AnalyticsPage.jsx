import KpiStrip from "../components/KpiStrip.jsx";
import { ARCHITECTURE_NAMES, pct } from "../classes.js";

function MaterialDistribution({ stats, health }) {
  const max = Math.max(1, ...Object.values(stats.per_class));
  return (
    <section className="panel">
      <h2 className="panel-title">Items by material</h2>
      <ul className="dist">
        {Object.entries(stats.per_class).map(([label, count]) => {
          const info = health?.class_info?.[label];
          return (
            <li key={label}>
              <span className="class-tag">
                {info?.display_name ?? label}
                {info?.code && <span className="code">{info.code}</span>}
              </span>
              <span className="bar"><span style={{ width: `${(count / max) * 100}%` }} /></span>
              <span className="num">{count}</span>
              <span className="num muted pct">{stats.total ? pct(count / stats.total) : "—"}</span>
            </li>
          );
        })}
      </ul>
    </section>
  );
}

function ModelInfo({ health, stats }) {
  const rows = [
    ["Model", ARCHITECTURE_NAMES[health?.architecture] ?? health?.architecture ?? "—"],
    ["Training dataset", "TrashNet"],
    ["Test accuracy", pct(health?.test_accuracy)],
    ["Input size", health?.img_size ? `${health.img_size} × ${health.img_size} px` : "—"],
    ["Review threshold", pct(health?.review_threshold, 0)],
    ["Average inference time", stats.avg_inference_ms != null ? `${Math.round(stats.avg_inference_ms)} ms` : "—"],
    ["Compute device", health?.device?.toUpperCase() ?? "—"],
  ];
  return (
    <section className="panel">
      <h2 className="panel-title">Model</h2>
      <dl className="kv">
        {rows.map(([k, v]) => (
          <div key={k}><dt>{k}</dt><dd className="num">{v}</dd></div>
        ))}
      </dl>
    </section>
  );
}

export default function AnalyticsPage({ health, stats }) {
  if (!stats) return <div className="empty-state">Loading…</div>;
  return (
    <div className="page">
      <KpiStrip stats={stats} />
      <div className="analytics-grid">
        <MaterialDistribution stats={stats} health={health} />
        <ModelInfo health={health} stats={stats} />
      </div>
    </div>
  );
}
