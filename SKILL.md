---
name: siglum
description: Validate, inspect trust tiers, resolve paths, build PageRank graphs, and migrate Open Knowledge Format (OKF) v0.3 bundles using the siglum CLI and MCP server.
compatibility: Python >= 3.10 (zero runtime dependencies); optional Pure Safe Rust worker binary.
metadata:
  author: Serhii Kupriienko
  version: "0.1.0"
  license: Apache-2.0
---

# siglum Agent Skill

Use `siglum` whenever working with Open Knowledge Format (OKF) v0.3 bundles:
- `siglum validate <bundle_root> --json`
- `siglum trust <file_path> --json`
- `siglum migrate <bundle_root> --apply --json`
- `siglum-mcp` for Stdio JSON-RPC 2.0 MCP integration (`siglum_validate`, `siglum_trust`, `siglum_resolve_path`, `siglum_graph`, `siglum_resolve_conflict`, `siglum_migrate`).
