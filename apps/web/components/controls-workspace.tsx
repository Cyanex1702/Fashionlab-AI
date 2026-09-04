"use client";

import { useEffect, useMemo, useRef, useState } from "react";
import { autoSelectMask, getModels, getProcessors, parseHuman, processControl } from "@/lib/api";
import type { ControlProcessorDiagnostic, HumanParsingResponse, ModelDiagnostic } from "@/lib/types";

type BrushMode = "add" | "remove";
type StackItem = {
  id: string;
  type: string;
  processorId: string;
  image: string;
  enabled: boolean;
  strength: number;
  start: number;
  end: number;
};

function MaskCanvas({ source }: { source: string | null }) {
  const ref = useRef<HTMLCanvasElement | null>(null);
  const [mode, setMode] = useState<BrushMode>("add");
  const [size, setSize] = useState(28);
  const [history, setHistory] = useState<string[]>([]);
  const [historyIndex, setHistoryIndex] = useState(-1);
  const drawing = useRef(false);
  const previous = useRef<{ x: number; y: number } | null>(null);

  const loadDataUrl = (value: string) => {
    const canvas = ref.current;
    if (!canvas) return;
    const image = new Image();
    image.onload = () => {
      canvas.width = image.naturalWidth;
      canvas.height = image.naturalHeight;
      const ctx = canvas.getContext("2d");
      if (!ctx) return;
      ctx.clearRect(0, 0, canvas.width, canvas.height);
      ctx.drawImage(image, 0, 0);
    };
    image.src = value;
  };

  useEffect(() => {
    if (!source) return;
    loadDataUrl(source);
    setHistory([source]);
    setHistoryIndex(0);
  }, [source]);

  const point = (event: React.PointerEvent<HTMLCanvasElement>) => {
    const canvas = event.currentTarget;
    const rect = canvas.getBoundingClientRect();
    return {
      x: ((event.clientX - rect.left) / rect.width) * canvas.width,
      y: ((event.clientY - rect.top) / rect.height) * canvas.height,
    };
  };

  const draw = (event: React.PointerEvent<HTMLCanvasElement>) => {
    if (!drawing.current) return;
    const canvas = ref.current;
    const ctx = canvas?.getContext("2d");
    if (!canvas || !ctx) return;
    const next = point(event);
    const last = previous.current ?? next;
    ctx.strokeStyle = mode === "add" ? "white" : "black";
    ctx.fillStyle = ctx.strokeStyle;
    ctx.lineWidth = size;
    ctx.lineCap = "round";
    ctx.lineJoin = "round";
    ctx.beginPath();
    ctx.moveTo(last.x, last.y);
    ctx.lineTo(next.x, next.y);
    ctx.stroke();
    previous.current = next;
  };

  const commit = () => {
    const canvas = ref.current;
    if (!canvas) return;
    const snapshot = canvas.toDataURL("image/png");
    const next = history.slice(0, historyIndex + 1);
    next.push(snapshot);
    setHistory(next.slice(-50));
    setHistoryIndex(Math.min(next.length - 1, 49));
  };

  const restore = (index: number) => {
    if (index < 0 || index >= history.length) return;
    setHistoryIndex(index);
    loadDataUrl(history[index]);
  };

  return (
    <div className="mask-editor-card">
      <div className="mask-toolbar">
        <div className="segmented-control">
          <button className={mode === "add" ? "active" : ""} onClick={() => setMode("add")} type="button">Brush Add</button>
          <button className={mode === "remove" ? "active" : ""} onClick={() => setMode("remove")} type="button">Brush Remove / Eraser</button>
        </div>
        <label className="compact-field">Brush <input type="range" min="4" max="80" value={size} onChange={(e) => setSize(Number(e.target.value))} /><span>{size}px</span></label>
        <button className="secondary-button" disabled={historyIndex <= 0} onClick={() => restore(historyIndex - 1)} type="button">Undo</button>
        <button className="secondary-button" disabled={historyIndex < 0 || historyIndex >= history.length - 1} onClick={() => restore(historyIndex + 1)} type="button">Redo</button>
        <button className="secondary-button" disabled={!source} onClick={() => restore(0)} type="button">Reset</button>
        <button className="secondary-button" disabled={!source} onClick={() => { const canvas = ref.current; if (!canvas) return; const link = document.createElement("a"); link.href = canvas.toDataURL("image/png"); link.download = "fashionlab-mask.png"; link.click(); }} type="button">Download Mask</button>
      </div>
      <div className="mask-canvas-wrap">
        {source ? (
          <canvas
            ref={ref}
            onPointerDown={(event) => { drawing.current = true; previous.current = point(event); event.currentTarget.setPointerCapture(event.pointerId); draw(event); }}
            onPointerMove={draw}
            onPointerUp={() => { if (drawing.current) commit(); drawing.current = false; previous.current = null; }}
            onPointerCancel={() => { drawing.current = false; previous.current = null; }}
          />
        ) : <div className="empty-preview">Auto Select a garment region to start editing.</div>}
      </div>
    </div>
  );
}

