# Changelog

All notable public-release changes should be recorded here. The project is currently pre-alpha and historical implementation details are preserved under `docs/milestones/`.

## 0.0.32 — Production hardening / release verification

### Added

- production upload, path, auth and request hardening;
- bounded persistent job queue with restart-failure recovery;
- disk-reserve protections and model-install preflight checks;
- Plugin SDK API 1.0 and sample plugins;
- release integrity checks and source manifest tooling;
- GitHub-ready README, contributor templates, web CI and CodeQL configuration.
- Raised the Gradio minimum to 6.6 to exclude the known `<=6.5.1` SSRF-vulnerable range.
- Fixed the Next.js production type errors in Campaigns, Projects, and Try On.
- Fixed WebP thumbnail content types, Windows UTF-8 test handling, and CRLF wheel metadata verification.
- Added a reproducible npm lockfile, `npm ci`, production dependency audit, and a dedicated Gradio smoke job to CI.
- Raised the pytest development floor to 9.0.3 after the live advisory scan identified a vulnerability in 8.4.2.
- Enforced Ruff formatting/linting across maintained Python sources and enabled a strict mypy gate for MVP-critical contracts and security/runtime boundaries.

### Notes

Real AI output remains model/runtime/hardware dependent. This release does not bundle all third-party model weights and does not imply commercial rights to third-party models.
