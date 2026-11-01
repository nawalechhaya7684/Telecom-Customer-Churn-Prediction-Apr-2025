import { useState } from "react";
import Icon from "./Icon.jsx";
import { ARCHITECTURE_NAMES } from "../classes.js";

function ThemeToggle() {
  // index.html sets the initial theme (light unless dark was saved)
  const [theme, setTheme] = useState(() => document.documentElement.dataset.theme || "light");

  function toggle() {
    const next = theme === "dark" ? "light" : "dark";
    document.documentElement.dataset.theme = next;
    try {
      localStorage.setItem("theme", next);
    } catch {
      // storage unavailable; the choice just won't persist
    }
    setTheme(next);
  }

  return (
    <button className="theme-toggle" onClick={toggle} aria-label={`Switch to ${theme === "dark" ? "light" : "dark"} mode`}>
      <Icon name={theme === "dark" ? "sun" : "moon"} size={15} />
      {theme === "dark" ? "Light mode" : "Dark mode"}
    </button>
  );
}

const NAV = [
  { id: "inspection", label: "Inspection", icon: "scan" },
  { id: "records", label: "Records", icon: "records" },
  { id: "analytics", label: "Analytics", icon: "chart" },
];

function SystemStatus({ health, healthError, onRetry }) {
  if (healthError) {
    return (
      <>
        <div className="status-line"><span className="dot dot-error" />Server offline</div>
        <button className="btn-link" onClick={onRetry}>Reconnect</button>
      </>
    );
  }
  if (!health) return <div className="status-line"><span className="dot" />Connecting…</div>;
  if (!health.model_loaded) return <div className="status-line"><span className="dot dot-warn" />Model not loaded</div>;
  return (
    <>
      <div className="status-line"><span className="dot dot-ok" />Model ready</div>
      <div className="status-detail">
        {ARCHITECTURE_NAMES[health.architecture] ?? health.architecture} · {health.device?.toUpperCase()}
      </div>
    </>
  );
}

export default function Sidebar({ page, onNavigate, health, healthError, onRetry }) {
  return (
    <aside className="sidebar">
      <div className="brand">
        <span className="brand-mark"><Icon name="logo" size={18} strokeWidth={2.2} /></span>
        <span className="brand-name">Waste Classification</span>
      </div>

      <nav className="nav">
        {NAV.map((item) => (
          <button
            key={item.id}
            className={`nav-item ${page === item.id ? "active" : ""}`}
            onClick={() => onNavigate(item.id)}
            aria-current={page === item.id ? "page" : undefined}
          >
            <Icon name={item.icon} />
            {item.label}
          </button>
        ))}
      </nav>

      <div className="sidebar-foot">
        <SystemStatus health={health} healthError={healthError} onRetry={onRetry} />
        <ThemeToggle />
      </div>
    </aside>
  );
}
