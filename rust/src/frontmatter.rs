#![forbid(unsafe_code)]

use std::collections::{BTreeMap, BTreeSet};

use crate::json::JsonValue;

/// Validate `x-<producer>-<name>` extension key naming per OKF v0.3 §4.1.
pub fn is_valid_x_extension_key(key: &str) -> bool {
    if !key.starts_with("x-") {
        return false;
    }
    let rest = &key[2..];
    let Some((producer, name)) = rest.split_once('-') else {
        return false;
    };
    if producer.is_empty()
        || !producer
            .bytes()
            .all(|b| b.is_ascii_lowercase() || b.is_ascii_digit())
    {
        return false;
    }
    let mut name_bytes = name.bytes();
    let Some(first) = name_bytes.next() else {
        return false;
    };
    if !(first.is_ascii_lowercase() || first.is_ascii_digit()) {
        return false;
    }
    name_bytes.all(|b| b.is_ascii_lowercase() || b.is_ascii_digit() || b == b'_' || b == b'-')
}

#[derive(Debug, Clone, PartialEq)]
pub struct ParsedDocument {
    pub has_frontmatter: bool,
    pub frontmatter: BTreeMap<String, JsonValue>,
    pub body: String,
    pub duplicate_keys: Vec<String>,
    pub unclosed_frontmatter: bool,
}

/// Extract YAML frontmatter and CommonMark body from a Markdown document.
pub fn parse_frontmatter(content: &str) -> ParsedDocument {
    let clean = content.strip_prefix('\u{feff}').unwrap_or(content);
    let mut lines = clean.split('\n');
    let Some(first) = lines.next() else {
        return ParsedDocument {
            has_frontmatter: false,
            frontmatter: BTreeMap::new(),
            body: String::new(),
            duplicate_keys: Vec::new(),
            unclosed_frontmatter: false,
        };
    };

    if first.trim_end_matches('\r') != "---" {
        return ParsedDocument {
            has_frontmatter: false,
            frontmatter: BTreeMap::new(),
            body: clean.to_string(),
            duplicate_keys: Vec::new(),
            unclosed_frontmatter: false,
        };
    }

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

    if !closed {
        return ParsedDocument {
            has_frontmatter: false,
            frontmatter: BTreeMap::new(),
            body: clean.to_string(),
            duplicate_keys: Vec::new(),
            unclosed_frontmatter: true,
        };
    }

    let (frontmatter, duplicate_keys) = parse_yaml_mapping(&fm_lines);
    ParsedDocument {
        has_frontmatter: true,
        frontmatter,
        body: body_lines.join("\n"),
        duplicate_keys,
        unclosed_frontmatter: false,
    }
}

fn unquote_scalar(raw: &str) -> String {
    let s = raw.trim();
    if s.len() >= 2
        && ((s.starts_with('"') && s.ends_with('"')) || (s.starts_with('\'') && s.ends_with('\'')))
    {
        return s[1..s.len() - 1].to_string();
    }
    s.to_string()
}

fn parse_scalar_value(raw: &str) -> JsonValue {
    let trimmed = raw.trim();
    if trimmed.is_empty() || trimmed == "null" || trimmed == "~" {
        return JsonValue::Null;
    }
    if trimmed == "true" {
        return JsonValue::Bool(true);
    }
    if trimmed == "false" {
        return JsonValue::Bool(false);
    }
    if trimmed.starts_with('{') && trimmed.ends_with('}') {
        return parse_inline_map(&trimmed[1..trimmed.len() - 1]);
    }
    if trimmed.starts_with('[') && trimmed.ends_with(']') {
        let inner = trimmed[1..trimmed.len() - 1].trim();
        if inner.is_empty() {
            return JsonValue::Array(Vec::new());
        }
        let items = split_top_level(inner, ',')
            .into_iter()
            .map(|p| parse_scalar_value(&p))
            .collect();
        return JsonValue::Array(items);
    }
    JsonValue::Str(unquote_scalar(trimmed))
}

