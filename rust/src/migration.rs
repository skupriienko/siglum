#![forbid(unsafe_code)]

use crate::frontmatter::parse_frontmatter;

#[derive(Debug, Clone, PartialEq, Eq)]
pub struct MigrationOutcome {
    pub changed: bool,
    pub content: String,
    pub actions: Vec<String>,
}

/// Deterministically migrate an OKF v0.1/v0.2 document to v0.3 while preserving `generated.at`.
pub fn migrate_document(content: &str, rel_path: &str) -> MigrationOutcome {
    let parsed = parse_frontmatter(content);
    let mut actions = Vec::new();
    let is_root_index = rel_path == "index.md";
    let is_log = rel_path == "log.md" || rel_path.ends_with("/log.md");

    if is_log && parsed.has_frontmatter {
        actions.push("strip_log_frontmatter".to_string());
        return MigrationOutcome {
            changed: true,
            content: parsed.body.trim_start_matches('\n').to_string(),
            actions,
        };
    }

    if !parsed.has_frontmatter {
        return MigrationOutcome {
            changed: false,
            content: content.to_string(),
            actions,
        };
    }

    let clean = content.strip_prefix('\u{feff}').unwrap_or(content);
    let mut lines = clean.split('\n');
    let _first = lines.next();
    let mut fm_lines = Vec::new();
    let mut body_lines = Vec::new();
    let mut closed = false;
    for line in lines {
        if !closed && line.trim_end_matches('\r') == "---" {
            closed = true;
            continue;
        }
        if closed {
            body_lines.push(line);
        } else {
            fm_lines.push(line.trim_end_matches('\r'));
        }
    }

    let has_generated = fm_lines.iter().any(|l| l.starts_with("generated:"));
    let mut out_fm = Vec::new();
    for line in fm_lines {
        if !is_root_index && line.starts_with("okf_version:") {
            actions.push("strip_non_root_okf_version".to_string());
            continue;
        }
        if is_root_index && line.starts_with("okf_version:") && !line.contains("\"0.3\"") {
            out_fm.push("okf_version: \"0.3\"".to_string());
            actions.push("bump_root_okf_version".to_string());
            continue;
        }
        if let Some(rest) = line.strip_prefix("timestamp:") {
            if !has_generated {
                let ts = rest.trim().trim_matches('"').trim_matches('\'');
                out_fm.push(format!("generated: {{ by: \"process:okf-migrator\", at: \"{ts}\" }}"));
                actions.push("migrate_timestamp".to_string());
                continue;
            }
        }
        if let Some(rest) = line.strip_prefix("tags:") {
            let val = rest.trim();
            if !val.starts_with('[') && val.contains(',') {
                let items: Vec<String> = val
                    .split(',')
                    .map(|s| s.trim().trim_matches('"').trim_matches('\'').to_string())
                    .filter(|s| !s.is_empty())
                    .collect();
                out_fm.push(format!("tags: [{}]", items.join(", ")));
                actions.push("normalize_csv_tags".to_string());
                continue;
            }
        }
        out_fm.push(line.to_string());
    }

    if actions.is_empty() {
        return MigrationOutcome {
            changed: false,
            content: content.to_string(),
            actions,
        };
    }

    let mut rebuilt = String::from("---\n");
    rebuilt.push_str(&out_fm.join("\n"));
    rebuilt.push_str("\n---\n");
    rebuilt.push_str(&body_lines.join("\n"));

    MigrationOutcome {
        changed: true,
        content: rebuilt,
        actions,
    }
}
