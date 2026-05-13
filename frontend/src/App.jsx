import { useState, useRef, useCallback } from "react";

const API = import.meta.env.VITE_API_URL || "http://localhost:8000";
const STATUS = { IDLE: "idle", EXTRACTING: "extracting", READY: "ready", GENERATING: "generating" };

export default function App() {
  const [files, setFiles]           = useState([]);
  const [status, setStatus]         = useState(STATUS.IDLE);
  const [items, setItems]           = useState([]);
  const [employee, setEmployee]     = useState("");
  const [personnelNo, setPersonnelNo] = useState("");
  const [startDate, setStartDate]   = useState("");
  const [dragging, setDragging]     = useState(false);
  const [error, setError]           = useState("");
  const fileRef = useRef();

  const addFiles = (newFiles) => {
    const pdfs = Array.from(newFiles).filter(f => f.type === "application/pdf");
    if (!pdfs.length) { setError("Please upload PDF files only."); return; }
    setError("");
    setFiles(prev => [...prev, ...pdfs]);
  };

  const onDrop = useCallback((e) => {
    e.preventDefault(); setDragging(false);
    addFiles(e.dataTransfer.files);
  }, []);

  const extract = async () => {
    if (!files.length) { setError("Add at least one receipt PDF first."); return; }
    setStatus(STATUS.EXTRACTING); setError("");
    const fd = new FormData();
    files.forEach(f => fd.append("files", f));
    try {
      const res = await fetch(`${API}/extract`, { method: "POST", body: fd });
      if (!res.ok) throw new Error(await res.text());
      const data = await res.json();
      setItems(data.map((d, i) => ({ ...d, id: i })));
      setStatus(STATUS.READY);
    } catch (e) {
      setError("Extraction failed: " + e.message);
      setStatus(STATUS.IDLE);
    }
  };

  const updateItem = (id, field, val) =>
    setItems(prev => prev.map(it => it.id === id ? { ...it, [field]: val } : it));

  const removeItem = (id) => setItems(prev => prev.filter(it => it.id !== id));

  const addRow = () => setItems(prev => [...prev, {
    id: Date.now(), date: "", description: "", currency: "EUR",
    value_in_currency: 0, value_in_eur: 0, receipt_no: "", source_file: "manual", scanned: false
  }]);

  const generate = async () => {
    setStatus(STATUS.GENERATING); setError("");
    try {
      const res = await fetch(`${API}/generate`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ items, employee, personnel_no: personnelNo, start_date: startDate })
      });
      if (!res.ok) throw new Error(await res.text());
      const blob = await res.blob();
      const url = URL.createObjectURL(blob);
      const a = document.createElement("a");
      a.href = url; a.download = "expense_report.xlsx"; a.click();
      URL.revokeObjectURL(url);
      setStatus(STATUS.READY);
    } catch (e) {
      setError("Generation failed: " + e.message);
      setStatus(STATUS.READY);
    }
  };

  const total = items.reduce((s, it) => s + (parseFloat(it.value_in_eur) || 0), 0);
  const scannedCount = items.filter(it => it.scanned).length;

  return (
    <div className="app">
      <header>
        <div className="header-inner">
          <div className="logo">
            <div className="logo-icon">⬡</div>
            <div>
              <div className="logo-title">ExpenseFlow</div>
              <div className="logo-sub">Local OCR · No external AI</div>
            </div>
          </div>
          <div className="privacy-badge">🔒 Data stays on your server</div>
        </div>
      </header>

      <main>
        {/* Step 1 */}
        <section className="card">
          <div className="step-label"><span className="step-num">01</span> Trip Details</div>
          <div className="fields-row">
            <div className="field">
              <label>Employee Name</label>
              <input value={employee} onChange={e => setEmployee(e.target.value)} placeholder="Mr. X" />
            </div>
            <div className="field">
              <label>Personnel No.</label>
              <input value={personnelNo} onChange={e => setPersonnelNo(e.target.value)} placeholder="P0025" />
            </div>
            <div className="field">
              <label>Trip Start Date</label>
              <input value={startDate} onChange={e => setStartDate(e.target.value)} placeholder="04.05.2026" />
            </div>
          </div>
        </section>

        {/* Step 2 */}
        <section className="card">
          <div className="step-label"><span className="step-num">02</span> Upload Receipts</div>
          <div
            className={`dropzone ${dragging ? "dragging" : ""}`}
            onDragOver={e => { e.preventDefault(); setDragging(true); }}
            onDragLeave={() => setDragging(false)}
            onDrop={onDrop}
            onClick={() => fileRef.current.click()}
          >
            <div className="drop-icon">📄</div>
            <div className="drop-text">Drop PDF receipts here or <span className="drop-link">browse files</span></div>
            <div className="drop-hint">Hotel folios, fuel receipts, car rentals, taxis — digital or scanned PDFs</div>
            <input ref={fileRef} type="file" accept=".pdf" multiple hidden onChange={e => addFiles(e.target.files)} />
          </div>

          {files.length > 0 && (
            <div className="file-list">
              {files.map((f, i) => (
                <div key={i} className="file-chip">
                  <span className="file-icon">📑</span>
                  <span className="file-name">{f.name}</span>
                  <span className="file-size">{(f.size / 1024).toFixed(0)} KB</span>
                  <button className="chip-remove" onClick={() => setFiles(p => p.filter((_, idx) => idx !== i))}>✕</button>
                </div>
              ))}
            </div>
          )}

          {error && <div className="error-msg">{error}</div>}

          <button className="btn-primary" onClick={extract} disabled={status === STATUS.EXTRACTING || !files.length}>
            {status === STATUS.EXTRACTING
              ? <><span className="spinner" /> Scanning receipts…</>
              : "Scan & Extract Data"}
          </button>
        </section>

        {/* Step 3 */}
        {(status === STATUS.READY || status === STATUS.GENERATING) && (
          <section className="card">
            <div className="step-label">
              <span className="step-num">03</span> Review & Edit
              <div className="badges">
                <span className="item-count">{items.length} items · €{total.toFixed(2)}</span>
                {scannedCount > 0 && (
                  <span className="scan-warning" title="OCR on scanned receipts may need corrections">
                    ⚠ {scannedCount} scanned — check carefully
                  </span>
                )}
              </div>
            </div>

            <div className="table-wrap">
              <table>
                <thead>
                  <tr>
                    <th></th>
                    <th>Date</th>
                    <th>Description</th>
                    <th>Receipt No.</th>
                    <th>Currency</th>
                    <th>Amount</th>
                    <th>EUR</th>
                    <th>Source</th>
                    <th></th>
                  </tr>
                </thead>
                <tbody>
                  {items.map(it => (
                    <tr key={it.id} className={it.scanned ? "row-scanned" : ""}>
                      <td>
                        <span className="type-dot" title={it.scanned ? "Scanned (OCR)" : "Digital PDF"}>
                          {it.scanned ? "🔍" : "📄"}
                        </span>
                      </td>
                      <td><input className="cell-input" value={it.date} onChange={e => updateItem(it.id, "date", e.target.value)} /></td>
                      <td><input className="cell-input wide" value={it.description} onChange={e => updateItem(it.id, "description", e.target.value)} /></td>
                      <td><input className="cell-input narrow" value={it.receipt_no || ""} onChange={e => updateItem(it.id, "receipt_no", e.target.value)} /></td>
                      <td>
                        <select className="cell-select" value={it.currency} onChange={e => updateItem(it.id, "currency", e.target.value)}>
                          {["EUR","USD","GBP","DKK","CHF","SEK","NOK","PLN","CZK"].map(c => <option key={c}>{c}</option>)}
                        </select>
                      </td>
                      <td><input className="cell-input narrow" type="number" step="0.01" value={it.value_in_currency} onChange={e => updateItem(it.id, "value_in_currency", e.target.value)} /></td>
                      <td><input className="cell-input narrow" type="number" step="0.01" value={it.value_in_eur} onChange={e => updateItem(it.id, "value_in_eur", e.target.value)} /></td>
                      <td><span className="source-badge">{it.source_file}</span></td>
                      <td><button className="row-remove" onClick={() => removeItem(it.id)}>✕</button></td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>

            <div className="table-actions">
              <button className="btn-ghost" onClick={addRow}>+ Add row</button>
              <div className="total-line">Total: <strong>€{total.toFixed(2)}</strong></div>
            </div>

            <button className="btn-primary btn-green" onClick={generate} disabled={status === STATUS.GENERATING}>
              {status === STATUS.GENERATING
                ? <><span className="spinner" /> Generating Excel…</>
                : "⬇ Download Expense Report (.xlsx)"}
            </button>
          </section>
        )}
      </main>
    </div>
  );
}
