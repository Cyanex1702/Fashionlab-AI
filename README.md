<h1 align="center">FashionLab</h1>

<p align="center">
  <strong>Local-first, model-agnostic AI fashion infrastructure.</strong><br/>
  Virtual try-on · fashion creation · studio workflows · wardrobe tools · research · benchmarking · extensible runtimes
</p>

<p align="center">
  <a href="LICENSE"><img alt="License" src="https://img.shields.io/badge/license-Community%20Non--Commercial%20v1.0-6E56CF?style=for-the-badge"></a>
  <img alt="Commercial use" src="https://img.shields.io/badge/commercial%20use-separate%20license-E11D48?style=for-the-badge">
  <img alt="Version" src="https://img.shields.io/badge/version-0.0.32-8B5CF6?style=for-the-badge">
  <img alt="Status" src="https://img.shields.io/badge/status-pre--alpha-F59E0B?style=for-the-badge">
  <img alt="Python" src="https://img.shields.io/badge/Python-3.11%E2%80%933.13-3776AB?style=for-the-badge&logo=python&logoColor=white">
  <img alt="FastAPI" src="https://img.shields.io/badge/FastAPI-API-009688?style=for-the-badge&logo=fastapi&logoColor=white">
  <img alt="Next.js" src="https://img.shields.io/badge/Next.js-Studio-111111?style=for-the-badge&logo=nextdotjs&logoColor=white">
  <img alt="Local first" src="https://img.shields.io/badge/local--first-privacy-22C55E?style=for-the-badge">
  <img alt="Plugin API" src="https://img.shields.io/badge/plugin%20API-1.0-22D3EE?style=for-the-badge">
</p>

<p align="center">
  <a href="#-quick-start">Quick start</a> ·
  <a href="#-product-surfaces">Features</a> ·
  <a href="#-architecture">Architecture</a> ·
  <a href="#-model-support">Models</a> ·
  <a href="#-api--cli">API & CLI</a> ·
  <a href="#-development--release-confidence">Development</a> ·
  <a href="SECURITY.md">Security</a>
</p>

> [!IMPORTANT]
> **Project status: pre-alpha (`0.0.32`).** The application architecture, API, CLI, local job system, project/wardrobe tooling, plugin SDK, and large automated Python test suite are implemented. Actual AI inference still depends on the model/runtime you install, its license, compatible hardware, and in some cases an explicitly trusted local research checkout. FashionLab does **not** bundle every model weight and does **not** claim that every Hugging Face model is compatible.

---

## ⚡ At a glance

| | |
|---|---|
| 🔐 **Local-first** | Personal images stay local by default; remote execution is explicit. |
| 🧠 **Model-agnostic** | The product stays stable while providers and runtimes can change. |
| 🖥️ **Hardware-aware** | CUDA, MPS, ROCm, XPU and CPU paths can inform VRAM planning and optimization. |
| 🧪 **Research-ready** | Reproducible jobs, arena comparisons, benchmarks, controls and profiling foundations. |
| 🧩 **Extensible** | Plugin SDK 1.0 supports model providers, control providers and processors. |
| 🧰 **Multi-interface** | Next.js, FastAPI, CLI, Python SDK, Gradio, Colab, Kaggle and local Jupyter. |

### The core idea

Most virtual try-on demos are tied to one model, one notebook, or one GPU assumption. FashionLab is built around the opposite constraint:

> **Build the product workflow once. Swap the model when the ecosystem moves.**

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

---

## 🎛 Product surfaces

**Status legend:** ✅ implemented surface · 🧩 provider/capability dependent · 🧪 experimental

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

> [!NOTE]
> The chart summarizes the 12 product areas above. It is a UI/workflow status view, **not** a claim that every model runtime works on every machine.

### Creative controls

FashionLab includes reusable foundations for:

`Pose` · `Depth` · `Edge` · `Segmentation` · `Sketch` · `Identity` · `Mask` · `Garment` · `Background`

Garment tooling also includes recoloring, material visualization, pattern application, redesign, quality review/repair, human parsing, and mask operations. A provider receives only the controls it explicitly declares support for.

---

## 🚀 Quick start

### 1) Requirements

- Python **3.11–3.13**
- Node.js **20.9+** for the web studio
- A supported accelerator is recommended for AI inference, but hardware inspection and many local workflows work without CUDA
- Internet access is needed the first time you install third-party model runtimes/weights

### 2) Install the core

```bash
python -m pip install -e .
```

Verify the installation:

```bash
fashionlab info
fashionlab doctor
fashionlab hardware
```

### 3) Start the API

```bash
python -m pip install -e ".[server]"
fashionlab serve
```

FastAPI starts on `http://127.0.0.1:8000` and exposes interactive OpenAPI docs at `/docs`.

