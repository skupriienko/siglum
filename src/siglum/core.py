"""High-level public API for siglum Open Knowledge Format (OKF) v0.3."""

from __future__ import annotations

import datetime
import re
import time
from pathlib import Path
from typing import Any

from .models import (
    BundleValidationReport,
    ConceptNode,
    ConflictDecision,
    Diagnostic,
    DocumentValidationReport,
    FreshnessReport,
    GraphReport,
    MigrationReport,
    ResolvedPath,
    TrustReport,
)
from .rust_core import (
    check_freshness_raw,
    compute_trust_raw,
    migrate_document_raw,
    parse_frontmatter_raw,
    resolve_conflict_raw,
    resolve_path_raw,
    using_rust_backend,
    validate_document_raw,
)

OKF_VERSION = "0.3"
OKF_SPEC_URL = "https://github.com/open-knowledge-format/open-knowledge-format/blob/main/SPEC.md"

_LINK_RE = re.compile(r"\[[^\]]*\]\(([^)]+)\)")


def parse_frontmatter(content: str, *, backend: str = "auto") -> tuple[dict[str, Any], str]:
    """Parse YAML frontmatter and CommonMark body from a Markdown string."""
    raw = parse_frontmatter_raw(content, backend=backend)
    fm = raw.get("frontmatter")
    return (dict(fm) if isinstance(fm, dict) else {}), str(raw.get("body", ""))


def compute_trust_tier(
    generated: dict[str, Any] | None,
    verified: list[dict[str, Any]] | dict[str, Any] | None,
    *,
    backend: str = "auto",
) -> TrustReport:
    """Derive OKF v0.3 current-only trust tier (§5.3)."""
    raw = compute_trust_raw(generated, verified, backend=backend)
    return TrustReport(
        tier=str(raw["tier"]),
        current_count=int(raw["current_count"]),
        stale_history_count=int(raw["stale_history_count"]),
        single_mapping_normalized=bool(raw.get("single_mapping_normalized", False)),
    )


def check_freshness(
    stale_after: str | None,
    *,
    reference_epoch: int | None = None,
    backend: str = "auto",
) -> FreshnessReport:
    """Evaluate `stale_after` against `reference_epoch` (defaults to current UTC time)."""
    ref = (
        int(datetime.datetime.now(datetime.timezone.utc).timestamp())
        if reference_epoch is None
        else reference_epoch
    )
    raw = check_freshness_raw(stale_after, ref, backend=backend)
    return FreshnessReport(is_stale=bool(raw["is_stale"]), malformed=bool(raw["malformed"]))


def resolve_path(
    target: str,
    containing_file: str | Path,
    bundle_root: str | Path,
    *,
    okf_version: str = OKF_VERSION,
    is_frontmatter_field: bool = False,
    allow_scope_descriptor: bool = False,
    backend: str = "auto",
) -> ResolvedPath:
    """Resolve an OKF v0.3 path or URI (§6)."""
    raw = resolve_path_raw(
        target,
        str(containing_file),
        str(bundle_root),
        okf_version=okf_version,
        is_frontmatter_field=is_frontmatter_field,
        allow_scope_descriptor=allow_scope_descriptor,
        backend=backend,
    )
    resolved_val = raw.get("resolved")
    return ResolvedPath(
        kind=str(raw["kind"]),
        resolved=str(resolved_val) if resolved_val is not None else None,
        exists=bool(raw["exists"]),
        fallback_used=bool(raw.get("fallback_used", False)),
    )


def resolve_conflict(
    a_status: str | None,
    a_tier: str,
    a_stale: bool,
    a_gen_at: str | None,
    b_status: str | None,
    b_tier: str,
    b_stale: bool,
    b_gen_at: str | None,
    *,
    backend: str = "auto",
) -> ConflictDecision:
    """Resolve a conflict between two concepts per OKF v0.3 §9."""
    raw = resolve_conflict_raw(
        a_status, a_tier, a_stale, a_gen_at, b_status, b_tier, b_stale, b_gen_at, backend=backend
    )
    return ConflictDecision(winner=str(raw["winner"]), reason=str(raw["reason"]))


def validate_document(
    content: str,
    rel_path: str,
    file_path: str | Path,
    bundle_root: str | Path,
    *,
    okf_version: str = OKF_VERSION,
    reference_epoch: int | None = None,
    backend: str = "auto",
) -> DocumentValidationReport:
    """Validate a single Markdown document against OKF v0.3 rules."""
    ref = (
        int(datetime.datetime.now(datetime.timezone.utc).timestamp())
        if reference_epoch is None
        else reference_epoch
    )
    raw = validate_document_raw(
        content,
        rel_path,
        str(file_path),
        str(bundle_root),
        okf_version=okf_version,
        reference_epoch=ref,
        backend=backend,
    )
    diags = tuple(
        Diagnostic(
            code=str(d["code"]),
            severity=str(d["severity"]),
            file_path=str(d["file_path"]),
            message=str(d["message"]),
        )
        for d in raw.get("diagnostics", [])
    )
    ctype = raw.get("concept_type")
    return DocumentValidationReport(
        concept_type=str(ctype) if ctype is not None else None,
        trust_tier=str(raw.get("trust_tier", "unverified")),
        is_stale=bool(raw.get("is_stale", False)),
        attested_ready=bool(raw.get("attested_ready", False)),
        diagnostics=diags,
    )


