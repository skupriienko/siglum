# Siglum Technical Specification (`docs/spec.md`)

**Standard:** Open Knowledge Format (OKF) v0.3 (`OKF_VERSION`)  
**Package Version:** `0.1.1`

## 1. Overview

`siglum` is a zero-dependency OKF v0.3 engine pairing a Pure Safe Rust (`#![forbid(unsafe_code)]`) core with a Python SDK, CLI, and Stdio JSON-RPC 2.0 MCP server. It validates knowledge bundles, computes current-only trust tiers, resolves bundle paths safely, builds concept graphs, and resolves multi-source conflicts deterministically.

## 2. Core Semantics (`core.py` & `models.py`)

- **Frontmatter & Document Validation:** `parse_frontmatter()`, `validate_document()` -> `DocumentValidationReport`, `validate_bundle()` -> `BundleValidationReport`.
- **Current-Only Trust Tiers (§5.3):** `compute_trust_tier()` -> `TrustReport`. Compares `verified[].at >= generated.at` in UTC; flags edits made after verification (`I204`) so stale human approvals cannot mask agent edits.
- **Path & URI Resolution (§6):** `resolve_path()` -> `ResolvedPath`. Resolves scheme URIs, `/` bundle-root paths, file-relative paths, `%20` percent-encoding, and scope descriptors while blocking `..` directory traversal escapes (`E301`).
- **Lifecycle & Freshness (§5.4, §5.5):** `check_freshness()` -> `FreshnessReport` (`stale_after`), `follow_supersession()` (`status: deprecated` + `superseded_by`).
- **Graph, Indexing & Conflict Resolution (§9):** `build_graph()` -> `GraphReport`, `generate_indexes()`, `resolve_conflict()` -> `ConflictDecision` (deterministic 4-step tie-breaker), `migrate_document()` / `migrate_bundle()` -> `MigrationReport`, `benchmark_bundle()`.

## 3. Architecture & Tooling

- **Python SDK (`src/siglum/`):** `core.py`, `models.py`, `cli.py`, `mcp_server.py`, `rust_core/`.
- **Pure Safe Rust Core (`rust/`):** `#![forbid(unsafe_code)]` persistent pipe worker (`siglum-worker --worker`) with automatic pure-Python parity fallback (`using_rust_backend()`).
- **CLI & MCP:**
  - `siglum` (`validate`, `trust`, `resolve`, `graph`, `index`, `migrate`, `conflict`, `benchmark`, `mcp`)
  - `siglum-mcp` (Stdio JSON-RPC 2.0 MCP server)