### 4) Start the web studio

In another terminal:

```bash
cd apps/web
npm ci
npm run dev
```

Open `http://127.0.0.1:3000`.

> [!TIP]
> The browser talks to a same-origin `/fashionlab-api/*` route. By default it proxies to the local API at `http://127.0.0.1:8000`, so API tokens do not need to be exposed through a public browser environment variable.

### Request flow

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
    F -. explicit opt-in .-> J[Compatible fallback]
    J --> G
```

---

## 👗 Virtual try-on

```bash
fashionlab tryon \
  --person person.jpg \
  --garment jacket.png \
  --category jacket \
  --model auto \
  --quality auto \
  --optimization-profile auto \
  --auto-recovery \
  --output result.png
```

`model=auto` uses task support, provider capabilities, hardware, memory, requested controls, and quality priorities. Model fallback is **opt-in** and a switch is never hidden from the user.

<details>
<summary><strong>Install and manage model runtimes</strong></summary>

A provider adapter being present does **not** mean its weights/runtime are installed. For Hugging Face model management:

```bash
python -m pip install -e ".[model-manager]"
fashionlab models search "virtual try on"
fashionlab models inspect <owner/model>
fashionlab models install <owner/model>
fashionlab models installed
```

FashionLab downloads model data without silently executing repository Python. Runtimes that require custom code must be explicitly trusted.

</details>

---

## 🧠 Model support

Built-in provider integrations currently include:

| Provider | Task | Integration note |
|---|---|---|
| **FASHN VTON v1.5** | Virtual try-on | Modern VTON provider adapter; runtime/weights installed separately |
| **CatVTON** | Virtual try-on | Local research runtime checkout supported with explicit trust |
| **CatV2TON** | Virtual try-on | Experimental local research integration |
| **Qwen Image Edit** | Image editing / creation | Optional image-edit runtime path |
| **FAL Try-Off adapter** | Garment reconstruction | Experimental try-off provider boundary |
| **Third-party plugins** | Provider-defined | Plugin SDK API 1.0 |

> [!NOTE]
> The source of truth is the provider's `capabilities()` result. Unsupported controls/categories are disabled or rejected before expensive inference.

---

## 🧩 Plugin SDK 1.0

Third-party extensions live outside the core and are discovered through manifests:

```text
plugins/
  my_plugin/
    manifest.yaml
    adapter.py
    requirements.txt
```

Included examples:

- `plugins/sample_vton_plugin`
- `plugins/sample_control_plugin`
- `plugins/sample_processor_plugin`

FashionLab checks SDK compatibility metadata **before** importing plugin Python and requires explicit trusted activation. It never auto-installs a plugin's dependencies behind your back.

See [`docs/plugins.md`](docs/plugins.md).

---

## 🏗 Architecture

<p align="center">
  <img src="docs/assets/architecture.svg" alt="FashionLab architecture diagram" width="100%" />
</p>

The reusable Python package does not import Torch, Gradio, Diffusers, Transformers, Hugging Face Hub, or model-specific runtimes just because you run `import fashionlab`. Heavy dependencies remain lazy and task-specific.

```mermaid
flowchart TB
    subgraph Clients[Interfaces]
        WEB[Next.js Studio]
        CLI[CLI]
        SDK[Python SDK]
        GR[Gradio / notebooks]
    end

    WEB --> API[FastAPI /api/v1]
    CLI --> API
    SDK --> API
    GR --> API

    API --> Q[Bounded persistent queue]
    Q --> R[Router + AUTO optimizer]
    R --> H[Hardware advisor]
    R --> MP[ModelProvider boundary]

    MP --> V[VTON runtimes]
    MP --> E[Editing runtimes]
    MP --> P[Plugins]

    R --> M[Projects / recipes / reproducibility]
    API --> S[Security + trust boundaries]
