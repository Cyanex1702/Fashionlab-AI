"use client";

import { useEffect, useMemo, useState } from "react";
import { branchGeneration, createProject, duplicateGeneration, getJob, getProjectGenerations, getProjects, projectAssetUrl, recipeUrl, reproduceGeneration } from "@/lib/api";
import type { Project, ProjectGeneration } from "@/lib/types";
import { DownloadIcon, FolderIcon, RefreshIcon, SparkIcon } from "./icons";

export function ProjectsWorkspace() {
  const [projects, setProjects] = useState<Project[]>([]);
  const [activeId, setActiveId] = useState<string | null>(null);
  const [generations, setGenerations] = useState<ProjectGeneration[]>([]);
  const [name, setName] = useState("");
  const [selected, setSelected] = useState<string[]>([]);
  const [message, setMessage] = useState<string | null>(null);

  async function refreshProjects(preferred?: string) {
    const payload = await getProjects();
    setProjects(payload.projects);
    const next = preferred ?? activeId ?? payload.projects[0]?.id ?? null;
    setActiveId(next);
    if (next) setGenerations((await getProjectGenerations(next)).generations); else setGenerations([]);
  }
  useEffect(() => { void refreshProjects().catch((e) => setMessage(String(e))); }, []);
  useEffect(() => { if (activeId) void getProjectGenerations(activeId).then((x) => setGenerations(x.generations)).catch((e) => setMessage(String(e))); }, [activeId]);

  const active = useMemo(() => projects.find((p) => p.id === activeId) ?? null, [projects, activeId]);

  async function addProject() {
    if (!name.trim()) return;
    try {
      const project = await createProject(name.trim());
      setName("");
      await refreshProjects(project.id);
      setMessage("Project created");
    } catch (e) { setMessage(e instanceof Error ? e.message : "Could not create project"); }
  }
  async function waitFor(jobId: string) {
    for (let i = 0; i < 3600; i += 1) {
      const job = await getJob(jobId);
      if (["completed", "failed", "cancelled"].includes(job.status)) return job;
      await new Promise((resolve) => window.setTimeout(resolve, 500));
    }
    throw new Error("Generation did not finish in time");
  }
  async function action(kind: "reproduce" | "duplicate" | "branch", generation: ProjectGeneration) {
    if (!activeId) return;
    setMessage(`${kind}…`);
    try {
      if (kind === "duplicate") await duplicateGeneration(activeId, generation.id);
      else {
        const job = kind === "reproduce"
          ? await reproduceGeneration(activeId, generation.id)
          : await branchGeneration(activeId, generation.id, { label: "Branch", quality: "high" });
        const finished = await waitFor(job.id);
        if (finished.status !== "completed") throw new Error(finished.error?.message ?? `Generation ${finished.status}`);
      }
      await refreshProjects(activeId);
      setMessage(`${kind} complete`);
    } catch (error) { setMessage(error instanceof Error ? error.message : `${kind} failed`); }
  }

  return (
    <div className="projects-layout">
      <aside className="card projects-sidebar">
        <div className="card-header"><div><span className="eyebrow">Library</span><h2>Projects</h2></div></div>
        <div className="project-create"><input value={name} onChange={(e) => setName(e.target.value)} placeholder="New project name" /><button className="button primary" onClick={addProject} type="button">Create</button></div>
        <div className="project-list">{projects.map((project) => <button key={project.id} type="button" className={activeId === project.id ? "selected" : ""} onClick={() => setActiveId(project.id)}><FolderIcon /><span><strong>{project.name}</strong><small>{project.generation_count} generations</small></span></button>)}</div>
      </aside>
      <section className="card project-history">
        <div className="card-header"><div><span className="eyebrow">History</span><h2>{active?.name ?? "Choose a project"}</h2></div>{message && <span className="badge">{message}</span>}</div>
        {!active ? <div className="empty-row"><FolderIcon /><div><strong>No project selected</strong><span>Create one to persist future try-on generations.</span></div></div> : generations.length === 0 ? <div className="empty-row"><SparkIcon /><div><strong>No generations yet</strong><span>Select this project in Try On and generate your first result.</span></div></div> : <div className="generation-grid">{generations.map((generation) => {
          const output = generation.outputs[0];
          const checked = selected.includes(generation.id);
          return <article className={`generation-card ${checked ? "selected" : ""}`} key={generation.id}>
            <button className="generation-preview" type="button" onClick={() => setSelected((current) => checked ? current.filter((id) => id !== generation.id) : [...current.slice(-1), generation.id])}>{output ? <img src={projectAssetUrl(output.thumbnail_url)} alt="Generation thumbnail" /> : null}<span>{generation.branch_label ?? (generation.reproduced_from ? "Reproduced" : generation.duplicated_from ? "Duplicate" : "Generation")}</span></button>
            <div className="generation-copy"><strong>{generation.provider_id}</strong><small>{new Date(generation.created_at).toLocaleString()}</small><small>Seed {String(generation.request.seed ?? "random")}</small></div>
            <div className="generation-actions"><button type="button" onClick={() => action("reproduce", generation)}><RefreshIcon /> Reproduce</button><button type="button" onClick={() => action("branch", generation)}>Branch</button><button type="button" onClick={() => action("duplicate", generation)}>Duplicate</button><a href={recipeUrl(active.id, generation.id)} download><DownloadIcon /> Recipe</a></div>
          </article>;
        })}</div>}
        {selected.length === 2 && <div className="compare-tray"><strong>Compare selected generations</strong><div>{selected.map((id) => { const g = generations.find((item) => item.id === id); const o = g?.outputs[0]; return o ? <img key={id} src={projectAssetUrl(o.url)} alt="Comparison result" /> : null; })}</div></div>}
      </section>
    </div>
  );
}
