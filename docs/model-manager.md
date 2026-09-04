# Model Manager

Milestone 5 adds a persistent model-management layer separate from `ModelRegistry`.

`ModelRegistry` answers **which provider adapters can run in this process**. `ModelManager` answers **which model repositories/revisions are inspected or stored on disk**. An installed Hugging Face repository is not automatically a runnable FashionLab model.

## Optional dependency

The common FashionLab import remains lightweight. Hub operations lazily require:

```bash
python -m pip install -e ".[model-manager]"
```

This installs `huggingface-hub`; it does not install Transformers, Diffusers, Torch, or execute repository Python.

## Search

```bash
fashionlab models search "virtual try on" --limit 10
```

Optional filtering:

```bash
fashionlab models search "fashion" --pipeline-tag image-to-image
```

## Inspect

```bash
fashionlab models inspect username/model-id
fashionlab models inspect username/model-id --revision main
```

Inspection reports, when the Hub exposes them:

- resolved commit SHA;
- pipeline tag;
- library name;
- repository size/file sizes;
- model-card license signal;
- gated/private state;
- safetensors availability;
- pickle-style weight presence;
- Python files;
- `auto_map`-style remote-code requirement;
- Hub security summary;
- FashionLab compatibility.

Missing license metadata is reported exactly as unknown; FashionLab does not invent a license.

## Compatibility scanner

Compatibility is conservative:

```text
Known built-in repository
        ↓
provider adapter recognized
        ↓
supported-provider
```

For an arbitrary Hub repository:

```text
repository metadata/files
        ↓
can be downloaded locally
        ↓
no registered provider adapter
        ↓
adapter-required
```

Seeing `library_name: diffusers` is reported as `diffusers_status: detected`; it is not treated as proof that a generic model implements FashionLab virtual try-on.

## Install

```bash
fashionlab models install username/model-id
```

FashionLab first resolves the requested branch/tag to a concrete 40-character commit SHA, then downloads into:

```text
~/.fashionlab/cache/model-manager/huggingface/<repo-key>/snapshots/<commit-sha>/
```

The installation record stores every installed revision, active revision, local path, local byte size, license signal, task/library metadata, provider mapping where known, and remote-code state.

### Remote-code files

By default repository `*.py` files are excluded from managed snapshots when the repository contains Python source:

```bash
fashionlab models install username/model-id
```

If a user explicitly wants to inspect/store those source files:

```bash
fashionlab models install username/model-id --include-remote-code-files
```

This **downloads** Python files but does not import or execute them.

For future generic loaders the separate execution gate defaults to:

```text
FASHIONLAB_ALLOW_REMOTE_CODE=false
```

A repository whose config indicates custom remote code is labeled:

```text
REMOTE CODE REQUIRED
```

Execution remains blocked unless a future execution path receives explicit trust for a pinned revision.

## Update and rollback

```bash
fashionlab models update username/model-id
fashionlab models rollback username/model-id
```

`update` resolves a new pinned commit and keeps the old snapshot. `rollback` switches the active revision to the most recently installed non-active snapshot without redownloading.

Target a specific installed revision:

```bash
fashionlab models rollback username/model-id --revision <commit-sha>
```

## Uninstall

Remove one revision:

```bash
fashionlab models uninstall username/model-id --revision <commit-sha>
```

Remove the complete managed installation:

```bash
fashionlab models uninstall username/model-id
```

Deletion is constrained to the FashionLab model-manager root. Tampered records that point outside that root are rejected.

## Inventory

```bash
fashionlab models installed
fashionlab models folder username/model-id
```

`folder` returns the active local snapshot path; it does not launch the OS file browser so the core remains portable and UI-independent.

## Offline mode

With:

```text
FASHIONLAB_OFFLINE=true
```

Hub search/inspection/install/update are blocked. Existing managed records can still be listed, rolled back, opened by path, and uninstalled.
