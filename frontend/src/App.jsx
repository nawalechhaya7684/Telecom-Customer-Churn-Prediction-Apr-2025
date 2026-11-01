import { useCallback, useEffect, useState } from "react";
import { api } from "./api.js";
import Sidebar from "./components/Sidebar.jsx";
import InspectionPage from "./pages/InspectionPage.jsx";
import RecordsPage from "./pages/RecordsPage.jsx";
import AnalyticsPage from "./pages/AnalyticsPage.jsx";

const PAGES = {
  inspection: { title: "Inspection", subtitle: "Classify an item and route it to the correct material stream." },
  records: { title: "Records", subtitle: "All classified items." },
  analytics: { title: "Analytics", subtitle: "Material mix and model performance." },
};

const pageFromHash = () => {
  const id = window.location.hash.slice(1);
  return id in PAGES ? id : "inspection";
};

export default function App() {
  const [page, setPage] = useState(pageFromHash);
  const [health, setHealth] = useState(null);
  const [healthError, setHealthError] = useState(null);
  const [stats, setStats] = useState(null);

  const loadHealth = useCallback(() => {
    setHealthError(null);
    api.health().then(setHealth).catch((e) => setHealthError(e.message));
  }, []);

  const loadStats = useCallback(() => {
    api.stats().then(setStats).catch(() => {});
  }, []);

  useEffect(() => {
    loadHealth();
    loadStats();
  }, [loadHealth, loadStats]);

  // Keep retrying while the server is unreachable (e.g. still loading the model)
  useEffect(() => {
    if (!healthError) return;
    const t = setTimeout(() => { loadHealth(); loadStats(); }, 3000);
    return () => clearTimeout(t);
  }, [healthError, loadHealth, loadStats]);

  useEffect(() => {
    const onHash = () => setPage(pageFromHash());
    window.addEventListener("hashchange", onHash);
    return () => window.removeEventListener("hashchange", onHash);
  }, []);

  const navigate = (id) => {
    window.location.hash = id;
    setPage(id);
    loadStats();
  };

  return (
    <div className="shell">
      <Sidebar page={page} onNavigate={navigate} health={health} healthError={healthError} onRetry={loadHealth} />
      <div className="main">
        <header className="header">
          <h1>{PAGES[page].title}</h1>
          <p>{PAGES[page].subtitle}</p>
        </header>
        <main className="content">
          {healthError && <div className="notice notice-error">{healthError}</div>}
          {page === "inspection" && (
            <InspectionPage health={health} stats={stats} onDataChange={loadStats} onNavigate={navigate} />
          )}
          {page === "records" && <RecordsPage health={health} onDataChange={loadStats} />}
          {page === "analytics" && <AnalyticsPage health={health} stats={stats} />}
        </main>
      </div>
    </div>
  );
}
