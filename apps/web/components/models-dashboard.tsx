"use client";

import { useEffect, useState } from "react";
import { getModels } from "@/lib/api";
import { titleCase } from "@/lib/format";
import type { ModelDiagnostic } from "@/lib/types";
import { FlaskIcon, RefreshIcon, ShieldIcon } from "./icons";

export function ModelsDashboard() {
  const [models, setModels] = useState<ModelDiagnostic[]>([]); const [loading, setLoading] = useState(true); const [error, setError] = useState<string | null>(null);
  async function refresh() { setLoading(true); setError(null); try { setModels((await getModels()).models); } catch (caught) { setError(caught instanceof Error ? caught.message : "Could not load models"); } finally { setLoading(false); } }
  useEffect(() => { void refresh(); }, []);
  if (loading && models.length === 0) return <div className="card loading-panel"><div><div className="spinner" style={{margin:"0 auto 10px"}} />Loading provider registry…</div></div>;
  if (error && models.length === 0) return <div className="card error-panel"><div><p>{error}</p><button className="button" onClick={refresh}><RefreshIcon /> Retry</button></div></div>;
  return (
    <div className="models-stack">
      <div className="model-summary-row">
        <div className="summary-box card"><span>{models.length}</span><div><strong>Built-in providers</strong><small>Registered without loading model weights</small></div></div>
        <div className="summary-box card"><span>{models.filter((model) => model.available).length}</span><div><strong>Runtime available</strong><small>Eligible for explicit selection / AUTO</small></div></div>
        <div className="summary-box card"><span>{models.filter((model) => model.commercial_use === true).length}</span><div><strong>Commercial-use signal</strong><small>Based only on known upstream metadata</small></div></div>
      </div>
      <section className="card">
        <div className="card-header"><div><h2>Virtual try-on providers</h2><p>Capabilities activate or disable UI behavior automatically.</p></div><button className="button" onClick={refresh} disabled={loading}><RefreshIcon /> Refresh</button></div>
        <div className="model-table">
          <div className="model-table-head"><span>Provider</span><span>Status</span><span>Memory</span><span>License</span><span>Capabilities</span></div>
          {models.map((model) => <div className="model-row" key={model.id}>
            <div className="model-name"><span className="model-icon"><FlaskIcon /></span><div><strong>{model.name}</strong><span>{model.id} · {titleCase(model.maturity)}</span></div></div>
            <div><span className={`badge ${model.available ? "good" : "warn"}`}>{model.available ? model.loaded ? "Loaded" : "Available" : "Runtime missing"}</span>{model.availability_reason && <small className="cell-note">{model.availability_reason}</small>}</div>
            <div className="model-memory"><strong>{model.recommended_vram_gb ? `${model.recommended_vram_gb} GB` : "—"}</strong><span>recommended{model.min_vram_gb ? ` · ${model.min_vram_gb} GB min` : ""}</span></div>
            <div className="model-license"><span><ShieldIcon />{model.license ?? "Unknown"}</span><small>{model.commercial_use === true ? "Commercial use indicated" : model.commercial_use === false ? "Non-commercial / restricted" : "Review upstream terms"}</small></div>
            <div className="capability-wrap">{model.garment_categories.slice(0, 5).map((category) => <span className="badge" key={category}>{titleCase(category)}</span>)}{model.garment_categories.length > 5 && <span className="badge">+{model.garment_categories.length - 5}</span>}<small>{model.max_variations} variation{model.max_variations === 1 ? "" : "s"} · {model.native_layering ? `Native outfit layering · up to ${model.max_garments} garments · ` : "Single-garment VTON · "}{model.supported_precisions.map((item) => item.toUpperCase()).join(" / ") || "Auto precision"}</small></div>
          </div>)}
        </div>
      </section>
      <div className="models-note card"><ShieldIcon /><div><strong>Model management stays explicit.</strong><p>This page reports registered runtime providers. Installing, updating, rolling back, or inspecting Hugging Face snapshots remains in <code>fashionlab models</code> in the current UI; the UI does not silently download or execute third-party Python.</p></div></div>
    </div>
  );
}
