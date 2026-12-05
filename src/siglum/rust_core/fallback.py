"""Pure-Python OKF v0.3 fallback engine with exact parity to the Pure Safe Rust core."""

from __future__ import annotations

import datetime
import posixpath
import re
from pathlib import Path
from typing import Any
from urllib.parse import unquote

_DATE_ONLY_RE = re.compile(r"^(\d{4})-(\d{2})-(\d{2})$")
_RFC3339_RE = re.compile(
    r"^(\d{4})-(\d{2})-(\d{2})[T ](\d{2}):(\d{2}):(\d{2})(?:\.\d+)?(Z|[+-]\d{2}:\d{2})$"
)
_URI_SCHEME_RE = re.compile(r"^[A-Za-z][A-Za-z0-9+.-]*:")
_X_EXT_KEY_RE = re.compile(r"^x-[a-z0-9]+-[a-z0-9][a-z0-9_-]*$")


def is_valid_x_extension_key(key: str) -> bool:
    """Validate `x-<producer>-<name>` extension key naming per OKF v0.3 §4.1."""
    return bool(_X_EXT_KEY_RE.match(key))


def parse_rfc3339_instant(value: Any) -> int | None:
    """Parse an RFC 3339 date-time with offset or YYYY-MM-DD date (00:00:00Z) to UTC epoch seconds."""
    if not isinstance(value, str):
        return None
    raw = value.strip()
    if not raw:
        return None

    if _DATE_ONLY_RE.match(raw):
        try:
            d = datetime.date.fromisoformat(raw)
            dt = datetime.datetime(d.year, d.month, d.day, tzinfo=datetime.timezone.utc)
            return int(dt.timestamp())
        except ValueError:
            return None

    if not _RFC3339_RE.match(raw):
        return None
    norm = raw.replace(" ", "T")
    if norm.endswith("Z"):
        norm = norm[:-1] + "+00:00"
    try:
        dt = datetime.datetime.fromisoformat(norm)
        return int(dt.astimezone(datetime.timezone.utc).timestamp())
    except ValueError:
        return None


def _unquote(raw: str) -> str:
    s = raw.strip()
    if len(s) >= 2 and ((s[0] == '"' and s[-1] == '"') or (s[0] == "'" and s[-1] == "'")):
        return s[1:-1]
    return s


def _split_top_level(s: str, sep: str = ",") -> list[str]:
    parts: list[str] = []
    cur: list[str] = []
    quote: str | None = None
    depth = 0
    for ch in s:
        if quote is not None:
            cur.append(ch)
            if ch == quote:
                quote = None
            continue
        if ch in ('"', "'"):
            quote = ch
            cur.append(ch)
        elif ch in ("{", "["):
            depth += 1
            cur.append(ch)
        elif ch in ("}", "]"):
            depth = max(0, depth - 1)
            cur.append(ch)
        elif ch == sep and depth == 0:
            item = "".join(cur).strip()
            if item:
                parts.append(item)
            cur = []
        else:
            cur.append(ch)
    tail = "".join(cur).strip()
    if tail:
        parts.append(tail)
    return parts


def _parse_scalar(raw: str) -> Any:
    trimmed = raw.strip()
    if not trimmed or trimmed in ("null", "~"):
        return None
    if trimmed == "true":
        return True
    if trimmed == "false":
        return False
    if trimmed.startswith("{") and trimmed.endswith("}"):
        return _parse_inline_map(trimmed[1:-1])
    if trimmed.startswith("[") and trimmed.endswith("]"):
        inner = trimmed[1:-1].strip()
        if not inner:
            return []
        return [_parse_scalar(p) for p in _split_top_level(inner, ",")]
    return _unquote(trimmed)


def _parse_inline_map(inner: str) -> dict[str, Any]:
    out: dict[str, Any] = {}
    for pair in _split_top_level(inner, ","):
        if ":" in pair:
            k, v = pair.split(":", 1)
            out[_unquote(k)] = _parse_scalar(v)
    return out


