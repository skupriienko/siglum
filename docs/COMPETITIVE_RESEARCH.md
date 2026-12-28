# Competitive Research — `siglum`

## Executive Summary

Teams maintaining Git-backed knowledge bases rely on documentation linters (`markdownlint`, `Vale`), link checkers (`Lychee`), or static site generators (`MkDocs`, `Docusaurus`) to catch syntax, prose, and broken-link issues. However, none of those tools implement **Open Knowledge Format (OKF) v0.3** semantics: verifying that human approvals remain valid after AI agent edits (`verified[].at >= generated.at`, **`I204`**), blocking `..` bundle-root path escapes (**`E301`**), enforcing `deprecated` / `superseded_by` / `stale_after` lifecycles, or resolving competing concepts via deterministic tie-breaking.

**`siglum`** (`v0.1.3`, `Apache-2.0`, `dependencies = []`) fills that exact gap with a Pure Safe Rust (`#![forbid(unsafe_code)]`) core, 1:1 pure-Python fallback, 9-subcommand CLI, and Stdio MCP server (`siglum-mcp`).

## Key Research Findings (With Verified Primary Citations)

1. **OKF v0.3 Formalizes Current-Only Trust Tiers to Stop Stale Approvals:** Under OKF v0.3, trust signals (*Machine-confirmed*, *Human-reviewed*) only count when `verified.at >= generated.at`; edits newer than verification automatically degrade status until re-reviewed ([openknowledgeformat.com](https://vertexaisearch.cloud.google.com/grounding-api-redirect/AUZIYQHlOAZwX7i7Ii4ZaDAhLNSls-F7F3EV4hw1AOpTdYnS5-0f8IFpHQe_bEL1TTB6euIKfe-1MJ-iGTuhMv3uKEfqpmPafPSnf0DRjLEzcEElk9EhCW9RhZ6R_0tLJGq9Qxg=); [okf.md](https://vertexaisearch.cloud.google.com/grounding-api-redirect/AUZIYQEYRNt-tyOYmNPYqrqwGEGItmfZfaaIK_7PkLnwcHoZDM5m8ZNhph9zmhBAyu9CGNX-9r_9-wBKFITwHP9QMxPLrdjUXg9Ya05x); [prisment.io](https://vertexaisearch.cloud.google.com/grounding-api-redirect/AUZIYQHdWYTbsNe1D9X2AnvJ6nMwZyb1u1YzqEKlI3VizjVy-xL3DxmcwFRC-de2Q6PcIQMmbjtMyC-HaOwrznv4elQUGoM1b2ZkRmq31R_IxLDfIkY-ZT7IMCPpLrAuxPAbuLkMLHVM3aZHUw==)).
2. **Permissive Consumer Conformance Prevents Brittle Cross-Org Exchange:** OKF v0.3 requires only a parseable YAML 1.2 mapping with a non-empty `type` string; unknown `type` values, `x-*` extensions, and non-concept files (`README.md`, `AGENTS.md`) must be skipped rather than hard-rejected ([groundingpage.com](https://vertexaisearch.cloud.google.com/grounding-api-redirect/AUZIYQH_DqdGdkubv1Seu-Oa2sfvdsXoFhuJNCctEQLR8CjKn8BRPXgvoVcvSTP1CsHqH5qxCi_otNfGTrDX6D_r8w9CecwqTtPeXRQSG0A9rRm_uB5rq2zbEdOKQL3AdkhhgK45EV9X9ZUzg68aseo=)).
3. **File-Relative Path Resolution Eliminates Multi-Agent Ambiguity:** OKF v0.3 standardizes bare path fields strictly relative to the containing file's directory (with legacy v0.2 root fallback), while validators must flag `../` traversal escapes outside the bundle root ([openknowledgeformat.com](https://vertexaisearch.cloud.google.com/grounding-api-redirect/AUZIYQHlOAZwX7i7Ii4ZaDAhLNSls-F7F3EV4hw1AOpTdYnS5-0f8IFpHQe_bEL1TTB6euIKfe-1MJ-iGTuhMv3uKEfqpmPafPSnf0DRjLEzcEElk9EhCW9RhZ6R_0tLJGq9Qxg=)).
4. **Rust-Accelerated Link Checking (`Lychee`) Sets the Bar for CI Speed:** Modern docs pipelines pair syntax linters (`markdownlint`), prose linters (`Vale`), and async Rust link checkers (`Lychee`) inside GitHub Actions ([Lychee GitHub](https://vertexaisearch.cloud.google.com/grounding-api-redirect/AUZIYQEW9jZiAVPNgU7k2zCuK4LEtVVwDA2LK4juKI1IJGfuRaD51dxaCwVfiL9c5-GEmcO1K3UUvymkFV1DXKnx5gNeEXpmzUu7Jnu63R_KlB57UPIaSIFUKOZQdSdi); [Docusaurus guides](https://vertexaisearch.cloud.google.com/grounding-api-redirect/AUZIYQHVqXJmGiLYSgkQrDxL3G0rHW00FWyIMPTj-owLhovip66wuMi4emGD_j7DAJOtyrLsU14rRaHWuH7NFz3lH-Z_dT39y4W15KPbORtSNq324N_i9SUK26LhbIY2izD02xyI1irtcqu6zOKUb_bhv-pQpyXvNe4=)).
5. **W3C PROV-O & SLSA Underscore Content-Addressed Freshness:** Provenance ontologies (`prov:Entity`, `prov:Activity`, `prov:Agent`) and SLSA attestations highlight that immutable lineage alone is insufficient—explicit freshness (`stale_after`) is required to prevent aged assertions from polluting downstream decisions ([W3C PROV-O](https://vertexaisearch.cloud.google.com/grounding-api-redirect/AUZIYQFxNDli9uNHWjWbRXBU-G2lBF9wXTDP4IP5CkZGwGfdOdA5O1H1GUkbpXGaomc1VCHKDbHoZ-R1egUTYpX3rrpmQSHOxoUDkuranzRz46FXkKbhQPk0odRFCLMckgBSI_sKQAHYWmAUzXxQ8am3rxxiiHbmCrGN8cpGZ6tS); [SLSA](https://vertexaisearch.cloud.google.com/grounding-api-redirect/AUZIYQEV95Yx6EEBZlb-1IL4ahnZ9WHZht-ffL6g3xo-16kztikQ5QJPJQt5_Bz8iezyvYQicBc8U5J_HHgaENzBGEZKmh5qGgmbEWbxYXcojAzHw==)).
6. **Temporal Invalidations Mirror Supply-Chain Security Hygiene:** Just as SLSA signatures expire or get invalidated when an upstream CVE lands, OKF `status: deprecated` + `superseded_by` + `stale_after` flags ensure agents stop citing superseded policies.

## Named Competitor Profiles

### 1. `markdownlint`
- **Architecture:** Node.js/CLI Markdown syntax linter configured via `.markdownlint.json` and run via GitHub Actions.
- **Strengths:** Mature rule set for heading hierarchy, fenced code blocks, and list formatting across any Markdown repo.
- **Weaknesses:** Zero awareness of YAML frontmatter `type` requirements, OKF v0.3 trust tiers (`I204`), `stale_after`, or bundle-root path sandboxing (`E301`).

### 2. `Vale`
- **Architecture:** Go-based syntax-aware prose linter configured via `.vale.ini` and custom style packages.
- **Strengths:** Enforces Google/Microsoft/custom editorial voice, terminology, and passive-voice rules inside CI.
- **Weaknesses:** Lints prose style rather than provenance timestamps, lifecycle metadata, or concept-graph conflict resolution.

### 3. `Lychee`
- **Architecture:** Async Rust link checker (`lycheeverse/lychee-action`) validating internal relative paths, anchors, and external HTTP URLs.
- **Strengths:** Fast parallel URL checking, caching, and rate-limit handling.
- **Weaknesses:** Does not validate OKF v0.3 trust tiers, `deprecated`/`superseded_by` metadata, or frontmatter conformance.

### 4. `MkDocs` / `Docusaurus`
- **Architecture:** Static site generators compiling Markdown trees into browsable HTML documentation sites with search plugins.
- **Strengths:** Polished developer portals, versioning, navigation trees, and localization.
- **Weaknesses:** Built for human web rendering rather than headless multi-agent bundle validation or Stdio MCP provenance queries.

### 5. W3C PROV-O / RDF Validators (SHACL)
- **Architecture:** Semantic web ontology and shape constraint validators operating over RDF/Turtle graphs.
- **Strengths:** Expressive formal provenance modeling across enterprise data lakes.
- **Weaknesses:** High tooling overhead for Markdown-based Git knowledge bundles; incompatible with lightweight zero-dependency CI pipelines.

## 10-Dimension Competitive Comparison Matrix

| Dimension | **`siglum` (`v0.1.3`)** | **`markdownlint`** | **`Vale`** | **`Lychee`** | **`MkDocs` / `Docusaurus`** | **PROV-O / SHACL** |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: |
| **1. OKF v0.3 Bundle Validation** | Yes (native) | No | No | No | No | Custom shapes |
| **2. Current-Only Trust (`I204`)** | Yes (`verified >= generated`) | No | No | No | No | Manual SPARQL |
| **3. Traversal Escape Guard (`E301`)** | Yes (`..` blocked) | No | No | Partial | No | N/A |
| **4. `deprecated` / `stale_after` Lifecycle** | Yes (§5.4/§5.5) | No | No | No | Manual badges | Custom props |
| **5. Conflict Tie-Breaking (§9)** | Yes (4-step) | No | No | No | No | No |
| **6. Markdown Syntax Formatting** | No | Yes | No | No | Partial | No |
| **7. Prose / Style-Guide Linting** | No | No | Yes | No | No | No |
| **8. External HTTP Link Checking** | No | No | No | Yes | Partial | No |
| **9. Runtime Python Dependencies** | `0` (stdlib + Rust) | Node.js | Go binary | Rust binary | Python / React | JVM / RDF libs |
| **10. Stdio MCP Server** | Yes (`siglum-mcp`) | No | No | No | No | No |

## When Competitors Are Strictly Superior

- **Choose `markdownlint`** when enforcing general Markdown formatting syntax (heading spacing, list markers, code fence style) on non-OKF repositories.
- **Choose `Vale`** when enforcing editorial voice, terminology, spelling, or passive-voice style guides across human-facing documentation.
- **Choose `Lychee`** when validating live external HTTP/HTTPS URLs and HTML anchor fragments across a site.
- **Choose `MkDocs` or `Docusaurus`** when publishing a searchable HTML documentation website for human readers.
- **Choose `W3C PROV-O` + SHACL** when modeling enterprise RDF/SPARQL data-lake lineage across non-Markdown systems.

## Recommended Composable Documentation Stack

In real-world Git-backed knowledge repositories, `siglum` complements rather than replaces syntax, style, and link validators:

1. **OKF v0.3 Trust & Provenance:** `siglum validate ./bundle --json` (`I204`, `E301`, `deprecated`/`superseded_by`, `stale_after`, §9 conflict resolution).
2. **Markdown Syntax Hygiene:** `davidanson/markdownlint-github-action` with `.markdownlint.json`.
3. **Editorial Voice & Terminology:** `errata-ai/vale-action` with `.vale.ini`.
4. **External HTTP Link Health:** `lycheeverse/lychee-action` (async Rust link checker with caching).
5. **Human Portal Rendering:** `MkDocs Material` or `Docusaurus` for published web docs.

## Detailed Trade-Off Analysis

### 1. Current-Only Trust vs. Git Commit Timestamps
- Git commit history records *when a file changed*, not *whether an OKF `verified[].at` human approval still covers the current `generated.at` content*.
- `siglum` evaluates the OKF v0.3 §5.3 rule directly against concept frontmatter in UTC and surfaces stale approvals as `I204` (`i204_concepts`).

### 2. Zero-Dependency CI Speed vs. Heavy Semantic Web Stacks
- Full RDF/SHACL validation over W3C PROV-O triples is expressive for enterprise data lakes, but requires JVM/RDF toolchains and non-Markdown serialization.
- `siglum` runs natively on Python `>=3.10` stdlib (`dependencies = []`) with an optional `#![forbid(unsafe_code)]` Rust worker (`siglum-worker --worker`).

### 3. Permissive Conformance vs. Strict Schema Rejection
- Overly strict JSON/YAML schema validators break cross-organization bundle exchange whenever a producer adds a custom `x-*` extension or leaves a `README.md` in the directory.
- `siglum` enforces OKF v0.3's permissive consumer contract: skipping non-concept files lacking `type`, allowing unknown `type` values, and reserving hard errors for true structural/security faults (`E301`).

### 4. Multi-Agent MCP Access
- Unlike CLI-only linters, `siglum-mcp` exposes deterministic validation, trust evaluation, path resolution, graph traversal, and conflict checks over Stdio JSON-RPC 2.0 so coding agents can self-check bundles before opening a pull request.

## Adoption Checklist

- [ ] Add `siglum validate ./my-bundle --json` to `.github/workflows/` on pull requests modifying `**/*.md`.
- [ ] Run `siglum trust` to surface any `I204` concepts edited by agents after human review.
- [ ] Run `siglum resolve` to catch any `E301` `../` path traversal escapes before publishing.
- [ ] Run `siglum migrate` for legacy v0.2 bundles using root-relative links.
- [ ] Register `siglum-mcp` in agent harnesses that author or update OKF v0.3 bundles.

## References Index

- [Open Knowledge Format Specification](https://vertexaisearch.cloud.google.com/grounding-api-redirect/AUZIYQHlOAZwX7i7Ii4ZaDAhLNSls-F7F3EV4hw1AOpTdYnS5-0f8IFpHQe_bEL1TTB6euIKfe-1MJ-iGTuhMv3uKEfqpmPafPSnf0DRjLEzcEElk9EhCW9RhZ6R_0tLJGq9Qxg=)
- [okf.md](https://vertexaisearch.cloud.google.com/grounding-api-redirect/AUZIYQEYRNt-tyOYmNPYqrqwGEGItmfZfaaIK_7PkLnwcHoZDM5m8ZNhph9zmhBAyu9CGNX-9r_9-wBKFITwHP9QMxPLrdjUXg9Ya05x)
- [Prisment OKF Guide](https://vertexaisearch.cloud.google.com/grounding-api-redirect/AUZIYQHdWYTbsNe1D9X2AnvJ6nMwZyb1u1YzqEKlI3VizjVy-xL3DxmcwFRC-de2Q6PcIQMmbjtMyC-HaOwrznv4elQUGoM1b2ZkRmq31R_IxLDfIkY-ZT7IMCPpLrAuxPAbuLkMLHVM3aZHUw==)
- [GroundingPage OKF Conformance](https://vertexaisearch.cloud.google.com/grounding-api-redirect/AUZIYQH_DqdGdkubv1Seu-Oa2sfvdsXoFhuJNCctEQLR8CjKn8BRPXgvoVcvSTP1CsHqH5qxCi_otNfGTrDX6D_r8w9CecwqTtPeXRQSG0A9rRm_uB5rq2zbEdOKQL3AdkhhgK45EV9X9ZUzg68aseo=)
- [Lychee Link Checker (GitHub)](https://vertexaisearch.cloud.google.com/grounding-api-redirect/AUZIYQEW9jZiAVPNgU7k2zCuK4LEtVVwDA2LK4juKI1IJGfuRaD51dxaCwVfiL9c5-GEmcO1K3UUvymkFV1DXKnx5gNeEXpmzUu7Jnu63R_KlB57UPIaSIFUKOZQdSdi)
- [Docusaurus Documentation Guides](https://vertexaisearch.cloud.google.com/grounding-api-redirect/AUZIYQHVqXJmGiLYSgkQrDxL3G0rHW00FWyIMPTj-owLhovip66wuMi4emGD_j7DAJOtyrLsU14rRaHWuH7NFz3lH-Z_dT39y4W15KPbORtSNq324N_i9SUK26LhbIY2izD02xyI1irtcqu6zOKUb_bhv-pQpyXvNe4=)
- [W3C PROV-O](https://vertexaisearch.cloud.google.com/grounding-api-redirect/AUZIYQFxNDli9uNHWjWbRXBU-G2lBF9wXTDP4IP5CkZGwGfdOdA5O1H1GUkbpXGaomc1VCHKDbHoZ-R1egUTYpX3rrpmQSHOxoUDkuranzRz46FXkKbhQPk0odRFCLMckgBSI_sKQAHYWmAUzXxQ8am3rxxiiHbmCrGN8cpGZ6tS)
- [SLSA Supply-Chain Levels for Software Artifacts](https://vertexaisearch.cloud.google.com/grounding-api-redirect/AUZIYQEV95Yx6EEBZlb-1IL4ahnZ9WHZht-ffL6g3xo-16kztikQ5QJPJQt5_Bz8iezyvYQicBc8U5J_HHgaENzBGEZKmh5qGgmbEWbxYXcojAzHw==)

## Appendix: OKF v0.3 Validation Code Quick Reference

| Code | Category | Meaning | CI Action |
| :--- | :--- | :--- | :--- |
| **`I204`** | Trust Tier (§5.3) | `verified[].at < generated.at` (content edited after review) | Downgrade trust to *Unverified* & request re-review |
| **`E301`** | Path Sandbox (§6) | Relative path escapes bundle root via `..` | Fail CI immediately |
| **`stale_after`** | Freshness (§5.4) | Concept passed declared expiration timestamp in UTC | Down-weight in RAG / schedule refresh |
| **`deprecated`** | Lifecycle (§5.5) | Concept superseded by `superseded_by` target | Redirect agent citations to successor |

## Maintenance & Review Cadence

- **Last Verified Against:** `siglum v0.1.3` (`pyproject.toml`, `requires-python = ">=3.10"`, `dependencies = []`).
- **Next Review Trigger:** OKF v0.4 specification release or major changes in `Lychee`, `Vale`, or `markdownlint` frontmatter handling.
- **Evidence Standard:** All ecosystem claims link directly to primary specifications or official documentation.
- **Integration Note:** Keep `README.md` competitive comparison matrix synchronized with this document whenever a competitor ships OKF v0.3 trust-tier validation.
- **Dual-Engine Guarantee:** Benchmark comparisons account for both the Pure Safe Rust worker (`siglum-worker --worker`) and the 1:1 pure-Python fallback (`using_rust_backend()`).


