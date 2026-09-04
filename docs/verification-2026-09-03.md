# FashionLab verification report — 2026-09-03

This report records what was actually repaired and exercised while preparing the public MVP. It deliberately separates verified application behavior from model inference that requires external weights, optional runtimes, and accelerator hardware.

## Release assessment

**Recommendation: publishable as a transparent pre-alpha MVP.** The core application, API, Gradio UI construction, optimized Next.js studio, local workflows, packaging, and automated quality gates are functional. It should not be marketed as production-ready or as proof that every advertised model integration generates correct output on every GPU.

## Final verification

| Check | Result | Evidence |
|---|---:|---|
| Full Python suite with Gradio installed | ✅ PASS | **259 passed, 1 skipped** on Python 3.12; the skipped case requires Windows symlink capability |
| Minimal server CI suite | ✅ PASS | **258 passed, 2 skipped**; Gradio is intentionally tested in its own CI job |
| Ruff lint | ✅ PASS | Maintained Python sources, tests, launchers, plugins, and notebooks |
| Ruff format | ✅ PASS | **168 files** checked |
| Strict mypy gate | ✅ PASS | **23 MVP-critical source files** covering contracts, SDK, security, registry/capabilities, hardware recommendations, jobs, projects, wardrobe, and API schemas |
| Next.js TypeScript | ✅ PASS | `npm run typecheck` |
| Next.js production build | ✅ PASS | Next.js 16.3.3 compiled and prerendered **19 routes** |
| Running API + web smoke | ✅ PASS | Major studio pages, FastAPI docs, direct health, and same-origin proxied health all returned HTTP 200 |
| Gradio UI smoke | ✅ PASS | **5 / 5** focused UI tests on Gradio 6.26.0 |
| Python dependency audit | ✅ PASS | No known vulnerabilities in the minimal CI environment or the installed Gradio/test environment after raising pytest to a patched release |
| npm production audit | ✅ PASS | **0 known vulnerabilities** |
| Wheel build | ✅ PASS | `fashionlab-0.0.32-py3-none-any.whl` built successfully |
| Wheel integrity verifier | ✅ PASS | ZIP integrity, metadata/version, dependency metadata, and SHA-256 checks passed |
| Clean wheel install | ✅ PASS | Installed into a fresh virtual environment; `fashionlab info`, `doctor`, and `hardware` all succeeded |
| Real model inference | ⚠️ NOT VERIFIED | This machine has no supported GPU and no third-party VTON weights/runtime were installed |

The Python suite emits one upstream Starlette/AnyIO deprecation warning. It does not fail tests or indicate a FashionLab behavior failure.

## Problems fixed in this pass

- Removed the duplicate Campaigns submit identifier that prevented TypeScript compilation.
- Corrected nullable project and try-on result handling in the web studio.
- Corrected WebP thumbnail responses to return `image/webp`.
- Made Windows source-reading tests explicitly UTF-8.
- Made wheel metadata verification robust to CRLF line endings.
- Repaired CI dependency installation so FastAPI tests collect and execute.
- Added the missing Starlette test-client dependency used by the current server stack.
- Added and committed an npm lockfile; CI now uses `npm ci`.
- Added npm production auditing and a dedicated Gradio smoke job to CI.
- Raised the pytest development floor to a version that fixes the advisory found during this audit.
- Enforced Ruff linting/formatting across the maintained Python codebase and added a strict type-check gate for the MVP-critical boundary modules.
- Pinned Turbopack's workspace root so unrelated parent lockfiles no longer produce build warnings.

## Known boundaries before a broader launch

1. Run at least one real person-plus-garment generation on a supported GPU with an explicitly installed provider runtime. Record GPU, driver, runtime revision, model revision, peak VRAM, runtime, and representative outputs.
2. Review each third-party model license. The release verifier correctly warns that CatVTON, CatV2TON, and the experimental FAL try-off integration have non-commercial or restricted terms.
3. Continue extending strict typing beyond the current 23-file MVP gate; the complete tree is already covered by Ruff and the regression suite.
4. Treat generated fashion imagery as visualization, not guaranteed sizing, fit, material, identity, or ecommerce truth.

## Publishing position

The repository is now suitable for GitHub if the README retains its **pre-alpha** label and the real-inference limitation above remains prominent. The strongest next milestone is not more feature surface—it is a reproducible GPU smoke recipe and a small, licensed benchmark set for the primary VTON provider.