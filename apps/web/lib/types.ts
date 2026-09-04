export type Health = {
  status: "ok";
  version: string;
  milestone: number;
  queue_worker_alive: boolean;
  worker_count: number;
  remote_mode: boolean;
  authentication_required: boolean;
};


export type WorkerStatus = {
  id: string;
  device: string;
  backend: string;
  index: number | null;
  name: string | null;
  alive: boolean;
  active_job_id: string | null;
  queued_jobs: number;
  load: number;
  loaded_models?: string[];
};

export type WorkersResponse = { mode: "single_worker" | "multi_gpu"; workers: WorkerStatus[] };

export type HardwareResponse = {
  hardware: Record<string, unknown>;
  recommendation: Record<string, unknown>;
};

export type ModelDiagnostic = {
  id: string;
  name: string;
  task: string;
  revision: string | null;
  loaded: boolean;
  available: boolean;
  availability_reason: string | null;
  license: string | null;
  commercial_use: boolean | null;
  maturity: string;
  supported_backends: string[];
  supported_precisions: string[];
  min_vram_gb: number | null;
  recommended_vram_gb: number | null;
  default_resolution: [number, number] | null;
  supports_custom_resolution: boolean;
  supports_cpu_offload: boolean;
  supports_sequential_cpu_offload: boolean;
  max_variations: number;
  garment_categories: string[];
  controls: string[];
  multi_item: boolean;
  max_garments: number;
  native_layering: boolean;
};

export type ModelsResponse = { models: ModelDiagnostic[] };

export type JobStatus =
  | "queued"
  | "loading_model"
  | "preprocessing"
  | "generating"
  | "postprocessing"
  | "completed"
  | "failed"
  | "cancelled";

export type JobOutput = {
  index: number;
  filename: string;
  seed: number | null;
  url: string;
  metadata: Record<string, unknown>;
};

export type JobResult = {
  provider: string;
  provider_revision: string | null;
  outputs: JobOutput[];
  warnings: string[];
  metrics: {
    total_seconds: number | null;
    model_load_seconds: number | null;
    peak_vram_bytes: number | null;
    stages: Record<string, number>;
  };
  metadata: Record<string, unknown>;
  evaluation?: QualityEvaluation;
  repair_plan?: QualityRepairPlan;
  arena?: ArenaRun;
  campaign?: CampaignRun;
  project_id?: string;
  generation_id?: string;
};

export type Job = {
  id: string;
  kind: string;
  status: JobStatus;
  progress: number;
  message: string | null;
  created_at: string;
  updated_at: string;
  started_at: string | null;
  finished_at: string | null;
  cancellation_requested: boolean;
  worker_id: string | null;
  device: string | null;
  result: JobResult | null;
  error: { type?: string; message?: string } | null;
};

export type Project = {
  id: string;
  name: string;
  notes: string;
  created_at: string;
  updated_at: string;
  generation_count: number;
};

export type ProjectGenerationOutput = {
  index: number;
  seed: number | null;
  url: string;
  thumbnail_url: string;
  metadata: Record<string, unknown>;
};

export type ProjectGeneration = {
  id: string;
  project_id: string;
  task: string;
  created_at: string;
  provider_id: string;
  provider_revision: string | null;
  request: Record<string, unknown>;
  inputs: Record<string, string>;
  outputs: ProjectGenerationOutput[];
  warnings: string[];
  metrics: Record<string, unknown>;
  metadata: Record<string, unknown>;
  parent_generation_id: string | null;
  branch_label: string | null;
  reproduced_from: string | null;
  duplicated_from: string | null;
};


export type HumanParsingResponse = {
  provider_id: string;
  model_id: string;
  revision: string | null;
  width: number;
  height: number;
  labels: string[];
  original: string;
  segmentation: string;
  overlay: string;
  masks: Record<string, string>;
};

export type ControlProcessorDiagnostic = {
  id: string;
  type: string;
  available: boolean;
  availability_reason: string | null;
  loaded: boolean;
  model_id?: string;
  revision?: string;
  license?: string;
};

export type ControlProcessResponse = {
  type: string;
  processor_id: string;
  image: string;
  width: number;
  height: number;
  metadata: Record<string, unknown>;
};

export type WardrobeItem = {
  id: string;
  name: string;
  image_url: string;
  thumbnail_url: string;
  category: string;
  color: string;
  material: string;
  pattern: string;
  season: string;
  formality: string;
  brand: string;
  tags: string[];
  notes: string;
  analysis: Record<string, unknown>;
  created_at: string;
  updated_at: string;
};

