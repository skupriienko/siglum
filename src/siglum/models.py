"""Strictly typed data models for siglum OKF v0.3 operations."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any


@dataclass(frozen=True)
class Diagnostic:
    code: str
    severity: str
    file_path: str
    message: str


@dataclass(frozen=True)
class TrustReport:
    tier: str
    current_count: int
    stale_history_count: int
    single_mapping_normalized: bool = False


@dataclass(frozen=True)
class FreshnessReport:
    is_stale: bool
    malformed: bool


@dataclass(frozen=True)
class ResolvedPath:
    kind: str
    resolved: str | None
    exists: bool
    fallback_used: bool = False


@dataclass(frozen=True)
class ConflictDecision:
    winner: str
    reason: str


@dataclass(frozen=True)
class DocumentValidationReport:
    concept_type: str | None
    trust_tier: str
    is_stale: bool
    attested_ready: bool
    diagnostics: tuple[Diagnostic, ...] = ()


@dataclass(frozen=True)
class BundleValidationReport:
    okf_version: str
    total_files: int
    concepts_count: int
    errors_count: int
    warnings_count: int
    info_count: int
    diagnostics: tuple[Diagnostic, ...] = ()
    i204_concepts: tuple[str, ...] = ()


@dataclass(frozen=True)
class ConceptNode:
    rel_path: str
    title: str
    concept_type: str
    trust_tier: str
    pagerank: float
    out_links: tuple[str, ...] = ()
    in_links: tuple[str, ...] = ()
    superseded_by: str | None = None


@dataclass(frozen=True)
class GraphReport:
    nodes: dict[str, ConceptNode] = field(default_factory=dict)
    edges_count: int = 0


@dataclass(frozen=True)
class MigrationReport:
    changed: bool
    content: str
    actions: tuple[str, ...] = ()
    metadata: dict[str, Any] = field(default_factory=dict)
