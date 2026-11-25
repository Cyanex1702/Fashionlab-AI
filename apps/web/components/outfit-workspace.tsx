"use client";

import { selectedWardrobe, wardrobeFile } from "@/lib/wardrobe-handoff";
import { useEffect, useState } from "react";
import { getJob, getOutfitCapabilities, outputUrl, submitOutfit } from "@/lib/api";
import type { Job, OutfitCapabilities } from "@/lib/types";

type LayerRow = { slot: string; category: string; file: File | null };
const initial: LayerRow[] = [
  { slot: "base_top", category: "top", file: null },
  { slot: "bottom", category: "bottom", file: null },
  { slot: "outerwear", category: "jacket", file: null },
];
const terminal = new Set(["completed", "failed", "cancelled"]);

export function OutfitWorkspace() {
  const [person, setPerson] = useState<File | null>(null);
  const [layers, setLayers] = useState(initial);
  const [caps, setCaps] = useState<OutfitCapabilities | null>(null);
  const [strategy, setStrategy] = useState("sequential_preview");
  const [model, setModel] = useState("auto");
  const [quality, setQuality] = useState("auto");
  const [seed, setSeed] = useState("");
  const [job, setJob] = useState<Job | null>(null);
  const [error, setError] = useState<string | null>(null);
  useEffect(() => {
    let active = true;
    const id = selectedWardrobe();
    if (id) void wardrobeFile(id).then((file) => { if (active) setLayers((rows) => rows.map((row,index) => index === 0 ? {...row,file} : row)); }).catch((e) => { if (active) setError(String(e)); });
    return () => { active = false; };
  }, []);
  useEffect(() => { void getOutfitCapabilities().then(setCaps).catch((e) => setError(String(e))); }, []);
  useEffect(() => {
    if (!job || terminal.has(job.status)) return;
    const timer = window.setInterval(() => void getJob(job.id).then(setJob).catch((e) => setError(String(e))), 1000);
    return () => window.clearInterval(timer);
  }, [job]);
  const selected = layers.filter((item) => item.file);
  async function generate() {
    if (!person || selected.length < 2) return;
    const data = new FormData(); data.append("person", person);
    selected.forEach((item) => data.append("garments", item.file as File));
    data.append("slots", selected.map((item) => item.slot).join(",")); data.append("categories", selected.map((item) => item.category).join(","));
    data.append("strategy", strategy); data.append("model", model); data.append("quality", quality); if (seed) data.append("seed", seed);
    data.append("allow_sequential_preview", String(strategy !== "native"));
    try { setError(null); setJob(await submitOutfit(data)); } catch (e) { setError(e instanceof Error ? e.message : String(e)); }
  }
  const outputs = job?.result?.outputs ?? [];
  const finalIndex = typeof job?.result?.metadata?.final_output_index === "number" ? job.result.metadata.final_output_index as number : Math.max(0, outputs.length - 1);
  return <div>
    <div className="page-heading"><div><span className="eyebrow">WARDROBE · OUTFIT COMPOSER</span><h1>Build a layered outfit, capability first.</h1><p>Native multi-item providers are used only when they explicitly declare layering support. Sequential preview is experimental and only exposes garment categories supported by installed VTON adapters.</p></div><span className="badge">Milestone 25</span></div>
    {error && <div className="inline-alert error"><div><strong>Outfit error</strong><span>{error}</span></div></div>}
    {caps && !caps.native_available && <div className="inline-alert"><div><strong>No native multi-garment provider installed</strong><span>Current built-ins are single-garment VTON adapters. Sequential preview applies each layer in order and may accumulate identity/detail drift.</span></div></div>}
    <div className="two-column-grid"><section className="card"><div className="card-header"><div><h2>Outfit layers</h2><p>Two to eight unique slots.</p></div></div><div className="card-body form-stack">
      <div className="field"><label>Person</label><input type="file" accept="image/*" onChange={(e) => setPerson(e.target.files?.[0] ?? null)}/></div>
      {layers.map((row, index) => <div className="outfit-layer" key={index}><div className="field"><label>Slot</label><select value={row.slot} onChange={(e) => setLayers((old) => old.map((item,i) => i===index ? {...item, slot:e.target.value}:item))}><option value="one_piece">One-piece</option><option value="base_top">Base top</option><option value="bottom">Bottom</option><option value="outerwear">Outerwear</option><option value="shoes">Shoes</option><option value="bag">Bag</option><option value="accessory">Accessory</option></select></div><div className="field"><label>Category</label><select value={row.category} onChange={(e) => setLayers((old) => old.map((item,i) => i===index ? {...item, category:e.target.value}:item))}><option value="top" disabled={!!caps && !caps.sequential_categories.includes("top")}>Top</option><option value="bottom" disabled={!!caps && !caps.sequential_categories.includes("bottom")}>Bottom</option><option value="dress" disabled={!!caps && !caps.sequential_categories.includes("dress")}>Dress</option><option value="jacket" disabled={!!caps && !caps.sequential_categories.includes("jacket")}>Jacket</option><option value="coat" disabled={!!caps && !caps.sequential_categories.includes("coat")}>Coat</option><option value="shoes" disabled={!!caps && !caps.sequential_categories.includes("shoes")}>Shoes</option><option value="bag" disabled={!!caps && !caps.sequential_categories.includes("bag")}>Bag</option><option value="accessory" disabled={!!caps && !caps.sequential_categories.includes("accessory")}>Accessory</option></select></div><div className="field"><label>Garment</label><input type="file" accept="image/*" onChange={(e) => setLayers((old) => old.map((item,i) => i===index ? {...item, file:e.target.files?.[0] ?? null}:item))}/></div></div>)}
      {layers.length < 8 && <button className="button" onClick={() => setLayers((old) => [...old, {slot:"accessory",category:"accessory",file:null}])}>Add layer</button>}
      <div className="field-grid"><div className="field"><label>Strategy</label><select value={strategy} onChange={(e) => setStrategy(e.target.value)}><option value="sequential_preview">Sequential preview · experimental</option><option value="native" disabled={!caps?.native_available}>Native layering</option><option value="auto">Auto · native first</option></select></div><div className="field"><label>Model</label><input value={model} onChange={(e) => setModel(e.target.value)}/></div></div>
      <div className="field-grid"><div className="field"><label>Quality</label><select value={quality} onChange={(e) => setQuality(e.target.value)}><option value="auto">Auto</option><option value="fast">Fast</option><option value="balanced">Balanced</option><option value="high">High</option></select></div><div className="field"><label>Seed</label><input value={seed} onChange={(e) => setSeed(e.target.value)} placeholder="Random"/></div></div>
      <button className="button primary" disabled={!person || selected.length < 2 || (!!job && !terminal.has(job.status))} onClick={() => void generate()}>Compose Outfit</button>
    </div></section>
    <section className="card"><div className="card-header"><div><h2>Preview</h2><p>{job ? `${job.status} · ${Math.round(job.progress*100)}%` : "Layered result and intermediate stages."}</p></div></div><div className="card-body">{outputs.length ? <><img className="design-preview" src={outputUrl(job!.id, finalIndex)} alt="Final outfit preview"/><div className="variation-strip">{outputs.map((item, index) => <a href={outputUrl(job!.id,index)} key={item.filename}><img src={outputUrl(job!.id,index)} alt={`Outfit stage ${index+1}`}/></a>)}</div>{job?.result?.warnings.map((warning) => <p className="field-hint" key={warning}>{warning}</p>)}</> : <div className="empty-panel">Choose at least two garment layers and generate a preview.</div>}</div></section></div>
  </div>;
}
