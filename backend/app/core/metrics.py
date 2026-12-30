"""Prometheus metrics definitions for FleetOpt Engine."""

from __future__ import annotations

from prometheus_client import Counter, Gauge, Histogram

RUNS_SUBMITTED = Counter(
    "fleetopt_runs_submitted_total",
    "Total optimization runs submitted.",
    ["solver_strategy"],
)

RUNS_COMPLETED = Counter(
    "fleetopt_runs_completed_total",
    "Total optimization runs completed by terminal status.",
    ["solver_strategy", "status"],
)

SOLVER_DURATION_SECONDS = Histogram(
    "fleetopt_solver_duration_seconds",
    "Wall-clock duration of optimization solver runs in seconds.",
    ["solver_strategy"],
    buckets=(0.1, 0.5, 1.0, 2.5, 5.0, 10.0, 30.0, 60.0, 120.0),
)

ACTIVE_WORKERS = Gauge(
    "fleetopt_active_solver_jobs",
    "Number of currently executing solver jobs in worker processes.",
)

DISTANCE_CACHE_HITS = Counter(
    "fleetopt_distance_cache_hits_total",
    "Total Redis cache hits for distance matrices.",
)

DISTANCE_CACHE_MISSES = Counter(
    "fleetopt_distance_cache_misses_total",
    "Total Redis cache misses for distance matrices.",
)

CONSTRAINT_VIOLATIONS_CAUGHT = Counter(
    "fleetopt_constraint_violations_caught_total",
    "Number of post-solve constraint violations caught by verifier.py.",
    ["solver_strategy"],
)
