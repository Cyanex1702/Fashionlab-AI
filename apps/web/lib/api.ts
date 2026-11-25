import type { ControlProcessResponse, ControlProcessorDiagnostic, GarmentToolResponse, HardwareResponse, Health, HumanParsingResponse, Job, ModelsResponse, PosePresetResponse, Project, ProjectGeneration, StudioPresets, StylingSuggestion, WardrobeItem } from "./types";

export const API_BASE = "/fashionlab-api/api/v1";

async function parseError(response: Response): Promise<Error> {
  let detail = `${response.status} ${response.statusText}`;
  try {
    const payload = (await response.json()) as { detail?: unknown };
    if (typeof payload.detail === "string") detail = payload.detail;
  } catch {
    // Keep HTTP status text when the body is not JSON.
  }
  return new Error(detail);
}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const response = await fetch(`${API_BASE}${path}`, {
    cache: "no-store",
    ...init,
  });
  if (!response.ok) throw await parseError(response);
  return (await response.json()) as T;
}

export function getHealth(): Promise<Health> {
  return request<Health>("/health");
}

export function getHardware(): Promise<HardwareResponse> {
  return request<HardwareResponse>("/hardware");
}

export function getWorkers(): Promise<import("./types").WorkersResponse> {
  return request<import("./types").WorkersResponse>("/workers");
}

export function getModels(): Promise<ModelsResponse> {
  return request<ModelsResponse>("/models");
}

export function getJobs(limit = 20): Promise<{ jobs: Job[] }> {
  return request<{ jobs: Job[] }>(`/jobs?limit=${limit}`);
}

export function getJob(id: string): Promise<Job> {
  return request<Job>(`/jobs/${encodeURIComponent(id)}`);
}

export function cancelJob(id: string): Promise<Job> {
  return request<Job>(`/jobs/${encodeURIComponent(id)}`, { method: "DELETE" });
}

export function submitTryOn(formData: FormData): Promise<Job> {
  return request<Job>("/tryon", { method: "POST", body: formData });
}

export function outputUrl(jobId: string, index: number): string {
  return `${API_BASE}/jobs/${encodeURIComponent(jobId)}/outputs/${index}`;
}

export function getProjects(): Promise<{ projects: Project[] }> { return request<{ projects: Project[] }>("/projects"); }
export function createProject(name: string, notes = ""): Promise<Project> { return request<Project>("/projects", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ name, notes }) }); }
export function getProjectGenerations(projectId: string): Promise<{ generations: ProjectGeneration[] }> { return request<{ generations: ProjectGeneration[] }>(`/projects/${encodeURIComponent(projectId)}/generations`); }
export function reproduceGeneration(projectId: string, generationId: string): Promise<Job> { return request<Job>(`/projects/${encodeURIComponent(projectId)}/generations/${encodeURIComponent(generationId)}/reproduce`, { method: "POST" }); }
export function duplicateGeneration(projectId: string, generationId: string): Promise<ProjectGeneration> { return request<ProjectGeneration>(`/projects/${encodeURIComponent(projectId)}/generations/${encodeURIComponent(generationId)}/duplicate`, { method: "POST" }); }
export function branchGeneration(projectId: string, generationId: string, payload: Record<string, unknown>): Promise<Job> { return request<Job>(`/projects/${encodeURIComponent(projectId)}/generations/${encodeURIComponent(generationId)}/branch`, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(payload) }); }
export function projectAssetUrl(path: string): string { return `/fashionlab-api${path}`; }
export function recipeUrl(projectId: string, generationId: string, format: "yaml" | "json" = "yaml"): string { return `${API_BASE}/projects/${encodeURIComponent(projectId)}/generations/${encodeURIComponent(generationId)}/recipe?format=${format}`; }


export function getProcessors(): Promise<{ human_parser: Record<string, unknown>; controls: ControlProcessorDiagnostic[] }> {
  return request<{ human_parser: Record<string, unknown>; controls: ControlProcessorDiagnostic[] }>("/processors");
}

export function parseHuman(image: File, device = "auto"): Promise<HumanParsingResponse> {
  const data = new FormData();
  data.append("image", image);
  data.append("device", device);
  return request<HumanParsingResponse>("/human-parsing", { method: "POST", body: data });
}

