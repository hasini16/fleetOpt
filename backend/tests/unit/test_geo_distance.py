"""Unit tests for Haversine distance symmetry and cache behavior."""

from __future__ import annotations

from app.core.geo import build_distance_matrix, haversine_km
from app.solver.types import HubSpec


class _InMemoryCache:
    def __init__(self) -> None:
        self.store: dict[str, str] = {}

    def get(self, key: str) -> str | None:
        return self.store.get(key)

    def setex(self, key: str, seconds: int, value: str) -> None:
        self.store[key] = value


def test_haversine_symmetry_and_zero_diagonal() -> None:
    assert haversine_km(17.385, 78.4867, 17.385, 78.4867) == 0.0
    d_ab = haversine_km(17.385, 78.4867, 12.9716, 77.5946)
    d_ba = haversine_km(12.9716, 77.5946, 17.385, 78.4867)
    assert d_ab == d_ba
    assert 490.0 <= d_ab <= 515.0


def test_distance_matrix_uses_cache() -> None:
    hubs = [
        HubSpec("HYD", "Hyderabad", 17.385, 78.4867, 200.0, True),
        HubSpec("BLR", "Bengaluru", 12.9716, 77.5946, 200.0),
    ]
    cache = _InMemoryCache()
    hits = 0
    misses = 0

    def on_hit() -> None:
        nonlocal hits
        hits += 1

    def on_miss() -> None:
        nonlocal misses
        misses += 1

    m1 = build_distance_matrix(hubs, cache=cache, on_cache_hit=on_hit, on_cache_miss=on_miss)
    m2 = build_distance_matrix(hubs, cache=cache, on_cache_hit=on_hit, on_cache_miss=on_miss)

    assert m1 == m2
    assert misses == 1
    assert hits == 1
