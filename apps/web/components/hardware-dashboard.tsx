"use client";

import { useEffect, useMemo, useState } from "react";
import { getHardware, getWorkers } from "@/lib/api";
import { titleCase, valueOrDash } from "@/lib/format";
import type { HardwareResponse, WorkersResponse } from "@/lib/types";
import { CpuIcon, DatabaseIcon, MemoryIcon, RefreshIcon, ServerIcon } from "./icons";

function number(value: unknown): number | null { return typeof value === "number" && Number.isFinite(value) ? value : null; }
function record(value: unknown): Record<string, unknown> { return value && typeof value === "object" && !Array.isArray(value) ? value as Record<string, unknown> : {}; }
function records(value: unknown): Record<string, unknown>[] { return Array.isArray(value) ? value.filter((item): item is Record<string, unknown> => Boolean(item) && typeof item === "object" && !Array.isArray(item)) : []; }

export function HardwareDashboard() {
  const [payload, setPayload] = useState<HardwareResponse | null>(null);
  const [workers, setWorkers] = useState<WorkersResponse | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);

  async function refresh() {
    setLoading(true); setError(null);
    try {
      const [hardware, workerState] = await Promise.all([getHardware(), getWorkers()]);
      setPayload(hardware); setWorkers(workerState);
    } catch (caught) { setError(caught instanceof Error ? caught.message : "Hardware scan failed"); } finally { setLoading(false); }
  }
  useEffect(() => { void refresh(); }, []);

  const hw = payload?.hardware ?? {};
  const rec = payload?.recommendation ?? {};
  const cpu = record(hw.cpu); const memory = record(hw.memory); const storage = record(hw.storage); const runtime = record(hw.runtime);
  const accelerators = records(hw.accelerators);
  const primary = useMemo(() => accelerators.find((item) => item.backend === hw.preferred_backend) ?? accelerators[0], [accelerators, hw.preferred_backend]);

  if (loading && !payload) return <div className="card loading-panel"><div><div className="spinner" style={{margin:"0 auto 10px"}} /><span>Reading local hardware…</span></div></div>;
  if (error && !payload) return <div className="card error-panel"><div><p>{error}</p><button className="button" onClick={refresh}><RefreshIcon /> Retry</button></div></div>;

  const totalRam = number(memory.total_gb); const freeRam = number(memory.available_gb); const totalStorage = number(storage.total_gb); const freeStorage = number(storage.free_gb);
  return (
    <div className="hardware-stack">
      <div className="hardware-hero card">
        <div className="hardware-hero-main">
          <span className="hero-icon"><CpuIcon /></span>
          <div><span className="eyebrow">Preferred compute</span><h2>{primary ? valueOrDash(primary.name) : "CPU fallback"}</h2><p>{primary ? `${String(primary.manufacturer ?? "Accelerator")} · ${String(primary.backend ?? "").toUpperCase()}` : `${valueOrDash(cpu.model)} · ${valueOrDash(cpu.architecture)}`}</p></div>
        </div>
        <div className="hardware-hero-side"><span className="badge good">{titleCase(String(rec.optimization_profile ?? "auto"))}</span><strong>{valueOrDash(rec.resolution)}</strong><small>Recommended resolution</small></div>
      </div>

      <div className="stat-grid">
        <div className="stat-card card"><span className="stat-icon"><MemoryIcon /></span><div><small>System memory</small><strong>{totalRam !== null ? `${totalRam.toFixed(1)} GB` : "—"}</strong><p>{freeRam !== null ? `${freeRam.toFixed(1)} GB available` : "Availability unknown"}</p></div></div>
        <div className="stat-card card"><span className="stat-icon"><DatabaseIcon /></span><div><small>Storage</small><strong>{freeStorage !== null ? `${freeStorage.toFixed(0)} GB free` : "—"}</strong><p>{totalStorage !== null ? `${totalStorage.toFixed(0)} GB total` : valueOrDash(storage.path)}</p></div></div>
        <div className="stat-card card"><span className="stat-icon"><ServerIcon /></span><div><small>Runtime</small><strong>{valueOrDash(runtime.pytorch) === "—" ? "Core only" : `PyTorch ${valueOrDash(runtime.pytorch)}`}</strong><p>Python {valueOrDash(runtime.python)}</p></div></div>
        <div className="stat-card card"><span className="stat-icon"><CpuIcon /></span><div><small>Precision</small><strong>{String(rec.precision ?? "fp32").toUpperCase()}</strong><p>{rec.cpu_offload ? "CPU offload recommended" : "No offload recommended"}</p></div></div>
      </div>

      <div className="two-column">
        <section className="card">
          <div className="card-header"><div><h2>Accelerators</h2><p>Detected devices and runtime availability</p></div><button className="button" onClick={refresh} disabled={loading}><RefreshIcon /> Refresh</button></div>
          <div className="device-list">
            {accelerators.length === 0 ? <div className="empty-row"><CpuIcon /><div><strong>No accelerator runtime available</strong><span>FashionLab will use the CPU fallback.</span></div></div> : accelerators.map((device, index) => (
              <div className="device-row" key={`${String(device.backend)}-${index}`}>
                <span className="device-icon"><CpuIcon /></span>
                <div className="device-main"><strong>{valueOrDash(device.name)}</strong><span>{String(device.manufacturer ?? "Unknown")} · {String(device.backend ?? "").toUpperCase()}</span></div>
                <div className="device-meta"><strong>{number(device.total_memory_gb) !== null ? `${number(device.total_memory_gb)?.toFixed(1)} GB` : "Unified / unknown"}</strong><span>{Array.isArray(device.supported_precisions) ? device.supported_precisions.map(String).join(" · ").toUpperCase() : ""}</span></div>
                <span className={`badge ${device.runtime_available ? "good" : "warn"}`}>{device.runtime_available ? "Runtime ready" : "Detected only"}</span>
              </div>
            ))}
          </div>
        </section>

        <section className="card">
          <div className="card-header"><div><h2>AUTO recommendation</h2><p>Model-agnostic baseline from this machine</p></div></div>
          <div className="recommendation-grid">
            {["optimization_profile", "resolution", "precision", "batch_size", "cpu_offload", "torch_compile"].map((key) => <div key={key}><span>{titleCase(key)}</span><strong>{valueOrDash(rec[key])}</strong></div>)}
          </div>
          {Array.isArray(rec.notes) && rec.notes.length > 0 && <div className="note-list">{rec.notes.map((note, index) => <p key={`${String(note)}-${index}`}>{String(note)}</p>)}</div>}
        </section>
      </div>

      <section className="card">
        <div className="card-header"><div><h2>Inference workers</h2><p>{workers?.mode === "multi_gpu" ? "One worker per accelerator" : "Single-worker execution"}</p></div></div>
        <div className="device-list">
          {(workers?.workers ?? []).map((worker) => (
            <div className="device-row" key={worker.id}>
              <span className="device-icon"><ServerIcon /></span>
              <div className="device-main"><strong>{worker.name ?? worker.id}</strong><span>{worker.id} · {worker.device}</span></div>
              <div className="device-meta"><strong>{worker.active_job_id ? "Busy" : "Ready"}</strong><span>{worker.queued_jobs} queued{worker.loaded_models?.length ? ` · ${worker.loaded_models.join(", ")}` : ""}</span></div>
              <span className={`badge ${worker.alive ? "good" : "warn"}`}>{worker.alive ? "Worker alive" : "Worker offline"}</span>
            </div>
          ))}
        </div>
      </section>

      <section className="card">
        <div className="card-header"><div><h2>Workload suitability</h2><p>Baseline guidance—not a model-specific guarantee</p></div></div>
        <div className="suitability-grid">{Object.entries(record(rec.suitability)).map(([key, value]) => <div key={key}><span>{titleCase(key)}</span><strong className={String(value).includes("Excellent") || String(value) === "Good" ? "positive" : String(value).includes("Not") ? "negative" : ""}>{String(value)}</strong></div>)}</div>
      </section>
    </div>
  );
}