export function autoSelectMask(image: File, labels: string[], options: Record<string, string | number | boolean>): Promise<{ mask: string; labels: string[]; width: number; height: number }> {
  const data = new FormData();
  data.append("image", image);
  data.append("labels", labels.join(","));
  Object.entries(options).forEach(([key, value]) => data.append(key, String(value)));
  return request<{ mask: string; labels: string[]; width: number; height: number }>("/masks/auto-select", { method: "POST", body: data });
}

export function processControl(processorId: string, image: File, device = "auto"): Promise<ControlProcessResponse> {
  const data = new FormData();
  data.append("image", image);
  data.append("device", device);
  return request<ControlProcessResponse>(`/controls/${encodeURIComponent(processorId)}`, { method: "POST", body: data });
}


export function getWardrobe(query = ""): Promise<{ items: WardrobeItem[] }> {
  const suffix = query.trim() ? `?q=${encodeURIComponent(query.trim())}` : "";
  return request<{ items: WardrobeItem[] }>(`/wardrobe${suffix}`);
}

export function addWardrobeItem(data: FormData): Promise<WardrobeItem> { return request<WardrobeItem>("/wardrobe", { method: "POST", body: data }); }
export function deleteWardrobeItem(id: string): Promise<void> { return fetch(`${API_BASE}/wardrobe/${encodeURIComponent(id)}`, { method: "DELETE" }).then(async (response) => { if (!response.ok) throw await parseError(response); }); }
export function duplicateWardrobeItem(id: string): Promise<WardrobeItem> { return request<WardrobeItem>(`/wardrobe/${encodeURIComponent(id)}/duplicate`, { method: "POST" }); }
export function wardrobeStylist(text: string): Promise<StylingSuggestion> { return request<StylingSuggestion>("/wardrobe/stylist", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ request: text }) }); }
export function wardrobeAsset(path: string): string { return `/fashionlab-api${path}`; }

export function garmentRecolor(data: FormData): Promise<GarmentToolResponse> { return request<GarmentToolResponse>("/garments/recolor", { method: "POST", body: data }); }
export function garmentMaterial(data: FormData): Promise<GarmentToolResponse> { return request<GarmentToolResponse>("/garments/material", { method: "POST", body: data }); }
export function garmentPattern(data: FormData): Promise<GarmentToolResponse> { return request<GarmentToolResponse>("/garments/pattern", { method: "POST", body: data }); }
export function garmentRedesign(data: FormData): Promise<Job> { return request<Job>("/garments/redesign", { method: "POST", body: data }); }
export function garmentSketchToFashion(data: FormData): Promise<Job> { return request<Job>("/garments/sketch-to-fashion", { method: "POST", body: data }); }

export function getStudioPresets(): Promise<StudioPresets> { return request<StudioPresets>("/studio/presets"); }
export function submitStudio(data: FormData): Promise<Job> { return request<Job>("/studio", { method: "POST", body: data }); }
export function getPosePresets(): Promise<PosePresetResponse> { return request<PosePresetResponse>("/pose/presets"); }
export function extractPoseReference(data: FormData): Promise<{ image: string; width: number; height: number; processor: string }> { return request<{ image: string; width: number; height: number; processor: string }>("/pose/extract", { method: "POST", body: data }); }

export function getQualityEvaluators(): Promise<{ evaluators: import("./types").QualityEvaluatorDiagnostic[] }> {
  return request<{ evaluators: import("./types").QualityEvaluatorDiagnostic[] }>("/quality/evaluators");
}

export function evaluateQuality(data: FormData): Promise<import("./types").QualityEvaluateResponse> {
  return request<import("./types").QualityEvaluateResponse>("/quality/evaluate", { method: "POST", body: data });
}

export function repairQuality(data: FormData): Promise<Job> {
  return request<Job>("/quality/repair", { method: "POST", body: data });
}

export function submitArena(data: FormData): Promise<Job> {
  return request<Job>("/arena", { method: "POST", body: data });
}

