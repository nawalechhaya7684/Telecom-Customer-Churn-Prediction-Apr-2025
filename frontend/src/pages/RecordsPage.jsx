import { useCallback, useEffect, useState } from "react";
import { api } from "../api.js";
import { recordId } from "../classes.js";
import Icon from "../components/Icon.jsx";
import RecordsTable from "../components/RecordsTable.jsx";
import RecordDrawer from "../components/RecordDrawer.jsx";

const PAGE_SIZE = 15;

export default function RecordsPage({ health, onDataChange }) {
  const [label, setLabel] = useState("");
  const [status, setStatus] = useState("");
  const [offset, setOffset] = useState(0);
  const [data, setData] = useState({ items: [], total: 0 });
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);
  const [selected, setSelected] = useState(null);

  const load = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      setData(await api.history({ limit: PAGE_SIZE, offset, label, status }));
    } catch (e) {
      setError(e.message);
    } finally {
      setLoading(false);
    }
  }, [offset, label, status]);

  useEffect(() => { load(); }, [load]);

  async function remove(record) {
    if (!window.confirm(`Delete record ${recordId(record.id)}? This cannot be undone.`)) return;
    try {
      await api.deleteRecord(record.id);
      setSelected(null);
      // Step back a page if the last item on this page was removed
      if (data.items.length === 1 && offset > 0) setOffset(offset - PAGE_SIZE);
      else load();
      onDataChange();
    } catch (e) {
      setError(e.message);
    }
  }

  async function clearAll() {
    if (!window.confirm("Delete all records and stored images? This cannot be undone.")) return;
    try {
      await api.clearRecords();
      setOffset(0);
      load();
      onDataChange();
    } catch (e) {
      setError(e.message);
    }
  }

  const from = data.total ? offset + 1 : 0;
  const to = Math.min(offset + PAGE_SIZE, data.total);

  return (
    <div className="page">
      <section className="panel">
        <div className="toolbar">
          <div className="toolbar-filters">
            <label className="field">
              <span className="label">Class</span>
              <select value={label} onChange={(e) => { setLabel(e.target.value); setOffset(0); }}>
                <option value="">All classes</option>
                {(health?.classes ?? []).map((c) => (
                  <option key={c} value={c}>{health.class_info[c]?.display_name ?? c}</option>
                ))}
              </select>
            </label>
            <label className="field">
              <span className="label">Status</span>
              <select value={status} onChange={(e) => { setStatus(e.target.value); setOffset(0); }}>
                <option value="">All statuses</option>
                <option value="accepted">Accepted</option>
                <option value="review">Review</option>
              </select>
            </label>
          </div>
          <div className="toolbar-actions">
            <a className="btn" href={api.exportUrl({ label, status })} download>
              <Icon name="download" size={15} /> Export CSV
            </a>
            <button className="btn btn-danger" onClick={clearAll} disabled={!data.total}>
              Delete all
            </button>
          </div>
        </div>

        {error && <div className="notice notice-error">{error}</div>}

        {data.items.length > 0 && <RecordsTable items={data.items} onSelect={setSelected} />}
        {!loading && data.items.length === 0 && (
          <div className="empty-state">
            {label || status ? "No records match these filters." : "No records yet."}
          </div>
        )}

        <div className="pagination">
          <span className="muted num">{from}–{to} of {data.total}</span>
          <div className="pagination-buttons">
            <button className="btn" disabled={offset === 0 || loading} onClick={() => setOffset(offset - PAGE_SIZE)}>
              <Icon name="chevronLeft" size={15} /> Previous
            </button>
            <button className="btn" disabled={to >= data.total || loading} onClick={() => setOffset(offset + PAGE_SIZE)}>
              Next <Icon name="chevronRight" size={15} />
            </button>
          </div>
        </div>
      </section>

      {selected && <RecordDrawer record={selected} health={health} onClose={() => setSelected(null)} onDelete={remove} />}
    </div>
  );
}
