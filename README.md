<p align="center">
  <img src="docs/assets/fashionlab-hero.svg" alt="FashionLab · Open AI Fashion Studio" width="100%">
</p>

<h1 align="center">FashionLab</h1>

<p align="center">
  <strong>A local AI studio for virtual try-on, garment design, and fashion imagery.</strong>
</p>

<p align="center">
  <a href="#quick-start">Quick start</a> ·
  <a href="#studio-tour">Studio tour</a> ·
  <a href="#architecture">Architecture</a> ·
  <a href="#model-support">Models</a> ·
  <a href="#development">Development</a>
</p>

---

FashionLab brings a garment library, image tools, and model workflows into one browser studio. Preview a garment on a person, iterate on colorways and patterns, or prepare a batch for a product catalog. Model providers sit behind a shared interface, so the same workflow can use a different compatible model without changing how you enter inputs or review results.

> **Pre-alpha · 0.0.32**. The studio and local garment tools run with the base setup. AI generation requires a compatible runtime, model weights, and hardware.

### How model routing fits into the studio

```mermaid
flowchart LR
    A[User workflow] --> B[Stable FashionLab product layer]
    B --> C{Capability-aware routing}
    C --> D[VTON provider]
    C --> E[Image-edit provider]
    C --> F[Third-party plugin]
    D --> G[Reproducible result]
    E --> G
    F --> G
```

## Quick start

### Windows

1. Install **Python 3.11–3.13** with the Windows Python launcher (`py`) and **Node.js 22 or newer**.
2. Clone this repository or download and extract its ZIP.
3. Double-click **[Start-FashionLab.bat](Start-FashionLab.bat)**.