def parse_frontmatter(content: str) -> dict[str, Any]:
    """Extract YAML frontmatter and CommonMark body from a Markdown document."""
    clean = content.removeprefix("\ufeff")
    lines = clean.split("\n")
    if not lines or lines[0].rstrip("\r") != "---":
        return {
            "has_frontmatter": False,
            "frontmatter": {},
            "body": clean,
            "unclosed": False,
            "duplicate_keys": [],
        }

    fm_lines: list[str] = []
    body_lines: list[str] = []
    closed = False
    for line in lines[1:]:
        if not closed and line.rstrip("\r") == "---":
            closed = True
            continue
        if closed:
            body_lines.append(line)
        else:
            fm_lines.append(line.rstrip("\r"))

    if not closed:
        return {
            "has_frontmatter": False,
            "frontmatter": {},
            "body": clean,
            "unclosed": True,
            "duplicate_keys": [],
        }

    fm: dict[str, Any] = {}
    seen: set[str] = set()
    dups: list[str] = []
    i = 0
    while i < len(fm_lines):
        line = fm_lines[i]
        stripped = line.strip()
        if (
            not stripped
            or stripped.startswith("#")
            or line.startswith((" ", "\t"))
            or ":" not in line
        ):
            i += 1
            continue
        raw_k, raw_v = line.split(":", 1)
        key = _unquote(raw_k)
        if key in seen:
            dups.append(key)
        seen.add(key)
        val_str = raw_v.strip()
        if val_str:
            fm[key] = _parse_scalar(val_str)
            i += 1
            continue

        block: list[str] = []
        j = i + 1
        while j < len(fm_lines):
            nxt = fm_lines[j]
            if not nxt.strip() or nxt.strip().startswith("#"):
                j += 1
                continue
            if nxt.startswith((" ", "\t")) or nxt.lstrip().startswith("- "):
                block.append(nxt)
                j += 1
            else:
                break
        if not block:
            fm[key] = None
        elif any(b.lstrip().startswith("- ") for b in block):
            items: list[Any] = []
            cur_obj: dict[str, Any] | None = None
            for bl in block:
                bt = bl.strip()
                if bt.startswith("- "):
                    if cur_obj is not None:
                        items.append(cur_obj)
                        cur_obj = None
                    rest = bt[2:].strip()
                    if rest.startswith("{") and rest.endswith("}"):
                        items.append(_parse_inline_map(rest[1:-1]))
                    elif ":" in rest:
                        sk, sv = rest.split(":", 1)
                        cur_obj = {_unquote(sk): _parse_scalar(sv)}
                    else:
                        items.append(_parse_scalar(rest))
                elif cur_obj is not None and ":" in bt:
                    sk, sv = bt.split(":", 1)
                    cur_obj[_unquote(sk)] = _parse_scalar(sv)
            if cur_obj is not None:
                items.append(cur_obj)
            fm[key] = items
        else:
            sub: dict[str, Any] = {}
            for bl in block:
                if ":" in bl:
                    sk, sv = bl.strip().split(":", 1)
                    sub[_unquote(sk)] = _parse_scalar(sv)
            fm[key] = sub
        i = j

    return {
        "has_frontmatter": True,
        "frontmatter": fm,
        "body": "\n".join(body_lines),
        "unclosed": False,
        "duplicate_keys": dups,
    }


