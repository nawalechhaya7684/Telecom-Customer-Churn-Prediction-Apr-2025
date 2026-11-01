import { useCallback, useEffect, useState } from "react";
import { api } from "../api.js";
import CapturePanel from "../components/CapturePanel.jsx";
import ResultPanel from "../components/ResultPanel.jsx";
import KpiStrip from "../components/KpiStrip.jsx";
import RecordsTable from "../components/RecordsTable.jsx";

export default function InspectionPage({ health, stats, onDataChange, onNavigate }) {
  const [preview, setPreview] = useState(null);
  const [fileName, setFileName] = useState(null);
  const [phase, setPhase] = useState("idle");
  const [result, setResult] = useState(null);
  const [error, setError] = useState(null);
  const [recent, setRecent] = useState(null);   // null until the first load finishes

  const loadRecent = useCallback(() => {
    api.history({ limit: 5 }).then((page) => setRecent(page.items)).catch(() => setRecent([]));
  }, []);

  useEffect(loadRecent, [loadRecent]);

  // Free the object URL when the preview changes or the page unmounts
  useEffect(() => () => preview && URL.revokeObjectURL(preview), [preview]);

  async function handleFile(file) {
    setPreview(URL.createObjectURL(file));
    setFileName(file.name || "Pasted image");
    setPhase("processing");
    setError(null);
    try {
      setResult(await api.predict(file));
      setPhase("done");
      loadRecent();
      onDataChange();
    } catch (e) {
      setError(e.message);
      setPhase("error");
    }
  }

  function clear() {
    setPreview(null);
    setFileName(null);
    setResult(null);
    setError(null);
    setPhase("idle");
  }

  return (
    <div className="page">
      {health && !health.model_loaded && (
        <div className="notice notice-warn">
          <strong>Classifier offline.</strong> {health.model_error}
        </div>
      )}

      <KpiStrip stats={stats} />

      <div className="inspection-grid">
        <CapturePanel
          preview={preview}
          fileName={fileName}
          busy={phase === "processing"}
          disabled={!health?.model_loaded}
          onFile={handleFile}
          onClear={clear}
        />
        <ResultPanel result={result} phase={phase} error={error} health={health} />
      </div>

      <section className="panel">
        <div className="panel-head">
          <h2 className="panel-title">Recent records</h2>
          <button className="btn-link" onClick={() => onNavigate("records")}>View all</button>
        </div>
        {recent?.length > 0 && <RecordsTable items={recent} />}
        {recent?.length === 0 && <div className="empty-state">No records yet.</div>}
      </section>
    </div>
  );
}