The launcher creates a Python environment, installs the API and web dependencies, builds the studio, and opens it at [127.0.0.1:3000](http://127.0.0.1:3000). The first launch needs internet access and time to install dependencies and build the UI. Later launches reuse the environment and build. Keep the launcher window open while working. Press **Ctrl+C** to stop the app.

For virtual try-on on Windows with a compatible NVIDIA GPU, run **[Install-TryOn.bat](Install-TryOn.bat)** once, then start the studio again. Allow at least **20 GiB** of free disk space for the initial AI setup. In **Try On**, add a person photo and a garment, then start with **Top**, **Fast**, and **one variation**. For a first run without model weights, open **Create**, add a garment, and apply a colorway.

See [manual installation](docs/installation.md) and the [web studio guide](docs/web.md) for other platforms and development setups.

## Studio tour

[Watch or download the MP4 walkthrough](https://raw.githubusercontent.com/Cyanex1702/Fashionlab-AI/main/docs/assets/tour/FashionLab_UI_tour_video.mp4)

### Virtual try-on

Use a person photo and a garment reference to generate a preview. Set a seed for repeatable comparisons and save runs to a project to retain inputs, settings, and outputs.

![Try On workspace with person and garment uploads, generation settings, and result preview](docs/assets/tour/FashionLab_01_try_on_UI.png)

<table>
  <tr>
    <td width="50%"><a href="docs/assets/tour/FashionLab_02_garment_design_UI.png"><img src="docs/assets/tour/FashionLab_02_garment_design_UI.png" alt="Garment design and local editing controls"></a></td>
    <td width="50%"><a href="docs/assets/tour/FashionLab_03_photoshoot_studio_UI.png"><img src="docs/assets/tour/FashionLab_03_photoshoot_studio_UI.png" alt="Photoshoot scene, lens, framing, and lighting controls"></a></td>
  </tr>
  <tr>
    <td><strong>Garment design</strong><br>Recolor pieces, preview materials, apply repeating patterns, and use a compatible image editor for prompt-driven redesign.</td>
    <td><strong>Photoshoot studio</strong><br>Set scene, lighting, lens, and framing for a shot. Generation requires a compatible image provider.</td>
  </tr>
  <tr>
    <td><a href="docs/assets/tour/FashionLab_04_model_arena_UI.png"><img src="docs/assets/tour/FashionLab_04_model_arena_UI.png" alt="Model Arena with shared inputs and blind comparison settings"></a></td>
    <td><a href="docs/assets/tour/FashionLab_05_batch_UI.png"><img src="docs/assets/tour/FashionLab_05_batch_UI.png" alt="Batch workspace with matrix settings and CSV manifest input"></a></td>
  </tr>
  <tr>
    <td><strong>Model Arena</strong><br>Compare providers on the same inputs, review runtime measurements, and rank results with model names hidden.</td>
    <td><strong>Batch / Ecommerce</strong><br>Run person and garment pairs from a matrix or CSV manifest, track individual jobs, and export results.</td>
  </tr>
</table>

The tour shows the studio with the API stopped. The Windows launcher starts both processes.

## Product surfaces

Status legend:** ✅ implemented surface · 🧩 provider/capability dependent · 🧪 experimental

| Product area | What it does | Current state |
|---|---|---|
| **Try On** | Person + garment → virtual try-on, AUTO routing, quality/seed/fidelity controls | ✅ Core workflow implemented; real output depends on installed provider/runtime |
| **Create** | Text/reference-guided fashion creation and garment redesign | 🧩 Provider-dependent image-editing path implemented |
| **Studio** | Scenes, lighting, lenses, framing, pose and campaign-oriented generation | 🧩 Workflow/UI implemented; generation depends on a compatible image provider |
| **Wardrobe** | Local garment library, metadata, search, duplication and stylist suggestions | ✅ Implemented |
| **Projects** | Generation history, branches, reproduce, recipes, thumbnails and comparisons | ✅ Implemented |
| **Campaigns** | Coordinated shot lists with consistency/reference chaining | ✅ Workflow implemented; model output provider-dependent |
| **Model Arena** | Same-input comparison, blind labels, timing/VRAM/evaluation signals | ✅ Implemented |
| **Batch / Ecommerce** | People × garments matrices, CSV manifests, progress and result exports | ✅ Implemented |
| **Outfit Composer** | Layered outfit planning and sequential preview where native multi-item is unavailable | 🧪 Experimental for built-in single-item VTON providers |
| **Accessories** | Glasses, hats, jewelry, bags, watches, scarves and shoes | 🧩 Capability-dependent |
| **Try-Off** | Reconstruct a standalone garment from a dressed-person image | 🧪 Experimental |
| **Lab** | Hardware, models, controls, plugins, pose, arena, batch, logs/profiling foundations | ✅ Implemented surfaces |

```mermaid
pie showData
    title Product surface status mix
    "Implemented / implemented surfaces" : 7
    "Provider or capability dependent" : 3
    "Experimental" : 2
```

The chart describes the 12 workflows above. Generation still depends on compatible models and hardware.

## Architecture

![FashionLab architecture showing interfaces, the FastAPI service, workflow core, model providers, and recorded results](docs/assets/tour/FashionLab_00_architecture.png)

### System flow

![FashionLab system overview with the job queue and provider families](docs/assets/architecture.svg)

The overview groups the interfaces together. The flowchart below shows the request paths in the current build.

```mermaid
flowchart TB
    subgraph Clients[Interfaces]
        WEB[Next.js Studio]
        CLI[CLI]
        SDK[Python SDK]
        GR[Gradio / notebooks]
    end

    WEB --> PROXY[Same-origin web proxy]
    PROXY -->|Launcher session token| API[FastAPI /api/v1]
    CLI --> CORE[Shared Python workflows]
    SDK --> CORE
    GR --> CORE
    CORE --> R

    API --> Q[Bounded persistent queue]
    Q --> R[Router + AUTO optimizer]
    R --> H[Hardware advisor]
    R --> MP[ModelProvider boundary]

    MP --> V[VTON runtimes]
    MP --> E[Editing runtimes]
    MP --> P[Plugins]

    R --> M[Projects / recipes / reproducibility]
    S[Host, origin, and request size checks] -.-> API
```

The browser uses the local API. The CLI, Python SDK, and Gradio can also run workflows directly through the shared Python core.

| Layer | Responsibility |
| --- | --- |
| **Interfaces** | The Next.js studio handles browser workflows. The CLI, Python SDK, and optional Gradio interface expose the core for scripts and notebooks. |
| **Local API** | Browser requests go through the same-origin web proxy to FastAPI. It handles uploads, jobs, projects, wardrobe, and results. The Windows launcher shares a per-session API credential between the proxy and the API. |
| **Workflow core** | Normalizes inputs and settings, prepares controls a provider supports, and queues work. AUTO routing weighs task capabilities, runtime availability, and hardware. |
| **Model providers** | Adapters load and run the selected model behind a shared interface. The plugin SDK can add providers, controls, or processors. |
| **Results** | Projects retain run inputs, outputs, seeds, and recipe settings for review and reruns. Arena and batch tools organize comparisons and job outcomes. |

Read more about the [architecture](docs/architecture.md), [routing](docs/model-routing.md), [API](docs/api.md), and [plugin SDK](docs/plugins.md).

### Try-on request flow

```mermaid
flowchart LR
    A[Person image] --> C[Try-on request]
    B[Garment image] --> C
    C --> D{AUTO router}
    D --> E[Capability match]
    E --> F[Hardware + memory plan]
    F --> G[Selected ModelProvider]
    G --> H[Inference]
    H --> I[Result + reproducibility metadata]
    H -.->|Failure after recovery| J{Fallback enabled?}
    J -->|Yes, compatible provider| G
    J -->|Disabled or none available| K[Report failure]
```

AUTO checks which providers support the request and plans around available memory. When fallback is enabled, an eligible provider can take over after recovery attempts fail. Saved run metadata records the provider and settings used.

## Model support

| Runtime | Intended workflow | Setup and validation |
| --- | --- | --- |
| **FASHN VTON 1.5** | Single-garment virtual try-on | Real inference verified on an 8 GiB Quadro M4000 using the Windows CUDA 11.8 profile. One Fast result took about 10 minutes on that card. |
| **Qwen Image Edit** | Prompt-driven garment redesign | Optional image-editing runtime with separate weights and hardware requirements. |
| **CatVTON / CatV2TON** | Research try-on integrations | Require explicitly trusted local runtimes. Review setup and upstream availability before installing. |
| **FLUX try-off** | Experimental garment extraction | Requires the compatible base model and adapter, model access, and supported hardware. |

Provider options depend on installed runtimes. FASHN is the model verified with real inference for this build. Other providers have separate setup and validation requirements. Check each model’s license before using its outputs commercially. See the [model catalog](docs/models.md) and [FASHN runtime guide](docs/fashn-vton.md).

## Development

```sh
uv venv
uv pip install -e ".[server,notebook,model-manager]" --group dev
uv run --no-sync pytest
uv run --no-sync ruff check .
```

```sh
npm ci --prefix apps/web
npm run typecheck --prefix apps/web
npm run build --prefix apps/web
```

Use `fashionlab doctor` to inspect the local setup and `fashionlab hardware` to view detected devices. Explore the [Python and CLI core](docs/core.md), [notebooks](notebooks/README.md), and [contribution guide](CONTRIBUTING.md).

## Engineering roadmap

These are planned areas for future work.

```mermaid
flowchart LR
    A[GPU smoke matrices] --> B[Reproducible runtime installs]
    B --> C[Provider fidelity testing]
    C --> D[UI polish + accessibility]
    D --> E[Signed releases + provenance]
    E --> F[Public benchmark fixtures]
    F --> G[Community plugin ecosystem]
```

## License

FashionLab uses the [Community Non-Commercial License v1.0](LICENSE). Commercial use requires written authorization or a separate license from [Cyanex](https://github.com/Cyanex1702). Third-party models, runtimes, and plugins carry their own terms.