fn split_top_level(s: &str, sep: char) -> Vec<String> {
    let mut parts = Vec::new();
    let mut cur = String::new();
    let mut quote: Option<char> = None;
    let mut depth = 0usize;
    for ch in s.chars() {
        if let Some(q) = quote {
            cur.push(ch);
            if ch == q {
                quote = None;
            }
            continue;
        }
        match ch {
            '"' | '\'' => {
                quote = Some(ch);
                cur.push(ch);
            }
            '{' | '[' => {
                depth += 1;
                cur.push(ch);
            }
            '}' | ']' => {
                depth = depth.saturating_sub(1);
                cur.push(ch);
            }
            c if c == sep && depth == 0 => {
                parts.push(cur.trim().to_string());
                cur.clear();
            }
            c => cur.push(c),
        }
    }
    if !cur.trim().is_empty() {
        parts.push(cur.trim().to_string());
    }
    parts
}

fn parse_inline_map(inner: &str) -> JsonValue {
    let mut map = BTreeMap::new();
    for pair in split_top_level(inner, ',') {
        if let Some((k, v)) = pair.split_once(':') {
            map.insert(unquote_scalar(k), parse_scalar_value(v));
        }
    }
    JsonValue::Object(map)
}

fn parse_yaml_mapping(lines: &[&str]) -> (BTreeMap<String, JsonValue>, Vec<String>) {
    let mut map = BTreeMap::new();
    let mut seen = BTreeSet::new();
    let mut duplicates = Vec::new();
    let mut i = 0usize;

    while i < lines.len() {
        let line = lines[i];
        let trimmed = line.trim();
        if trimmed.is_empty() || trimmed.starts_with('#') {
            i += 1;
            continue;
        }
        if line.starts_with(' ') || line.starts_with('\t') {
            i += 1;
            continue;
        }
        let Some((raw_k, raw_v)) = line.split_once(':') else {
            i += 1;
            continue;
        };
        let key = unquote_scalar(raw_k);
        if !seen.insert(key.clone()) {
            duplicates.push(key.clone());
        }
        let val_str = raw_v.trim();
        if !val_str.is_empty() {
            map.insert(key, parse_scalar_value(val_str));
            i += 1;
            continue;
        }

        // Indented block (list or nested mapping)
        let mut block_lines = Vec::new();
        let mut j = i + 1;
        while j < lines.len() {
            let next = lines[j];
            if next.trim().is_empty() || next.trim().starts_with('#') {
                j += 1;
                continue;
            }
            if next.starts_with(' ') || next.starts_with('\t') || next.trim_start().starts_with("- ") {
                block_lines.push(next);
                j += 1;
            } else {
                break;
            }
        }
        if block_lines.is_empty() {
            map.insert(key, JsonValue::Null);
        } else if block_lines.iter().any(|l| l.trim_start().starts_with("- ")) {
            map.insert(key, parse_block_list(&block_lines));
        } else {
            let mut sub_map = BTreeMap::new();
            for bl in &block_lines {
                if let Some((sk, sv)) = bl.trim().split_once(':') {
                    sub_map.insert(unquote_scalar(sk), parse_scalar_value(sv));
                }
            }
            map.insert(key, JsonValue::Object(sub_map));
        }
        i = j;
    }

    (map, duplicates)
}

fn parse_block_list(lines: &[&str]) -> JsonValue {
    let mut items: Vec<JsonValue> = Vec::new();
    let mut current_obj: Option<BTreeMap<String, JsonValue>> = None;

    for line in lines {
        let trimmed = line.trim();
        if let Some(rest) = trimmed.strip_prefix("- ") {
            if let Some(obj) = current_obj.take() {
                items.push(JsonValue::Object(obj));
            }
            let r = rest.trim();
            if r.starts_with('{') && r.ends_with('}') {
                items.push(parse_inline_map(&r[1..r.len() - 1]));
            } else if let Some((k, v)) = r.split_once(':') {
                let mut obj = BTreeMap::new();
                obj.insert(unquote_scalar(k), parse_scalar_value(v));
                current_obj = Some(obj);
            } else {
                items.push(parse_scalar_value(r));
            }
        } else if let Some(ref mut obj) = current_obj {
            if let Some((k, v)) = trimmed.split_once(':') {
                obj.insert(unquote_scalar(k), parse_scalar_value(v));
            }
        }
    }
    if let Some(obj) = current_obj {
        items.push(JsonValue::Object(obj));
    }
    JsonValue::Array(items)
}
