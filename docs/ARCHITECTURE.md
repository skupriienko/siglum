# Architecture — `siglum`

**`siglum`** (`v0.1.3`, `Apache-2.0`, `requires-python = ">=3.10"`, `dependencies = []`) validates, resolves, graphs, and migrates **Open Knowledge Format (OKF) v0.3** bundles with zero runtime Python dependencies. It pairs a `#![forbid(unsafe_code)]` Pure Safe Rust worker (`siglum-worker --worker`) with a 1:1 pure-Python fallback, a CLI (`siglum`), and a Stdio MCP server (`siglum-mcp`).

## Dual-Plane System Topology

```text
+------------------------------------------------------------------------------+
|                       Client & CI/CD Entrypoints                             |
|   CLI: siglum (validate | trust | resolve | graph | index | migrate |        |
|                conflict | benchmark | mcp)                                   |
|   MCP: siglum-mcp (siglum.mcp_server:main, Stdio JSON-RPC 2.0)               |
+--------------------------------------+---------------------------------------+
                                       |
                                       v
+------------------------------------------------------------------------------+
|                     Python Control Plane (src/siglum/)                       |
|   core.py      — OKF v0.3 validator, §5.3 current-only trust evaluator,      |
|                  §6 path/URI resolver, §5.4/§5.5 lifecycle, §9 conflicts     |
|   models.py    — typed report & concept dataclasses                          |
|   rust_core/   — worker dispatch + fallback.py (using_rust_backend())        |
+--------------------+----------------------------------+----------------------+
                     |                                  |
                     v                                  v
+------------------------------------+  +--------------------------------------+
|   Pure Safe Rust Core (rust/)      |  |   OKF v0.3 Bundle Filesystem         |
|   siglum_core crate                |  |   *.md with YAML 1.2 frontmatter     |
|   #![forbid(unsafe_code)]          |  |   Required key: `type` (non-empty)   |
|   siglum-worker --worker pipe      |  |   Non-concepts skipped (README.md)   |
+--------------------+---------------+  +------------------+-------------------+
                     |                                     |
                     +------------------+------------------+
                                        v
+------------------------------------------------------------------------------+
|                 Deterministic Conformance & Provenance Report                |
|   errors_count | i204_concepts (stale verified) | E301 (path escape blocked) |
|   stale_after advisories | deprecated/superseded_by | conflict tie-breaks    |
+------------------------------------------------------------------------------+
```

## Core Validation & Resolution Planes

### 1. Current-Only Trust Tier Evaluator (OKF v0.3 §5.3)
- Evaluates `verified[].at >= generated.at` strictly in UTC.
- If an AI agent or human edits a concept (`generated.at`) *after* its prior human approval (`verified[].at`), `siglum` downgrades trust to *Unverified* and flags the concept under `I204` (`i204_concepts`).
- Recognizes structured actor formats (`<producer>/<version>`, `human:<name>`, `team:<id>`) for cross-team accountability.

### 2. Unified Path & URI Resolver (OKF v0.3 §6)
- Resolves scheme URIs, `/` bundle-root paths, file-relative paths, `%20` percent-encoded segments, and scope descriptors.
- Enforces strict bundle-root sandbox containment: any `..` traversal escaping the bundle root is blocked as **`E301`**.
- Supports permissive fallback checks for legacy v0.2 bundles when migrating forward.

### 3. Permissive Conformance & Non-Concept Skipping
- Every OKF concept file **MUST** carry parseable YAML 1.2 frontmatter containing a non-empty string `type` field.
- Markdown files lacking `type` (e.g., `README.md`, `AGENTS.md`) are treated as non-concepts and skipped cleanly without failing validation.
- Unknown `type` values, custom `x-*` extension keys, missing optional fields, and lifecycle flags (`status: deprecated`, `stale_after`) are surfaced as advisory signals rather than brittle hard syntax errors.

### 4. Lifecycle, Freshness & Conflict Resolution (§5.4, §5.5, §9)
- Tracks `status: deprecated` paired with `superseded_by` target pointers.
- Evaluates `stale_after` expiration timestamps in UTC so downstream RAG/agent pipelines can down-weight or re-verify aged knowledge.
- Implements deterministic 4-step conflict tie-breaking when duplicate or competing concept definitions exist in a bundle.

### 5. Dual-Engine Rust/Python Parity (`src/siglum/rust_core/`)
- `siglum-worker --worker` executes hot-path checks in Pure Safe Rust (`#![forbid(unsafe_code)]`, zero external crates).
- `src/siglum/rust_core/fallback.py` provides an identical pure-Python fallback, selected automatically when the compiled worker is absent (`using_rust_backend()` reports active engine).

