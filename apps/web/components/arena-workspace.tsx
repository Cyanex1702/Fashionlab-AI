"use client";

import { useEffect, useMemo, useState } from "react";
import { arenaOutputUrl, getJob, getModels, getQualityEvaluators, rankArena, revealArena, submitArena } from "@/lib/api";
import { formatBytes, formatSeconds, titleCase } from "@/lib/format";
import type { ArenaRun, Job, ModelDiagnostic, QualityEvaluatorDiagnostic } from "@/lib/types";
import { AlertIcon, CheckIcon, SparkIcon } from "./icons";
import { UploadDropzone } from "./upload-dropzone";

const terminal = new Set(["completed", "failed", "cancelled"]);

export function ArenaWorkspace() {
  const [person, setPerson] = useState<File | null>(null);
  const [garment, setGarment] = useState<File | null>(null);
  const [models, setModels] = useState<ModelDiagnostic[]>([]);
  const [selected, setSelected] = useState<string[]>([]);
  const [evaluators, setEvaluators] = useState<QualityEvaluatorDiagnostic[]>([]);
  const [evaluator, setEvaluator] = useState("auto");
  const [category, setCategory] = useState("top");
  const [quality, setQuality] = useState("balanced");
  const [seed, setSeed] = useState("");
  const [blind, setBlind] = useState(true);
  const [job, setJob] = useState<Job | null>(null);
  const [arena, setArena] = useState<ArenaRun | null>(null);
  const [ranking, setRanking] = useState<string[]>([]);
  const [reveal, setReveal] = useState<Record<string, string> | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    void getModels().then((payload) => {
      const tryon = payload.models.filter((item) => item.task === "virtual_tryon");
      setModels(tryon);
      setSelected(tryon.filter((item) => item.available).slice(0, 2).map((item) => item.id));
    }).catch(() => undefined);
    void getQualityEvaluators().then((payload) => setEvaluators(payload.evaluators)).catch(() => undefined);
  }, []);

  useEffect(() => {
    if (!job || terminal.has(job.status)) return;
    let active = true;
    const timer = window.setInterval(async () => {
      try {
        const next = await getJob(job.id);
        if (!active) return;
        setJob(next);
        if (next.status === "completed" && next.result?.arena) {
          setArena(next.result.arena);
          setRanking(next.result.arena.ranking ?? []);
        }
      } catch (pollError) {
        if (active) setError(pollError instanceof Error ? pollError.message : "Could not refresh Arena job");
      }
    }, 900);
    return () => { active = false; window.clearInterval(timer); };
  }, [job?.id, job?.status]);

  const eligible = useMemo(() => models.filter((item) => item.available), [models]);
  const busy = !!job && !terminal.has(job.status);

  function toggleModel(id: string) {
    setSelected((current) => current.includes(id) ? current.filter((value) => value !== id) : [...current, id]);
  }

  async function run() {
    if (!person || !garment || selected.length < 2) return;
    setError(null); setArena(null); setRanking([]); setReveal(null);
    const data = new FormData();
    data.append("person", person); data.append("garment", garment);
    data.append("providers", selected.join(",")); data.append("category", category);
    data.append("quality", quality); data.append("evaluator", evaluator); data.append("blind", String(blind));
    if (seed.trim()) data.append("seed", seed.trim());
    try { setJob(await submitArena(data)); }
    catch (submitError) { setError(submitError instanceof Error ? submitError.message : "Arena request failed"); }
  }

  function chooseRank(label: string) {
    setRanking((current) => current.includes(label) ? current.filter((value) => value !== label) : [...current, label]);
  }

  async function saveRanking() {
    if (!arena) return;
    try { setArena(await rankArena(arena.id, ranking)); }
    catch (rankError) { setError(rankError instanceof Error ? rankError.message : "Could not save ranking"); }
  }

  async function revealModels() {
    if (!arena) return;
    try { setReveal((await revealArena(arena.id)).mapping); }
    catch (revealError) { setError(revealError instanceof Error ? revealError.message : "Could not reveal models"); }
  }

  return (
    <div className="project-layout">
      <section className="card control-card">
        <div className="upload-pair">
          <UploadDropzone label="Person" title="Add the comparison person" hint="The exact same input is sent to every candidate" value={person} onChange={setPerson} />
          <UploadDropzone label="Garment" title="Add the comparison garment" hint="Use one garment reference for the entire Arena run" value={garment} onChange={setGarment} />
        </div>
        <div className="control-grid">
          <div className="field"><label>Models</label><div className="warning-list">{eligible.map((item) => <label key={item.id} className="toggle-line"><span><strong>{item.name}</strong><small>{item.id} · {item.recommended_vram_gb ?? "?"} GB recommended</small></span><input type="checkbox" checked={selected.includes(item.id)} onChange={() => toggleModel(item.id)} /></label>)}</div><span className="field-hint">Select at least two. Failed/incompatible models remain visible in the run.</span></div>
          <div className="field"><label>Category</label><select value={category} onChange={(e) => setCategory(e.target.value)}><option value="top">Top</option><option value="bottom">Bottom</option><option value="dress">Dress</option><option value="one_piece">One-piece</option><option value="jacket">Jacket</option><option value="coat">Coat</option></select></div>
          <div className="field"><label>Quality intent</label><select value={quality} onChange={(e) => setQuality(e.target.value)}><option value="fast">Fast</option><option value="balanced">Balanced</option><option value="high">High</option></select></div>
          <div className="field"><label>Seed</label><input type="number" min="0" placeholder="Shared random seed" value={seed} onChange={(e) => setSeed(e.target.value)} /></div>
          <div className="field"><label>Quality evaluator</label><select value={evaluator} onChange={(e) => setEvaluator(e.target.value)}><option value="auto">Auto · local heuristic</option>{evaluators.filter((item) => item.id !== "local-heuristic-v1").map((item) => <option key={item.id} value={item.id} disabled={!item.available}>{item.id}{item.semantic ? " · semantic" : ""}{!item.available ? " · unavailable" : ""}</option>)}</select></div>
          <label className="toggle-line"><span><strong>Blind comparison</strong><small>Hide provider names until you reveal the mapping.</small></span><input type="checkbox" checked={blind} onChange={(e) => setBlind(e.target.checked)} /></label>
        </div>
        {error && <div className="inline-alert error"><AlertIcon /><div><strong>Arena issue</strong><span>{error}</span></div></div>}
        {busy && <div><p>{job?.message ?? titleCase(job?.status ?? "queued")}</p><div className="progress-track"><span style={{ width: `${Math.max(3, (job?.progress ?? 0) * 100)}%` }} /></div></div>}
        <div className="generate-row"><div className="privacy-note"><CheckIcon /><span>Arena outputs are stored locally under FashionLab data.</span></div><button className="button primary" type="button" disabled={!person || !garment || selected.length < 2 || busy} onClick={run}><SparkIcon /> Run Arena</button></div>
      </section>

      {arena && <section className="card control-card">
        <div className="result-topline"><div><span className="eyebrow">Arena {arena.id.slice(0, 8)}</span><h2>Blind comparison</h2><p>Shared seed {arena.seed} · {titleCase(arena.category)} · {titleCase(arena.quality)}</p></div><button className="button" type="button" onClick={revealModels}>Reveal models</button></div>
        <div className="model-grid">{arena.candidates.map((candidate) => {
          const rank = ranking.indexOf(candidate.blind_label);
          const evaluation = candidate.evaluation as { assessment?: string } | null;
          return <article className="model-card" key={candidate.blind_label}>
            <div className="model-card-head"><div><span className="eyebrow">Candidate {candidate.blind_label}</span><h3>{reveal?.[candidate.blind_label] ?? candidate.provider_id ?? `Model ${candidate.blind_label}`}</h3></div><span className={`badge ${candidate.status === "completed" ? "" : "danger"}`}>{candidate.status}</span></div>
            {candidate.status === "completed" ? <img src={arenaOutputUrl(arena.id, candidate.blind_label)} alt={`Arena candidate ${candidate.blind_label}`} style={{ width: "100%", borderRadius: 12 }} /> : <div className="inline-alert error"><AlertIcon /><div><strong>{candidate.error?.type ?? "Failed"}</strong><span>{candidate.error?.message ?? "Provider did not complete."}</span></div></div>}
            <div className="result-metrics"><div><span>Time</span><strong>{formatSeconds(candidate.generation_seconds)}</strong></div><div><span>Peak VRAM</span><strong>{formatBytes(candidate.peak_vram_bytes)}</strong></div><div><span>Review</span><strong>{titleCase(evaluation?.assessment ?? "—")}</strong></div></div>
            {candidate.status === "completed" && <button className="button" type="button" onClick={() => chooseRank(candidate.blind_label)}>{rank >= 0 ? `Ranked #${rank + 1}` : "Add to ranking"}</button>}
          </article>;
        })}</div>
        <div className="generate-row"><span className="field-hint">Ranking: {ranking.length ? ranking.join(" → ") : "Choose candidates in preference order."}</span><button className="button primary" type="button" onClick={saveRanking} disabled={ranking.length !== arena.candidates.filter((item) => item.status === "completed").length}>Save blind ranking</button></div>
        <div className="warning-list">{arena.notes.map((note) => <div key={note}><AlertIcon /><span>{note}</span></div>)}</div>
      </section>}
    </div>
  );
}
