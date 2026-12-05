"""Zero-leakage, private-path, and FFI-safety verification tests."""

from __future__ import annotations

import re
from pathlib import Path

_REPO_ROOT = Path(__file__).resolve().parents[2]

_FORBIDDEN_INTERNAL_TOKENS: tuple[str, ...] = (
    "tok" + "qor",
    "syn" + "tex",
    "q" + "loom",
    "qui" + "pu",
    "mem" + "palace",
    "vue" + ".gov",
    "gate" + "0",
    "ccm_" + "layer",
    "pravo" + "pys",
)

_FORBIDDEN_FFI_TOKENS: tuple[str, ...] = (
    "extern" + ' "C"',
    "cdy" + "lib",
    "c" + "types",
    "py" + "o3",
    "un" + "safe ",
    "un" + "safe{",
)

_PRIVATE_PATH_OR_SECRET_RE = re.compile(
    r"(?:/home/[a-z0-9._-]+/|/users/[a-z0-9._-]+/|[a-z]:\\users\\[a-z0-9._-]+\\"
    r"|gh[pousr]_[A-Za-z0-9_]{20,}|sk-[A-Za-z0-9_-]{20,}|AKIA[0-9A-Z]{16})",
    re.IGNORECASE,
)


def _iter_repo_files() -> list[Path]:
    files: list[Path] = []
    for dir_name in ("src", "rust/src", "docs", "tests", "examples", "skills", ".github"):
        sub = _REPO_ROOT / dir_name
        if sub.is_dir():
            for path in sorted(sub.rglob("*")):
                if path.is_file() and "__pycache__" not in path.parts and path.suffix != ".pyc":
                    files.append(path)
    for top_name in (
        "README.md",
        "SKILL.md",
        "pyproject.toml",
        "CHANGELOG.md",
        "LICENSE",
        "NOTICE",
    ):
        top_path = _REPO_ROOT / top_name
        if top_path.is_file():
            files.append(top_path)
    return files


def test_zero_internal_leakage_and_ffi_safety() -> None:
    for path in _iter_repo_files():
        text = path.read_text(encoding="utf-8", errors="replace")
        low = text.lower()
        for tok in _FORBIDDEN_INTERNAL_TOKENS:
            assert tok not in low, f"Forbidden internal token '{tok}' in {path}"
        assert not _PRIVATE_PATH_OR_SECRET_RE.search(text), f"Private path or secret in {path}"
        if path.suffix in (".rs", ".py") and "tests" not in path.parts:
            for ffi in _FORBIDDEN_FFI_TOKENS:
                assert ffi not in text, f"Forbidden FFI token '{ffi}' in {path}"
        if path.suffix == ".rs":
            assert "#![forbid(unsafe_code)]" in text, f"Missing forbid(unsafe_code) in {path}"
