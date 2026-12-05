"""Deterministic adversarial fuzz harness for siglum frontmatter and path resolution."""

from __future__ import annotations

from pathlib import Path

import siglum


def _splitmix64(seed: int) -> int:
    z = (seed + 0x9E3779B97F4A7C15) & 0xFFFFFFFFFFFFFFFF
    z = ((z ^ (z >> 30)) * 0xBF58476D1CE4E5B9) & 0xFFFFFFFFFFFFFFFF
    z = ((z ^ (z >> 27)) * 0x94D049BB133111EB) & 0xFFFFFFFFFFFFFFFF
    return z ^ (z >> 31)


def test_fuzz_350_adversarial_inputs(tmp_path: Path) -> None:
    state = 42
    for i in range(350):
        state = _splitmix64(state + i)
        sample = (
            f'---\ntype: Note\ntags: a, b\nstale_after: "{state % 9999}-99-99"\n---\nbody {state}'
        )
        rep = siglum.validate_document(sample, "fuzz.md", tmp_path / "fuzz.md", tmp_path)
        assert rep.trust_tier in ("unverified", "machine-confirmed", "human-reviewed")
        rp = siglum.resolve_path(f"%2e%2e/%2e%2e/x_{state}", tmp_path / "fuzz.md", tmp_path)
        assert rp.kind == "external_escape"
