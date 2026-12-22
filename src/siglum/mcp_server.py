"""Zero-dependency Stdio JSON-RPC 2.0 MCP Server for siglum."""

from __future__ import annotations

import json
import sys
from dataclasses import asdict
from typing import IO, Any

from .core import (
    build_graph,
    compute_trust_tier,
    migrate_bundle,
    resolve_conflict,
    resolve_path,
    validate_bundle,
)

MCP_PROTOCOL_VERSION = "2024-11-05"
SERVER_NAME = "siglum-mcp"
SERVER_VERSION = "0.1.0"

SIGLUM_TOOLS: list[dict[str, Any]] = [
    {
        "name": "siglum_validate",
        "description": "Validate an OKF v0.3 bundle and return diagnostics and I204 concepts.",
        "inputSchema": {
            "type": "object",
            "properties": {"bundle_root": {"type": "string"}},
            "required": ["bundle_root"],
        },
    },
    {
        "name": "siglum_trust",
        "description": "Compute OKF v0.3 current-only trust tier from generated and verified metadata.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "generated": {"type": ["object", "null"]},
                "verified": {"type": ["array", "object", "null"]},
            },
        },
    },
    {
        "name": "siglum_resolve_path",
        "description": "Resolve an OKF v0.3 path, URI, or scope descriptor.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "target": {"type": "string"},
                "containing_file": {"type": "string"},
                "bundle_root": {"type": "string"},
            },
            "required": ["target", "containing_file", "bundle_root"],
        },
    },
    {
        "name": "siglum_graph",
        "description": "Build OKF bundle concept graph and PageRank scores.",
        "inputSchema": {
            "type": "object",
            "properties": {"bundle_root": {"type": "string"}},
            "required": ["bundle_root"],
        },
    },
    {
        "name": "siglum_resolve_conflict",
        "description": "Resolve conflict between two concepts per OKF v0.3 §9.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "a_status": {"type": ["string", "null"]},
                "a_tier": {"type": "string"},
                "a_stale": {"type": "boolean"},
                "a_gen_at": {"type": ["string", "null"]},
                "b_status": {"type": ["string", "null"]},
                "b_tier": {"type": "string"},
                "b_stale": {"type": "boolean"},
                "b_gen_at": {"type": ["string", "null"]},
            },
            "required": ["a_tier", "a_stale", "b_tier", "b_stale"],
        },
    },
    {
        "name": "siglum_migrate",
        "description": "Migrate an OKF v0.1/v0.2 bundle to OKF v0.3.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "bundle_root": {"type": "string"},
                "apply": {"type": "boolean"},
            },
            "required": ["bundle_root"],
        },
    },
]


def _call_tool(name: str, args: dict[str, Any]) -> dict[str, Any]:
    if name == "siglum_validate":
        return asdict(validate_bundle(str(args["bundle_root"])))
    if name == "siglum_trust":
        return asdict(compute_trust_tier(args.get("generated"), args.get("verified")))
    if name == "siglum_resolve_path":
        return asdict(
            resolve_path(
                str(args["target"]), str(args["containing_file"]), str(args["bundle_root"])
            )
        )
    if name == "siglum_graph":
        gr = build_graph(str(args["bundle_root"]))
        return {
            "nodes_count": len(gr.nodes),
            "edges_count": gr.edges_count,
            "nodes": {k: asdict(v) for k, v in gr.nodes.items()},
        }
    if name == "siglum_resolve_conflict":
        return asdict(
            resolve_conflict(
                args.get("a_status"),
                str(args.get("a_tier", "unverified")),
                bool(args.get("a_stale", False)),
                args.get("a_gen_at"),
                args.get("b_status"),
                str(args.get("b_tier", "unverified")),
                bool(args.get("b_stale", False)),
                args.get("b_gen_at"),
            )
        )
    if name == "siglum_migrate":
        return migrate_bundle(str(args["bundle_root"]), apply=bool(args.get("apply", False)))
    raise ValueError(f"Unknown tool: {name}")


def handle_jsonrpc_message(msg: dict[str, Any]) -> dict[str, Any] | None:
    """Process a single JSON-RPC 2.0 request and return a response (or None for notifications)."""
    method = msg.get("method")
    req_id = msg.get("id")
    if method == "notifications/initialized" or req_id is None:
        return None
    if method == "initialize":
        return {
            "jsonrpc": "2.0",
            "id": req_id,
            "result": {
                "protocolVersion": MCP_PROTOCOL_VERSION,
                "serverInfo": {"name": SERVER_NAME, "version": SERVER_VERSION},
                "capabilities": {"tools": {}},
            },
        }
    if method == "ping":
        return {"jsonrpc": "2.0", "id": req_id, "result": {}}
    if method == "tools/list":
        return {"jsonrpc": "2.0", "id": req_id, "result": {"tools": SIGLUM_TOOLS}}
    if method == "tools/call":
        params = msg.get("params") or {}
        tool_name = str(params.get("name", ""))
        tool_args = params.get("arguments") or {}
        try:
            res = _call_tool(tool_name, tool_args)
            return {
                "jsonrpc": "2.0",
                "id": req_id,
                "result": {"content": [{"type": "text", "text": json.dumps(res)}]},
            }
        except Exception as exc:  # noqa: BLE001
            return {"jsonrpc": "2.0", "id": req_id, "error": {"code": -32602, "message": str(exc)}}
    return {
        "jsonrpc": "2.0",
        "id": req_id,
        "error": {"code": -32601, "message": f"Method not found: {method}"},
    }


def run_stdio_server(stdin: IO[str] | None = None, stdout: IO[str] | None = None) -> int:
    """Run newline-delimited JSON-RPC 2.0 MCP server over stdio."""
    in_stream = stdin or sys.stdin
    out_stream = stdout or sys.stdout
    for raw in in_stream:
        line = raw.strip()
        if not line:
            continue
        try:
            msg = json.loads(line)
        except json.JSONDecodeError:
            continue
        if isinstance(msg, dict):
            resp = handle_jsonrpc_message(msg)
            if resp is not None:
                out_stream.write(json.dumps(resp) + "\n")
                out_stream.flush()
    return 0


def main() -> int:
    if any(arg in {"-h", "--help"} for arg in sys.argv[1:]):
        sys.stdout.write(
            f"usage: {SERVER_NAME} [-h]\n\n"
            f"{SERVER_NAME} ({SERVER_VERSION}) — stdio JSON-RPC 2.0 MCP server.\n"
        )
        return 0
    return run_stdio_server()


if __name__ == "__main__":
    sys.exit(main())