def compute_trust_tier(
    generated: dict[str, Any] | None,
    verified: list[dict[str, Any]] | dict[str, Any] | None,
) -> dict[str, Any]:
    """Derive OKF v0.3 current-only trust tier (§5.3)."""
    gen_at = parse_rfc3339_instant(generated.get("at")) if isinstance(generated, dict) else None
    single_norm = isinstance(verified, dict)
    if isinstance(verified, dict):
        events = [verified]
    elif isinstance(verified, list):
        events = [e for e in verified if isinstance(e, dict)]
    else:
        events = []

    current: list[str] = []
    stale_history = 0
    for ev in events:
        by_val = ev.get("by")
        if not isinstance(by_val, str) or not by_val.strip():
            continue
        ev_at = parse_rfc3339_instant(ev.get("at"))
        if ev_at is None:
            continue
        if gen_at is None or ev_at >= gen_at:
            current.append(by_val)
        else:
            stale_history += 1

    if not current:
        tier = "unverified"
    elif any(by.startswith("human:") for by in current):
        tier = "human-reviewed"
    else:
        tier = "machine-confirmed"

    return {
        "tier": tier,
        "current_count": len(current),
        "stale_history_count": stale_history,
        "single_mapping_normalized": single_norm,
    }


def check_freshness(stale_after: str | None, reference_epoch: int) -> dict[str, Any]:
    """Evaluate `stale_after` against `reference_epoch` (§5.5)."""
    if stale_after is None:
        return {"is_stale": False, "malformed": False}
    trimmed = stale_after.strip()
    if not trimmed or trimmed == "null":
        return {"is_stale": False, "malformed": False}
    ts = parse_rfc3339_instant(trimmed)
    if ts is None:
        return {"is_stale": True, "malformed": True}
    return {"is_stale": reference_epoch >= ts, "malformed": False}


def resolve_path(
    target: str,
    containing_file: str,
    bundle_root: str,
    okf_version: str = "0.3",
    is_frontmatter_field: bool = False,
    allow_scope_descriptor: bool = False,
) -> dict[str, Any]:
    """Resolve an OKF v0.3 path or URI (§6)."""
    raw = target.strip()
    if not raw:
        return {"kind": "empty", "resolved": None, "exists": False, "fallback_used": False}
    if _URI_SCHEME_RE.match(raw):
        return {"kind": "uri", "resolved": raw, "exists": True, "fallback_used": False}
    if allow_scope_descriptor and " " in raw and not raw.startswith("/"):
        return {
            "kind": "scope_descriptor",
            "resolved": None,
            "exists": True,
            "fallback_used": False,
        }

    clean = unquote(raw.split("#", 1)[0].split("?", 1)[0])
    root_norm = posixpath.normpath(bundle_root.replace("\\", "/"))
    if clean.startswith("/"):
        joined = posixpath.join(root_norm, clean.lstrip("/"))
    else:
        parent = posixpath.dirname(containing_file.replace("\\", "/")) or root_norm
        joined = posixpath.join(parent, clean)
    candidate = posixpath.normpath(joined)

    if candidate != root_norm and not candidate.startswith(root_norm.rstrip("/") + "/"):
        return {
            "kind": "external_escape",
            "resolved": candidate,
            "exists": False,
            "fallback_used": False,
        }

    if Path(candidate).exists():
        return {
            "kind": "bundle_path",
            "resolved": candidate,
            "exists": True,
            "fallback_used": False,
        }

    if is_frontmatter_field and not clean.startswith("/") and okf_version in ("0.2", "0.1", ""):
        fb = posixpath.normpath(posixpath.join(root_norm, clean))
        if (fb == root_norm or fb.startswith(root_norm.rstrip("/") + "/")) and Path(fb).exists():
            return {"kind": "bundle_path", "resolved": fb, "exists": True, "fallback_used": True}

    return {"kind": "bundle_path", "resolved": candidate, "exists": False, "fallback_used": False}