export function getArena(runId: string, reveal = false): Promise<import("./types").ArenaRun> {
  return request<import("./types").ArenaRun>(`/arena/${encodeURIComponent(runId)}?reveal=${String(reveal)}`);
}

export function rankArena(runId: string, ranking: string[]): Promise<import("./types").ArenaRun> {
  return request<import("./types").ArenaRun>(`/arena/${encodeURIComponent(runId)}/rank`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ ranking }),
  });
}

export function revealArena(runId: string): Promise<{ mapping: Record<string, string> }> {
  return request<{ mapping: Record<string, string> }>(`/arena/${encodeURIComponent(runId)}/reveal`);
}

export function arenaOutputUrl(runId: string, label: string): string {
  return `${API_BASE}/arena/${encodeURIComponent(runId)}/outputs/${encodeURIComponent(label)}`;
}


export function getBatches(limit = 20): Promise<{ batches: import("./types").BatchRun[] }> {
  return request<{ batches: import("./types").BatchRun[] }>(`/batches?limit=${limit}`);
}
export function getBatch(id: string): Promise<import("./types").BatchRun> { return request<import("./types").BatchRun>(`/batches/${encodeURIComponent(id)}`); }
export function submitBatch(data: FormData): Promise<import("./types").BatchRun> { return request<import("./types").BatchRun>("/batches", { method: "POST", body: data }); }
export function submitBatchCsv(data: FormData): Promise<import("./types").BatchRun> { return request<import("./types").BatchRun>("/batches/csv", { method: "POST", body: data }); }
export function cancelBatch(id: string): Promise<import("./types").BatchRun> { return request<import("./types").BatchRun>(`/batches/${encodeURIComponent(id)}`, { method: "DELETE" }); }
export function batchCsvUrl(id: string): string { return `${API_BASE}/batches/${encodeURIComponent(id)}/export.csv`; }

export function getOutfitCapabilities(): Promise<import("./types").OutfitCapabilities> { return request<import("./types").OutfitCapabilities>("/outfits/capabilities"); }
export function submitOutfit(data: FormData): Promise<Job> { return request<Job>("/outfits/compose", { method: "POST", body: data }); }
export function submitWardrobeOutfit(data: FormData): Promise<Job> { return request<Job>("/outfits/from-wardrobe", { method: "POST", body: data }); }

export function getAccessoryCapabilities(): Promise<import("./types").AccessoryCapabilities> { return request<import("./types").AccessoryCapabilities>("/accessories/capabilities"); }
export function submitAccessory(data: FormData): Promise<Job> { return request<Job>("/accessories/tryon", { method: "POST", body: data }); }
export function getTryOffCapabilities(): Promise<import("./types").TryOffCapabilities> { return request<import("./types").TryOffCapabilities>("/tryoff/capabilities"); }
export function submitTryOff(data: FormData): Promise<Job> { return request<Job>("/tryoff", { method: "POST", body: data }); }

export function getCampaignPresets(): Promise<import("./types").CampaignPresets> { return request<import("./types").CampaignPresets>("/campaigns/presets"); }
export function getCampaigns(limit = 20): Promise<{campaigns: import("./types").CampaignRun[]}> { return request<{campaigns: import("./types").CampaignRun[]}>(`/campaigns?limit=${limit}`); }
export function submitCampaign(data: FormData): Promise<Job> { return request<Job>("/campaigns", { method: "POST", body: data }); }
export function campaignOutputUrl(path: string): string { return `/fashionlab-api${path}`; }
export function getPlugins(): Promise<import("./types").PluginsResponse> { return request<import("./types").PluginsResponse>("/plugins"); }
export function activatePlugin(id: string): Promise<{status: string; plugin: Record<string, unknown>}> { return request(`/plugins/${encodeURIComponent(id)}/activate`, { method: "POST", headers: {"Content-Type": "application/json"}, body: JSON.stringify({trust_local_code: true}) }); }

export function updateWardrobeItem(id: string, changes: Record<string, unknown>): Promise<WardrobeItem> { return request<WardrobeItem>(`/wardrobe/${encodeURIComponent(id)}`, {method:"PATCH",headers:{"Content-Type":"application/json"},body:JSON.stringify(changes)}); }
