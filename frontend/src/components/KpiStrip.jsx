import { pct } from "../classes.js";

export default function KpiStrip({ stats }) {
  const total = stats?.total ?? 0;
  const share = (n) => (total ? pct(n / total) : "—");

  const kpis = [
    { label: "Items processed", value: stats ? total.toLocaleString() : "—" },
    { label: "Recyclable", value: stats ? share(stats.recyclable_count) : "—", hint: stats && `${stats.recyclable_count} items` },
    { label: "Flagged for review", value: stats ? stats.review_count.toLocaleString() : "—", hint: stats && `${share(stats.review_count)} of items` },
    { label: "Average confidence", value: stats ? pct(stats.avg_confidence) : "—" },
  ];

  return (
    <div className="kpis">
      {kpis.map((k) => (
        <div key={k.label} className="kpi">
          <div className="label">{k.label}</div>
          <div className="kpi-value num">{k.value}</div>
          <div className="kpi-hint">{k.hint || " "}</div>
        </div>
      ))}
    </div>
  );
}
