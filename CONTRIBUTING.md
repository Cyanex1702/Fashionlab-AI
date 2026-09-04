# Contributing to FashionLab

Thanks for helping build FashionLab. The project is intentionally model-agnostic: product logic belongs in reusable FashionLab modules, while model-specific behavior belongs behind providers/plugins.

## Before you start

- Search existing issues before opening a duplicate.
- Open an issue before a large architectural change or new runtime dependency.
- Never include private photos, tokens, proprietary model weights, or licensed datasets in an issue/PR.
- Review `SECURITY.md` for security-sensitive changes.

## Development setup

Python 3.11–3.13 is supported.

```bash
uv venv
uv pip install -e . --group dev
```

The `uv pip` flow is preferred for contributor setup because it installs the core + development group without resolving every optional model runtime. Install task-specific extras only when you are actively working on them.

Run the Python quality gate:

```bash
uv run --no-sync ruff check .
uv run --no-sync ruff format --check .
uv run --no-sync mypy
uv run --no-sync pytest
```

For the web studio:

```bash
cd apps/web
npm install
npm run typecheck
npm run build
```

## Architectural rules

- Keep heavy AI imports lazy.
- Do not make `import fashionlab` import Torch/Diffusers/Transformers/Gradio/FastAPI.
- Keep UI and transport layers out of inference implementations.
- Add provider capabilities rather than checking provider names in generic code.
- Never silently execute remote Python or silently switch models.
- Do not stretch source images to square model resolutions.
- Treat non-CUDA execution as a first-class possibility.
- Record reproducibility settings where generation behavior changes.

## Tests

Behavior changes need tests. GPU/model smoke tests may be marked/skipped when weights or compatible hardware are unavailable, but interfaces and validation should still have deterministic tests.

For a bug fix, add a regression test that fails before the fix and passes after it whenever practical.

## Pull requests

Keep PRs focused. In the description include:

- what changed and why;
- affected modules/interfaces;
- tests and checks run;
- GPU/model runtime used, if any;
- new dependencies or license considerations;
- screenshots for UI changes when practical.

## Plugin/provider contributions

A provider should clearly declare its task, categories/inputs, optimization support, runtime requirements, maturity, and license metadata source. If a runtime requires custom local Python, require explicit trust and do not auto-install or auto-execute it.

Use the sample plugins in `plugins/` and `docs/plugins.md` as the SDK reference.
