"use client";

import { useEffect, useMemo, useState } from "react";
import { batchCsvUrl, cancelBatch, getBatch, getBatches, submitBatch, submitBatchCsv } from "@/lib/api";
import type { BatchRun } from "@/lib/types";

const TERMINAL = new Set(["completed", "partial_failed", "failed", "cancelled"]);

export function BatchWorkspace() {
  const [people, setPeople] = useState<File[]>([]);
  const [garments, setGarments] = useState<File[]>([]);
  const [mode, setMode] = useState("many_people_many_garments");
  const [category, setCategory] = useState("top");
  const [model, setModel] = useState("auto");
  const [quality, setQuality] = useState("auto");
  const [seed, setSeed] = useState("");
  const [run, setRun] = useState<BatchRun | null>(null);
  const [history, setHistory] = useState<BatchRun[]>([]);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const [csvFile, setCsvFile] = useState<File | null>(null);
  const [csvAssets, setCsvAssets] = useState<File[]>([]);

  useEffect(() => { void getBatches(8).then((data) => setHistory(data.batches)).catch(() => undefined); }, []);
  useEffect(() => {
    if (!run || TERMINAL.has(run.status)) return;
    const timer = window.setInterval(() => void getBatch(run.id).then(setRun).catch((e) => setError(String(e))), 1000);
    return () => window.clearInterval(timer);
  }, [run]);
  const completed = run?.counts.completed ?? 0;
  const progress = run ? Math.round(((completed + (run.counts.failed ?? 0) + (run.counts.cancelled ?? 0)) / Math.max(1, run.total)) * 100) : 0;
  const matrixSize = useMemo(() => {
    if (mode === "one_person_many_garments") return garments.length;
    if (mode === "many_people_one_garment") return people.length;
    if (mode === "paired") return Math.min(people.length, garments.length);
    return people.length * garments.length;
  }, [people, garments, mode]);

  async function startMatrix() {
    const data = new FormData();
    people.forEach((file) => data.append("persons", file));
    garments.forEach((file) => data.append("garments", file));
    data.append("person_names", JSON.stringify(people.map((file) => file.name)));
    data.append("garment_names", JSON.stringify(garments.map((file) => file.name)));
    data.append("mode", mode); data.append("category", category); data.append("model", model); data.append("quality", quality);
    if (seed) data.append("seed", seed);
    try { setBusy(true); setError(null); setRun(await submitBatch(data)); }
    catch (e) { setError(e instanceof Error ? e.message : String(e)); }
    finally { setBusy(false); }
  }

  async function startCsv() {
    if (!csvFile) return;
    const data = new FormData(); data.append("manifest", csvFile);
    csvAssets.forEach((file) => data.append("assets", file)); data.append("asset_names", JSON.stringify(csvAssets.map((file) => file.name)));
    try { setBusy(true); setError(null); setRun(await submitBatchCsv(data)); }
    catch (e) { setError(e instanceof Error ? e.message : String(e)); }
    finally { setBusy(false); }
  }

  return <div>
    <div className="page-heading"><div><span className="eyebrow">LAB · BATCH / ECOMMERCE</span><h1>Batch generation without babysitting every job.</h1><p>Expand people × garments into independent jobs, distribute them across available workers, keep per-item failures visible, and export the run as CSV.</p></div><span className="badge">Milestone 24</span></div>
    {error && <div className="inline-alert error"><div><strong>Batch error</strong><span>{error}</span></div></div>}
    <div className="two-column-grid">
      <section className="card"><div className="card-header"><div><h2>Matrix batch</h2><p>One×many, many×one, paired, or full Cartesian ecommerce expansion.</p></div></div><div className="card-body form-stack">
        <div className="field"><label>People</label><input type="file" accept="image/*" multiple onChange={(e) => setPeople(Array.from(e.target.files ?? []))}/><span className="field-hint">{people.length} selected</span></div>
        <div className="field"><label>Garments</label><input type="file" accept="image/*" multiple onChange={(e) => setGarments(Array.from(e.target.files ?? []))}/><span className="field-hint">{garments.length} selected</span></div>
        <div className="field-grid"><div className="field"><label>Mode</label><select value={mode} onChange={(e) => setMode(e.target.value)}><option value="many_people_many_garments">Many people × many garments</option><option value="one_person_many_garments">1 person × many garments</option><option value="many_people_one_garment">Many people × 1 garment</option><option value="paired">Paired rows</option></select></div><div className="field"><label>Category</label><select value={category} onChange={(e) => setCategory(e.target.value)}><option value="top">Top</option><option value="bottom">Bottom</option><option value="dress">Dress</option><option value="jacket">Jacket</option><option value="coat">Coat</option></select></div></div>
        <div className="field-grid"><div className="field"><label>Model</label><input value={model} onChange={(e) => setModel(e.target.value)}/></div><div className="field"><label>Quality</label><select value={quality} onChange={(e) => setQuality(e.target.value)}><option value="auto">Auto</option><option value="fast">Fast</option><option value="balanced">Balanced</option><option value="high">High</option></select></div></div>
        <div className="field"><label>Base seed</label><input inputMode="numeric" value={seed} onChange={(e) => setSeed(e.target.value)} placeholder="Random"/><span className="field-hint">Planned jobs: {matrixSize}. Seed increments per item when provided.</span></div>
        <button className="button primary" disabled={busy || !people.length || !garments.length} onClick={() => void startMatrix()}>{busy ? "Submitting…" : "Run Batch"}</button>
      </div></section>
      <section className="card"><div className="card-header"><div><h2>CSV manifest</h2><p>Columns: person, garment, category; optional model, quality, seed, variations, output_name.</p></div></div><div className="card-body form-stack">
        <div className="field"><label>Manifest CSV</label><input type="file" accept=".csv,text/csv" onChange={(e) => setCsvFile(e.target.files?.[0] ?? null)}/></div>
        <div className="field"><label>Referenced image assets</label><input type="file" accept="image/*" multiple onChange={(e) => setCsvAssets(Array.from(e.target.files ?? []))}/><span className="field-hint">CSV uses uploaded file basenames; server paths are never trusted.</span></div>
        <button className="button" disabled={busy || !csvFile || !csvAssets.length} onClick={() => void startCsv()}>Import & Run CSV</button>
        <div className="empty-panel">Batch child jobs reuse the existing worker queue, so multi-GPU servers distribute them automatically.</div>
      </div></section>
    </div>
    {run && <section className="card"><div className="card-header"><div><h2>Run {run.id.slice(0,8)}</h2><p>{run.status.replaceAll("_", " ")} · {completed}/{run.total} completed</p></div><div className="button-row"><a className="button" href={batchCsvUrl(run.id)}>Export CSV</a>{!TERMINAL.has(run.status) && <button className="button danger" onClick={() => void cancelBatch(run.id).then(setRun)}>Cancel</button>}</div></div><div className="card-body"><div className="batch-progress"><span style={{width: `${progress}%`}}/></div><div className="batch-table"><div className="batch-row batch-head"><span>Person</span><span>Garment</span><span>Status</span><span>Worker</span><span>Output</span></div>{run.items.map((item) => <div className="batch-row" key={item.id}><span>{item.person_name}</span><span>{item.garment_name}</span><span><b>{item.status}</b>{item.error?.message && <small>{item.error.message}</small>}</span><span>{item.worker_id ?? "—"}<small>{item.device ?? ""}</small></span><span>{item.outputs.map((url, i) => <a className="text-link" href={`/fashionlab-api${url}`} key={url}>Download {i+1}</a>)}</span></div>)}</div></div></section>}
    {!run && history.length > 0 && <section className="card"><div className="card-header"><div><h2>Recent batches</h2><p>Persistent local batch records.</p></div></div><div className="card-body tag-row">{history.map((item) => <button className="button" key={item.id} onClick={() => setRun(item)}>{item.id.slice(0,8)} · {item.status} · {item.total}</button>)}</div></section>}
  </div>;
}
