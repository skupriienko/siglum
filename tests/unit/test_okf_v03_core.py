"""Core unit tests for siglum OKF v0.3 engine."""

from __future__ import annotations

from pathlib import Path

import siglum


def test_trust_tier_and_i204() -> None:
    rep = siglum.compute_trust_tier(
        {"by": "agent/1.0", "at": "2026-12-05T10:00:00Z"},
        [{"by": "human:alice", "at": "2026-12-01T00:00:00Z"}],
    )
    assert rep.tier == "unverified"
    assert rep.stale_history_count == 1
    assert rep.current_count == 0

    rep_ok = siglum.compute_trust_tier(
        {"by": "agent/1.0", "at": "2026-12-05T10:00:00Z"},
        {"by": "human:alice", "at": "2026-12-05T10:00:00Z"},
    )
    assert rep_ok.tier == "human-reviewed"
    assert rep_ok.single_mapping_normalized is True


def test_path_resolution_and_bundle_validation(tmp_path: Path) -> None:
    (tmp_path / "metrics").mkdir()
    (tmp_path / "index.md").write_text(
        '---\nokf_version: "0.3"\ntitle: Acme\ndescription: Metrics bundle.\nlicense: Apache-2.0\n---\n\n# Acme\n',
        encoding="utf-8",
    )
    (tmp_path / "metrics" / "rev.md").write_text(
        '---\ntype: Metric\ntitle: Revenue\ndescription: Gross revenue.\ntags: [finance]\nx-acme-owner: fin\ngenerated: { by: "human:alice", at: "2026-12-05T00:00:00Z" }\nverified:\n  - { by: "human:alice", at: "2026-12-05T00:00:00Z" }\nstale_after: "2027-06-01"\n---\n\n# Revenue\n',
        encoding="utf-8",
    )
    rep = siglum.validate_bundle(tmp_path, reference_epoch=1_796_428_800)
    assert rep.errors_count == 0
    assert rep.concepts_count == 1

    rp = siglum.resolve_path("/metrics/rev.md", tmp_path / "index.md", tmp_path)
    assert rp.kind == "bundle_path"
    assert rp.exists is True

    esc = siglum.resolve_path("../../etc/passwd", tmp_path / "metrics" / "rev.md", tmp_path)
    assert esc.kind == "external_escape"
    assert esc.exists is False


def test_graph_supersession_and_migration(tmp_path: Path) -> None:
    (tmp_path / "index.md").write_text('---\nokf_version: "0.3"\n---\n# Root\n', encoding="utf-8")
    (tmp_path / "old.md").write_text(
        "---\ntype: Metric\nstatus: deprecated\nsuperseded_by: /new.md\n---\n# Old\n",
        encoding="utf-8",
    )
    (tmp_path / "new.md").write_text("---\ntype: Metric\n---\n# New\n", encoding="utf-8")
    gr = siglum.build_graph(tmp_path)
    assert "old.md" in gr.nodes
    assert gr.nodes["old.md"].superseded_by == "new.md"

    chain, cycle = siglum.follow_supersession("old.md", {"old.md": "new.md"})
    assert chain == ("old.md", "new.md")
    assert cycle is False

    mig = siglum.migrate_document(
        '---\ntype: Note\nokf_version: "0.2"\ntags: a, b\n---\n# Hi\n', "note.md"
    )
    assert mig.changed is True
    assert "tags: [a, b]" in mig.content
    assert "okf_version" not in mig.content
