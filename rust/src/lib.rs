#![forbid(unsafe_code)]

pub mod frontmatter;
pub mod graph;
pub mod json;
pub mod migration;
pub mod paths;
pub mod trust;
pub mod validator;

#[cfg(test)]
mod tests {
    use std::collections::BTreeMap;

    use super::frontmatter::{is_valid_x_extension_key, parse_frontmatter};
    use super::graph::{compute_pagerank, follow_supersession};
    use super::json::parse_json;
    use super::migration::migrate_document;
    use super::trust::{compute_trust_tier, parse_rfc3339_instant, resolve_conflict, ConflictCandidate};

    #[test]
    fn test_rfc3339_and_trust_tier() {
        let z = parse_rfc3339_instant("2026-12-05T10:00:00Z").unwrap();
        let off = parse_rfc3339_instant("2026-12-05T12:00:00+02:00").unwrap();
        assert_eq!(z, off);
        assert!(parse_rfc3339_instant("2026-12-05T10:00:00").is_none());

        let doc = parse_frontmatter(
            "---\ntype: Metric\ngenerated: { by: \"agent/1.0\", at: \"2026-12-05T10:00:00Z\" }\nverified:\n  - { by: \"human:alice\", at: \"2026-12-01T00:00:00Z\" }\n---\n# Metric\n",
        );
        let tr = compute_trust_tier(doc.frontmatter.get("generated"), doc.frontmatter.get("verified"));
        assert_eq!(tr.tier, "unverified");
        assert_eq!(tr.stale_history_count, 1);
    }

    #[test]
    fn test_x_extension_and_conflict() {
        assert!(is_valid_x_extension_key("x-acme-owner"));
        assert!(!is_valid_x_extension_key("x-bad"));
        let a = ConflictCandidate {
            status: Some("stable"),
            tier: "human-reviewed",
            is_stale: false,
            generated_at: Some("2026-12-01T00:00:00Z"),
        };
        let b = ConflictCandidate {
            status: Some("deprecated"),
            tier: "human-reviewed",
            is_stale: false,
            generated_at: Some("2026-12-05T00:00:00Z"),
        };
        let (winner, reason) = resolve_conflict(&a, &b);
        assert_eq!(winner, "a");
        assert_eq!(reason, "status");
    }

    #[test]
    fn test_graph_and_migration() {
        let nodes = vec!["a.md".to_string(), "b.md".to_string()];
        let mut edges = BTreeMap::new();
        edges.insert("a.md".to_string(), vec!["b.md".to_string()]);
        let pr = compute_pagerank(&nodes, &edges, 0.85, 50, 1e-6);
        assert!(pr["b.md"] > pr["a.md"]);

        let mut sup = BTreeMap::new();
        sup.insert("old.md".to_string(), "new.md".to_string());
        let (chain, cycle) = follow_supersession("old.md", &sup);
        assert_eq!(chain, vec!["old.md", "new.md"]);
        assert!(!cycle);

        let mig = migrate_document("---\ntype: Note\nokf_version: \"0.2\"\ntags: a, b\n---\n# Hi\n", "note.md");
        assert!(mig.changed);
        assert!(mig.content.contains("tags: [a, b]"));
        assert!(!mig.content.contains("okf_version"));
    }

    #[test]
    fn test_json_roundtrip() {
        let parsed = parse_json("{\"op\":\"ping\",\"ok\":true}").unwrap();
        assert_eq!(parsed.to_json_string(), "{\"ok\":true,\"op\":\"ping\"}");
    }
}
