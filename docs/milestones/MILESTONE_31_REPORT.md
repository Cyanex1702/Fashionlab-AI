# MILESTONE 31 REPORT — Release Verification & Distribution

## Status

Completed as a release-gate extension. This milestone is not defined by the supplied master build prompt; it intentionally adds no new FashionLab product area.

## What was added

- package version advanced to `0.0.32` for the Milestone 31 handoff;
- `fashionlab release check` command;
- wheel ZIP, package name/version metadata, and SHA-256 verification;
- deterministic offline runtime/storage/dependency readiness checks;
- provider licensing warning checks when invoked through the CLI;
- `MANIFEST.in` for complete source-distribution handoff content;
- `RELEASE_CHECKLIST.md`;
- production/security docs and release CI steps;
- notebook version pins updated to the release version.

## Architecture decisions

Milestone 31 is deliberately a verification layer rather than an invented feature milestone. Product/API architecture remains backward-compatible with Milestone 30, except for the expected health/info milestone number and package version changes.

Release checks distinguish `fail` from `warn`. Unknown or commercially restricted third-party model licensing is surfaced as a warning because FashionLab must not invent or reinterpret license facts.

## Tests run

- `PYTHONPATH=src python -m pytest -q`: **260 passed**.
- `python -m compileall -q src tests`: passed.
- source `fashionlab release check`: passed with expected licensing warnings for providers that declare non-commercial/restricted use.
- wheel/sdist build, artifact verification, and fresh-venv install/CLI smoke checks are part of the final release gate.
- the Python regression suite includes static Next.js source checks; a local `next build`/TypeScript run is not claimed because this offline handoff has no installed `apps/web/node_modules` or package lock.

`ruff` and `mypy` are configured by the project but are not installed/cached in this offline runner, so this handoff does not falsely report those two commands as executed. Network-backed dependency advisory lookup is delegated to CI, where `pip-audit` is configured.

## Known limitations

GPU/model integration is not asserted unless the runner has the required hardware and model weights. The local release runner is also not a substitute for network-backed dependency advisory data or a full frontend dependency install/build.

## How to verify

```bash
fashionlab release check
fashionlab release check --artifact dist/fashionlab-0.0.32-py3-none-any.whl
```

## Next milestone

No Milestone 32 is defined by the supplied master build plan. Future work should be driven by a new explicit scope rather than silently extending the plan.