def resolve_conflict(
    a_status: str | None,
    a_tier: str,
    a_stale: bool,
    a_gen_at: str | None,
    b_status: str | None,
    b_tier: str,
    b_stale: bool,
    b_gen_at: str | None,
) -> dict[str, str]:
    """Rank conflict between two concepts per OKF v0.3 §9."""
    sa = 2 if (a_status or "stable") in ("stable", "draft") else 1
    sb = 2 if (b_status or "stable") in ("stable", "draft") else 1
    if sa != sb:
        return {"winner": "a" if sa > sb else "b", "reason": "status"}

    ranks = {"human-reviewed": 3, "machine-confirmed": 2}
    ta = ranks.get(a_tier, 1)
    tb = ranks.get(b_tier, 1)
    if ta != tb:
        return {"winner": "a" if ta > tb else "b", "reason": "trust_tier"}

    if a_stale != b_stale:
        return {"winner": "a" if not a_stale else "b", "reason": "freshness"}

    ga = parse_rfc3339_instant(a_gen_at)
    gb = parse_rfc3339_instant(b_gen_at)
    ga_val = ga if ga is not None else -(2**62)
    gb_val = gb if gb is not None else -(2**62)
    if ga_val != gb_val:
        return {"winner": "a" if ga_val > gb_val else "b", "reason": "recency"}

    return {"winner": "tie", "reason": "equal"}


