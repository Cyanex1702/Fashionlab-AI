# MILESTONE 5 COMPLETED — Model Manager

## Goal

Add persistent model-management foundations without coupling FashionLab Core to arbitrary Hugging Face repositories or silently executing remote Python code.

## What was added

### Persistent Model Manager

Added `src/fashionlab/models/manager.py` with:

- `ModelManager`;
- `ModelInspection`;
- `CompatibilityReport`;
- `InstalledModel`;
- `InstalledRevision`;
- `ModelSearchResult`;
- `HuggingFaceFile`.

The manager database is separate from the in-process `ModelRegistry`.

### Hugging Face integration

Implemented lazy Hub operations:

- search;
- inspect;
- install;
- update;
- rollback;
- uninstall;
- installed-model inventory;
- active-folder lookup.

`huggingface-hub` is an optional `model-manager` extra and is not imported by normal FashionLab startup.

### Compatibility scanner

Inspection records:

- repository ID;
- requested revision;
- resolved commit SHA;
- pipeline tag;
- library name;
- private/gated state;
- repository/file-size metadata when available;
- license metadata when present;
- conservative commercial-use signal only for unambiguous known cases;
- safetensors presence;
- common pickle-style weight presence;
- Python files;
- custom `auto_map` remote-code requirement;
- Hub security summary when returned.

Compatibility remains conservative:

- known primary repository + registered built-in adapter -> `supported-provider`;
- arbitrary repository -> `adapter-required`.

A Diffusers metadata signal is reported as `detected`, not treated as proof that the model implements FashionLab virtual try-on.

### Revision management

Every install requires a concrete 40-character resolved commit SHA.

Layout:

```text
cache/model-manager/huggingface/<repo-key>/
├── .fashionlab-model.json
└── snapshots/
    ├── <commit-a>/
    └── <commit-b>/
```

Update keeps older snapshots. Rollback only changes the active revision and does not redownload.

### Security

Added:

- strict `owner/model` repository-ID validation;
- commit-SHA pin requirement;
- path containment checks for destructive operations and stored revision paths;
- temporary download directories with cleanup on failure;
- repository Python excluded from managed snapshots by default;
- explicit `--include-remote-code-files` opt-in for storing Python source;
- storing code still never imports/executes it;
- `REMOTE CODE REQUIRED` detection from custom `auto_map` metadata;
- `FASHIONLAB_ALLOW_REMOTE_CODE=false` default;
- explicit future execution guard raising `RemoteCodeRequiredError`;
- offline-mode blocking for Hub search/inspect/install/update.

### License handling

FashionLab does not invent missing license data.

Unknown model-card license -> `license: null` plus compatibility note to review the repository license.

Commercial-use signal is only inferred for a small set of unambiguous permissive licenses and obvious non-commercial license IDs; other licenses remain `null` rather than being guessed.

### CLI

Added:

```bash
fashionlab models search QUERY
fashionlab models inspect OWNER/MODEL
fashionlab models install OWNER/MODEL
fashionlab models installed
fashionlab models update OWNER/MODEL
fashionlab models rollback OWNER/MODEL
fashionlab models uninstall OWNER/MODEL
fashionlab models folder OWNER/MODEL
```

Existing provider commands remain backward compatible:

```bash
fashionlab models
fashionlab models list
fashionlab models load MODEL_ID
fashionlab models unload MODEL_ID
```

## Files changed / added

Major additions/changes:

- `src/fashionlab/models/manager.py`
- `src/fashionlab/models/__init__.py`
- `src/fashionlab/core/exceptions.py`
- `src/fashionlab/core/config.py`
- `src/fashionlab/app.py`
- `src/fashionlab/cli/main.py`
- `tests/test_model_manager.py`
- `tests/test_config.py`
- `tests/test_cli.py`
- `tests/test_import.py`
- `docs/model-manager.md`
- `docs/models.md`
- `docs/installation.md`
- `docs/architecture.md`
- `README.md`
- `.env.example`
- `pyproject.toml`

