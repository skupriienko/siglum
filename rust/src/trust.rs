#![forbid(unsafe_code)]

use std::collections::BTreeMap;

use crate::json::JsonValue;

/// Parse an RFC 3339 date-time with offset or YYYY-MM-DD date (00:00:00Z) into UTC epoch seconds.
pub fn parse_rfc3339_instant(raw: &str) -> Option<i64> {
    let s = raw.trim();
    if s.is_empty() {
        return None;
    }

    // Date-only: YYYY-MM-DD -> 00:00:00Z
    if s.len() == 10 && s.as_bytes()[4] == b'-' && s.as_bytes()[7] == b'-' {
        let (y, m, d) = parse_ymd(s)?;
        return ymd_hms_to_epoch(y, m, d, 0, 0, 0);
    }

    // Date-time: YYYY-MM-DD[T ]HH:MM:SS[.frac](Z|±HH:MM)
    if s.len() < 20 {
        return None;
    }
    let bytes = s.as_bytes();
    if bytes[4] != b'-' || bytes[7] != b'-' || (bytes[10] != b'T' && bytes[10] != b' ') {
        return None;
    }
    if bytes[13] != b':' || bytes[16] != b':' {
        return None;
    }

    let (y, m, d) = parse_ymd(&s[..10])?;
    let hh: i64 = s[11..13].parse().ok()?;
    let mm: i64 = s[14..16].parse().ok()?;
    let ss: i64 = s[17..19].parse().ok()?;
    if hh > 23 || mm > 59 || ss > 59 {
        return None;
    }

    let mut rest = &s[19..];
    if let Some(after_dot) = rest.strip_prefix('.') {
        let frac_len = after_dot.bytes().take_while(|b| b.is_ascii_digit()).count();
        if frac_len == 0 {
            return None;
        }
        rest = &after_dot[frac_len..];
    }

    let offset_secs: i64 = if rest == "Z" {
        0
    } else if rest.len() == 6 && (rest.starts_with('+') || rest.starts_with('-')) && rest.as_bytes()[3] == b':' {
        let sign: i64 = if rest.starts_with('+') { 1 } else { -1 };
        let oh: i64 = rest[1..3].parse().ok()?;
        let om: i64 = rest[4..6].parse().ok()?;
        if oh > 23 || om > 59 {
            return None;
        }
        sign * (oh * 3600 + om * 60)
    } else {
        return None;
    };

    let base = ymd_hms_to_epoch(y, m, d, hh, mm, ss)?;
    Some(base - offset_secs)
}

fn parse_ymd(s: &str) -> Option<(i64, i64, i64)> {
    let y: i64 = s[0..4].parse().ok()?;
    let m: i64 = s[5..7].parse().ok()?;
    let d: i64 = s[8..10].parse().ok()?;
    if !(1..=12).contains(&m) || !(1..=31).contains(&d) {
        return None;
    }
    let max_d = days_in_month(y, m);
    if d > max_d {
        return None;
    }
    Some((y, m, d))
}

fn is_leap_year(y: i64) -> bool {
    (y % 4 == 0 && y % 100 != 0) || (y % 400 == 0)
}

fn days_in_month(y: i64, m: i64) -> i64 {
    match m {
        1 | 3 | 5 | 7 | 8 | 10 | 12 => 31,
        4 | 6 | 9 | 11 => 30,
        2 => {
            if is_leap_year(y) {
                29
            } else {
                28
            }
        }
        _ => 0,
    }
}

/// Howard Hinnant's civil-from-days inverse for UTC epoch seconds.
fn ymd_hms_to_epoch(y: i64, m: i64, d: i64, hh: i64, mm: i64, ss: i64) -> Option<i64> {
    let y_adj = y - if m <= 2 { 1 } else { 0 };
    let era = y_adj.div_euclid(400);
    let yoe = y_adj.rem_euclid(400);
    let doy = (153 * (m + if m > 2 { -3 } else { 9 }) + 2) / 5 + d - 1;
    let doe = yoe * 365 + yoe / 4 - yoe / 100 + doy;
    let days = era * 146097 + doe - 719468;
    Some(days * 86400 + hh * 3600 + mm * 60 + ss)
}

#[derive(Debug, Clone, PartialEq, Eq)]
pub struct TrustResult {
    pub tier: String,
    pub current_count: usize,
    pub stale_history_count: usize,
    pub single_mapping_normalized: bool,
}

