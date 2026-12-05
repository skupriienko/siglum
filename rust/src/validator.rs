#![forbid(unsafe_code)]

use std::collections::BTreeSet;
use std::path::Path;

use crate::frontmatter::{is_valid_x_extension_key, parse_frontmatter};
use crate::json::JsonValue;
use crate::paths::resolve_okf_path;
use crate::trust::{check_freshness, compute_trust_tier};

#[derive(Debug, Clone, PartialEq, Eq)]
pub struct Diagnostic {
    pub code: String,
    pub severity: String,
    pub file_path: String,
    pub message: String,
}

#[derive(Debug, Clone)]
pub struct DocumentValidation {
    pub concept_type: Option<String>,
    pub trust_tier: String,
    pub is_stale: bool,
    pub attested_ready: bool,
    pub diagnostics: Vec<Diagnostic>,
}

/// Validate a single Markdown document against OKF v0.3 rules.
pub fn validate_document(
    content: &str,
    rel_path: &str,
    file_path: &Path,
    bundle_root: &Path,
    okf_version: &str,
    reference_epoch: i64,
) -> DocumentValidation {
    let mut diags = Vec::new();
    let parsed = parse_frontmatter(content);
    let file_name = Path::new(rel_path)
        .file_name()
        .and_then(|s| s.to_str())
        .unwrap_or("");
    let is_root_index = rel_path == "index.md";
    let is_sub_index = file_name == "index.md" && !is_root_index;
    let is_log = file_name == "log.md";

    if parsed.unclosed_frontmatter {
        diags.push(Diagnostic {
            code: "E101".to_string(),
            severity: "error".to_string(),
            file_path: rel_path.to_string(),
            message: "Unclosed YAML frontmatter delimiter".to_string(),
        });
    }
    for dup in &parsed.duplicate_keys {
        diags.push(Diagnostic {
            code: "E102".to_string(),
            severity: "error".to_string(),
            file_path: rel_path.to_string(),
            message: format!("Duplicate YAML key '{dup}'"),
        });
    }

    if is_sub_index {
        if parsed.has_frontmatter {
            diags.push(Diagnostic {
                code: "E403".to_string(),
                severity: "error".to_string(),
                file_path: rel_path.to_string(),
                message: "Subdirectory index.md must have zero frontmatter".to_string(),
            });
        }
        return DocumentValidation {
            concept_type: None,
            trust_tier: "unverified".to_string(),
            is_stale: false,
            attested_ready: false,
            diagnostics: diags,
        };
    }

    if is_log {
        if parsed.has_frontmatter {
            diags.push(Diagnostic {
                code: "E404".to_string(),
                severity: "error".to_string(),
                file_path: rel_path.to_string(),
                message: "log.md must have zero frontmatter".to_string(),
            });
        }
        return DocumentValidation {
            concept_type: None,
            trust_tier: "unverified".to_string(),
            is_stale: false,
            attested_ready: false,
            diagnostics: diags,
        };
    }

    if is_root_index {
        if !parsed.has_frontmatter {
            diags.push(Diagnostic {
                code: "E401".to_string(),
                severity: "error".to_string(),
                file_path: rel_path.to_string(),
                message: "Bundle root index.md must carry okf_version frontmatter".to_string(),
            });
        } else {
            if parsed.frontmatter.contains_key("type") {
                diags.push(Diagnostic {
                    code: "E401".to_string(),
                    severity: "error".to_string(),
                    file_path: rel_path.to_string(),
                    message: "Bundle root index.md must not carry 'type'".to_string(),
                });
            }
            let ver = parsed
                .frontmatter
                .get("okf_version")
                .and_then(|v| v.as_str())
                .unwrap_or("");
            if ver != "0.3" {
                diags.push(Diagnostic {
                    code: "W401".to_string(),
                    severity: "warn".to_string(),
                    file_path: rel_path.to_string(),
                    message: format!("Bundle root index.md declares okf_version '{ver}', expected '0.3'"),
                });
            }
            for k in parsed.frontmatter.keys() {
                if !matches!(k.as_str(), "okf_version" | "title" | "description" | "license")
                    && !k.starts_with("x-")
                {
                    diags.push(Diagnostic {
                        code: "W402".to_string(),
                        severity: "warn".to_string(),
                        file_path: rel_path.to_string(),
                        message: format!("Unexpected key '{k}' in bundle root index.md"),
                    });
                }
            }
        }
        return DocumentValidation {
            concept_type: None,
            trust_tier: "unverified".to_string(),
            is_stale: false,
            attested_ready: false,
            diagnostics: diags,
        };
    }

    // Non-reserved file: untyped .md files are ignored per OKF v0.3 §4.1
    let concept_type = parsed
        .frontmatter
        .get("type")
        .and_then(|v| v.as_str())
        .map(|s| s.trim().to_string())
        .filter(|s| !s.is_empty());

    if !parsed.has_frontmatter || concept_type.is_none() {
        return DocumentValidation {
            concept_type: None,
            trust_tier: "unverified".to_string(),
            is_stale: false,
            attested_ready: false,
            diagnostics: diags,
        };
    }

    let fm = &parsed.frontmatter;
    if fm.contains_key("okf_version") {
        diags.push(Diagnostic {
            code: "E402".to_string(),
            severity: "error".to_string(),
            file_path: rel_path.to_string(),
            message: "'okf_version' is allowed only in bundle-root index.md".to_string(),
        });
    }

    for k in fm.keys() {
        if k.starts_with("x-") && !is_valid_x_extension_key(k) {
            diags.push(Diagnostic {
                code: "W105".to_string(),
                severity: "warn".to_string(),
                file_path: rel_path.to_string(),
                message: format!("Extension key '{k}' should match x-<producer>-<name>"),
            });
        }
    }

    if fm.contains_key("timestamp") {
        diags.push(Diagnostic {
            code: "W103".to_string(),
            severity: "warn".to_string(),
            file_path: rel_path.to_string(),
            message: "Legacy 'timestamp' key; migrate to 'generated.at'".to_string(),
        });
    }

    if let Some(JsonValue::Str(tags_s)) = fm.get("tags") {
        if tags_s.contains(',') {
            diags.push(Diagnostic {
                code: "W106".to_string(),
                severity: "warn".to_string(),
                file_path: rel_path.to_string(),
                message: "Scalar comma-separated 'tags'; migrate to YAML list".to_string(),
            });
        }
    }

    // Trust tier & I204
    let trust = compute_trust_tier(fm.get("generated"), fm.get("verified"));
    if trust.single_mapping_normalized {
        diags.push(Diagnostic {
            code: "W201".to_string(),
            severity: "warn".to_string(),
            file_path: rel_path.to_string(),
            message: "'verified' is a single mapping; normalize to a list".to_string(),
        });
    }
    if trust.stale_history_count > 0 && trust.current_count == 0 {
        diags.push(Diagnostic {
            code: "I204".to_string(),
            severity: "info".to_string(),
            file_path: rel_path.to_string(),
            message: "All verified events are older than generated.at; trust tier is unverified".to_string(),
        });
    }

    // Freshness (§5.5)
    let stale_str = fm.get("stale_after").and_then(|v| v.as_str());
    let fresh = check_freshness(stale_str, reference_epoch);
    if fresh.malformed {
        diags.push(Diagnostic {
            code: "E205".to_string(),
            severity: "error".to_string(),
            file_path: rel_path.to_string(),
            message: "Malformed 'stale_after' timestamp; treated as stale".to_string(),
        });
    } else if fresh.is_stale {
        diags.push(Diagnostic {
            code: "W205".to_string(),
            severity: "warn".to_string(),
            file_path: rel_path.to_string(),
            message: "Concept is past its 'stale_after' timestamp".to_string(),
        });
    }

    // Status & superseded_by (§5.4)
    let status = fm.get("status").and_then(|v| v.as_str()).unwrap_or("stable");
    if let Some(sup) = fm.get("superseded_by").and_then(|v| v.as_str()) {
        if !sup.trim().is_empty() {
            if status != "deprecated" {
                diags.push(Diagnostic {
                    code: "E206".to_string(),
                    severity: "error".to_string(),
                    file_path: rel_path.to_string(),
                    message: "'superseded_by' is valid only when status is 'deprecated'".to_string(),
                });
            } else {
                let res = resolve_okf_path(sup, file_path, bundle_root, okf_version, true, false);
                if res.kind == "external_escape" || !res.exists {
                    diags.push(Diagnostic {
                        code: "W207".to_string(),
                        severity: "warn".to_string(),
                        file_path: rel_path.to_string(),
                        message: format!("superseded_by target '{sup}' does not resolve in bundle"),
                    });
                }
            }
        }
    }

    // Sources (§5.1)
    let mut source_ids = BTreeSet::new();
    if let Some(JsonValue::Array(sources)) = fm.get("sources") {
        for s in sources {
            if let Some(obj) = s.as_object() {
                if let Some(id) = obj.get("id").and_then(|v| v.as_str()) {
                    source_ids.insert(id.to_string());
                }
                let res_val = obj.get("resource").and_then(|v| v.as_str()).unwrap_or("");
                if res_val.trim().is_empty() {
                    diags.push(Diagnostic {
                        code: "E501".to_string(),
                        severity: "error".to_string(),
                        file_path: rel_path.to_string(),
                        message: "sources[] entry missing required 'resource'".to_string(),
                    });
                } else {
                    let rp = resolve_okf_path(res_val, file_path, bundle_root, okf_version, true, true);
                    if rp.kind == "external_escape" {
                        diags.push(Diagnostic {
                            code: "E301".to_string(),
                            severity: "error".to_string(),
                            file_path: rel_path.to_string(),
                            message: format!("sources[].resource '{res_val}' escapes bundle root"),
                        });
                    }
                }
            }
        }
    }

    // Attested Computation (§10)
    let mut attested_ready = false;
    if concept_type.as_deref() == Some("Attested Computation") {
        let has_runtime = fm
            .get("runtime")
            .and_then(|v| v.as_str())
            .is_some_and(|s| !s.trim().is_empty());
        if !has_runtime {
            diags.push(Diagnostic {
                code: "E601".to_string(),
                severity: "error".to_string(),
                file_path: rel_path.to_string(),
                message: "Attested Computation missing required 'runtime'".to_string(),
            });
        }
        let has_comp_path = fm
            .get("computation")
            .and_then(|v| v.as_str())
            .is_some_and(|s| !s.trim().is_empty());
        let has_comp_heading = parsed
            .body
            .lines()
            .any(|l| l.trim_start().starts_with('#') && l.to_lowercase().contains("computation"));
        if !has_comp_path && !has_comp_heading {
            diags.push(Diagnostic {
                code: "E602".to_string(),
                severity: "error".to_string(),
                file_path: rel_path.to_string(),
                message: "Attested Computation requires 'computation' path or '# Computation' section".to_string(),
            });
        }
        let has_attester = fm.get("attester").is_some();
        attested_ready = has_runtime && has_attester;
    }

    DocumentValidation {
        concept_type,
        trust_tier: trust.tier,
        is_stale: fresh.is_stale,
        attested_ready,
        diagnostics: diags,
    }
}
