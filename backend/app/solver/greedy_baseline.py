"""Deterministic greedy baseline heuristic solver.

Establishes an honest baseline cost for comparing OR-Tools MIP and GLS runs.
Assigns each day's demands in descending volume*distance order to the lowest
marginal-cost feasible owned vehicle, falling back to ad-hoc hiring when
allowed and required.
"""

from __future__ import annotations

import time
from collections import defaultdict

from app.solver.types import (
    ConvergencePoint,
    DemandSpec,
    DiagnosticIssue,
    ProgressCallback,
    ProgressEvent,
    RouteLegResult,
    SolverInput,
    SolverResult,
    SolverStatus,
    SolverStrategy,
)


def _compute_metrics(
    legs: list[RouteLegResult],
    problem: SolverInput,
) -> tuple[float, float, float, float, float, float]:
    """Compute fixed, variable, ad-hoc, total cost, total km, and utilization."""
    vt_map = problem.vehicle_map()
    used_owned: set[tuple[int, str, int]] = set()
    fixed_cost = 0.0
    variable_cost = 0.0
    adhoc_cost = 0.0
    total_km = 0.0
    total_owned_load = 0.0

    for leg in legs:
        total_km += leg.distance_km
        if leg.is_adhoc:
            adhoc_cost += leg.leg_cost
        else:
            variable_cost += leg.leg_cost
            key = (leg.day_index, leg.vehicle_type_code, leg.vehicle_instance_idx)
            if key not in used_owned:
                used_owned.add(key)
                fixed_cost += vt_map[leg.vehicle_type_code].fixed_daily_cost
            total_owned_load += leg.load_volume

    total_cost = fixed_cost + variable_cost + adhoc_cost
    used_capacity = sum(vt_map[vcode].capacity for _, vcode, _ in used_owned)
    utilization_pct = (total_owned_load / used_capacity * 100.0) if used_capacity > 0 else 0.0
    return total_cost, fixed_cost, variable_cost, adhoc_cost, total_km, utilization_pct


def solve_greedy(
    problem: SolverInput,
    progress_cb: ProgressCallback | None = None,
) -> SolverResult:
    """Run deterministic greedy assignment across the planning horizon."""
    start = time.perf_counter()
    demands_by_day: dict[int, list[DemandSpec]] = defaultdict(list)
    for d in problem.demands:
        if d.origin_code != d.dest_code and d.volume > 0:
            demands_by_day[d.day_index].append(d)

    # Sort vehicle types by cost efficiency (per km + fixed spread over capacity)
    vehicle_types = sorted(
        problem.vehicle_types,
        key=lambda vt: (vt.cost_per_km + vt.fixed_daily_cost / max(vt.capacity, 1.0)),
    )
    adhoc_rate = min(vt.adhoc_cost_per_unit for vt in problem.vehicle_types)

    legs: list[RouteLegResult] = []
    diagnostics: list[DiagnosticIssue] = []

    for day in range(1, problem.horizon_days + 1):
        day_demands = sorted(
            demands_by_day.get(day, []),
            key=lambda d: d.volume * problem.distance_km(d.origin_code, d.dest_code),
            reverse=True,
        )
        # Track remaining capacity and distance per owned vehicle instance
        rem_cap: dict[tuple[str, int], float] = {}
        rem_dist: dict[tuple[str, int], float] = {}
        seq_counter: dict[tuple[str, int], int] = defaultdict(int)
        used_flag: set[tuple[str, int]] = set()
        for vt in vehicle_types:
            for idx in range(vt.owned_count):
                rem_cap[(vt.code, idx)] = vt.capacity
                rem_dist[(vt.code, idx)] = vt.max_distance_km

        for d in day_demands:
            dist = problem.distance_km(d.origin_code, d.dest_code)
            remaining = d.volume

            while remaining > 1e-6:
                best_choice: tuple[float, str, int, float] | None = None
                for vt in vehicle_types:
                    if dist > vt.max_distance_km:
                        continue
                    for idx in range(vt.owned_count):
                        key = (vt.code, idx)
                        avail_cap = rem_cap[key]
                        if avail_cap <= 1e-6 or rem_dist[key] + 1e-6 < dist:
                            continue
                        take = min(remaining, avail_cap)
                        marginal = dist * vt.cost_per_km
                        if key not in used_flag:
                            marginal += vt.fixed_daily_cost
                        score = marginal / take
                        if best_choice is None or score < best_choice[0]:
                            best_choice = (score, vt.code, idx, take)

                if best_choice is None:
                    if problem.allow_adhoc:
                        leg_cost = remaining * adhoc_rate
                        legs.append(
                            RouteLegResult(
                                day_index=day,
                                vehicle_type_code="ADHOC",
                                vehicle_instance_idx=len(legs),
                                is_adhoc=True,
                                origin_code=d.origin_code,
                                dest_code=d.dest_code,
                                distance_km=dist,
                                load_volume=remaining,
                                leg_cost=leg_cost,
                                sequence_order=0,
                            )
                        )
                        remaining = 0.0
                    else:
                        diagnostics.append(
                            DiagnosticIssue(
                                code="GREEDY_UNASSIGNED_DEMAND",
                                severity="error",
                                message=(
                                    f"Greedy baseline could not place {remaining:.2f} units "
                                    f"on day {day} lane {d.origin_code}->{d.dest_code}."
                                ),
                                remediation=(
                                    "Increase fleet capacity/range, enable ad-hoc hiring, "
                                    "or run ortools_mip."
                                ),
                            )
                        )
                        break
                else:
                    _, vcode, vidx, take = best_choice
                    vt = problem.vehicle_map()[vcode]
                    key = (vcode, vidx)
                    used_flag.add(key)
                    rem_cap[key] -= take
                    rem_dist[key] -= dist
                    seq = seq_counter[key]
                    seq_counter[key] += 1
                    legs.append(
                        RouteLegResult(
                            day_index=day,
                            vehicle_type_code=vcode,
                            vehicle_instance_idx=vidx,
                            is_adhoc=False,
                            origin_code=d.origin_code,
                            dest_code=d.dest_code,
                            distance_km=dist,
                            load_volume=take,
                            leg_cost=dist * vt.cost_per_km,
                            sequence_order=seq,
                        )
                    )
                    remaining -= take

    elapsed_ms = int((time.perf_counter() - start) * 1000)
    if diagnostics:
        return SolverResult(
            status=SolverStatus.INFEASIBLE,
            strategy=SolverStrategy.GREEDY_BASELINE,
            runtime_ms=elapsed_ms,
            diagnostics=diagnostics,
        )

    total_cost, fixed_cost, variable_cost, adhoc_cost, total_km, util = _compute_metrics(
        legs, problem
    )
    if progress_cb is not None:
        progress_cb(
            ProgressEvent(
                stage="SOLVING",
                elapsed_ms=elapsed_ms,
                best_cost=total_cost,
                optimality_gap=None,
                message="Greedy baseline solution constructed.",
            )
        )

    return SolverResult(
        status=SolverStatus.SUCCEEDED,
        strategy=SolverStrategy.GREEDY_BASELINE,
        legs=legs,
        total_cost=total_cost,
        fixed_cost=fixed_cost,
        variable_cost=variable_cost,
        adhoc_cost=adhoc_cost,
        total_km=total_km,
        utilization_pct=util,
        optimality_gap=None,
        runtime_ms=elapsed_ms,
        convergence_log=[ConvergencePoint(elapsed_ms=elapsed_ms, objective_cost=total_cost)],
    )
