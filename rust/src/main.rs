#![forbid(unsafe_code)]

use std::collections::BTreeMap;
use std::io::{self, BufRead, Write};
use std::path::Path;

use siglum_core::frontmatter::parse_frontmatter;
use siglum_core::json::{parse_json, JsonValue};
use siglum_core::migration::migrate_document;
use siglum_core::paths::resolve_okf_path;
use siglum_core::trust::{check_freshness, compute_trust_tier, resolve_conflict, ConflictCandidate};
use siglum_core::validator::validate_document;

fn handle_request(req: &JsonValue) -> JsonValue {
    let Some(obj) = req.as_object() else {
        return err_resp("Request must be a JSON object");
    };
    let op = obj.get("op").and_then(|v| v.as_str()).unwrap_or("");
    match op {
        "ping" => {
            let mut m = BTreeMap::new();
            m.insert("ok".to_string(), JsonValue::Bool(true));
            m.insert("okf_version".to_string(), JsonValue::Str("0.3".to_string()));
            JsonValue::Object(m)
        }
        "parse_frontmatter" => {
            let content = obj.get("content").and_then(|v| v.as_str()).unwrap_or("");
            let parsed = parse_frontmatter(content);
            let mut m = BTreeMap::new();
            m.insert("ok".to_string(), JsonValue::Bool(true));
            m.insert("has_frontmatter".to_string(), JsonValue::Bool(parsed.has_frontmatter));
            m.insert("frontmatter".to_string(), JsonValue::Object(parsed.frontmatter));
            m.insert("body".to_string(), JsonValue::Str(parsed.body));
            m.insert("unclosed".to_string(), JsonValue::Bool(parsed.unclosed_frontmatter));
            m.insert(
                "duplicate_keys".to_string(),
                JsonValue::Array(parsed.duplicate_keys.into_iter().map(JsonValue::Str).collect()),
            );
            JsonValue::Object(m)
        }
        "compute_trust" => {
            let tr = compute_trust_tier(obj.get("generated"), obj.get("verified"));
            let mut m = BTreeMap::new();
            m.insert("ok".to_string(), JsonValue::Bool(true));
            m.insert("tier".to_string(), JsonValue::Str(tr.tier));
            m.insert("current_count".to_string(), JsonValue::Number(tr.current_count as f64));
            m.insert("stale_history_count".to_string(), JsonValue::Number(tr.stale_history_count as f64));
            m.insert(
                "single_mapping_normalized".to_string(),
                JsonValue::Bool(tr.single_mapping_normalized),
            );
            JsonValue::Object(m)
        }
        "check_freshness" => {
            let stale_after = obj.get("stale_after").and_then(|v| v.as_str());
            let ref_epoch = match obj.get("reference_epoch") {
                Some(JsonValue::Number(n)) => *n as i64,
                _ => 0,
            };
            let fr = check_freshness(stale_after, ref_epoch);
            let mut m = BTreeMap::new();
            m.insert("ok".to_string(), JsonValue::Bool(true));
            m.insert("is_stale".to_string(), JsonValue::Bool(fr.is_stale));
            m.insert("malformed".to_string(), JsonValue::Bool(fr.malformed));
            JsonValue::Object(m)
        }
        "resolve_path" => {
            let target = obj.get("target").and_then(|v| v.as_str()).unwrap_or("");
            let containing = Path::new(obj.get("containing_file").and_then(|v| v.as_str()).unwrap_or(""));
            let root = Path::new(obj.get("bundle_root").and_then(|v| v.as_str()).unwrap_or("."));
            let ver = obj.get("okf_version").and_then(|v| v.as_str()).unwrap_or("0.3");
            let is_fm = matches!(obj.get("is_frontmatter_field"), Some(JsonValue::Bool(true)));
            let allow_scope = matches!(obj.get("allow_scope_descriptor"), Some(JsonValue::Bool(true)));
            let rp = resolve_okf_path(target, containing, root, ver, is_fm, allow_scope);
            let mut m = BTreeMap::new();
            m.insert("ok".to_string(), JsonValue::Bool(true));
            m.insert("kind".to_string(), JsonValue::Str(rp.kind));
            m.insert(
                "resolved".to_string(),
                rp.resolved.map(JsonValue::Str).unwrap_or(JsonValue::Null),
            );
            m.insert("exists".to_string(), JsonValue::Bool(rp.exists));
            m.insert("fallback_used".to_string(), JsonValue::Bool(rp.fallback_used));
            JsonValue::Object(m)
        }
        "validate_document" => {
            let content = obj.get("content").and_then(|v| v.as_str()).unwrap_or("");
            let rel = obj.get("rel_path").and_then(|v| v.as_str()).unwrap_or("doc.md");
            let fpath = Path::new(obj.get("file_path").and_then(|v| v.as_str()).unwrap_or("doc.md"));
            let root = Path::new(obj.get("bundle_root").and_then(|v| v.as_str()).unwrap_or("."));
            let ver = obj.get("okf_version").and_then(|v| v.as_str()).unwrap_or("0.3");
            let ref_epoch = match obj.get("reference_epoch") {
                Some(JsonValue::Number(n)) => *n as i64,
                _ => 0,
            };
            let res = validate_document(content, rel, fpath, root, ver, ref_epoch);
            let diags: Vec<JsonValue> = res
                .diagnostics
                .into_iter()
                .map(|d| {
                    let mut dm = BTreeMap::new();
                    dm.insert("code".to_string(), JsonValue::Str(d.code));
                    dm.insert("severity".to_string(), JsonValue::Str(d.severity));
                    dm.insert("file_path".to_string(), JsonValue::Str(d.file_path));
                    dm.insert("message".to_string(), JsonValue::Str(d.message));
                    JsonValue::Object(dm)
                })
                .collect();
            let mut m = BTreeMap::new();
            m.insert("ok".to_string(), JsonValue::Bool(true));
            m.insert(
                "concept_type".to_string(),
                res.concept_type.map(JsonValue::Str).unwrap_or(JsonValue::Null),
            );
            m.insert("trust_tier".to_string(), JsonValue::Str(res.trust_tier));
            m.insert("is_stale".to_string(), JsonValue::Bool(res.is_stale));
            m.insert("attested_ready".to_string(), JsonValue::Bool(res.attested_ready));
            m.insert("diagnostics".to_string(), JsonValue::Array(diags));
            JsonValue::Object(m)
        }
        "resolve_conflict" => {
            let a = ConflictCandidate {
                status: obj.get("a_status").and_then(|v| v.as_str()),
                tier: obj.get("a_tier").and_then(|v| v.as_str()).unwrap_or("unverified"),
                is_stale: matches!(obj.get("a_stale"), Some(JsonValue::Bool(true))),
                generated_at: obj.get("a_gen_at").and_then(|v| v.as_str()),
            };
            let b = ConflictCandidate {
                status: obj.get("b_status").and_then(|v| v.as_str()),
                tier: obj.get("b_tier").and_then(|v| v.as_str()).unwrap_or("unverified"),
                is_stale: matches!(obj.get("b_stale"), Some(JsonValue::Bool(true))),
                generated_at: obj.get("b_gen_at").and_then(|v| v.as_str()),
            };
            let (winner, reason) = resolve_conflict(&a, &b);
            let mut m = BTreeMap::new();
            m.insert("ok".to_string(), JsonValue::Bool(true));
            m.insert("winner".to_string(), JsonValue::Str(winner.to_string()));
            m.insert("reason".to_string(), JsonValue::Str(reason.to_string()));
            JsonValue::Object(m)
        }
        "migrate_document" => {
            let content = obj.get("content").and_then(|v| v.as_str()).unwrap_or("");
            let rel = obj.get("rel_path").and_then(|v| v.as_str()).unwrap_or("doc.md");
            let res = migrate_document(content, rel);
            let mut m = BTreeMap::new();
            m.insert("ok".to_string(), JsonValue::Bool(true));
            m.insert("changed".to_string(), JsonValue::Bool(res.changed));
            m.insert("content".to_string(), JsonValue::Str(res.content));
            m.insert(
                "actions".to_string(),
                JsonValue::Array(res.actions.into_iter().map(JsonValue::Str).collect()),
            );
            JsonValue::Object(m)
        }
        _ => err_resp("Unknown op"),
    }
}

fn err_resp(msg: &str) -> JsonValue {
    let mut m = BTreeMap::new();
    m.insert("ok".to_string(), JsonValue::Bool(false));
    m.insert("error".to_string(), JsonValue::Str(msg.to_string()));
    JsonValue::Object(m)
}

fn main() {
    let args: Vec<String> = std::env::args().collect();
    if !args.iter().any(|a| a == "--worker") {
        eprintln!("Usage: siglum-worker --worker");
        std::process::exit(2);
    }

    let stdin = io::stdin();
    let stdout = io::stdout();
    let mut out = io::BufWriter::new(stdout.lock());

    for line in stdin.lock().lines() {
        let Ok(raw) = line else {
            break;
        };
        let trimmed = raw.trim();
        if trimmed.is_empty() {
            continue;
        }
        let resp = match parse_json(trimmed) {
            Ok(req) => handle_request(&req),
            Err(e) => err_resp(&e),
        };
        if writeln!(out, "{}", resp.to_json_string()).is_err() || out.flush().is_err() {
            break;
        }
    }
}
