"use client";

import { selectedWardrobe, wardrobeFile } from "@/lib/wardrobe-handoff";
import { useEffect, useState } from "react";
import { garmentMaterial, garmentPattern, garmentRecolor, garmentRedesign, garmentSketchToFashion, getJob, outputUrl } from "@/lib/api";
import type { GarmentToolResponse, Job } from "@/lib/types";

const materials = ["cotton", "leather", "denim", "satin", "suede", "knit", "metallic"];

export function GarmentDesignWorkspace() {
  const [image, setImage] = useState<File | null>(null);
  const [pattern, setPattern] = useState<File | null>(null);
  const [sketch, setSketch] = useState<File | null>(null);
  const [patternScale, setPatternScale] = useState(1);
  const [patternRotation, setPatternRotation] = useState(0);
  const [patternX, setPatternX] = useState(0);
  const [patternY, setPatternY] = useState(0);
  const [patternOpacity, setPatternOpacity] = useState(0.72);
  const [result, setResult] = useState<GarmentToolResponse | null>(null);
  const [job, setJob] = useState<Job | null>(null);
  const [color, setColor] = useState("#1d3557");
  const [material, setMaterial] = useState("denim");
  const [prompt, setPrompt] = useState("Change the garment to an oversized cream varsity jacket with dark green embroidery while preserving its construction.");
  const [error, setError] = useState<string | null>(null);
  const [preview, setPreview] = useState<string | null>(null);
  useEffect(() => {
    if (!image) { setPreview(null); return; }
    const url = URL.createObjectURL(image);
    setPreview(url);
    return () => URL.revokeObjectURL(url);
  }, [image]);

  useEffect(() => {
    let active = true;
    const id = selectedWardrobe();
    if (id) void wardrobeFile(id).then((file) => { if (active) setImage(file); }).catch((e) => { if (active) setError(String(e)); });
    return () => { active = false; };
  }, []);
  useEffect(() => { if (!job || ["completed", "failed", "cancelled"].includes(job.status)) return; const timer = window.setInterval(async () => { try { setJob(await getJob(job.id)); } catch {} }, 900); return () => window.clearInterval(timer); }, [job]);

  async function runLocal(kind: "recolor" | "material" | "pattern") {
    if (!image) return;
    try { setError(null); const data = new FormData(); data.append("image", image); let next;
      if (kind === "recolor") { data.append("color_hex", color); next = await garmentRecolor(data); }
      else if (kind === "material") { data.append("material", material); next = await garmentMaterial(data); }
      else { if (!pattern) throw new Error("Choose a pattern image first."); data.append("pattern", pattern); data.append("scale", String(patternScale)); data.append("rotation", String(patternRotation)); data.append("position_x", String(patternX)); data.append("position_y", String(patternY)); data.append("opacity", String(patternOpacity)); next = await garmentPattern(data); }
      setResult(next);
    } catch (err) { setError(err instanceof Error ? err.message : "Garment tool failed"); }
  }

  async function redesign() { if (!image) return; try { const data = new FormData(); data.append("image", image); data.append("prompt", prompt); data.append("model", "auto"); data.append("quality", "auto"); setJob(await garmentRedesign(data)); setError(null); } catch (err) { setError(err instanceof Error ? err.message : "Could not queue redesign"); } }
  async function sketchToFashion() { if (!sketch) return; try { const data = new FormData(); data.append("sketch", sketch); data.append("prompt", prompt); data.append("model", "auto"); data.append("quality", "auto"); setJob(await garmentSketchToFashion(data)); setError(null); } catch (err) { setError(err instanceof Error ? err.message : "Could not queue sketch visualization"); } }
  const aiOutput = job?.status === "completed" && job.result?.outputs?.length ? outputUrl(job.id, job.result.outputs[0].index) : null;

  return <div><div className="page-heading"><div><span className="eyebrow">CREATE · MILESTONE 17</span><h1>Garment Design Tools</h1><p>Recolor, visualize materials, apply patterns, or route text-guided redesign through an installed image-editing model.</p></div></div>
    {error && <div className="inline-alert error"><div><strong>Design tool error</strong><span>{error}</span></div></div>}
    <div className="design-grid">
      <div className="card"><div className="card-header"><div><h2>Source garment</h2><p>PNG, JPEG or WebP. Local tools do not upload data outside FashionLab.</p></div></div><div className="card-body form-stack"><input type="file" accept="image/png,image/jpeg,image/webp" onChange={(e) => setImage(e.target.files?.[0] ?? null)}/>{preview ? <img className="design-preview" src={preview} alt="Garment preview"/> : <div className="empty-panel">Choose a garment image</div>}</div></div>
      <div className="card"><div className="card-header"><div><h2>Local edits</h2><p>Construction-preserving visual tools; material mode is not physical simulation.</p></div></div><div className="card-body form-stack"><div className="field"><label>Colorway</label><input type="color" value={color} onChange={(e) => setColor(e.target.value)}/><button className="button" onClick={() => void runLocal("recolor")}>Apply Colorway</button></div><div className="field"><label>Material visualization</label><select value={material} onChange={(e) => setMaterial(e.target.value)}>{materials.map((value) => <option value={value} key={value}>{value}</option>)}</select><button className="button" onClick={() => void runLocal("material")}>Visualize Material</button></div><div className="field"><label>Pattern image</label><input type="file" accept="image/*" onChange={(e) => setPattern(e.target.files?.[0] ?? null)}/><div className="mini-grid"><input type="number" min="0.1" step="0.1" value={patternScale} onChange={(e) => setPatternScale(Number(e.target.value))} title="Scale"/><input type="number" step="1" value={patternRotation} onChange={(e) => setPatternRotation(Number(e.target.value))} title="Rotation"/><input type="number" step="1" value={patternX} onChange={(e) => setPatternX(Number(e.target.value))} title="X offset"/><input type="number" step="1" value={patternY} onChange={(e) => setPatternY(Number(e.target.value))} title="Y offset"/><input type="number" min="0" max="1" step="0.05" value={patternOpacity} onChange={(e) => setPatternOpacity(Number(e.target.value))} title="Opacity"/></div><button className="button" onClick={() => void runLocal("pattern")}>Apply Repeating Pattern</button></div></div></div>
      <div className="card"><div className="card-header"><div><h2>Text-guided redesign</h2><p>Requires an installed IMAGE_EDITING provider such as Qwen Image Edit 2509.</p></div></div><div className="card-body form-stack"><div className="field"><label>Direction</label><textarea value={prompt} onChange={(e) => setPrompt(e.target.value)} rows={6}/></div><button className="button primary" disabled={!image || !!(job && !["completed","failed","cancelled"].includes(job.status))} onClick={() => void redesign()}>{job && !["completed","failed","cancelled"].includes(job.status) ? `Working · ${Math.round(job.progress*100)}%` : "Generate Redesign"}</button><div className="field"><label>Sketch to fashion</label><input type="file" accept="image/*" onChange={(e) => setSketch(e.target.files?.[0] ?? null)}/></div><button className="button" disabled={!sketch || !!(job && !["completed","failed","cancelled"].includes(job.status))} onClick={() => void sketchToFashion()}>Visualize Sketch</button>{job?.status === "failed" && <small className="danger-text">{job.error?.message ?? "Generation failed"}</small>}</div></div>
      <div className="card"><div className="card-header"><div><h2>Result</h2><p>Favorite results can be saved into Wardrobe in a later workflow pass.</p></div></div><div className="card-body">{aiOutput ? <img className="design-preview" src={aiOutput} alt="AI redesign"/> : result ? <><img className="design-preview" src={result.image} alt="Garment edit result"/>{result.warnings.map((warning) => <p className="field-hint" key={warning}>{warning}</p>)}</> : <div className="empty-panel">Run a garment tool to preview the result.</div>}</div></div>
    </div>
  </div>;
}
