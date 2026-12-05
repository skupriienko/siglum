# siglum

`siglum` validates, resolves, and migrates Open Knowledge Format (OKF) v0.3 bundles with zero runtime dependencies. It pairs a `#![forbid(unsafe_code)]` Pure Safe Rust core with a Python SDK, CLI, and Stdio MCP server to catch stale agent-edited verifications (`I204`), path escapes, and schema drift before knowledge reaches production.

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

## When NOT to Use

Do **not** use `siglum` as a general-purpose YAML/Markdown linter for non-OKF repositories, or as a vector/embedding search engine. It is built strictly for OKF v0.3 bundle conformance, trust-tier provenance, and path/graph integrity.
