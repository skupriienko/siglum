"""Parity tests ensuring Pure Safe Rust worker and Python fallback match identically."""

from __future__ import annotations

from pathlib import Path

import pytest

import siglum


@pytest.mark.parametrize("backend", ["python", "rust"])
def test_rust_python_parity_trust_and_validation(tmp_path: Path, backend: str) -> None:
    if backend == "rust" and not siglum.using_rust_backend():
        pytest.skip("Rust worker binary not built")

    doc = (
        "---\ntype: Metric\ntitle: Margin\ntags: a, b\n"
        'generated: { by: "agent/1.0", at: "2026-12-05T10:00:00Z" }\n'
        'verified:\n  - { by: "human:alice", at: "2026-12-01T00:00:00Z" }\n'
        'stale_after: "bad-date"\n---\n\n# Margin\n'
    )
    rep = siglum.validate_document(
        doc, "margin.md", tmp_path / "margin.md", tmp_path, backend=backend
    )
    assert rep.trust_tier == "unverified"
    assert rep.is_stale is True
    codes = {d.code for d in rep.diagnostics}
    assert {"W106", "I204", "E205"}.issubset(codes)
