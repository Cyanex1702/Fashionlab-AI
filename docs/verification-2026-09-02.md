# FashionLab verification report — 2026-09-02

This report records what was actually exercised while preparing the GitHub-ready tree. It deliberately separates verified application behavior from checks that require external network access, model weights, or a real accelerator.

## Result summary

| Check | Result | Notes |
|---|---:|---|
| Python regression suite | ✅ PASS | **260 / 260 tests** |
| Python coverage run | ✅ PASS | **76% total line/branch coverage report** over the test run |
| Python bytecode compilation | ✅ PASS | `src`, `tests`, and Gradio launcher compile |
| FastAPI in-process smoke | ✅ PASS | Health, security, hardware, models, plugins, controls, pose/studio presets, outfit/accessory/try-off capabilities |
| Real Uvicorn startup | ✅ PASS | Wheel-based CLI started server; `/api/v1/health` and `/docs` returned HTTP 200 |
| Remote Bearer auth smoke | ✅ PASS | Unauthenticated request returned 401; valid token returned 200 |
| Hardware Advisor | ✅ PASS | Correctly detected CPU-only runner and returned conservative ECO recommendation |
| System benchmark | ✅ PASS | 6/6 CPU/preprocessing microbenchmark cases passed; correctly labeled as **not model inference** |
| CLI parser/help smoke | ✅ PASS | All **18** implemented top-level commands accept `--help`; a stale README-only `studio` CLI claim was found and removed |
| Built-in provider discovery | ✅ PASS | FASHN, CatVTON, CatV2TON, Qwen Image Edit and experimental Try-Off adapters report availability/license/capability diagnostics without importing unavailable runtimes |
| Gradio UI construction | ✅ PASS | `Blocks` app built successfully (52 components/blocks in this environment) |
| Notebook schema validation | ✅ PASS | Colab, Kaggle and Local notebooks validate as nbformat v4 |
| Wheel build | ✅ PASS | PEP 517 wheel built locally with existing build tooling |
| Wheel release verification | ✅ PASS | ZIP integrity, metadata/version and SHA-256 checks passed |
| Wheel CLI import smoke | ✅ PASS | `fashionlab info`, `doctor`, `hardware`, and `release check` executed from installed wheel |
| README/doc local links | ✅ PASS | No broken local Markdown/image links found |
| Secret-pattern scan | ✅ PASS | No committed token/private-key pattern found outside documented placeholders |
| Web local-import scan | ✅ PASS | All `@/` and relative TS/TSX imports resolve to files in the source tree |
| TypeScript parser smoke | ✅ PASS with environment limitation | Global `tsc` found no parser/syntax-class errors; dependency types are unavailable because `node_modules` cannot be installed in this offline runner |
| Full Next.js `npm run typecheck` / `npm run build` | ⚠️ NOT RUN | Runner has no outbound DNS and no cached Next/React packages |
| Ruff / mypy | ⚠️ NOT RUN locally | Tools are not installed/cached and the runner cannot reach package registries; CI installs and runs them |
| Dependency vulnerability audit | ⚠️ CI GATE | Network-backed `pip-audit`/npm checks cannot resolve registries here; Dependabot + CI audit + CodeQL are configured |
| Real VTON / Studio GPU inference | ⚠️ NOT VERIFIED here | No CUDA GPU and no third-party model weights/runtimes were installed |

## Important observations

### 1. Core runtime is healthy

The complete Python suite passes after the GitHub/documentation changes. The test suite covers the architecture from core contracts through APIs, providers, queues, projects, plugins, remote mode and release hardening.

### 2. The runner is CPU-only

FashionLab correctly reported no accelerator and did not pretend CPU benchmarking measured VTON inference. The real-model benchmark path remains separate by design.

### 3. Model availability is honest

Provider adapters are discoverable while unavailable runtimes stay unloaded. CatVTON/CatV2TON correctly report local-checkout requirements; FASHN reports its optional runtime requirement; Qwen/try-off report missing optional Diffusers/Transformers dependencies.

### 4. Web source is structurally consistent, but a production build needs npm access

The TypeScript tree has valid local imports and no parser-class syntax errors in the globally available compiler. A real Next.js typecheck/build still needs the package dependencies from npm. GitHub CI performs this on every push/PR.

### 5. “Perfect” cannot be certified from one environment

No responsible release can guarantee every GPU, driver, model revision and third-party runtime without running that matrix. The repository therefore keeps provider smoke tests optional and explicitly records what was and was not exercised.

## Recommended next verification after pushing to GitHub

Wait for all GitHub Actions checks to complete. On at least one supported NVIDIA workstation, install one redistributable/allowed VTON runtime and run an actual person+garment smoke generation, then record the exact GPU, driver, model revision, runtime revision, seconds/image and peak VRAM in a release note.


### 6. Known-vulnerable Gradio floor was removed

The local runner carries Gradio 6.5.1, which is below the current project minimum after this audit. The package metadata now requires `gradio>=6.6,<7` for Gradio/notebook extras so fresh installations do not resolve to the known `<=6.5.1` SSRF-vulnerable range. The existing UI construction smoke passed on 6.5.1; CI is responsible for validating the supported `>=6.6` dependency line because this runner has no package-registry access.
