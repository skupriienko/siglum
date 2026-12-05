"""Integration tests for siglum CLI and Stdio JSON-RPC 2.0 MCP server."""

from __future__ import annotations

import io
import json
from pathlib import Path

from siglum.cli import main as cli_main
from siglum.mcp_server import run_stdio_server


def test_cli_validate_and_index(tmp_path: Path, capsys: object) -> None:
    (tmp_path / "note.md").write_text(
        "---\ntype: Reference\ntitle: Note\n---\n# Note\n", encoding="utf-8"
    )
    assert cli_main(["index", str(tmp_path), "--json"]) == 0
    assert (tmp_path / "index.md").is_file()
    assert cli_main(["validate", str(tmp_path), "--json"]) == 0


def test_mcp_stdio_roundtrip(tmp_path: Path) -> None:
    (tmp_path / "index.md").write_text('---\nokf_version: "0.3"\n---\n# Root\n', encoding="utf-8")
    reqs = [
        {"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {}},
        {"jsonrpc": "2.0", "id": 2, "method": "tools/list", "params": {}},
        {
            "jsonrpc": "2.0",
            "id": 3,
            "method": "tools/call",
            "params": {"name": "siglum_validate", "arguments": {"bundle_root": str(tmp_path)}},
        },
    ]
    stdin = io.StringIO("\n".join(json.dumps(r) for r in reqs) + "\n")
    stdout = io.StringIO()
    assert run_stdio_server(stdin=stdin, stdout=stdout) == 0
    lines = [json.loads(ln) for ln in stdout.getvalue().strip().splitlines()]
    assert len(lines) == 3
    assert lines[0]["result"]["serverInfo"]["name"] == "siglum-mcp"
    assert len(lines[1]["result"]["tools"]) == 6
    payload = json.loads(lines[2]["result"]["content"][0]["text"])
    assert payload["errors_count"] == 0
