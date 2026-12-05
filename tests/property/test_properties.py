"""Property-based tests for OKF v0.3 trust tiers and path containment."""

from __future__ import annotations

from pathlib import Path

from hypothesis import given
from hypothesis import strategies as st

import siglum


@given(
    gen_ts=st.integers(min_value=1_700_000_000, max_value=1_800_000_000),
    delta=st.integers(min_value=-100_000, max_value=100_000),
)
def test_trust_tier_monotonicity(gen_ts: int, delta: int) -> None:
    import datetime

    gen_iso = datetime.datetime.fromtimestamp(gen_ts, tz=datetime.timezone.utc).strftime(
        "%Y-%m-%dT%H:%M:%SZ"
    )
    ver_iso = datetime.datetime.fromtimestamp(gen_ts + delta, tz=datetime.timezone.utc).strftime(
        "%Y-%m-%dT%H:%M:%SZ"
    )
    rep = siglum.compute_trust_tier(
        {"by": "agent/1.0", "at": gen_iso},
        [{"by": "human:alice", "at": ver_iso}],
    )
    if delta >= 0:
        assert rep.tier == "human-reviewed"
        assert rep.current_count == 1
    else:
        assert rep.tier == "unverified"
        assert rep.stale_history_count == 1


@given(depth=st.integers(min_value=2, max_value=6))
def test_escape_paths_never_resolve_inside_bundle(depth: int) -> None:
    bundle = Path("/tmp/siglum_prop_bundle")
    target = "/".join([".."] * depth) + "/secret.txt"
    rp = siglum.resolve_path(target, bundle / "sub" / "doc.md", bundle)
    assert rp.kind == "external_escape"
    assert rp.exists is False
