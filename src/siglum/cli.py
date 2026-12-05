"""Command-line interface for siglum."""

from __future__ import annotations

import argparse
import json
import sys
from dataclasses import asdict
from pathlib import Path
from typing import Any

from .core import (
    benchmark_bundle,
    build_graph,
    compute_trust_tier,
    generate_indexes,
    migrate_bundle,
    parse_frontmatter,
    resolve_conflict,
    resolve_path,
    validate_bundle,
)
from .mcp_server import run_stdio_server


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="siglum", description="Open Knowledge Format (OKF) v0.3 CLI"
    )
    sub = parser.add_subparsers(dest="command", required=True)

    p_val = sub.add_parser("validate", help="Validate an OKF v0.3 bundle")
    p_val.add_argument("bundle_root", nargs="?", default=".")
    p_val.add_argument("--strict", action="store_true")
    p_val.add_argument("--json", action="store_true")

    p_trust = sub.add_parser("trust", help="Inspect current-only trust tier of a Markdown file")
    p_trust.add_argument("file_path")
    p_trust.add_argument("--json", action="store_true")

    p_res = sub.add_parser("resolve", help="Resolve an OKF v0.3 path or URI")
    p_res.add_argument("target")
    p_res.add_argument("--from-file", required=True)
    p_res.add_argument("--bundle-root", default=".")
    p_res.add_argument("--json", action="store_true")

    p_graph = sub.add_parser("graph", help="Build concept graph and PageRank")
    p_graph.add_argument("bundle_root", nargs="?", default=".")
    p_graph.add_argument("--json", action="store_true")

    p_idx = sub.add_parser("index", help="Generate OKF v0.3 index.md files")
    p_idx.add_argument("bundle_root", nargs="?", default=".")
    p_idx.add_argument("--title", default="Knowledge Bundle")
    p_idx.add_argument("--description", default="OKF v0.3 knowledge bundle.")
    p_idx.add_argument("--json", action="store_true")

    p_mig = sub.add_parser("migrate", help="Migrate an OKF v0.1/v0.2 bundle to v0.3")
    p_mig.add_argument("bundle_root", nargs="?", default=".")
    p_mig.add_argument("--apply", action="store_true")
    p_mig.add_argument("--json", action="store_true")

    p_conf = sub.add_parser("conflict", help="Resolve conflict between two concepts")
    p_conf.add_argument("--a-status", default="stable")
    p_conf.add_argument("--a-tier", default="unverified")
    p_conf.add_argument("--a-stale", action="store_true")
    p_conf.add_argument("--a-gen-at", default=None)
    p_conf.add_argument("--b-status", default="stable")
    p_conf.add_argument("--b-tier", default="unverified")
    p_conf.add_argument("--b-stale", action="store_true")
    p_conf.add_argument("--b-gen-at", default=None)
    p_conf.add_argument("--json", action="store_true")

    p_bench = sub.add_parser("benchmark", help="Benchmark Rust vs Python validation")
    p_bench.add_argument("bundle_root", nargs="?", default=".")
    p_bench.add_argument("--iterations", type=int, default=5)
    p_bench.add_argument("--json", action="store_true")

    sub.add_parser("mcp", help="Run stdio JSON-RPC 2.0 MCP server")
    return parser


def _emit(payload: dict[str, Any], as_json: bool) -> None:
    if as_json:
        print(json.dumps(payload, indent=2))
    else:
        for k, v in payload.items():
            print(f"{k}: {v}")


def main(argv: list[str] | None = None) -> int:
    args = _build_parser().parse_args(argv)
    cmd = args.command

    if cmd == "mcp":
        return run_stdio_server()

    if cmd == "validate":
        rep = validate_bundle(args.bundle_root)
        _emit(asdict(rep), args.json)
        if rep.errors_count > 0:
            return 2
        if args.strict and rep.warnings_count > 0:
            return 1
        return 0

    if cmd == "trust":
        fm, _ = parse_frontmatter(
            Path(args.file_path).read_text(encoding="utf-8", errors="replace")
        )
        tr = compute_trust_tier(fm.get("generated"), fm.get("verified"))
        _emit(asdict(tr), args.json)
        return 0

    if cmd == "resolve":
        rp = resolve_path(args.target, args.from_file, args.bundle_root)
        _emit(asdict(rp), args.json)
        return 0 if rp.kind != "external_escape" else 2

    if cmd == "graph":
        gr = build_graph(args.bundle_root)
        _emit(
            {
                "nodes_count": len(gr.nodes),
                "edges_count": gr.edges_count,
                "nodes": {k: asdict(v) for k, v in gr.nodes.items()},
            },
            args.json,
        )
        return 0

    if cmd == "index":
        written = generate_indexes(args.bundle_root, title=args.title, description=args.description)
        _emit({"written_count": len(written), "files": [str(p) for p in written]}, args.json)
        return 0

    if cmd == "migrate":
        res = migrate_bundle(args.bundle_root, apply=args.apply)
        _emit(res, args.json)
        return 0

    if cmd == "conflict":
        dec = resolve_conflict(
            args.a_status,
            args.a_tier,
            args.a_stale,
            args.a_gen_at,
            args.b_status,
            args.b_tier,
            args.b_stale,
            args.b_gen_at,
        )
        _emit(asdict(dec), args.json)
        return 0

    if cmd == "benchmark":
        res = benchmark_bundle(args.bundle_root, iterations=args.iterations)
        _emit(res, args.json)
        return 0

    return 2


if __name__ == "__main__":
    sys.exit(main())
