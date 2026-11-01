import { imageUrl } from "../api.js";
import { formatTimestamp, pct, recordId } from "../classes.js";
import { ClassTag, StatusBadge } from "./Tags.jsx";

export default function RecordsTable({ items, onSelect }) {
  return (
    <div className="table-wrap">
      <table className="table">
        <thead>
          <tr>
            <th>Record</th>
            <th>Time</th>
            <th className="hide-sm">Image</th>
            <th>Class</th>
            <th>Confidence</th>
            <th>Status</th>
          </tr>
        </thead>
        <tbody>
          {items.map((r) => (
            <tr
              key={r.id}
              className={onSelect ? "clickable" : ""}
              onClick={() => onSelect?.(r)}
              tabIndex={onSelect ? 0 : undefined}
              onKeyDown={(e) => e.key === "Enter" && onSelect?.(r)}
            >
              <td className="num">{recordId(r.id)}</td>
              <td className="num muted nowrap">{formatTimestamp(r.created_at)}</td>
              <td className="hide-sm"><img className="thumb" src={imageUrl(r.image_url)} alt="" loading="lazy" /></td>
              <td><ClassTag label={r.label} info={r.info} /></td>
              <td className="num">{pct(r.confidence)}</td>
              <td><StatusBadge needsReview={r.needs_review} /></td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
