"""Rust-first dispatch layer with seamless pure-Python fallback parity."""

from __future__ import annotations

from typing import Any

from . import fallback
from .worker import call_worker, find_worker_binary


def using_rust_backend() -> bool:
    """Return True if the compiled Pure Safe Rust worker binary is available."""
    return find_worker_binary() is not None


def _dispatch(op: str, payload: dict[str, Any], backend: str) -> dict[str, Any] | None:
    if backend == "python":
        return None
    if backend in ("auto", "rust"):
        res = call_worker({"op": op, **payload})
        if res is not None:
            return res
        if backend == "rust":
            raise RuntimeError("Rust worker binary 'siglum-worker' is unavailable")
    return None


def parse_frontmatter_raw(content: str, *, backend: str = "auto") -> dict[str, Any]:
    res = _dispatch("parse_frontmatter", {"content": content}, backend)
    return res if res is not None else fallback.parse_frontmatter(content)


def compute_trust_raw(
    generated: dict[str, Any] | None,
    verified: list[dict[str, Any]] | dict[str, Any] | None,
    *,
    backend: str = "auto",
) -> dict[str, Any]:
    res = _dispatch("compute_trust", {"generated": generated, "verified": verified}, backend)
    return res if res is not None else fallback.compute_trust_tier(generated, verified)


def check_freshness_raw(
    stale_after: str | None,
    reference_epoch: int,
    *,
    backend: str = "auto",
) -> dict[str, Any]:
    res = _dispatch(
        "check_freshness",
        {"stale_after": stale_after, "reference_epoch": reference_epoch},
        backend,
    )
    return res if res is not None else fallback.check_freshness(stale_after, reference_epoch)


def resolve_path_raw(
    target: str,
    containing_file: str,
    bundle_root: str,
    *,
    okf_version: str = "0.3",
    is_frontmatter_field: bool = False,
    allow_scope_descriptor: bool = False,
    backend: str = "auto",
) -> dict[str, Any]:
    res = _dispatch(
        "resolve_path",
        {
            "target": target,
            "containing_file": containing_file,
            "bundle_root": bundle_root,
            "okf_version": okf_version,
            "is_frontmatter_field": is_frontmatter_field,
            "allow_scope_descriptor": allow_scope_descriptor,
        },
        backend,
    )
    if res is not None:
        return res
    return fallback.resolve_path(
        target,
        containing_file,
        bundle_root,
        okf_version,
        is_frontmatter_field,
        allow_scope_descriptor,
    )


def resolve_conflict_raw(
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
) -> dict[str, Any]:
    res = _dispatch(
        "resolve_conflict",
        {
            "a_status": a_status,
            "a_tier": a_tier,
            "a_stale": a_stale,
            "a_gen_at": a_gen_at,
            "b_status": b_status,
            "b_tier": b_tier,
            "b_stale": b_stale,
            "b_gen_at": b_gen_at,
        },
        backend,
    )
    if res is not None:
        return res
    return fallback.resolve_conflict(
        a_status, a_tier, a_stale, a_gen_at, b_status, b_tier, b_stale, b_gen_at
    )


def validate_document_raw(
    content: str,
    rel_path: str,
    file_path: str,
    bundle_root: str,
    *,
    okf_version: str = "0.3",
    reference_epoch: int = 0,
    backend: str = "auto",
) -> dict[str, Any]:
    res = _dispatch(
        "validate_document",
        {
            "content": content,
            "rel_path": rel_path,
            "file_path": file_path,
            "bundle_root": bundle_root,
            "okf_version": okf_version,
            "reference_epoch": reference_epoch,
        },
        backend,
    )
    if res is not None:
        return res
    return fallback.validate_document(
        content, rel_path, file_path, bundle_root, okf_version, reference_epoch
    )


def migrate_document_raw(content: str, rel_path: str, *, backend: str = "auto") -> dict[str, Any]:
    res = _dispatch("migrate_document", {"content": content, "rel_path": rel_path}, backend)
    return res if res is not None else fallback.migrate_document(content, rel_path)