export type StylingSuggestion = {
  request: string;
  item_ids: string[];
  rationale: string[];
  color_harmony_estimate: string;
  style_compatibility_estimate: string;
};

export type GarmentToolResponse = {
  image: string;
  operation: string;
  warnings: string[];
  metadata: Record<string, unknown>;
};

export type StudioPresets = {
  scenes: string[];
  lenses: string[];
  framings: string[];
  lighting: string[];
};

export type PosePresetResponse = {
  presets: Record<string, { width: number; height: number; source: string; keypoints: Array<Record<string, unknown>> }>;
};

export type QualitySignal = {
  metric: string;
  status: "ok" | "review" | "not_measured";
  message: string;
  estimate: number | null;
  confidence: number | null;
  repair_hint: string | null;
};

export type QualityEvaluation = {
  evaluator_id: string;
  evaluator_revision: string | null;
  assessment: "pass" | "review" | "repair_recommended" | string;
  repair_recommended: boolean;
  signals: QualitySignal[];
  warnings: string[];
  metadata: Record<string, unknown>;
};

export type QualityRepairPlan = {
  recommended: boolean;
  targets: string[];
  prompt: string;
  notes: string[];
};

export type QualityEvaluateResponse = {
  evaluation: QualityEvaluation;
  repair_plan: QualityRepairPlan;
};

export type QualityEvaluatorDiagnostic = {
  id: string;
  revision: string | null;
  available: boolean;
  semantic: boolean;
  model_id?: string | null;
  license?: string | null;
  commercial_use?: boolean | null;
};

export type ArenaCandidate = {
  blind_label: string;
  provider_id: string | null;
  status: "completed" | "failed" | "skipped";
  output_url?: string;
  provider_revision: string | null;
  generation_seconds: number | null;
  peak_vram_bytes: number | null;
  model_load_seconds: number | null;
  evaluation: QualityEvaluation | { assessment: string; warnings?: string[] } | null;
  warnings: string[];
  metadata: Record<string, unknown>;
  error: { type: string; message: string } | null;
};

export type ArenaRun = {
  id: string;
  created_at: string;
  category: string;
  quality: string;
  seed: number;
  width: number | null;
  height: number | null;
  blind: boolean;
  evaluator_id: string;
  candidates: ArenaCandidate[];
  ranking: string[];
  notes: string[];
};


export type BatchItem = {
  id: string; person_name: string; garment_name: string; category: string; model: string; quality: string;
  seed: number | null; variations: number; job_id: string | null; status: string; worker_id: string | null;
  device: string | null; outputs: string[]; error: { type?: string; message?: string } | null;
};
export type BatchRun = {
  id: string; mode: string; status: string; created_at: string; updated_at: string; cancelled: boolean;
  total: number; counts: Record<string, number>; items: BatchItem[];
};
export type OutfitCapabilities = {
  providers: Array<{ id: string; name: string; available: boolean; availability_reason: string | null; native_multi_item: boolean; max_garments: number; garment_categories: string[] }>;
  native_available: boolean; sequential_preview_available: boolean; sequential_categories: string[]; slots: string[];
};

export type AccessoryCapabilities = {
  providers: { provider_id: string; name: string; categories: string[]; available: boolean; license: string | null; commercial_use: boolean | null; maturity: string }[];
  categories: string[];
  disclaimer: string;
};
export type TryOffCapabilities = {
  providers: ModelDiagnostic[];
  categories: string[];
  backgrounds: string[];
  experimental: boolean;
};

export type CampaignShot = {
  index: number;
  name: string;
  status: string;
  provider_id: string | null;
  provider_revision: string | null;
  seed: number | null;
  output_url?: string;
  seconds: number | null;
  peak_vram_bytes: number | null;
  warnings: string[];
  error: string | null;
};
export type CampaignRun = {
  id: string;
  title: string;
  consistency: string;
  created_at: string;
  shots: CampaignShot[];
  metadata: Record<string, unknown>;
};
export type CampaignPresets = {
  consistency_modes: string[];
  shots: Array<{ name: string; framing: string; lens: string; scene: string | null; lighting: string | null; camera_angle: string; prompt: string }>;
};
export type PluginDiagnostic = {
  id: string; name: string; version: string; kind: string; task: string; schema_version: number;
  fashionlab_api: string; sdk_compatible: boolean; requirements_file: string | null; dependencies: string[];
  license: string | null; commercial_use: boolean | null;
};
export type PluginsResponse = { sdk_api: string; plugins: PluginDiagnostic[]; errors: Array<{path: string; message: string}> };
