# Changelog

## [0.1.3] - 2026-12-22

- Package CI matrix/atheris/Rust build fixes and pre-commit v4 updates; synchronize pyproject.toml, rust/Cargo.toml, and package __version__ for v0.1.3.

## [0.1.2] - 2026-12-12

### Changed
- Standardized CI matrix, packaging floors, 5-tier smoke tests, and release hygiene.

## [0.1.1] - 2026-12-08

### Added
- Concise technical specification in `docs/spec.md` covering OKF v0.3 validation, current-only trust tiers (§5.3), path resolution (§6), and Pure Safe Rust parity.
- Pain-first `pyproject.toml` description and refreshed `README.md` with version badge, `## Technical Architecture & Specialist Reference`, `## When NOT to Use`, and `## Maintainer`.

## 0.1.0 (2026-12-05)
- Initial release of `siglum`: Pure Safe Rust (`#![forbid(unsafe_code)]`) OKF v0.3 core, Python SDK, CLI, and Stdio JSON-RPC 2.0 MCP server.
