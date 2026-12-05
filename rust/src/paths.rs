#![forbid(unsafe_code)]

use std::path::{Component, Path, PathBuf};

#[derive(Debug, Clone, PartialEq, Eq)]
pub struct ResolvedPath {
    pub kind: String,
    pub resolved: Option<String>,
    pub exists: bool,
    pub fallback_used: bool,
}

/// Decode percent-encoded `%XX` sequences in UTF-8.
pub fn percent_decode(input: &str) -> String {
    let bytes = input.as_bytes();
    let mut out = Vec::with_capacity(bytes.len());
    let mut i = 0usize;
    while i < bytes.len() {
        if bytes[i] == b'%' && i + 2 < bytes.len() {
            if let (Some(h), Some(l)) = (hex_val(bytes[i + 1]), hex_val(bytes[i + 2])) {
                out.push((h << 4) | l);
                i += 3;
                continue;
            }
        }
        out.push(bytes[i]);
        i += 1;
    }
    String::from_utf8_lossy(&out).into_owned()
}

fn hex_val(b: u8) -> Option<u8> {
    match b {
        b'0'..=b'9' => Some(b - b'0'),
        b'a'..=b'f' => Some(b - b'a' + 10),
        b'A'..=b'F' => Some(b - b'A' + 10),
        _ => None,
    }
}

fn has_uri_scheme(s: &str) -> bool {
    let Some((scheme, _)) = s.split_once(':') else {
        return false;
    };
    let mut chars = scheme.bytes();
    let Some(first) = chars.next() else {
        return false;
    };
    first.is_ascii_alphabetic()
        && chars.all(|b| b.is_ascii_alphanumeric() || matches!(b, b'+' | b'.' | b'-'))
}

fn lexical_normalize(path: &Path) -> PathBuf {
    let mut out = PathBuf::new();
    for comp in path.components() {
        match comp {
            Component::Prefix(p) => out.push(p.as_os_str()),
            Component::RootDir => out.push(comp.as_os_str()),
            Component::CurDir => {}
            Component::ParentDir => {
                out.pop();
            }
            Component::Normal(s) => out.push(s),
        }
    }
    out
}

/// Resolve an OKF v0.3 path or URI (§6), with optional v0.2 frontmatter fallback.
pub fn resolve_okf_path(
    target: &str,
    containing_file: &Path,
    bundle_root: &Path,
    okf_version: &str,
    is_frontmatter_field: bool,
    allow_scope_descriptor: bool,
) -> ResolvedPath {
    let raw = target.trim();
    if raw.is_empty() {
        return ResolvedPath {
            kind: "empty".to_string(),
            resolved: None,
            exists: false,
            fallback_used: false,
        };
    }

    if has_uri_scheme(raw) {
        return ResolvedPath {
            kind: "uri".to_string(),
            resolved: Some(raw.to_string()),
            exists: true,
            fallback_used: false,
        };
    }

    if allow_scope_descriptor && raw.contains(' ') && !raw.starts_with('/') {
        return ResolvedPath {
            kind: "scope_descriptor".to_string(),
            resolved: None,
            exists: true,
            fallback_used: false,
        };
    }

    let stripped = raw.split('#').next().unwrap_or(raw).split('?').next().unwrap_or(raw);
    let clean = percent_decode(stripped);
    let root_norm = lexical_normalize(bundle_root);

    let candidate = if clean.starts_with('/') {
        lexical_normalize(&root_norm.join(clean.trim_start_matches('/')))
    } else {
        let parent = containing_file.parent().unwrap_or(bundle_root);
        lexical_normalize(&parent.join(&clean))
    };

    if !candidate.starts_with(&root_norm) {
        return ResolvedPath {
            kind: "external_escape".to_string(),
            resolved: Some(candidate.to_string_lossy().into_owned()),
            exists: false,
            fallback_used: false,
        };
    }

    if candidate.exists() {
        return ResolvedPath {
            kind: "bundle_path".to_string(),
            resolved: Some(candidate.to_string_lossy().into_owned()),
            exists: true,
            fallback_used: false,
        };
    }

    if is_frontmatter_field && !clean.starts_with('/') && matches!(okf_version, "0.2" | "0.1" | "") {
        let fb = lexical_normalize(&root_norm.join(&clean));
        if fb.starts_with(&root_norm) && fb.exists() {
            return ResolvedPath {
                kind: "bundle_path".to_string(),
                resolved: Some(fb.to_string_lossy().into_owned()),
                exists: true,
                fallback_used: true,
            };
        }
    }

    ResolvedPath {
        kind: "bundle_path".to_string(),
        resolved: Some(candidate.to_string_lossy().into_owned()),
        exists: false,
        fallback_used: false,
    }
}