```

<details>
<summary><strong>Repository layout</strong></summary>

```text
FashionLab/
├── apps/
│   ├── web/                 # Next.js creative studio
│   └── gradio/              # lightweight launcher
├── src/fashionlab/
│   ├── api/                 # FastAPI transport
│   ├── core/                # contracts, config, requests/responses
│   ├── models/              # providers, registry, manager/router
│   ├── hardware/            # hardware advisor + runtime memory
│   ├── optimization/        # AUTO planning / OOM recovery
│   ├── jobs/                # bounded persistent local queue
│   ├── controls/            # modular conditioning stack
│   ├── projects/            # history, recipes, branches
│   ├── wardrobe/            # local garment library
│   ├── studio/              # photoshoot controls
│   ├── campaigns/           # coordinated shot lists
│   ├── arena/               # provider comparisons
│   ├── batch/               # ecommerce batch workflows
│   ├── quality/             # assistive quality evaluators
│   └── security/            # path/auth/trust boundaries
├── plugins/                 # sample Plugin SDK extensions
├── notebooks/               # Colab, Kaggle, local Jupyter
├── tests/                   # automated regression suite
├── docs/                    # operating + architecture docs
└── legacy/2023/             # preserved original implementation
```

</details>

---

## 🖥 Hardware & optimization

```bash
fashionlab hardware
fashionlab benchmark
```

The Hardware Advisor detects CPU/RAM/storage and available CUDA, ROCm, MPS, XPU or CPU execution paths where possible. AUTO optimization can reason about:

- precision (`FP32`, `FP16`, `BF16` where supported)
- resolution
- VRAM estimates and live free memory
- CPU/sequential offload hooks
- batch size
- retry after accelerator OOM
- compatible model fallback when explicitly enabled

FashionLab deliberately reports useful measurements such as **seconds/image**, **peak VRAM**, **model load time**, and **supported resolution** instead of inventing a single "GPU score".

---

## 🔌 API & CLI

The API is versioned under `/api/v1`. It includes routes for health/security, hardware, models/plugins, jobs, try-on, projects, pose, studio, campaigns, wardrobe, garment tools, quality evaluation, arena, batch, outfits, accessories and try-off.

```bash
fashionlab serve
```

### CLI map

| Area | Command |
|---|---|
| System | `fashionlab info` · `fashionlab doctor` |
| Hardware | `fashionlab hardware` · `fashionlab benchmark` |
| Models | `fashionlab models ...` |
| Generation | `fashionlab tryon ...` · `fashionlab outfit ...` · `fashionlab campaign ...` |
| Evaluation | `fashionlab quality ...` · `fashionlab arena ...` |
| Batch | `fashionlab batch ...` |
| Interfaces | `fashionlab gradio` · `fashionlab serve` |
| Remote | `fashionlab remote ...` |
| Release | `fashionlab release check` |

### Python SDK

```python
from fashionlab import FashionLab

lab = FashionLab()
print(lab.hardware_profile().to_dict())
```

---

## 🌐 Remote GPU mode

A GPU workstation can serve FashionLab to another machine on a trusted network:

```bash
fashionlab remote token --output ~/.fashionlab/remote-token.txt

fashionlab serve \
  --host 0.0.0.0 \
  --allow-remote \
  --token-file ~/.fashionlab/remote-token.txt
```

Query it remotely:

```bash
fashionlab remote workers \
  --url http://gpu-workstation.local:8000 \
  --token-file ~/.fashionlab/remote-token.txt
```

> [!WARNING]
> Non-loopback serving requires explicit opt-in and Bearer authentication. Bearer tokens are **authentication, not encryption**; use TLS, a VPN, or an encrypted tunnel on untrusted networks.

---

## 🔒 Privacy & security

FashionLab handles personal photographs, model repositories, local plugins, and potentially very large files, so secure defaults matter.

| Boundary | Default / protection |
|---|---|
| Personal data | Local storage and local inference by default |
| Remote code | No silent remote-code execution |
| Remote API | Strong-token requirement for non-loopback serving |
| Filesystem | Path traversal and symlink containment checks |
| Images/uploads | Decoded-image validation and request/upload limits |
| Jobs | Bounded queue with restart-aware recovery |
| Storage | Configurable free-disk reserve |
| Tokens | Remote token-file permission checks |
| Metadata | EXIF/private metadata stripping in image handling |
| Repository | Dependency audit + Dependabot + CodeQL workflows |

Read the full [`SECURITY.md`](SECURITY.md) before exposing a server beyond localhost.

---

## 🧪 Development & release confidence

The repository includes regression tests across configuration, image handling, providers, routing, optimization, model management, plugins, API/jobs, projects, parsing/controls, studio/wardrobe, quality, arena, batch/outfits, accessories/try-off, campaigns, remote mode, multi-GPU scheduling, security hardening and release verification.

<details open>
<summary><strong>Local Python development</strong></summary>

```bash
# avoids resolving optional model extras unless you explicitly request them
uv venv
uv pip install -e ".[server]" --group dev