/// Derive OKF v0.3 current-only trust tier (§5.3).
pub fn compute_trust_tier(
    generated: Option<&JsonValue>,
    verified: Option<&JsonValue>,
) -> TrustResult {
    let gen_at = generated
        .and_then(|g| g.as_object())
        .and_then(|m| m.get("at"))
        .and_then(|v| v.as_str())
        .and_then(parse_rfc3339_instant);

    let (events, single_norm): (Vec<&BTreeMap<String, JsonValue>>, bool) = match verified {
        Some(JsonValue::Object(m)) => (vec![m], true),
        Some(JsonValue::Array(arr)) => (
            arr.iter().filter_map(|v| v.as_object()).collect(),
            false,
        ),
        _ => (Vec::new(), false),
    };

    let mut current = Vec::new();
    let mut stale_history = 0usize;

    for ev in events {
        let Some(by_val) = ev.get("by").and_then(|v| v.as_str()) else {
            continue;
        };
        if by_val.trim().is_empty() {
            continue;
        }
        let Some(ev_at) = ev.get("at").and_then(|v| v.as_str()).and_then(parse_rfc3339_instant) else {
            continue;
        };
        match gen_at {
            None => current.push(by_val),
            Some(gat) if ev_at >= gat => current.push(by_val),
            Some(_) => stale_history += 1,
        }
    }

    let tier = if current.is_empty() {
        "unverified"
    } else if current.iter().any(|by| by.starts_with("human:")) {
        "human-reviewed"
    } else {
        "machine-confirmed"
    };

    TrustResult {
        tier: tier.to_string(),
        current_count: current.len(),
        stale_history_count: stale_history,
        single_mapping_normalized: single_norm,
    }
}

#[derive(Debug, Clone, PartialEq, Eq)]
pub struct FreshnessResult {
    pub is_stale: bool,
    pub malformed: bool,
}

/// Evaluate `stale_after` against `reference_epoch` (§5.5).
pub fn check_freshness(stale_after: Option<&str>, reference_epoch: i64) -> FreshnessResult {
    let Some(raw) = stale_after else {
        return FreshnessResult {
            is_stale: false,
            malformed: false,
        };
    };
    let trimmed = raw.trim();
    if trimmed.is_empty() || trimmed == "null" {
        return FreshnessResult {
            is_stale: false,
            malformed: false,
        };
    }
    match parse_rfc3339_instant(trimmed) {
        None => FreshnessResult {
            is_stale: true,
            malformed: true,
        },
        Some(ts) => FreshnessResult {
            is_stale: reference_epoch >= ts,
            malformed: false,
        },
    }
}

#[derive(Debug, Clone, Copy)]
pub struct ConflictCandidate<'a> {
    pub status: Option<&'a str>,
    pub tier: &'a str,
    pub is_stale: bool,
    pub generated_at: Option<&'a str>,
}

/// Rank conflict between two concepts per OKF v0.3 §9:
/// 1. Current status (stable/draft > deprecated/other)
/// 2. Trust tier (human-reviewed > machine-confirmed > unverified)
/// 3. Freshness (fresh > stale)
/// 4. Later generated.at
pub fn resolve_conflict(a: &ConflictCandidate<'_>, b: &ConflictCandidate<'_>) -> (&'static str, &'static str) {
    let status_rank = |s: Option<&str>| -> u8 {
        match s.unwrap_or("stable") {
            "stable" | "draft" => 2,
            _ => 1,
        }
    };
    let sa = status_rank(a.status);
    let sb = status_rank(b.status);
    if sa != sb {
        return if sa > sb { ("a", "status") } else { ("b", "status") };
    }

    let tier_rank = |t: &str| -> u8 {
        match t {
            "human-reviewed" => 3,
            "machine-confirmed" => 2,
            _ => 1,
        }
    };
    let ta = tier_rank(a.tier);
    let tb = tier_rank(b.tier);
    if ta != tb {
        return if ta > tb { ("a", "trust_tier") } else { ("b", "trust_tier") };
    }

    if a.is_stale != b.is_stale {
        return if !a.is_stale { ("a", "freshness") } else { ("b", "freshness") };
    }

    let ga = a.generated_at.and_then(parse_rfc3339_instant).unwrap_or(i64::MIN);
    let gb = b.generated_at.and_then(parse_rfc3339_instant).unwrap_or(i64::MIN);
    if ga != gb {
        return if ga > gb { ("a", "recency") } else { ("b", "recency") };
    }

    ("tie", "equal")
}
