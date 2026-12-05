# Architecture and Rationale

`siglum` is structured around a `#![forbid(unsafe_code)]` Pure Safe Rust core (`siglum_core` + `siglum-worker`) paired with a zero-dependency Python SDK (`siglum`), CLI, and Stdio MCP server.

## Design Decisions
1. **Subprocess Worker vs Native FFI:** Communicating with `siglum-worker --worker` over newline-delimited JSON eliminates ABI coupling and memory-safety risks while keeping cold-start and batch throughput fast.
2. **Exact Pure-Python Fallback:** Every operation in `siglum.rust_core.fallback` mirrors the Rust core so environments without a compiled binary behave identically.
3. **Current-Only Trust (§5.3):** `compute_trust_tier` compares `verified[].at` against `generated.at` in UTC, ensuring agent edits automatically drop stale human reviews to `unverified` (`I204`) until re-reviewed.