uv run --no-sync ruff check src tests apps/gradio plugins notebooks
uv run --no-sync ruff format --check src tests apps/gradio plugins notebooks
uv run --no-sync mypy
uv run --no-sync pytest
```

</details>

<details>
<summary><strong>Web development</strong></summary>

```bash
cd apps/web
npm ci
npm run typecheck
npm run build
```

</details>

<details>
<summary><strong>Release verification</strong></summary>

```bash
fashionlab release check --artifact dist/fashionlab-0.0.32-py3-none-any.whl
```

</details>

> [!NOTE]
> A passing core test suite cannot prove every third-party model works on every GPU. GPU/model smoke tests are intentionally separate and should only be reported successful when the exact runtime, weights and hardware were actually exercised.

---

## 📓 Colab, Kaggle & Jupyter

Hosted notebooks reuse FashionLab Core instead of duplicating inference logic:

- [`notebooks/FashionLab-Colab.ipynb`](notebooks/FashionLab-Colab.ipynb)
- [`notebooks/FashionLab-Kaggle.ipynb`](notebooks/FashionLab-Kaggle.ipynb)
- [`notebooks/FashionLab-Local.ipynb`](notebooks/FashionLab-Local.ipynb)

The notebook workflow installs the package and selected model runtime as separate explicit steps and launches the lightweight Gradio interface rather than requiring the full Next.js studio.

---

## 🗺 Roadmap

The original milestone plan has reached its production-hardening stage. The next public-release work should focus on **maturity rather than adding more checkboxes**:

```mermaid
flowchart LR
    A[GPU smoke matrices] --> B[Reproducible runtime installs]
    B --> C[Provider fidelity testing]
    C --> D[UI polish + accessibility]
    D --> E[Signed releases + provenance]
    E --> F[Public benchmark fixtures]
    F --> G[Community plugin ecosystem]
```

- real GPU smoke matrices for supported providers
- reproducible model/runtime install recipes
- more provider-specific fidelity testing
- production UI polish and accessibility testing
- signed releases / provenance
- public benchmark fixtures where licensing permits
- community plugin ecosystem

Historical implementation reports are preserved in [`docs/milestones/`](docs/milestones/).

---

## 🤝 Contributing

Contributions are welcome, especially around provider adapters, hardware support, tests, documentation, accessibility, and reproducible model setup.

1. Read [`CONTRIBUTING.md`](CONTRIBUTING.md).
2. Open an issue before large architectural changes.
3. Keep model-specific logic behind provider/plugin boundaries.
4. Add tests and docs with behavioral changes.
5. Never commit model weights, user photographs, API tokens, `.env` secrets, or proprietary datasets.

Please use the included bug/feature templates and pull-request checklist.

---

## ⚖️ License, models & responsible use

FashionLab is distributed under the **[Community Non-Commercial License v1.0](LICENSE)**.

| Use | Status |
|---|---|
| Personal, educational, academic, research, evaluation and hobby use | ✅ Permitted, subject to the License |
| Inspecting, studying and modifying the source for non-commercial use | ✅ Permitted |
| Redistributing the Software or modified versions for non-commercial use | ✅ Permitted, subject to the License's attribution and redistribution conditions |
| Commercial deployment, paid services, SaaS, internal for-profit business use, or incorporation into commercial products | 🚫 **Not permitted without prior written authorization or a separate commercial license from Cyanex** |

> [!IMPORTANT]
> **Commercial use requires a separate license.** For commercial licensing, deployment, enterprise use, SaaS/hosting, paid services, or special permissions, contact **Cyanex** at [maliksaad277@email.com](mailto:maliksaad277@email.com) or via [GitHub](https://github.com/Cyanex1702).

Third-party models, weights, datasets, plugins, research repositories and other dependencies remain subject to their **own** licenses and terms. FashionLab's license does not override third-party licensing requirements.

> [!CAUTION]
> AI fashion output is a visualization. Material appearance, accessory placement, fit, sizing, body geometry, logos and garment details can be inaccurate. Review generated output before ecommerce, editorial, manufacturing or other consequential use.

---

## 📚 Documentation

| Topic | Documentation |
|---|---|
| Installation | [`docs/installation.md`](docs/installation.md) |
| Architecture | [`docs/architecture.md`](docs/architecture.md) |
| Models | [`docs/models.md`](docs/models.md) · [`docs/model-manager.md`](docs/model-manager.md) |
| Hardware | [`docs/hardware.md`](docs/hardware.md) |
| AUTO optimization | [`docs/auto-optimization.md`](docs/auto-optimization.md) |
| Web studio | [`docs/web.md`](docs/web.md) |
| HTTP API | [`docs/api.md`](docs/api.md) |
| Plugin SDK | [`docs/plugins.md`](docs/plugins.md) |
| Remote GPU | [`docs/remote-gpu.md`](docs/remote-gpu.md) |
| Production hardening | [`docs/production.md`](docs/production.md) |
| Verification | [`docs/verification-2026-09-03.md`](docs/verification-2026-09-03.md) |
| GitHub setup | [`docs/github-setup.md`](docs/github-setup.md) |
| Release gate | [`RELEASE_CHECKLIST.md`](RELEASE_CHECKLIST.md) |

---

<p align="center">
  <strong>FashionLab · Open AI Fashion Studio</strong><br/>
  Build the fashion workflow once. Swap the model when the ecosystem moves.
</p>
