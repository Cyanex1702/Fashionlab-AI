# FashionLab Architecture

FashionLab uses a `src/` package layout and keeps UI, provider runtimes, model storage, optimization, plugins, hardware discovery, and the archived 2023 project separated.

```text
apps/                 Gradio launcher + future Next.js surface
src/fashionlab/       reusable product core
plugins/              local third-party plugin area
legacy/2023/          preserved pre-FashionLab implementation
notebooks/            future Colab/Kaggle/local entrypoints
tests/                modern tests
docs/                 architecture and operating docs
```

## Dependency direction

```text
UI / CLI / future API
       ↓
FashionLab composition root
       ├────────────→ Hardware Advisor
       ├────────────→ Model Manager
       ↓
request + registry + router
       ↓
AUTO Optimization
       ↓
ModelProvider + capabilities
       ↓
model-specific local runtime
```

The common package does not import Torch, Gradio, Hugging Face Hub, FASHN, CatVTON, or CatV2TON merely because `import fashionlab` is executed. Heavy/optional libraries remain lazy runtime dependencies.

## Core contracts

The common layer provides:

- typed requests/responses;
- image validation/encoding;
- exception hierarchy;
- configuration/logging;
- provider interface;
- capability declarations;
- provider registry;
- safe model cache;
- plugin manifests/discovery;
- top-level `FashionLab()` composition root.

## Provider boundary

Each inference backend implements `ModelProvider`:

```text
capabilities()
availability()
load()
unload()
validate_request()
estimate_memory()
generate()
```

Provider capabilities now include task/input support plus optimization declarations such as backend, precision, default resolution, custom-resolution support, VRAM tiers, and offload hooks.

FashionLab does not infer unsupported features from a repository name or framework.

## Built-in VTON adapters

Milestones 3–4 provide:

- FASHN VTON v1.5;
- CatVTON;
- experimental CatV2TON.

Registering these adapters does not import their heavy inference runtimes. Runtime source/code trust remains explicit.

## Hardware boundary

The Hardware Advisor creates a dependency-light `HardwareProfile` containing CPU, RAM, storage, runtime, and accelerator metadata.

Milestone 7 adds a separate live-memory snapshot:

```text
HardwareProfile          long-lived machine facts
RuntimeMemorySnapshot    current free/total runtime memory
```

Keeping these separate avoids treating physical VRAM capacity as currently available VRAM.

## Model routing

`ModelRouter` performs capability/runtime/hardware-aware selection for `model_id="auto"`.

Explicit provider selection remains explicit. The router does not silently substitute another model if an explicit provider fails.

For opt-in OOM fallback, the optimization executor asks the router for a new AUTO selection while excluding provider IDs that already failed. The resulting model switch is recorded and shown to the user.

## Persistent Model Manager

Model installation is separate from executable provider registration:

```text
Hugging Face Hub
      ↓ metadata/files only
ModelManager
      ↓ pinned snapshots + records
Local model inventory

ModelRegistry
      ↓ executable adapters
ModelProvider
      ↓ explicit runtime load
Inference
```

This prevents `downloaded` from being treated as synonymous with `compatible` or `trusted executable code`.

## AUTO optimization

Milestone 7 introduces two dedicated components:

```text
AutoOptimizationEngine
        ↓
OptimizationPlan

OptimizedGenerationExecutor
        ↓
provider load/generate
```

The engine combines:

- generation request;
- provider capabilities;
- provider memory estimate;
- hardware profile;
- live free memory;
- requested optimization profile.

The executor handles only memory-specific recovery:

```text
attempt
  ↓ accelerator OOM
clear cache + unload provider
  ↓
lower-memory plan
  ↓
bounded same-provider retry
  ↓ still OOM + auto_fallback enabled
exclude failed provider
  ↓
router selects another compatible provider
  ↓
warning + reproducibility metadata
```

Ordinary model errors do not trigger fallback.

## Gradio boundary

Gradio remains a presentation layer:

```text
Gradio Blocks
    ↓
GradioController
    ↓
FashionLab()
```

The controller calls the same core runtime as CLI/future API surfaces. No inference implementation is duplicated in the UI.

## Legacy boundary

Nothing under `src/fashionlab/` imports `legacy/`. The archived 2023 implementation remains preservation/audit material, not a compatibility layer.

## Benchmark boundary

Milestone 8 keeps benchmark execution independent from the optimization executor:

```text
FashionLab
   ↓
BenchmarkService
   ├── BenchmarkRunner
   │     ├── system microbenchmarks
   │     └── direct ModelProvider benchmark
   └── BenchmarkStore
         ↓
<FASHIONLAB_DATA_DIR>/benchmarks/results
```

Real provider benchmarks bypass AUTO OOM retry/fallback so the tested model/resolution does not change mid-measurement. Failed cases are retained. System microbenchmarks are explicitly marked as not measuring model inference.

## FastAPI and local job-queue boundary

FastAPI adds an HTTP transport without moving inference into request handlers:

```text
FastAPI request handler
      ↓ enqueue
LocalJobQueue / MultiGPUJobQueue
      ↓ one job per worker
JobContext
      ↓
FashionLab.try_on()
```

`src/fashionlab/jobs/` is framework-independent. The production-hardened local queue is bounded, persists job records, marks interrupted work failed after restart, supports cooperative cancellation, and contains per-job output directories. Multi-GPU mode creates one FashionLab/provider runtime per accelerator worker and schedules independent jobs across compatible workers. FastAPI owns request parsing and file delivery only.

A provider failure is captured at the worker boundary and changes only that job to `failed`. The server remains loopback-only by default; authenticated non-loopback serving requires `--allow-remote` plus a strong Bearer token.


## Parsing and conditioning

Milestones 12–13 add two independent extension boundaries:

```text
Image -> Human Parser -> semantic masks -> MaskEditor
Image/reference -> Control Processor -> ControlCondition -> ordered ControlStack -> provider capability gate
```

Human parsing and control preprocessing are not embedded inside VTON providers. Providers declare supported control types explicitly; unsupported conditioning is rejected before runtime loading.

## Remote and multi-GPU execution (Milestones 22–23)

Remote mode keeps FastAPI/job/provider boundaries unchanged and adds an authenticated transport layer. Multi-GPU mode places a separate FashionLab/provider runtime behind each accelerator worker; providers are never shared between device workers. The shared scheduler chooses the least-loaded compatible worker and records the assignment on the job.
