"""Boundary-killing tests for mutation testing readiness."""

from __future__ import annotations

import siglum


def test_exact_boundary_trust_and_x_keys() -> None:
    # Exact equality ev_at == gen_at must be current
    eq_rep = siglum.compute_trust_tier(
        {"by": "agent/1.0", "at": "2026-12-05T10:00:00Z"},
        [{"by": "human:alice", "at": "2026-12-05T10:00:00Z"}],
    )
    assert eq_rep.tier == "human-reviewed"

    # 1 second earlier must be stale history (I204)
    lt_rep = siglum.compute_trust_tier(
        {"by": "agent/1.0", "at": "2026-12-05T10:00:00Z"},
        [{"by": "human:alice", "at": "2026-12-05T09:59:59Z"}],
    )
    assert lt_rep.tier == "unverified"
    assert lt_rep.stale_history_count == 1
