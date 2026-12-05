# OKF v0.3 Diagnostic Specification

| Code | Severity | Meaning |
| :--- | :--- | :--- |
| `E101` | error | Unclosed YAML frontmatter delimiter |
| `E102` | error | Duplicate YAML key in frontmatter |
| `E205` | error | Malformed `stale_after` timestamp (treated as stale) |
| `E206` | error | `superseded_by` used without `status: deprecated` |
| `E301` | error | Path escapes bundle root |
| `E401` | error | Invalid bundle-root `index.md` |
| `E402` | error | `okf_version` placed on non-root concept |
| `E403` | error | Subdirectory `index.md` contains frontmatter |
| `E404` | error | `log.md` contains frontmatter |
| `E501` | error | `sources[]` entry missing `resource` |
| `E601` | error | `Attested Computation` missing `runtime` |
| `E602` | error | `Attested Computation` missing `computation` or `# Computation` |
| `I204` | info | All `verified` events older than `generated.at` |
| `W103` | warn | Legacy `timestamp` key |
| `W105` | warn | Invalid `x-<producer>-<name>` extension key |
| `W106` | warn | Scalar comma-separated `tags` |
| `W201` | warn | Single-mapping `verified` normalized to list |
| `W205` | warn | Concept past `stale_after` |
| `W207` | warn | `superseded_by` target does not resolve |
| `W401` | warn | Root `index.md` `okf_version` is not `"0.3"` |
| `W402` | warn | Unexpected key in root `index.md` |
