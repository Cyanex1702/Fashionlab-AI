# Development

## Quality gate

Run before merging:

```bash
uv venv
uv pip install -e ".[server]" --group dev
uv run --no-sync ruff check src tests apps/gradio plugins notebooks
uv run --no-sync ruff format --check src tests apps/gradio plugins notebooks
uv run --no-sync mypy
uv run --no-sync pytest
```

The strict mypy gate currently covers the MVP contracts, SDK, security boundaries, provider registry/capabilities, hardware recommendations, job queue contracts, project/wardrobe contracts, and API schemas listed in `pyproject.toml`. The complete source tree remains covered by Ruff, formatting, and pytest while the remaining advanced modules are progressively annotated.

## Architecture rules

- Keep `src/fashionlab` independent from `legacy/`.
- Keep the core importable without Torch, Diffusers, Gradio, FastAPI, or Next.js.
- Add model-specific dependencies in dedicated extras/groups when those providers are implemented.
- Do not add network access to configuration/import-time code.
- Prefer typed small modules over monolithic entrypoints.
- New feature work must include tests and update the relevant docs.

## Local validation

For environments where dev tools cannot be downloaded, the dependency-free foundation can still be checked with:

```bash
python -m compileall -q src tests
PYTHONPATH=src:. python -m pytest
PYTHONPATH=src python -m fashionlab.cli.main info
```