def validate_document(
    content: str,
    rel_path: str,
    file_path: str,
    bundle_root: str,
    okf_version: str = "0.3",
    reference_epoch: int = 0,
) -> dict[str, Any]:
    """Validate a single Markdown document against OKF v0.3 rules."""
    diags: list[dict[str, str]] = []
    parsed = parse_frontmatter(content)
    fname = posixpath.basename(rel_path)
    is_root_index = rel_path == "index.md"
    is_sub_index = fname == "index.md" and not is_root_index
    is_log = fname == "log.md"

    if parsed["unclosed"]:
        diags.append(
            {
                "code": "E101",
                "severity": "error",
                "file_path": rel_path,
                "message": "Unclosed YAML frontmatter delimiter",
            }
        )
    for dup in parsed["duplicate_keys"]:
        diags.append(
            {
                "code": "E102",
                "severity": "error",
                "file_path": rel_path,
                "message": f"Duplicate YAML key '{dup}'",
            }
        )

    if is_sub_index:
        if parsed["has_frontmatter"]:
            diags.append(
                {
                    "code": "E403",
                    "severity": "error",
                    "file_path": rel_path,
                    "message": "Subdirectory index.md must have zero frontmatter",
                }
            )
        return {
            "concept_type": None,
            "trust_tier": "unverified",
            "is_stale": False,
            "attested_ready": False,
            "diagnostics": diags,
        }

    if is_log:
        if parsed["has_frontmatter"]:
            diags.append(
                {
                    "code": "E404",
                    "severity": "error",
                    "file_path": rel_path,
                    "message": "log.md must have zero frontmatter",
                }
            )
        return {
            "concept_type": None,
            "trust_tier": "unverified",
            "is_stale": False,
            "attested_ready": False,
            "diagnostics": diags,
        }

    if is_root_index:
        if not parsed["has_frontmatter"]:
            diags.append(
                {
                    "code": "E401",
                    "severity": "error",
                    "file_path": rel_path,
                    "message": "Bundle root index.md must carry okf_version frontmatter",
                }
            )
        else:
            fm = parsed["frontmatter"]
            if "type" in fm:
                diags.append(
                    {
                        "code": "E401",
                        "severity": "error",
                        "file_path": rel_path,
                        "message": "Bundle root index.md must not carry 'type'",
                    }
                )
            ver = str(fm.get("okf_version") or "")
            if ver != "0.3":
                diags.append(
                    {
                        "code": "W401",
                        "severity": "warn",
                        "file_path": rel_path,
                        "message": f"Bundle root index.md declares okf_version '{ver}', expected '0.3'",
                    }
                )
            for k in fm:
                if k not in ("okf_version", "title", "description", "license") and not k.startswith(
                    "x-"
                ):
                    diags.append(
                        {
                            "code": "W402",
                            "severity": "warn",
                            "file_path": rel_path,
                            "message": f"Unexpected key '{k}' in bundle root index.md",
                        }
                    )
        return {
            "concept_type": None,
            "trust_tier": "unverified",
            "is_stale": False,
            "attested_ready": False,
            "diagnostics": diags,
        }

    fm = parsed["frontmatter"]
    raw_type = fm.get("type")
    concept_type = raw_type.strip() if isinstance(raw_type, str) and raw_type.strip() else None
    if not parsed["has_frontmatter"] or concept_type is None:
        return {
            "concept_type": None,
            "trust_tier": "unverified",
            "is_stale": False,
            "attested_ready": False,
            "diagnostics": diags,
        }

    if "okf_version" in fm:
        diags.append(
            {
                "code": "E402",
                "severity": "error",
                "file_path": rel_path,
                "message": "'okf_version' is allowed only in bundle-root index.md",
            }
        )
    for k in fm:
        if k.startswith("x-") and not is_valid_x_extension_key(k):
            diags.append(
                {
                    "code": "W105",
                    "severity": "warn",
                    "file_path": rel_path,
                    "message": f"Extension key '{k}' should match x-<producer>-<name>",
                }
            )
    if "timestamp" in fm:
        diags.append(
            {
                "code": "W103",
                "severity": "warn",
                "file_path": rel_path,
                "message": "Legacy 'timestamp' key; migrate to 'generated.at'",
            }
        )
    if isinstance(fm.get("tags"), str) and "," in fm["tags"]:
        diags.append(
            {
                "code": "W106",
                "severity": "warn",
                "file_path": rel_path,
                "message": "Scalar comma-separated 'tags'; migrate to YAML list",
            }
        )

    trust = compute_trust_tier(fm.get("generated"), fm.get("verified"))
    if trust["single_mapping_normalized"]:
        diags.append(
            {
                "code": "W201",
                "severity": "warn",
                "file_path": rel_path,
                "message": "'verified' is a single mapping; normalize to a list",
            }
        )
    if trust["stale_history_count"] > 0 and trust["current_count"] == 0:
        diags.append(
            {
                "code": "I204",
                "severity": "info",
                "file_path": rel_path,
                "message": "All verified events are older than generated.at; trust tier is unverified",
            }
        )

    stale_val = fm.get("stale_after")
    fresh = check_freshness(stale_val if isinstance(stale_val, str) else None, reference_epoch)
    if fresh["malformed"]:
        diags.append(
            {
                "code": "E205",
                "severity": "error",
                "file_path": rel_path,
                "message": "Malformed 'stale_after' timestamp; treated as stale",
            }
        )
    elif fresh["is_stale"]:
        diags.append(
            {
                "code": "W205",
                "severity": "warn",
                "file_path": rel_path,
                "message": "Concept is past its 'stale_after' timestamp",
            }
        )

    status = fm.get("status") if isinstance(fm.get("status"), str) else "stable"
    sup = fm.get("superseded_by")
    if isinstance(sup, str) and sup.strip():
        if status != "deprecated":
            diags.append(
                {
                    "code": "E206",
                    "severity": "error",
                    "file_path": rel_path,
                    "message": "'superseded_by' is valid only when status is 'deprecated'",
                }
            )
        else:
            rp = resolve_path(sup, file_path, bundle_root, okf_version, True, False)
            if rp["kind"] == "external_escape" or not rp["exists"]:
                diags.append(
                    {
                        "code": "W207",
                        "severity": "warn",
                        "file_path": rel_path,
                        "message": f"superseded_by target '{sup}' does not resolve in bundle",
                    }
                )

    sources = fm.get("sources")
    if isinstance(sources, list):
        for s in sources:
            if isinstance(s, dict):
                res_val = s.get("resource")
                if not isinstance(res_val, str) or not res_val.strip():
                    diags.append(
                        {
                            "code": "E501",
                            "severity": "error",
                            "file_path": rel_path,
                            "message": "sources[] entry missing required 'resource'",
                        }
                    )
                else:
                    rp = resolve_path(res_val, file_path, bundle_root, okf_version, True, True)
                    if rp["kind"] == "external_escape":
                        diags.append(
                            {
                                "code": "E301",
                                "severity": "error",
                                "file_path": rel_path,
                                "message": f"sources[].resource '{res_val}' escapes bundle root",
                            }
                        )

    attested_ready = False
    if concept_type == "Attested Computation":
        has_runtime = isinstance(fm.get("runtime"), str) and bool(fm["runtime"].strip())
        if not has_runtime:
            diags.append(
                {
                    "code": "E601",
                    "severity": "error",
                    "file_path": rel_path,
                    "message": "Attested Computation missing required 'runtime'",
                }
            )
        has_comp_path = isinstance(fm.get("computation"), str) and bool(fm["computation"].strip())
        has_comp_heading = any(
            ln.lstrip().startswith("#") and "computation" in ln.lower()
            for ln in parsed["body"].splitlines()
        )
        if not has_comp_path and not has_comp_heading:
            diags.append(
                {
                    "code": "E602",
                    "severity": "error",
                    "file_path": rel_path,
                    "message": "Attested Computation requires 'computation' path or '# Computation' section",
                }
            )
        attested_ready = has_runtime and ("attester" in fm)

    return {
        "concept_type": concept_type,
        "trust_tier": trust["tier"],
        "is_stale": fresh["is_stale"],
        "attested_ready": attested_ready,
        "diagnostics": diags,
    }