def _detect_bundle_okf_version(bundle_root: Path) -> str:
    root_idx = bundle_root / "index.md"
    if root_idx.is_file():
        fm, _ = parse_frontmatter(root_idx.read_text(encoding="utf-8", errors="replace"))
        ver = fm.get("okf_version")
        if isinstance(ver, str) and ver.strip():
            return ver.strip()
    return OKF_VERSION


def validate_bundle(
    bundle_root: str | Path,
    *,
    reference_epoch: int | None = None,
    backend: str = "auto",
) -> BundleValidationReport:
    """Validate every Markdown file in an OKF bundle."""
    root = Path(bundle_root).resolve()
    okf_ver = _detect_bundle_okf_version(root)
    ref = (
        int(datetime.datetime.now(datetime.timezone.utc).timestamp())
        if reference_epoch is None
        else reference_epoch
    )

    diags: list[Diagnostic] = []
    i204_list: list[str] = []
    total_files = 0
    concepts_count = 0

    for md in sorted(root.rglob("*.md")):
        if any(p.startswith(".") for p in md.relative_to(root).parts):
            continue
        total_files += 1
        rel = md.relative_to(root).as_posix()
        res = validate_document(
            md.read_text(encoding="utf-8", errors="replace"),
            rel,
            md,
            root,
            okf_version=okf_ver,
            reference_epoch=ref,
            backend=backend,
        )
        if res.concept_type is not None:
            concepts_count += 1
        for d in res.diagnostics:
            diags.append(d)
            if d.code == "I204":
                i204_list.append(rel)

    errors_count = sum(1 for d in diags if d.severity == "error")
    warnings_count = sum(1 for d in diags if d.severity == "warn")
    info_count = sum(1 for d in diags if d.severity == "info")

    return BundleValidationReport(
        okf_version=okf_ver,
        total_files=total_files,
        concepts_count=concepts_count,
        errors_count=errors_count,
        warnings_count=warnings_count,
        info_count=info_count,
        diagnostics=tuple(diags),
        i204_concepts=tuple(sorted(set(i204_list))),
    )


def follow_supersession(
    start_rel: str,
    supersession_map: dict[str, str],
) -> tuple[tuple[str, ...], bool]:
    """Follow `superseded_by` forwarding pointers with cycle detection."""
    chain = [start_rel]
    seen = {start_rel}
    cur = start_rel
    while cur in supersession_map:
        nxt = supersession_map[cur]
        if nxt in seen:
            return tuple(chain), True
        seen.add(nxt)
        chain.append(nxt)
        cur = nxt
    return tuple(chain), False


def build_graph(bundle_root: str | Path, *, backend: str = "auto") -> GraphReport:
    """Build an OKF bundle concept graph with PageRank scores."""
    root = Path(bundle_root).resolve()
    okf_ver = _detect_bundle_okf_version(root)
    raw_nodes: dict[str, dict[str, Any]] = {}
    out_edges: dict[str, set[str]] = {}
    in_edges: dict[str, set[str]] = {}

    for md in sorted(root.rglob("*.md")):
        if any(p.startswith(".") for p in md.relative_to(root).parts):
            continue
        rel = md.relative_to(root).as_posix()
        text = md.read_text(encoding="utf-8", errors="replace")
        fm, body = parse_frontmatter(text, backend=backend)
        ctype = str(fm.get("type") or "")
        if not ctype:
            continue
        trust = compute_trust_tier(fm.get("generated"), fm.get("verified"), backend=backend)
        sup_raw = fm.get("superseded_by")
        sup_rel: str | None = None
        if isinstance(sup_raw, str) and sup_raw.strip():
            rp = resolve_path(
                sup_raw, md, root, okf_version=okf_ver, is_frontmatter_field=True, backend=backend
            )
            if rp.resolved and rp.exists:
                try:
                    sup_rel = Path(rp.resolved).relative_to(root).as_posix()
                except ValueError:
                    sup_rel = None

        raw_nodes[rel] = {
            "title": str(fm.get("title") or md.stem),
            "type": ctype,
            "tier": trust.tier,
            "body": body,
            "path": md,
            "superseded_by": sup_rel,
        }
        out_edges[rel] = set()
        in_edges[rel] = set()

    for rel, info in raw_nodes.items():
        for raw_tgt in _LINK_RE.findall(info["body"]):
            clean = raw_tgt.split("#", 1)[0].strip()
            if not clean:
                continue
            rp = resolve_path(clean, info["path"], root, okf_version=okf_ver, backend=backend)
            if rp.kind == "bundle_path" and rp.resolved and rp.exists:
                try:
                    tgt_rel = Path(rp.resolved).relative_to(root).as_posix()
                    if tgt_rel in raw_nodes and tgt_rel != rel:
                        out_edges[rel].add(tgt_rel)
                        in_edges[tgt_rel].add(rel)
                except ValueError:
                    pass
        if info["superseded_by"] and info["superseded_by"] in raw_nodes:
            out_edges[rel].add(info["superseded_by"])
            in_edges[info["superseded_by"]].add(rel)

    n = len(raw_nodes)
    scores = {k: (1.0 / n if n else 0.0) for k in raw_nodes}
    damping = 0.85
    for _ in range(60):
        if n == 0:
            break
        nxt_scores: dict[str, float] = {}
        diff = 0.0
        base = (1.0 - damping) / n
        for k in raw_nodes:
            s = sum(scores[src] / len(out_edges[src]) for src in in_edges[k] if out_edges[src])
            val = base + damping * s
            diff += abs(val - scores[k])
            nxt_scores[k] = val
        scores = nxt_scores
        if diff < 1e-6:
            break

    nodes = {
        rel: ConceptNode(
            rel_path=rel,
            title=info["title"],
            concept_type=info["type"],
            trust_tier=info["tier"],
            pagerank=round(scores[rel], 6),
            out_links=tuple(sorted(out_edges[rel])),
            in_links=tuple(sorted(in_edges[rel])),
            superseded_by=info["superseded_by"],
        )
        for rel, info in raw_nodes.items()
    }
    edges_count = sum(len(v) for v in out_edges.values())
    return GraphReport(nodes=nodes, edges_count=edges_count)


