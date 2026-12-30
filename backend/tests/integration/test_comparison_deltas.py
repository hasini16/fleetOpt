"""Integration test for comparison delta percentage calculations."""

from __future__ import annotations

from app.services.comparison_service import compute_improvement_pct


def test_compute_improvement_pct() -> None:
    assert compute_improvement_pct(1000.0, 850.0) == 15.0
    assert compute_improvement_pct(1000.0, 1000.0) == 0.0
    assert compute_improvement_pct(None, 850.0) is None
    assert compute_improvement_pct(0.0, 850.0) is None