## Key Source Modules & Symbols

| Module / Path | Primary Responsibility | Key Symbols / Contracts |
| :--- | :--- | :--- |
| `src/siglum/core.py` | Validation, trust tiers, path resolution, graph, conflict, migration | `validate_bundle`, `I204`, `E301`, `verified[].at >= generated.at` |
| `src/siglum/models.py` | Typed report & bundle dataclasses | `errors_count`, `i204_concepts` |
| `src/siglum/cli.py` | 9-subcommand CLI entrypoint (`siglum.cli:main`) | `validate`, `trust`, `resolve`, `graph`, `index`, `migrate`, `conflict`, `benchmark`, `mcp` |
| `src/siglum/mcp_server.py` | Stdio MCP server (`siglum.mcp_server:main`) | `siglum-mcp` |
| `src/siglum/rust_core/fallback.py` | Exact pure-Python fallback engine | `using_rust_backend()` |
| `rust/` | Pure Safe Rust (`#![forbid(unsafe_code)]`) crate | `siglum_core`, `siglum-worker --worker` |

## AIAG-VDA FMEA Failure Mode Matrix

| Failure Mode | Potential Effect | Severity | Occurrence | Detection | Mitigation |
| :--- | :--- | :---: | :---: | :---: | :--- |
| Agent edits file without re-verification | Stale human approval served as trusted (`I204`) | High | High | High | Current-only UTC rule `verified[].at >= generated.at` |
| Path traversal (`../`) outside bundle root | Arbitrary file read / broken sandbox (`E301`) | High | Low | High | Strict bundle-root containment in §6 resolver |
| Rejecting valid custom `x-*` extensions | Fragile cross-org bundle interoperability | Medium | Medium | High | Permissive OKF v0.3 consumer model |
| Misclassifying `README.md` / `AGENTS.md` | Spurious CI failures on non-concept docs | Low | High | High | Skip Markdown files lacking required `type` key |
| Expired `stale_after` concept silently trusted | Outdated policy/fact fed to agent | High | Medium | Medium | Explicit §5.4/§5.5 lifecycle freshness auditing |
| Ambiguous competing concept definitions | Non-deterministic RAG retrieval | Medium | Low | High | Deterministic 4-step §9 conflict tie-breaking |
| Missing `siglum-worker` binary | Broken CI/local invocation | Low | Medium | High | Automatic pure-Python fallback in `rust_core/fallback.py` |
| Divergent Rust vs Python output | Silent parity regression | High | Low | High | `mutmut` + `hypothesis` differential tests across both paths |

## Verification & Quality Gates

- **Tests:** `pytest` (`addopts = "-W error"`, `pytest-cov>=5.0.0`, `hypothesis>=6.100.0`, `fuzz_long` atheris marker).
- **Static checks:** `ruff` (`line-length = 100`, `target-version = "py310"`), `mypy>=1.14.0`, `bandit>=1.7.8`.
- **Mutation testing:** `mutmut` targeting `src/siglum/core.py` and `src/siglum/rust_core/fallback.py`.
- **License:** `Apache-2.0` (`LICENSE`, `NOTICE`).

## Operational & Integration Guide

### CI/CD Integration Pattern
1. Install `siglum` (`pip install siglum`) or run with the optional compiled `siglum-worker` binary.
2. Execute `siglum validate ./my-bundle --json` on every pull request touching OKF v0.3 concept files.
3. Fail merges on `errors_count > 0` (`E301` path escapes, malformed YAML 1.2 frontmatter) and review `i204_concepts` whenever agents edit previously verified concepts.
4. Use `siglum migrate` when upgrading legacy v0.2 bundles with root-relative paths to strict v0.3 file-relative paths.

### Boundary & Non-Goals
- `siglum` validates structural conformance, trust-tier timestamps, path sandboxing, lifecycle flags, and conflict tie-breaking.
- It does **not** perform Markdown prose linting (pair with `Vale`), general Markdown formatting (`markdownlint`), live HTTP link checking (`Lychee`), or vector similarity search.

## Appendix: Package Metadata

- **Version:** `0.1.3` (`pyproject.toml`), `Apache-2.0`, `requires-python = ">=3.10"`, `dependencies = []`.
- **Entrypoints:** `siglum = "siglum.cli:main"`, `siglum-mcp = "siglum.mcp_server:main"`.


