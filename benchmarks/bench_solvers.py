"""Benchmark CLI comparing Greedy vs. OR-Tools MIP vs. OR-Tools GLS.

Evaluates 15-hub, 30-hub, and 50-hub synthetic India-corridor instances under
identical time budgets and writes honest JSON + Markdown reports.
"""

from __future__ import annotations

import json
import random
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))

from app.core.geo import build_distance_matrix  # noqa: E402
from app.solver.dispatcher import run_solver  # noqa: E402
from app.solver.types import (  # noqa: E402
    DemandSpec,
    HubSpec,
    SolverInput,
    SolverStrategy,
    VehicleTypeSpec,
)

ANCHORS = [
    ("DEL", "Delhi NCR", 28.6139, 77.2090),
    ("MUM", "Mumbai", 19.0760, 72.8777),
    ("BLR", "Bengaluru", 12.9716, 77.5946),
    ("HYD", "Hyderabad", 17.3850, 78.4867),
    ("MAA", "Chennai", 13.0827, 80.2707),
    ("CCU", "Kolkata", 22.5726, 88.3639),
    ("PNQ", "Pune", 18.5204, 73.8567),
    ("AMD", "Ahmedabad", 23.0225, 72.5714),
    ("VIZ", "Visakhapatnam", 17.6868, 83.2185),
    ("JAI", "Jaipur", 26.9124, 75.7873),
]


def build_instance(hub_count: int, horizon_days: int = 3, time_limit_s: int = 10) -> SolverInput:
    rng = random.Random(42 + hub_count)
    hubs: list[HubSpec] = []
    for idx in range(hub_count):
        code, name, lat, lon = ANCHORS[idx % len(ANCHORS)]
        ring = idx // len(ANCHORS)
        if ring == 0:
            hubs.append(HubSpec(code, name, lat, lon, capacity=650.0, is_depot=True))
        else:
            hubs.append(
                HubSpec(
                    f"{code}{ring:02d}",
                    f"{name} Sat {ring}",
                    round(lat + rng.uniform(-1.3, 1.3), 4),
                    round(lon + rng.uniform(-1.3, 1.3), 4),
                    capacity=420.0,
                )
            )
    vts = [
        VehicleTypeSpec("HCV_20T", 20.0, 12, 4800.0, 34.0, 1600.0, 1450.0),
        VehicleTypeSpec("MCV_12T", 12.0, 16, 3200.0, 25.0, 1100.0, 1550.0),
        VehicleTypeSpec("LCV_6T", 6.0, 20, 1900.0, 17.0, 650.0, 1700.0),
    ]
    depots = [h.code for h in hubs if h.is_depot]
    spokes = [h.code for h in hubs if not h.is_depot] or depots
    demands: list[DemandSpec] = []
    for day in range(1, horizon_days + 1):
        for _ in range(max(6, hub_count // 2)):
            orig = rng.choice(depots)
            dest = rng.choice([s for s in spokes if s != orig])
            demands.append(DemandSpec(day, orig, dest, round(rng.uniform(4.0, 17.5), 1)))
    return SolverInput(
        horizon_days=horizon_days,
        hubs=hubs,
        vehicle_types=vts,
        demands=demands,
        distance_matrix_km=build_distance_matrix(hubs),
        time_limit_seconds=time_limit_s,
    )


def main() -> None:
    results = []
    for hubs in (15, 30, 50):
        problem = build_instance(hubs, horizon_days=3, time_limit_s=10)
        greedy_cost = None
        for strategy in (
            SolverStrategy.GREEDY_BASELINE,
            SolverStrategy.ORTOOLS_MIP,
            SolverStrategy.ORTOOLS_VRP_GLS,
        ):
            res = run_solver(strategy, problem)
            if strategy == SolverStrategy.GREEDY_BASELINE and res.total_cost > 0:
                greedy_cost = res.total_cost
            delta = (
                round(((greedy_cost - res.total_cost) / greedy_cost) * 100.0, 2)
                if greedy_cost
                else None
            )
            results.append(
                {
                    "hubs": hubs,
                    "strategy": strategy.value,
                    "status": res.status.value,
                    "total_cost": round(res.total_cost, 2),
                    "total_km": round(res.total_km, 2),
                    "utilization_pct": round(res.utilization_pct, 2),
                    "vs_greedy_pct": delta,
                    "runtime_ms": res.runtime_ms,
                }
            )

    out_dir = Path(__file__).resolve().parent
    (out_dir / "latest_results.json").write_text(json.dumps(results, indent=2))
    print("| Hubs | Strategy | Status | Total Cost | Total km | Util % | vs Greedy | Runtime |")
    print("| ---: | :--- | :--- | ---: | ---: | ---: | ---: | ---: |")
    for r in results:
        delta_str = f"{r['vs_greedy_pct']:+.2f}%" if r["vs_greedy_pct"] is not None else "—"
        print(
            f"| {r['hubs']} | `{r['strategy']}` | {r['status']} | "
            f"{r['total_cost']:,.2f} | {r['total_km']:,.1f} | "
            f"{r['utilization_pct']:.1f}% | {delta_str} | {r['runtime_ms']} ms |"
        )


if __name__ == "__main__":
    main()
