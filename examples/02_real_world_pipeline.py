"""Real-world pipeline: migrate v0.2 bundle, build graph, and resolve conflicts."""

from __future__ import annotations

import tempfile
from pathlib import Path

import siglum


def main() -> None:
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        (root / "index.md").write_text('---\nokf_version: "0.2"\n---\n# Root\n', encoding="utf-8")
        (root / "old.md").write_text(
            '---\ntype: Metric\nokf_version: "0.2"\ntags: finance, legacy\nstatus: deprecated\nsuperseded_by: /new.md\n---\n# Old\n',
            encoding="utf-8",
        )
        (root / "new.md").write_text(
            "---\ntype: Metric\ntitle: New Metric\n---\n# New\n", encoding="utf-8"
        )

        mig = siglum.migrate_bundle(root, apply=True)
        graph = siglum.build_graph(root)
        decision = siglum.resolve_conflict(
            "stable",
            "human-reviewed",
            False,
            "2026-12-01T00:00:00Z",
            "deprecated",
            "human-reviewed",
            False,
            "2026-12-05T00:00:00Z",
        )
        print(
            f"Migrated {mig['changed_count']} files; graph nodes={len(graph.nodes)}; conflict winner={decision.winner} ({decision.reason})"
        )


if __name__ == "__main__":
    main()
