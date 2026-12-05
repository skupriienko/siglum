"""Quickstart example: create and validate an OKF v0.3 bundle."""

from __future__ import annotations

import tempfile
from pathlib import Path

import siglum


def main() -> None:
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        (root / "metrics").mkdir()
        (root / "index.md").write_text(
            '---\nokf_version: "0.3"\ntitle: Acme Metrics\ndescription: Finance metrics.\nlicense: Apache-2.0\n---\n\n# Acme\n',
            encoding="utf-8",
        )
        (root / "metrics" / "margin.md").write_text(
            '---\ntype: Metric\ntitle: Gross Margin\ngenerated: { by: "human:alice", at: "2026-12-05T00:00:00Z" }\nverified:\n  - { by: "human:alice", at: "2026-12-05T00:00:00Z" }\nstale_after: "2027-06-01"\n---\n\n# Gross Margin\n',
            encoding="utf-8",
        )
        report = siglum.validate_bundle(root)
        print(
            f"OKF v{report.okf_version}: {report.concepts_count} concepts, {report.errors_count} errors"
        )


if __name__ == "__main__":
    main()
