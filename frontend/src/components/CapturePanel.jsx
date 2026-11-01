import { useEffect, useRef, useState } from "react";
import Icon from "./Icon.jsx";

const MAX_MB = 10;

export default function CapturePanel({ preview, fileName, busy, disabled, onFile, onClear }) {
  const inputRef = useRef(null);
  const [dragOver, setDragOver] = useState(false);
  const [error, setError] = useState(null);

  function accept(file) {
    if (!file) return;
    if (!file.type.startsWith("image/")) {
      setError("Unsupported file type. Use JPG, PNG or WEBP.");
      return;
    }
    if (file.size > MAX_MB * 1024 * 1024) {
      setError(`File exceeds the ${MAX_MB} MB limit.`);
      return;
    }
    setError(null);
    onFile(file);
  }

  // Accept images pasted from the clipboard
  useEffect(() => {
    if (disabled) return;
    const onPaste = (e) => {
      const item = [...(e.clipboardData?.items ?? [])].find((i) => i.type.startsWith("image/"));
      if (item) accept(item.getAsFile());
    };
    window.addEventListener("paste", onPaste);
    return () => window.removeEventListener("paste", onPaste);
  });

  const openPicker = () => !disabled && !busy && inputRef.current.click();

  return (
    <section className="panel">
      <div className="panel-head">
        <h2 className="panel-title">Image</h2>
        <div className="panel-actions">
          {preview && <button className="btn" onClick={onClear} disabled={busy}>Clear</button>}
          <button className="btn btn-primary" onClick={openPicker} disabled={busy || disabled}>
            <Icon name="upload" size={15} /> Upload image
          </button>
        </div>
      </div>

      <div
        className={`dropzone ${preview ? "" : "empty"} ${dragOver ? "drag" : ""} ${disabled ? "disabled" : ""}`}
        onClick={preview ? undefined : openPicker}
        onDragOver={(e) => { e.preventDefault(); if (!disabled) setDragOver(true); }}
        onDragLeave={() => setDragOver(false)}
        onDrop={(e) => { e.preventDefault(); setDragOver(false); if (!disabled && !busy) accept(e.dataTransfer.files[0]); }}
        role={preview ? undefined : "button"}
        tabIndex={preview || disabled ? undefined : 0}
        onKeyDown={(e) => !preview && (e.key === "Enter" || e.key === " ") && openPicker()}
      >
        {preview ? (
          <img src={preview} alt="Item being classified" className="dropzone-img" />
        ) : (
          <div className="dropzone-empty">
            <Icon name="image" size={28} strokeWidth={1.5} />
            <strong>{disabled ? "Classifier unavailable" : "Drop an image here or click to upload"}</strong>
            <span>{disabled ? "The model must be loaded on the server first." : `JPG, PNG or WEBP, up to ${MAX_MB} MB`}</span>
          </div>
        )}
        {busy && (
          <div className="overlay">
            <div className="spinner" />
            Classifying…
          </div>
        )}
      </div>

      <input
        ref={inputRef}
        type="file"
        accept="image/*"
        hidden
        onChange={(e) => {
          accept(e.target.files[0]);
          e.target.value = ""; // allow selecting the same file again
        }}
      />

      {error && <div className="notice notice-error">{error}</div>}
      {fileName && !error && <div className="file-name truncate">{fileName}</div>}
    </section>
  );
}