Version: `0.0.6`

Milestone: `5`

## Architecture decisions

1. **Installed is not runnable.** The model manager stores repositories; providers execute models.
2. **Resolved revisions are immutable identities.** Branch/tag inputs are resolved before installation.
3. **Remote Python is a separate trust surface.** Model file download is never equivalent to code execution.
4. **Unknown compatibility stays unknown.** Generic Hub repositories require adapters.
5. **Hub dependency remains optional/lazy.** Normal FashionLab import/listing does not import `huggingface_hub`.
6. **Rollback is local.** Previous installed revisions stay on disk until explicitly removed.
7. **Offline mode remains useful.** Local inventory/rollback/uninstall still work while network operations are blocked.

## Tests run

Final implementation suite before packaging:

```text
108 passed
```

Coverage includes:

- metadata normalization;
- unknown/non-commercial/permissive license signals;
- safetensors/pickle detection;
- custom remote-code detection;
- explicit remote-code execution guard;
- known-provider vs adapter-required compatibility;
- Hugging Face search normalization;
- repo-ID validation;
- install pinning;
- default Python exclusion;
- explicit Python-source inclusion without execution;
- update;
- rollback;
- per-revision uninstall;
- full uninstall;
- offline restrictions;
- offline local inventory;
- CLI inventory/inspection surfaces;
- default remote-code configuration;
- package import isolation.

## Known limitations

- This execution runner cannot resolve live Hugging Face downloads because outbound DNS/network access is unavailable. Hub integration is therefore tested with injected/mocked Hub responses and snapshot downloaders.
- No arbitrary Hugging Face model is automatically turned into a FashionLab provider. This is deliberate.
- `FASHIONLAB_ALLOW_REMOTE_CODE` is only a policy gate/foundation in Milestone 5; there is no generic remote-code model loader yet.
- The manager does not automatically convert pickle weights to safetensors.
- OS file-browser launching is intentionally not implemented in the core; `models folder` returns the path.
- Ruff/mypy/`uv lock` depend on development packages/pinned Git dependencies unavailable in this runner's offline cache; their project configuration remains present and CI is expected to enforce them in a networked environment.

## How to run

Core:

```bash
python -m pip install -e .
fashionlab info
fashionlab models
fashionlab models installed
```

Hub manager:

```bash
python -m pip install -e ".[model-manager]"
fashionlab models search "virtual try on"
fashionlab models inspect fashn-ai/fashn-vton-1.5
fashionlab models install fashn-ai/fashn-vton-1.5
```

Security default:

```text
FASHIONLAB_ALLOW_REMOTE_CODE=false
```

## Next milestone

Milestone 6 — Gradio Development UI.

## Final artifact verification

The packaged source ZIP was extracted into a separate directory and validated:

```text
SOURCE_MANIFEST.sha256   106 / 106 verified
pytest                   108 passed
compileall               PASS
fashionlab info          PASS
fashionlab models        PASS
fashionlab models installed PASS
```

The `0.0.6` wheel was also installed with `--no-deps` into a clean target directory while reusing this runner's already-installed Pillow/PyYAML core dependencies:

```text
wheel target install     PASS
fashionlab info          PASS
models installed         PASS
provider listing         PASS
huggingface_hub import isolation PASS
```

A completely dependency-empty virtual environment was also attempted with `--no-deps`; as expected it could not start FashionLab because Pillow was absent. This was an environment/dependency omission in that deliberately no-dependency venv, not a wheel build failure.

Offline quality-tool attempts:

```text
uv lock                   NOT RUN TO COMPLETION — pinned FASHN Git commit not cached
uv run ruff check .       NOT RUN TO COMPLETION — same offline Git resolution blocker
uv run mypy               NOT RUN TO COMPLETION — same offline Git resolution blocker
```

No Ruff/mypy success is claimed.
