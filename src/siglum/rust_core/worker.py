"""Persistent subprocess bridge to the Pure Safe Rust ``siglum-worker --worker`` binary."""

from __future__ import annotations

import atexit
import json
import shutil
import subprocess  # nosec B404
import threading
from pathlib import Path
from typing import Any

_BIN_NAME = "siglum-worker"
_LOCK = threading.Lock()
_PROC: subprocess.Popen[str] | None = None


def find_worker_binary() -> Path | None:
    """Locate the compiled Pure Safe Rust worker binary."""
    repo_root = Path(__file__).resolve().parents[3]
    candidate = repo_root / "rust" / "target" / "release" / _BIN_NAME
    if candidate.is_file():
        return candidate
    found = shutil.which(_BIN_NAME)
    return Path(found) if found else None


def _shutdown() -> None:
    global _PROC
    if _PROC is not None and _PROC.poll() is None:
        _PROC.terminate()
        try:
            _PROC.wait(timeout=2)
        except subprocess.TimeoutExpired:
            _PROC.kill()
    _PROC = None


atexit.register(_shutdown)


def call_worker(payload: dict[str, Any]) -> dict[str, Any] | None:
    """Send a JSON-line request to the persistent Rust worker and return the parsed response."""
    binary = find_worker_binary()
    if binary is None:
        return None

    line_in = json.dumps(payload, separators=(",", ":"), ensure_ascii=False)
    global _PROC
    with _LOCK:
        try:
            if _PROC is None or _PROC.poll() is not None:
                _PROC = subprocess.Popen(  # nosec B603
                    [str(binary), "--worker"],
                    stdin=subprocess.PIPE,
                    stdout=subprocess.PIPE,
                    stderr=subprocess.DEVNULL,
                    text=True,
                    encoding="utf-8",
                    shell=False,
                )
            if _PROC.stdin is None or _PROC.stdout is None:
                return None
            _PROC.stdin.write(line_in + "\n")
            _PROC.stdin.flush()
            reply = _PROC.stdout.readline().strip()
            if not reply:
                return None
            parsed = json.loads(reply)
            return parsed if isinstance(parsed, dict) and parsed.get("ok") is True else None
        except Exception:  # noqa: BLE001
            _shutdown()
            return None
