import { useEffect } from "react";
import Icon from "./Icon.jsx";
import { ClassTag, StatusBadge } from "./Tags.jsx";
import { Candidates } from "./ResultPanel.jsx";
import { imageUrl } from "../api.js";
import { formatTimestamp, pct, recordId } from "../classes.js";

export default function RecordDrawer({ record, health, onClose, onDelete }) {
  useEffect(() => {
    const onKey = (e) => e.key === "Escape" && onClose();
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [onClose]);

  return (
    <div className="drawer-backdrop" onClick={onClose}>
      <aside className="drawer" onClick={(e) => e.stopPropagation()} role="dialog" aria-label={`Record ${recordId(record.id)}`}>
        <div className="drawer-head">
          <div>
            <div className="panel-title num">Record {recordId(record.id)}</div>
            <div className="panel-sub num">{formatTimestamp(record.created_at)}</div>
          </div>
          <button className="icon-btn" onClick={onClose} aria-label="Close"><Icon name="close" size={18} /></button>
        </div>

        <div className="drawer-body">
          <img className="drawer-img" src={imageUrl(record.image_url)} alt={record.filename} />

          <dl className="fields">
            <div><dt className="label">Class</dt><dd><ClassTag label={record.label} info={record.info} /></dd></div>
            <div><dt className="label">Status</dt><dd><StatusBadge needsReview={record.needs_review} /></dd></div>
            <div><dt className="label">Confidence</dt><dd className="num">{pct(record.confidence)}</dd></div>
            <div><dt className="label">Target stream</dt><dd>{record.info.stream}</dd></div>
            <div className="full"><dt className="label">Source file</dt><dd className="truncate">{record.filename}</dd></div>
          </dl>

          <Candidates topK={record.top_k} health={health} />
        </div>

        <div className="drawer-foot">
          <button className="btn btn-danger" onClick={() => onDelete(record)}>
            <Icon name="trash" size={15} /> Delete record
          </button>
        </div>
      </aside>
    </div>
  );
}
