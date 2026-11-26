# Production Hardening and Release Operations

Milestone 30 hardens FashionLab's local API/worker boundary. Milestone 31 is an explicit release-verification extension used by this handoff because the master build plan ends at Milestone 30.

## Resource limits

The following settings have conservative defaults and can be changed without code modifications:

| Environment variable | Default | Purpose |
| --- | ---: | --- |
| `FASHIONLAB_MAX_PENDING_JOBS` | `100` | Maximum non-terminal jobs accepted by each local worker. |
| `FASHIONLAB_MIN_FREE_DISK_MIB` | `256` | Absolute free-space reserve used by queue/output writes. A 2% disk reserve is also applied by the hardening helper. |
| `FASHIONLAB_MAX_UPLOAD_MIB` | `32` | Maximum size of each validated image upload. |
| `FASHIONLAB_MAX_REQUEST_MIB` | `256` | Maximum declared HTTP request body size. Must be at least the upload limit. |

The API returns `503` with `Retry-After` when queue backpressure is hit and `507` when the free-disk reserve cannot be preserved. Hugging Face installs also preflight the inspected repository-size estimate against the same reserve before starting a snapshot download.

## Upload boundary

Primary image ingress uses `validate_image_upload`, which checks byte size, supported image format, decoded dimensions/pixel count, and actual decodability. Validation is based on decoded content rather than trusting the multipart filename or MIME type.

The global request-envelope limit is a second line of defense against unexpectedly large multipart requests. Reverse proxies should enforce a matching or tighter body-size limit.

## Filesystem containment

`resolve_within()` resolves symlinks and rejects any candidate that escapes its storage root. Existing project, wardrobe, batch, campaign, arena, plugin, and job stores retain their ID/path-specific checks; the new helper is used by hardened queue storage and is available to future stores.

## Queue backpressure and crash recovery

Local worker records are atomically persisted under the job records directory. Completed/failed/cancelled records survive restart. A record that was `queued`, `loading_model`, `preprocessing`, `generating`, or `postprocessing` when the process died is recovered as:

```text
failed
error.type = WorkerRestarted
```

FashionLab does not serialize arbitrary Python work callables and therefore does not pretend that an interrupted GPU inference can be resumed safely. The client may explicitly resubmit/reproduce the work.

One `LocalJobQueue` worker still executes one job at a time. Multi-GPU mode creates one such worker per detected accelerator and rebuilds job-to-worker mappings from persisted history on startup.

## API hardening

API responses add:

```text
X-Content-Type-Options: nosniff
X-Frame-Options: DENY
Referrer-Policy: no-referrer
Cache-Control: no-store
Cross-Origin-Resource-Policy: same-origin
```

`GET /api/v1/security` exposes non-secret hardening diagnostics: resource limits, disk capacity, remote/auth mode, and remote-code default.

Non-loopback serving keeps the existing explicit opt-in and Bearer authentication requirements. A token file used by a remote server must be mode `0600` (or equivalently private) on POSIX. FashionLab still expects TLS/VPN termination outside the Python process for untrusted networks.

## Model/plugin trust and licensing

Plugin discovery remains metadata-only and activation remains explicit. Model custom code remains disabled by default. `fashionlab release check` inspects built-in provider license metadata and warns when a license is unknown or when a provider explicitly declares non-commercial use. Warnings are informational; FashionLab does not reinterpret third-party license terms.

## Dependency vulnerability process

CI exports the resolved core dependency set and audits it with `pip-audit`. Dependabot monitors Python, npm, and GitHub Actions dependencies. An advisory scanner requires current vulnerability data, so a network-backed audit is a CI/release operation rather than something FashionLab claims to complete offline.

## Release verification

Run:

```bash
fashionlab release check
fashionlab release check --artifact dist/fashionlab-0.0.32-py3-none-any.whl
```

The check validates supported Python, writable local storage, disk reserve, remote-code default, required base dependencies, provider license metadata (when run through the CLI), and optional wheel ZIP/metadata/hash integrity.

Build artifacts with:

```bash
uv build
```

Then install the wheel into a clean environment and run:

```bash
fashionlab info
fashionlab doctor
fashionlab release check --artifact dist/fashionlab-0.0.32-py3-none-any.whl
```

GPU/model smoke tests remain separate because model weights and compatible accelerators may not be present in the release test machine.
