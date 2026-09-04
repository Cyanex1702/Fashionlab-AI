# FashionLab Security Policy

FashionLab processes personal images and can execute explicitly trusted local plugin/model runtime code. Security-sensitive defaults are therefore local-first and deny-by-default.

## Supported release line

The current development release line is `0.0.x`. Security fixes are applied to the latest milestone/release build; older milestone handoffs are snapshots and are not maintained as parallel security branches.

## Reporting a vulnerability

Use the repository host's private security-advisory mechanism when available. If that is not available, contact the repository maintainers privately before publishing exploit details. Include the affected version, reproduction steps, impact, and whether the issue requires local trust, remote exposure, or a malicious file/model/plugin.

Do not attach private user photographs, API tokens, proprietary model weights, or other secrets to a public report.

## Security boundaries

- Remote serving is loopback-only unless `--allow-remote` is explicitly supplied.
- Non-loopback serving requires a strong Bearer token; token files used for remote serving must be private on POSIX systems.
- Bearer authentication does not provide encryption. Use TLS, a VPN, or an encrypted tunnel on untrusted networks.
- Remote model/plugin Python is not executed silently. Explicit trust remains required.
- Uploaded images are decoded and validated before primary inference paths; EXIF/private metadata is stripped by image handling.
- Filesystem helpers reject traversal and symlink escapes from protected roots.
- The local inference queue is bounded and persisted. Jobs interrupted by a process restart are reported as failed rather than falsely resumed.
- Disk-reserve checks reject new work before FashionLab consumes the configured final free-space reserve.

## Dependency advisories

CI performs a dependency vulnerability audit for the resolved core runtime dependency set. Dependabot is also configured for Python, GitHub Actions, and the web application. A clean dependency audit does not imply that third-party model weights or remote repositories are trusted.