export function ControlsWorkspace() {
  const [source, setSource] = useState<File | null>(null);
  const [parse, setParse] = useState<HumanParsingResponse | null>(null);
  const [selectedLabels, setSelectedLabels] = useState<string[]>(["Upper-clothes"]);
  const [mask, setMask] = useState<string | null>(null);
  const [protectFace, setProtectFace] = useState(true);
  const [protectHair, setProtectHair] = useState(true);
  const [protectHands, setProtectHands] = useState(true);
  const [protectBackground, setProtectBackground] = useState(true);
  const [expand, setExpand] = useState(0);
  const [contract, setContract] = useState(0);
  const [feather, setFeather] = useState(2);
  const [processors, setProcessors] = useState<ControlProcessorDiagnostic[]>([]);
  const [models, setModels] = useState<ModelDiagnostic[]>([]);
  const [providerId, setProviderId] = useState("auto");
  const [stack, setStack] = useState<StackItem[]>([]);
  const [busy, setBusy] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    void Promise.all([getProcessors(), getModels()]).then(([processorData, modelData]) => {
      setProcessors(processorData.controls);
      setModels(modelData.models);
    }).catch((reason) => setError(String(reason)));
  }, []);

  const sourcePreview = useMemo(() => source ? URL.createObjectURL(source) : null, [source]);
  useEffect(() => () => { if (sourcePreview) URL.revokeObjectURL(sourcePreview); }, [sourcePreview]);

  const analyze = async () => {
    if (!source) return;
    setBusy("Parsing human image"); setError(null);
    try {
      const result = await parseHuman(source);
      setParse(result);
      setMask(null);
      if (!selectedLabels.some((label) => result.labels.includes(label))) setSelectedLabels(["Upper-clothes"]);
    } catch (reason) { setError(reason instanceof Error ? reason.message : String(reason)); }
    finally { setBusy(null); }
  };

  const autoMask = async () => {
    if (!source || selectedLabels.length === 0) return;
    setBusy("Building protected mask"); setError(null);
    try {
      const result = await autoSelectMask(source, selectedLabels, {
        protect_face: protectFace, protect_hair: protectHair, protect_hands: protectHands,
        protect_background: protectBackground, expand, contract, feather,
      });
      setMask(result.mask);
    } catch (reason) { setError(reason instanceof Error ? reason.message : String(reason)); }
    finally { setBusy(null); }
  };

  const addGeneratedControl = async (processorId: string, file: File | null, label?: string) => {
    if (!file) return;
    setBusy(`Preparing ${label ?? processorId}`); setError(null);
    try {
      const result = await processControl(processorId, file);
      setStack((items) => [...items, {
        id: crypto.randomUUID(), type: result.type, processorId: result.processor_id, image: result.image,
        enabled: true, strength: result.type === "pose" ? 0.85 : 0.7, start: 0, end: 1,
      }]);
    } catch (reason) { setError(reason instanceof Error ? reason.message : String(reason)); }
    finally { setBusy(null); }
  };

  const addSegmentation = () => {
    if (!parse) return;
    setStack((items) => [...items, { id: crypto.randomUUID(), type: "segmentation", processorId: "segmentation-reference", image: parse.segmentation, enabled: true, strength: 0.7, start: 0, end: 1 }]);
  };

  const move = (index: number, delta: number) => {
    const target = index + delta;
    if (target < 0 || target >= stack.length) return;
    setStack((items) => { const next = [...items]; const [item] = next.splice(index, 1); next.splice(target, 0, item); return next; });
  };
  const patch = (index: number, next: Partial<StackItem>) => setStack((items) => items.map((item, i) => i === index ? { ...item, ...next } : item));

  const selectedProvider = models.find((model) => model.id === providerId);
  const unsupported = selectedProvider ? stack.filter((item) => item.enabled && !selectedProvider.controls.includes(item.type)) : [];
  const depthAvailable = processors.find((processor) => processor.id === "depth-anything-v2-small")?.available ?? false;

  return (
    <div className="workspace-page controls-page">
      <div className="page-heading">
        <div><span className="eyebrow">LAB · MILESTONES 12–13</span><h1>Parsing, Masks & Controls</h1><p>Inspect human regions, paint a protected edit mask, and build an ordered conditioning stack without coupling the workflow to one model.</p></div>
        <div className="lab-badge">Non-destructive</div>
      </div>

      {error && <div className="inline-alert error">{error}</div>}
      {busy && <div className="inline-alert">{busy}…</div>}

      <section className="control-lab-grid">
        <div className="studio-panel">
          <div className="panel-heading"><div><span>01</span><h2>Human Parser</h2></div><p>Original · segmentation · overlay</p></div>
          <label className="drop-zone compact-drop">
            <input type="file" accept="image/png,image/jpeg,image/webp" onChange={(e) => setSource(e.target.files?.[0] ?? null)} />
            {sourcePreview ? <img src={sourcePreview} alt="Selected person" /> : <div><strong>Upload person image</strong><small>EXIF-safe local preprocessing</small></div>}
          </label>
          <button className="primary-button" disabled={!source || Boolean(busy)} onClick={analyze} type="button">Analyze Human Regions</button>
          {parse && <div className="debug-preview-grid">
            <figure><img src={parse.original} alt="Original" /><figcaption>Original</figcaption></figure>
            <figure><img src={parse.segmentation} alt="Segmentation" /><figcaption>Segmentation</figcaption></figure>
            <figure><img src={parse.overlay} alt="Overlay" /><figcaption>Overlay</figcaption></figure>
          </div>}
        </div>

        <div className="studio-panel">
          <div className="panel-heading"><div><span>02</span><h2>Auto Select Mask</h2></div><p>Editable parser metadata, never objective truth</p></div>
          <div className="label-chip-grid">
            {(parse?.labels ?? ["Upper-clothes", "Pants", "Dress", "Skirt", "Bag", "Scarf"]).map((label) => (
              <label className={`label-chip ${selectedLabels.includes(label) ? "selected" : ""}`} key={label}>
                <input type="checkbox" checked={selectedLabels.includes(label)} onChange={(e) => setSelectedLabels((items) => e.target.checked ? [...items, label] : items.filter((item) => item !== label))} />{label}
              </label>
            ))}
          </div>
          <div className="protection-grid">
            <label><input type="checkbox" checked={protectFace} onChange={(e) => setProtectFace(e.target.checked)} /> Protect Face</label>
            <label><input type="checkbox" checked={protectHair} onChange={(e) => setProtectHair(e.target.checked)} /> Protect Hair</label>
            <label><input type="checkbox" checked={protectHands} onChange={(e) => setProtectHands(e.target.checked)} /> Protect Hands/Arms</label>
            <label><input type="checkbox" checked={protectBackground} onChange={(e) => setProtectBackground(e.target.checked)} /> Protect Background</label>
          </div>
          <div className="mask-adjust-grid">
            <label>Expand <input type="number" min="0" max="30" value={expand} onChange={(e) => setExpand(Number(e.target.value))} /></label>
            <label>Contract <input type="number" min="0" max="30" value={contract} onChange={(e) => setContract(Number(e.target.value))} /></label>
            <label>Feather <input type="number" min="0" max="30" step="0.5" value={feather} onChange={(e) => setFeather(Number(e.target.value))} /></label>
          </div>
          <button className="primary-button" disabled={!parse || selectedLabels.length === 0 || Boolean(busy)} onClick={autoMask} type="button">Auto Select</button>
          <MaskCanvas source={mask} />
        </div>
      </section>

      <section className="studio-panel control-stack-panel">
        <div className="panel-heading"><div><span>03</span><h2>Control Stack</h2></div><p>Reorder · enable · strength · guidance range</p></div>
        <div className="control-toolbar">
          <button className="secondary-button" disabled={!source || !depthAvailable || Boolean(busy)} onClick={() => void addGeneratedControl("depth-anything-v2-small", source, "Depth")} type="button">Generate Depth</button>
          <button className="secondary-button" disabled={!source || Boolean(busy)} onClick={() => void addGeneratedControl("pillow-edge", source, "Edges")} type="button">Generate Edges</button>
          <button className="secondary-button" disabled={!source || Boolean(busy)} onClick={() => void addGeneratedControl("pillow-sketch", source, "Sketch")} type="button">Generate Sketch</button>
          <button className="secondary-button" disabled={!parse} onClick={addSegmentation} type="button">Use Segmentation</button>
          <label className="file-button">Pose Reference<input type="file" accept="image/*" onChange={(e) => { const file = e.target.files?.[0] ?? null; if (file) void addGeneratedControl("pose-reference", file, "Pose"); }} /></label>
        </div>
        {!depthAvailable && <div className="inline-alert muted">Depth Anything V2 runtime is not installed. Install the optional FashionLab vision dependencies plus a compatible PyTorch build to enable depth generation.</div>}
        <div className="provider-compat-row">
          <label>Check compatibility with<select value={providerId} onChange={(e) => setProviderId(e.target.value)}><option value="auto">AUTO / future routed model</option>{models.map((model) => <option key={model.id} value={model.id}>{model.name}</option>)}</select></label>
          {selectedProvider && <span className={unsupported.length ? "compat-bad" : "compat-good"}>{unsupported.length ? `${unsupported.map((item) => item.type).join(", ")} unsupported by this provider` : "Current stack is capability-compatible"}</span>}
        </div>
        <div className="control-stack-list">
          {stack.length === 0 && <div className="empty-stack">No controls yet. Generate depth/edges/sketch, add parser segmentation, or upload a pose reference.</div>}
          {stack.map((item, index) => (
            <article className={`control-stack-item ${item.enabled ? "" : "disabled"}`} key={item.id}>
              <div className="control-order"><button type="button" onClick={() => move(index, -1)} disabled={index === 0}>↑</button><strong>{String(index + 1).padStart(2, "0")}</strong><button type="button" onClick={() => move(index, 1)} disabled={index === stack.length - 1}>↓</button></div>
              <img src={item.image} alt={`${item.type} control`} />
              <div className="control-fields">
                <div className="control-title"><label><input type="checkbox" checked={item.enabled} onChange={(e) => patch(index, { enabled: e.target.checked })} /> {item.type.toUpperCase()}</label><small>{item.processorId}</small></div>
                <label>Strength <input type="range" min="0" max="2" step="0.05" value={item.strength} onChange={(e) => patch(index, { strength: Number(e.target.value) })} /><b>{item.strength.toFixed(2)}</b></label>
                <div className="guidance-range"><label>Start <input type="number" min="0" max="1" step="0.05" value={item.start} onChange={(e) => patch(index, { start: Math.min(Number(e.target.value), item.end) })} /></label><label>End <input type="number" min="0" max="1" step="0.05" value={item.end} onChange={(e) => patch(index, { end: Math.max(Number(e.target.value), item.start) })} /></label></div>
              </div>
              <button className="remove-control" onClick={() => setStack((items) => items.filter((_, i) => i !== index))} type="button">Remove</button>
            </article>
          ))}
        </div>
        <details className="recipe-preview"><summary>Control metadata preview</summary><pre>{JSON.stringify(stack.map(({ type, enabled, strength, start, end, processorId }) => ({ type, enabled, strength, guidance_start: start, guidance_end: end, processor_id: processorId })), null, 2)}</pre></details>
      </section>
    </div>
  );
}