def generate_indexes(
    bundle_root: str | Path,
    *,
    title: str = "Knowledge Bundle",
    description: str = "OKF v0.3 knowledge bundle.",
) -> list[Path]:
    """Generate OKF v0.3 compliant root and subdirectory `index.md` files."""
    root = Path(bundle_root).resolve()
    written: list[Path] = []
    dirs = sorted({p.parent for p in root.rglob("*.md")}, key=lambda d: len(d.parts), reverse=True)
    for d in dirs:
        if any(part.startswith(".") for part in d.relative_to(root).parts if d != root):
            continue
        lines: list[str] = []
        if d == root:
            lines.extend(
                [
                    "---",
                    'okf_version: "0.3"',
                    f"title: {title}",
                    f"description: {description}",
                    "license: Apache-2.0",
                    "---",
                    "",
                    f"# {title}",
                    "",
                ]
            )
        else:
            lines.extend([f"# {d.name.replace('_', ' ').title()}", ""])

        for child in sorted(d.iterdir()):
            if child.name == "index.md":
                continue
            if child.is_file() and child.suffix == ".md":
                fm, _ = parse_frontmatter(child.read_text(encoding="utf-8", errors="replace"))
                if fm.get("type"):
                    c_title = str(fm.get("title") or child.stem)
                    c_desc = str(fm.get("description") or "")
                    suffix = f" - {c_desc}" if c_desc else ""
                    lines.append(f"* [{c_title}]({child.name}){suffix}")
            elif child.is_dir() and (child / "index.md").is_file():
                lines.append(f"* [{child.name}]({child.name}/index.md)")

        idx_path = d / "index.md"
        idx_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
        written.append(idx_path)
    return written


def migrate_document(content: str, rel_path: str, *, backend: str = "auto") -> MigrationReport:
    """Deterministically migrate an OKF v0.1/v0.2 document to v0.3."""
    raw = migrate_document_raw(content, rel_path, backend=backend)
    return MigrationReport(
        changed=bool(raw["changed"]),
        content=str(raw["content"]),
        actions=tuple(str(a) for a in raw.get("actions", ())),
    )


def migrate_bundle(
    bundle_root: str | Path, *, apply: bool = False, backend: str = "auto"
) -> dict[str, Any]:
    """Migrate an entire OKF bundle to v0.3."""
    root = Path(bundle_root).resolve()
    changed_files: list[str] = []
    for md in sorted(root.rglob("*.md")):
        if any(p.startswith(".") for p in md.relative_to(root).parts):
            continue
        rel = md.relative_to(root).as_posix()
        rep = migrate_document(
            md.read_text(encoding="utf-8", errors="replace"), rel, backend=backend
        )
        if rep.changed:
            changed_files.append(rel)
            if apply:
                md.write_text(rep.content, encoding="utf-8")
    return {
        "bundle_root": str(root),
        "applied": apply,
        "changed_count": len(changed_files),
        "changed_files": changed_files,
    }


def benchmark_bundle(bundle_root: str | Path, *, iterations: int = 5) -> dict[str, Any]:
    """Benchmark Rust vs Python bundle validation latency."""
    results: dict[str, Any] = {"iterations": iterations, "rust_available": using_rust_backend()}
    for mode in ("python", "rust") if using_rust_backend() else ("python",):
        t0 = time.perf_counter()
        for _ in range(iterations):
            validate_bundle(bundle_root, backend=mode)
        elapsed_ms = (time.perf_counter() - t0) * 1000.0
        results[f"{mode}_ms"] = round(elapsed_ms, 2)
    return results