def migrate_document(content: str, rel_path: str) -> dict[str, Any]:
    """Deterministically migrate an OKF v0.1/v0.2 document to v0.3 while preserving `generated.at`."""
    parsed = parse_frontmatter(content)
    actions: list[str] = []
    is_root_index = rel_path == "index.md"
    is_log = rel_path == "log.md" or rel_path.endswith("/log.md")

    if is_log and parsed["has_frontmatter"]:
        return {
            "changed": True,
            "content": parsed["body"].lstrip("\n"),
            "actions": ["strip_log_frontmatter"],
        }
    if not parsed["has_frontmatter"]:
        return {"changed": False, "content": content, "actions": []}

    clean = content.removeprefix("\ufeff")
    lines = clean.split("\n")
    fm_lines: list[str] = []
    body_lines: list[str] = []
    closed = False
    for line in lines[1:]:
        if not closed and line.rstrip("\r") == "---":
            closed = True
            continue
        if closed:
            body_lines.append(line)
        else:
            fm_lines.append(line.rstrip("\r"))

    has_gen = any(ln.startswith("generated:") for ln in fm_lines)
    out_fm: list[str] = []
    for ln in fm_lines:
        if not is_root_index and ln.startswith("okf_version:"):
            actions.append("strip_non_root_okf_version")
            continue
        if is_root_index and ln.startswith("okf_version:") and '"0.3"' not in ln:
            out_fm.append('okf_version: "0.3"')
            actions.append("bump_root_okf_version")
            continue
        if ln.startswith("timestamp:") and not has_gen:
            ts = ln.split(":", 1)[1].strip().strip("\"'")
            out_fm.append(f'generated: {{ by: "process:okf-migrator", at: "{ts}" }}')
            actions.append("migrate_timestamp")
            continue
        if ln.startswith("tags:"):
            val = ln.split(":", 1)[1].strip()
            if not val.startswith("[") and "," in val:
                items = [s.strip().strip("\"'") for s in val.split(",") if s.strip()]
                out_fm.append("tags: [" + ", ".join(items) + "]")
                actions.append("normalize_csv_tags")
                continue
        out_fm.append(ln)

    if not actions:
        return {"changed": False, "content": content, "actions": []}
    rebuilt = "---\n" + "\n".join(out_fm) + "\n---\n" + "\n".join(body_lines)
    return {"changed": True, "content": rebuilt, "actions": actions}
