"""Edge cases and Rust-vs-Python benchmark example."""

from __future__ import annotations

import tempfile
from pathlib import Path

import siglum


def main() -> None:
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        (root / "index.md").write_text('---\nokf_version: "0.3"\n---\n# Root\n', encoding="utf-8")
        (root / "note.md").write_text(
            '---\ntype: Note\ngenerated: { by: "agent/1.0", at: "2026-12-05T12:00:00Z" }\nverified:\n  - { by: "human:alice", at: "2026-12-01T00:00:00Z" }\n---\n# Note\n',
            encoding="utf-8",
        )
        rep = siglum.validate_bundle(root)
        esc = siglum.resolve_path("../../etc/passwd", root / "note.md", root)
        bench = siglum.benchmark_bundle(root, iterations=5)
        print(f"I204 concepts={rep.i204_concepts}; escape_kind={esc.kind}; bench={bench}")


if __name__ == "__main__":
    main()
