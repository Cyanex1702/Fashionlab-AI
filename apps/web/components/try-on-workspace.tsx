"use client";

import { selectedWardrobe, wardrobeFile } from "@/lib/wardrobe-handoff";
import { useEffect, useMemo, useState } from "react";
import { cancelJob, evaluateQuality, getJob, getModels, getProjects, getQualityEvaluators, outputUrl, repairQuality, submitTryOn } from "@/lib/api";
import { formatBytes, formatSeconds, titleCase } from "@/lib/format";
import type { Job, ModelDiagnostic, Project, QualityEvaluateResponse, QualityEvaluatorDiagnostic } from "@/lib/types";
import { AlertIcon, CheckIcon, CloseIcon, DownloadIcon, RefreshIcon, SparkIcon } from "./icons";
import { BeforeAfter } from "./before-after";
import { UploadDropzone } from "./upload-dropzone";

const terminal = new Set(["completed", "failed", "cancelled"]);

function filePreview(file: File | null): string | null {
  return file ? URL.createObjectURL(file) : null;
}

export function TryOnWorkspace() {
  const [person, setPerson] = useState<File | null>(null);
  const [garment, setGarment] = useState<File | null>(null);
  const [models, setModels] = useState<ModelDiagnostic[]>([]);
  const [projects, setProjects] = useState<Project[]>([]);
  const [projectId, setProjectId] = useState("");
  const [category, setCategory] = useState("top");
  const [model, setModel] = useState("auto");
  const [quality, setQuality] = useState("fast");
  const [variations, setVariations] = useState(1);
  const [seed, setSeed] = useState<string>("");
  const [autoFallback, setAutoFallback] = useState(false);
  const [job, setJob] = useState<Job | null>(null);
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [selectedOutput, setSelectedOutput] = useState(0);
  const [personPreview, setPersonPreview] = useState<string | null>(null);
  const [qualityEvaluators, setQualityEvaluators] = useState<QualityEvaluatorDiagnostic[]>([]);
  const [qualityEvaluator, setQualityEvaluator] = useState("auto");
  const [qualityReview, setQualityReview] = useState<QualityEvaluateResponse | null>(null);
  const [qualityBusy, setQualityBusy] = useState(false);
  const [repairJob, setRepairJob] = useState<Job | null>(null);

  useEffect(() => {
    let active = true;
    const id = selectedWardrobe();
    if (id) void wardrobeFile(id).then((file) => { if (active) setGarment(file); }).catch((e) => { if (active) setError(String(e)); });
    return () => { active = false; };
  }, []);
  useEffect(() => {
    void getModels().then((payload) => setModels(payload.models)).catch(() => undefined);
    void getProjects().then((payload) => setProjects(payload.projects)).catch(() => undefined);
    void getQualityEvaluators().then((payload) => setQualityEvaluators(payload.evaluators)).catch(() => undefined);
  }, []);
  useEffect(() => {
    if (!person) { setPersonPreview(null); return; }
    const url = filePreview(person);
    setPersonPreview(url);
    return () => { if (url) URL.revokeObjectURL(url); };
  }, [person]);

  useEffect(() => {
    if (!job || terminal.has(job.status)) return;
    let active = true;
    const timer = window.setInterval(async () => {
      try {
        const next = await getJob(job.id);
        if (!active) return;
        setJob(next);
        if (next.status === "completed") setSelectedOutput(0);
      } catch (pollError) {
        if (active) setError(pollError instanceof Error ? pollError.message : "Could not refresh job status");
      }
    }, 900);
    return () => { active = false; window.clearInterval(timer); };
  }, [job?.id, job?.status]);

  useEffect(() => {
    if (!repairJob || terminal.has(repairJob.status)) return;
    let active = true;
    const timer = window.setInterval(async () => {
      try {
        const next = await getJob(repairJob.id);
        if (active) setRepairJob(next);
      } catch (pollError) {
        if (active) setError(pollError instanceof Error ? pollError.message : "Could not refresh repair job");
      }
    }, 900);
    return () => { active = false; window.clearInterval(timer); };
  }, [repairJob?.id, repairJob?.status]);

  useEffect(() => {
    setQualityReview(null);
    setRepairJob(null);
  }, [job?.id, selectedOutput]);

  const selectedModel = useMemo(() => models.find((item) => item.id === model), [model, models]);
  const maxVariations = model === "auto" ? 4 : selectedModel?.max_variations ?? 4;
  const result = job?.result;
  const outputs = result?.outputs ?? [];
  const currentOutput = outputs[selectedOutput];
  const busy = submitting || (!!job && !terminal.has(job.status));
  const ready = Boolean(person && garment && !busy);

  async function generate() {
    if (!person || !garment) return;
    setError(null);
    setSubmitting(true);
    setJob(null);
    setSelectedOutput(0);
    try {
      const data = new FormData();
      data.append("person", person);
      data.append("garment", garment);
      data.append("category", category);
      data.append("model", model);
      data.append("quality", quality);
      if (model === "catvton") { data.append("width", "384"); data.append("height", "512"); data.append("precision", "fp32"); }
      data.append("variations", String(variations));
      data.append("optimization_profile", "auto");
      data.append("auto_recovery", "true");
      data.append("auto_fallback", String(autoFallback));
      if (projectId) data.append("project_id", projectId);
      if (seed.trim()) data.append("seed", seed.trim());
      const next = await submitTryOn(data);
      setJob(next);
    } catch (submitError) {
      setError(submitError instanceof Error ? submitError.message : "Generation request failed");
    } finally {
      setSubmitting(false);
    }
  }

  async function resultFile(): Promise<File> {
    if (!job || !currentOutput) throw new Error("No completed result is selected");
    const response = await fetch(outputUrl(job.id, currentOutput.index), { cache: "no-store" });
    if (!response.ok) throw new Error("Could not read the generated result");
    return new File([await response.blob()], "result.png", { type: "image/png" });
  }

  async function runQualityEvaluation() {
    if (!person || !garment || !job || !currentOutput) return;
    setQualityBusy(true);
    setError(null);
    try {
      const data = new FormData();
      data.append("person", person);
      data.append("garment", garment);
      data.append("result", await resultFile());
      data.append("evaluator", qualityEvaluator);
      setQualityReview(await evaluateQuality(data));
    } catch (qualityError) {
      setError(qualityError instanceof Error ? qualityError.message : "Quality evaluation failed");
    } finally {
      setQualityBusy(false);
    }
  }

  async function runAutoRepair() {
    if (!person || !garment || !job || !currentOutput || !qualityReview) return;
    setQualityBusy(true);
    setError(null);
    try {
      const data = new FormData();
      data.append("person", person);
      data.append("garment", garment);
      data.append("result", await resultFile());
      data.append("evaluator", qualityEvaluator);
      data.append("model", "auto");
      data.append("quality", "balanced");
      setRepairJob(await repairQuality(data));
    } catch (repairError) {
      setError(repairError instanceof Error ? repairError.message : "Auto Repair failed to start");
    } finally {
      setQualityBusy(false);
    }
  }

  async function stop() {
    if (!job) return;
    try { setJob(await cancelJob(job.id)); } catch (cancelError) { setError(cancelError instanceof Error ? cancelError.message : "Cancellation failed"); }
  }

  return (
    <>
      <div className="tryon-grid">
        <section className="tryon-inputs">
          <div className="upload-pair">
            <UploadDropzone label="Person" title="Add a person photo" hint="Full or three-quarter body works best" value={person} onChange={setPerson} />
            <UploadDropzone label="Garment" title="Add a garment" hint="Flat-lay or product image · PNG, JPG, WebP" value={garment} onChange={setGarment} />
          </div>

          <div className="control-card card">
            <div className="control-grid">
              <div className="field"><label htmlFor="category">Category</label><select id="category" value={category} onChange={(e) => setCategory(e.target.value)}><option value="auto">Auto detect</option><option value="top">Top</option><option value="bottom">Bottom</option><option value="dress">Dress</option><option value="one_piece">One-piece</option><option value="jacket">Jacket</option><option value="coat">Coat</option></select></div>
              <div className="field"><label htmlFor="model">Model</label><select id="model" value={model} onChange={(e) => setModel(e.target.value)}><option value="auto">Auto · Recommended</option>{models.map((item) => <option value={item.id} key={item.id} disabled={!item.available}>{item.name}{!item.available ? " · unavailable" : ""}</option>)}</select></div>
              <div className="field"><label htmlFor="quality">Quality</label><select id="quality" value={quality} onChange={(e) => setQuality(e.target.value)}><option value="auto">Auto</option><option value="fast">Fast</option><option value="balanced">Balanced</option><option value="high">High</option><option value="ultra">Ultra</option></select></div>
              <div className="field"><label htmlFor="variations">Variations</label><select id="variations" value={variations} onChange={(e) => setVariations(Number(e.target.value))}>{[1,2,3,4].filter((count) => count <= maxVariations).map((count) => <option key={count} value={count}>{count}</option>)}</select></div>
              <div className="field"><label htmlFor="seed">Seed</label><input id="seed" type="number" min="0" placeholder="Random" value={seed} onChange={(e) => setSeed(e.target.value)} /><span className="field-hint">Leave blank for a new result each run.</span></div>
              <div className="field"><label htmlFor="project">Save to project</label><select id="project" value={projectId} onChange={(e) => setProjectId(e.target.value)}><option value="">Temporary only</option>{projects.map((item) => <option key={item.id} value={item.id}>{item.name}</option>)}</select><span className="field-hint">Projects keep inputs, outputs, recipes and history.</span></div>
              <div className="toggle-line advanced-toggle"><div className="toggle-copy"><strong>Automatic fallback</strong><small>Allow AUTO to switch model after recovery fails. You’ll be notified.</small></div><label className="switch"><input type="checkbox" checked={autoFallback} onChange={(e) => setAutoFallback(e.target.checked)} /><span /></label></div>
            </div>
          </div>

          {error && <div className="inline-alert error"><AlertIcon /><div><strong>Couldn’t generate</strong><span>{error}</span></div><button type="button" onClick={() => setError(null)} aria-label="Dismiss"><CloseIcon /></button></div>}

          <div className="generate-row">
            <div className="privacy-note"><CheckIcon /><span>Images stay on your configured FashionLab runtime.</span></div>
            {busy ? <button type="button" className="button danger" onClick={stop}><CloseIcon /> Cancel</button> : null}
            <button className="button primary generate-button" type="button" disabled={!ready} onClick={generate}><SparkIcon />{submitting ? "Submitting…" : "Generate Try-On"}</button>
          </div>
        </section>

        <aside className="result-panel card">
          <div className="result-topline">
            <div><span className="eyebrow">Result</span><h2>{job?.status === "completed" ? "Try-on ready" : "Preview"}</h2></div>
            {result?.provider && <span className="badge dark">{result.provider}</span>}
          </div>

          {!job && <div className="result-empty"><div className="result-empty-mark"><SparkIcon /></div><strong>Your result will appear here</strong><p>Add a person and garment, then generate. FashionLab keeps the original aspect ratio at the core boundary.</p></div>}

          {job && !terminal.has(job.status) && <div className="job-progress"><div className="progress-orbit"><span>{Math.round(job.progress * 100)}%</span></div><strong>{job.message ?? titleCase(job.status)}</strong><p>{titleCase(job.status).replace("Model", "model")}</p><div className="progress-track"><span style={{ width: `${Math.max(3, job.progress * 100)}%` }} /></div></div>}

          {job?.status === "failed" && <div className="result-state failed"><AlertIcon /><strong>{job.error?.type ?? "Generation failed"}</strong><p>{job.error?.message ?? "The provider could not complete this request."}</p><button className="button" type="button" onClick={() => setJob(null)}><RefreshIcon /> Try again</button></div>}
          {job?.status === "cancelled" && <div className="result-state"><CloseIcon /><strong>Generation cancelled</strong><p>{job.message}</p><button className="button" type="button" onClick={() => setJob(null)}>Reset</button></div>}

          {job?.status === "completed" && result && currentOutput && personPreview && (
            <div className="completed-result">
              <BeforeAfter before={personPreview} after={outputUrl(job.id, currentOutput.index)} />
              {outputs.length > 1 && <div className="variation-strip">{outputs.map((output, index) => <button type="button" className={selectedOutput === index ? "selected" : ""} key={output.index} onClick={() => setSelectedOutput(index)}><img src={outputUrl(job.id, output.index)} alt={`Variation ${index + 1}`} /><span>{index + 1}</span></button>)}</div>}
              <div className="result-actions"><a className="button primary" href={outputUrl(job.id, currentOutput.index)} download={currentOutput.filename}><DownloadIcon /> Download</a><button className="button" type="button" onClick={generate}><RefreshIcon /> Regenerate</button></div>
              {result.warnings.length > 0 && <div className="warning-list">{result.warnings.map((warning, index) => <div key={`${warning}-${index}`}><AlertIcon /><span>{warning}</span></div>)}</div>}
              <div className="result-metrics"><div><span>Total time</span><strong>{formatSeconds(result.metrics.total_seconds)}</strong></div><div><span>Peak VRAM</span><strong>{formatBytes(result.metrics.peak_vram_bytes)}</strong></div><div><span>Seed</span><strong>{currentOutput.seed ?? "—"}</strong></div></div>
              <div className="control-card card quality-card">
                <div className="result-topline"><div><span className="eyebrow">Quality critic</span><h3>Assistive review</h3></div>{qualityReview && <span className="badge">{titleCase(qualityReview.evaluation.assessment)}</span>}</div>
                <div className="field"><label htmlFor="quality-evaluator">Evaluator</label><select id="quality-evaluator" value={qualityEvaluator} onChange={(e) => setQualityEvaluator(e.target.value)}><option value="auto">Auto · lightweight heuristic</option>{qualityEvaluators.filter((item) => item.id !== "local-heuristic-v1").map((item) => <option key={item.id} value={item.id} disabled={!item.available}>{item.id}{item.semantic ? " · semantic" : ""}{!item.available ? " · unavailable" : ""}</option>)}</select><span className="field-hint">Estimates are review aids, not objective quality scores.</span></div>
                <div className="result-actions"><button className="button" type="button" onClick={runQualityEvaluation} disabled={qualityBusy}>{qualityBusy ? "Reviewing…" : "Evaluate Result"}</button>{qualityReview?.repair_plan.recommended && <button className="button primary" type="button" onClick={runAutoRepair} disabled={qualityBusy || (!!repairJob && !terminal.has(repairJob.status))}><SparkIcon /> Auto Repair</button>}</div>
                {qualityReview && <div className="warning-list">{qualityReview.evaluation.signals.filter((signal) => signal.status !== "ok").map((signal) => <div key={signal.metric}><AlertIcon /><span><strong>{titleCase(signal.metric)}</strong> · {signal.message}</span></div>)}</div>}
                {repairJob && !terminal.has(repairJob.status) && <div className="progress-track"><span style={{ width: `${Math.max(4, repairJob.progress * 100)}%` }} /></div>}
                {repairJob?.status === "completed" && repairJob.result?.outputs?.[0] && <div><p className="field-hint">Auto Repair created a separate result. The original above was not overwritten.</p><div className="result-actions"><a className="button primary" href={outputUrl(repairJob.id, repairJob.result.outputs[0].index)} download>Download repaired result</a></div></div>}
                {repairJob?.status === "failed" && <div className="inline-alert error"><AlertIcon /><div><strong>Repair failed</strong><span>{repairJob.error?.message ?? "The image-edit provider could not complete the repair."}</span></div></div>}
              </div>
            </div>
          )}
        </aside>
      </div>
    </>
  );
}
