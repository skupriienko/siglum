"""siglum — Zero-dependency Open Knowledge Format (OKF) v0.3 engine with Pure Safe Rust core."""

from __future__ import annotations

from .core import (
    OKF_SPEC_URL,
    OKF_VERSION,
    benchmark_bundle,
    build_graph,
    check_freshness,
    compute_trust_tier,
    follow_supersession,
    generate_indexes,
    migrate_bundle,
    migrate_document,
    parse_frontmatter,
    resolve_conflict,
    resolve_path,
    validate_bundle,
    validate_document,
)
from .models import (
    BundleValidationReport,
    ConceptNode,
    ConflictDecision,
    Diagnostic,
    DocumentValidationReport,
    FreshnessReport,
    GraphReport,
    MigrationReport,
    ResolvedPath,
    TrustReport,
)
from .rust_core import using_rust_backend

__version__ = "0.1.2"

__all__ = [
    "OKF_SPEC_URL",
    "OKF_VERSION",
    "BundleValidationReport",
    "ConceptNode",
    "ConflictDecision",
    "Diagnostic",
    "DocumentValidationReport",
    "FreshnessReport",
    "GraphReport",
    "MigrationReport",
    "ResolvedPath",
    "TrustReport",
    "__version__",
    "benchmark_bundle",
    "build_graph",
    "check_freshness",
    "compute_trust_tier",
    "follow_supersession",
    "generate_indexes",
    "migrate_bundle",
    "migrate_document",
    "parse_frontmatter",
    "resolve_conflict",
    "resolve_path",
    "using_rust_backend",
    "validate_bundle",
    "validate_document",
]
