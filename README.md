# siglum

[![Version: 0.1.1](https://img.shields.io/badge/version-0.1.1-blue.svg)](CHANGELOG.md)
[![Python 3.10+](https://img.shields.io/badge/python-3.10+-blue.svg)](https://www.python.org/downloads/)
[![Rust: 2021 (Pure Safe)](https://img.shields.io/badge/rust-forbid(unsafe_code)-orange.svg)](rust/Cargo.toml)
[![License: Apache-2.0](https://img.shields.io/badge/License-Apache--2.0-blue.svg)](LICENSE)

Agent edits frequently invalidate prior human approvals without updating metadata, while relative path escapes and schema drift break downstream knowledge pipelines. `siglum` validates, resolves, and migrates Open Knowledge Format (OKF) v0.3 bundles with zero runtime dependencies, pairing a `#![forbid(unsafe_code)]` Pure Safe Rust core with a Python SDK, CLI, and Stdio MCP server to catch stale verifications (`I204`), path escapes (`E301`), and schema drift before knowledge reaches production.

## The Problem
Agent edits frequently invalidate prior human approvals without updating metadata, while relative path escapes and schema drift break downstream knowledge pipelines.

## Key Capabilities

- **Current-Only Trust Tiers (§5.3):** Evaluates `verified[].at >= generated.at` in UTC; flags edits that invalidate prior human reviews (`I204`).
- **Unified Path & URI Resolution (§6):** Resolves scheme URIs, `/` bundle-root paths, file-relative paths, `%20` encoding, scope descriptors, and blocks `..` escapes (`E301`).
- **Lifecycle & Conflict Resolution (§5.4, §5.5, §9):** Enforces `status: deprecated` + `superseded_by`, `stale_after` freshness, and deterministic 4-step conflict tie-breaking.
- **Pure Safe Rust Core + Python Parity:** Persistent `siglum-worker --worker` pipe with automatic pure-Python fallback.
- **CLI & Stdio MCP Server:** `siglum` CLI (`validate`, `trust`, `resolve`, `graph`, `index`, `migrate`, `conflict`, `benchmark`, `mcp`) and `siglum-mcp`.

## Quickstart

```bash
pip install siglum
siglum validate ./my-bundle --json
```

```python
import siglum

report = siglum.validate_bundle("./my-bundle")
print(report.errors_count, report.i204_concepts)
```

Runnable examples are in [examples/](examples/) (`01_quickstart.py`, `02_real_world_pipeline.py`, `03_edge_cases_and_benchmark.py`).

## Technical Architecture & Specialist Reference

- **Specification:** [docs/spec.md](docs/spec.md)
- **Architecture & FMEA:** [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md)
- **Competitive Research:** [docs/COMPETITIVE_RESEARCH.md](docs/COMPETITIVE_RESEARCH.md)
- **Python SDK (`src/siglum/`):** `core.py` (validation, trust tiers, path resolution, graph, conflict, migration), `models.py` (typed dataclasses), `cli.py`, `mcp_server.py`, and `rust_core/`.
- **Rust Worker (`rust/`):** `#![forbid(unsafe_code)]` `siglum_core` crate (`siglum-worker --worker`) with automatic pure-Python parity fallback (`using_rust_backend()`).

## Competitive Comparison Matrix

See [docs/COMPETITIVE_RESEARCH.md](docs/COMPETITIVE_RESEARCH.md) for the ecosystem comparison matrix.

| Dimension | `siglum` | Ad-hoc Scripts | Heavyweight Platforms | Manual Workflow |
| :--- | :---: | :---: | :---: | :---: |
| Offline deterministic execution | Yes | Partial | No (cloud/JVM) | No |
| Zero heavyweight runtime deps | Yes | Yes | No | N/A |
| Structured verification / tests | Yes | Rarely | Complex setup | Error-prone |
| Local CI / reproducible output | Yes | Unreliable | Vendor-locked | Manual |

## When NOT to Use

Do **not** use `siglum` as a general-purpose YAML/Markdown linter for non-OKF repositories, or as a vector/embedding search engine. It is built strictly for OKF v0.3 bundle conformance, trust-tier provenance, and path/graph integrity.

## Maintainer

Serhii Kupriienko (@skupriienko) — https://github.com/skupriienko · https://skupriienko.github.io/

## License

Licensed under the [Apache License, Version 2.0](LICENSE). See [NOTICE](NOTICE).
