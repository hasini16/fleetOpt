"""Geospatial Haversine distance matrix calculation with Redis caching."""

from __future__ import annotations

import hashlib
import json
import math
from typing import Protocol

from app.solver.types import HubSpec

_EARTH_RADIUS_KM = 6371.0088


class CacheBackend(Protocol):
    """Minimal cache protocol for distance-matrix reuse."""

    def get(self, key: str) -> str | None: ...
    def setex(self, key: str, seconds: int, value: str) -> None: ...


def haversine_km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    """Compute symmetric great-circle distance in kilometers between two coordinates."""
    if lat1 == lat2 and lon1 == lon2:
        return 0.0
    phi1 = math.radians(lat1)
    phi2 = math.radians(lat2)
    d_phi = math.radians(lat2 - lat1)
    d_lambda = math.radians(lon2 - lon1)
    a = (
        math.sin(d_phi / 2.0) ** 2
        + math.cos(phi1) * math.cos(phi2) * math.sin(d_lambda / 2.0) ** 2
    )
    c = 2.0 * math.atan2(math.sqrt(a), math.sqrt(max(0.0, 1.0 - a)))
    return round(_EARTH_RADIUS_KM * c, 4)


def compute_hubs_hash(hubs: list[HubSpec]) -> str:
    """Compute deterministic SHA-256 hash over hub codes and coordinates."""
    canonical = sorted(
        [(h.code, round(h.lat, 6), round(h.lon, 6)) for h in hubs],
        key=lambda item: item[0],
    )
    raw = json.dumps(canonical, separators=(",", ":")).encode("utf-8")
    return hashlib.sha256(raw).hexdigest()


def build_distance_matrix(
    hubs: list[HubSpec],
    cache: CacheBackend | None = None,
    ttl_seconds: int = 3600,
    on_cache_hit: callable | None = None,
    on_cache_miss: callable | None = None,
) -> dict[tuple[str, str], float]:
    """Compute or retrieve a symmetric hub-to-hub distance matrix in km."""
    cache_key = f"fleetopt:dist:{compute_hubs_hash(hubs)}"
    if cache is not None:
        cached = cache.get(cache_key)
        if cached:
            if on_cache_hit is not None:
                on_cache_hit()
            raw_map: dict[str, float] = json.loads(cached)
            return {
                (k.split("|", 1)[0], k.split("|", 1)[1]): float(v)
                for k, v in raw_map.items()
            }
        if on_cache_miss is not None:
            on_cache_miss()

    matrix: dict[tuple[str, str], float] = {}
    for i, origin in enumerate(hubs):
        matrix[(origin.code, origin.code)] = 0.0
        for dest in hubs[i + 1 :]:
            d = haversine_km(origin.lat, origin.lon, dest.lat, dest.lon)
            matrix[(origin.code, dest.code)] = d
            matrix[(dest.code, origin.code)] = d

    if cache is not None:
        serializable = {f"{orig}|{dest}": dist for (orig, dest), dist in matrix.items()}
        cache.setex(cache_key, ttl_seconds, json.dumps(serializable))

    return matrix
