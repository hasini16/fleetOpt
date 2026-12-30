"""Google OR-Tools Mixed-Integer Programming (MIP) line-haul solver.

Formulates the daily multi-vehicle-type assignment problem with:
- Binary activation variables y[v, k] per owned vehicle instance (fixed daily cost)
- Binary dispatch variables z[l, v, k] per lane-vehicle pair (per-km variable cost)
- Continuous flow variables x[l, v, k] respecting vehicle capacity & max range
- Optional ad-hoc slack flow variables s[l] priced at lowest ad-hoc unit cost

Decomposes cleanly by day (exact when vehicle fleets reset daily) so even a
50-hub, 15-day, 4-vehicle-type horizon solves reliably within time budget.
"""

from __future__ import annotations

import time
from collections import defaultdict

from ortools.linear_solver import pywraplp

from app.solver.greedy_baseline import _compute_metrics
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


def _create_mip_solver() -> pywraplp.Solver:
    """Create the best available OR-Tools MIP backend (HiGHS > SCIP > CBC)."""
    for backend in ("HIGHS", "SCIP", "CBC_MIXED_INTEGER_PROGRAMMING", "CBC"):
        solver = pywraplp.Solver.CreateSolver(backend)
        if solver is not None:
            return solver
    raise RuntimeError("No OR-Tools MIP backend available (tried HiGHS, SCIP, CBC).")


def solve_mip(
    problem: SolverInput,
    progress_cb: ProgressCallback | None = None,
) -> SolverResult:
    """Solve the multi-day line-haul fleet assignment via OR-Tools MIP."""
    start = time.perf_counter()
    demands_by_day: dict[int, list[DemandSpec]] = defaultdict(list)
    for d in problem.demands:
        if d.origin_code != d.dest_code and d.volume > 0:
            demands_by_day[d.day_index].append(d)

    active_days = [day for day in range(1, problem.horizon_days + 1) if demands_by_day.get(day)]
    per_day_budget_ms = max(
        1000,
        int((problem.time_limit_seconds * 1000) / max(len(active_days), 1)),
    )
    adhoc_rate = min(vt.adhoc_cost_per_unit for vt in problem.vehicle_types)

    all_legs: list[RouteLegResult] = []
    convergence_log: list[ConvergencePoint] = []
    cumulative_obj = 0.0
    cumulative_bound = 0.0

    for day in range(1, problem.horizon_days + 1):
        day_demands = demands_by_day.get(day, [])
        if not day_demands:
            continue

        # Aggregate duplicate OD lanes within the same day
        lane_volumes: dict[tuple[str, str], float] = defaultdict(float)
        for d in day_demands:
            lane_volumes[(d.origin_code, d.dest_code)] += d.volume
        lanes = list(lane_volumes.items())

        solver = _create_mip_solver()
        solver.SetTimeLimit(per_day_budget_ms)
        params = pywraplp.MPSolverParameters()
        params.SetDoubleParam(
            pywraplp.MPSolverParameters.RELATIVE_MIP_GAP,
            max(0.0, problem.optimality_gap_target),
        )

        # Decision variables
        y_var: dict[tuple[str, int], pywraplp.Variable] = {}
        z_var: dict[tuple[int, str, int], pywraplp.Variable] = {}
        x_var: dict[tuple[int, str, int], pywraplp.Variable] = {}
        s_var: dict[int, pywraplp.Variable] = {}

        objective = solver.Objective()
        objective.SetMinimization()

        for vt in problem.vehicle_types:
            for k in range(vt.owned_count):
                y = solver.BoolVar(f"y_{vt.code}_{k}")
                y_var[(vt.code, k)] = y
                objective.SetCoefficient(y, vt.fixed_daily_cost)

                # Daily distance limit per vehicle instance
                dist_ct = solver.Constraint(-solver.infinity(), vt.max_distance_km)
                # Daily capacity limit per vehicle instance
                cap_ct = solver.Constraint(-solver.infinity(), vt.capacity)

                for l_idx, ((orig, dest), vol) in enumerate(lanes):
                    dist = problem.distance_km(orig, dest)
                    if dist > vt.max_distance_km:
                        continue
                    z = solver.BoolVar(f"z_{l_idx}_{vt.code}_{k}")
                    x = solver.NumVar(0.0, min(vol, vt.capacity), f"x_{l_idx}_{vt.code}_{k}")
                    z_var[(l_idx, vt.code, k)] = z
                    x_var[(l_idx, vt.code, k)] = x

                    objective.SetCoefficient(z, dist * vt.cost_per_km)

                    # Linking: x <= min(vol, cap) * z  and  z <= y
                    link_xz = solver.Constraint(-solver.infinity(), 0.0)
                    link_xz.SetCoefficient(x, 1.0)
                    link_xz.SetCoefficient(z, -min(vol, vt.capacity))

                    link_zy = solver.Constraint(-solver.infinity(), 0.0)
                    link_zy.SetCoefficient(z, 1.0)
                    link_zy.SetCoefficient(y, -1.0)

                    dist_ct.SetCoefficient(z, dist)
                    cap_ct.SetCoefficient(x, 1.0)

        # Symmetry breaking: activate instance k only if instance k-1 is active
        for vt in problem.vehicle_types:
            for k in range(1, vt.owned_count):
                sym = solver.Constraint(-solver.infinity(), 0.0)
                sym.SetCoefficient(y_var[(vt.code, k)], 1.0)
                sym.SetCoefficient(y_var[(vt.code, k - 1)], -1.0)

        # Demand satisfaction constraints
        for l_idx, ((orig, dest), vol) in enumerate(lanes):
            dem_ct = solver.Constraint(vol, vol)
            for vt in problem.vehicle_types:
                for k in range(vt.owned_count):
                    x = x_var.get((l_idx, vt.code, k))
                    if x is not None:
                        dem_ct.SetCoefficient(x, 1.0)
            if problem.allow_adhoc:
                s = solver.NumVar(0.0, vol, f"adhoc_{l_idx}")
                s_var[l_idx] = s
                dem_ct.SetCoefficient(s, 1.0)
                objective.SetCoefficient(s, adhoc_rate)

        status = solver.Solve(params)
        if status not in (pywraplp.Solver.OPTIMAL, pywraplp.Solver.FEASIBLE):
            elapsed_ms = int((time.perf_counter() - start) * 1000)
            return SolverResult(
                status=SolverStatus.INFEASIBLE,
                strategy=SolverStrategy.ORTOOLS_MIP,
                runtime_ms=elapsed_ms,
                diagnostics=[
                    DiagnosticIssue(
                        code="MIP_DAY_INFEASIBLE",
                        severity="error",
                        message=(
                            f"OR-Tools MIP found no feasible schedule for day {day} "
                            f"within {per_day_budget_ms} ms."
                        ),
                        remediation=(
                            "Increase time_limit_seconds, add fleet capacity/range, "
                            "or enable ad-hoc hiring."
                        ),
                        context={"day_index": day},
                    )
                ],
            )

        day_obj = objective.Value()
        cumulative_obj += day_obj
        best_bound = getattr(objective, "BestBound", None)
        if callable(best_bound):
            try:
                cumulative_bound += float(best_bound())
            except Exception:
                cumulative_bound += day_obj
        else:
            cumulative_bound += day_obj

        seq_counter: dict[tuple[str, int], int] = defaultdict(int)
        for (l_idx, vcode, k), x in x_var.items():
            vol = x.solution_value()
            if vol <= 1e-5:
                continue
            (orig, dest), _ = lanes[l_idx]
            dist = problem.distance_km(orig, dest)
            vt = problem.vehicle_map()[vcode]
            seq = seq_counter[(vcode, k)]
            seq_counter[(vcode, k)] += 1
            all_legs.append(
                RouteLegResult(
                    day_index=day,
                    vehicle_type_code=vcode,
                    vehicle_instance_idx=k,
                    is_adhoc=False,
                    origin_code=orig,
                    dest_code=dest,
                    distance_km=dist,
                    load_volume=vol,
                    leg_cost=dist * vt.cost_per_km,
                    sequence_order=seq,
                )
            )

        for l_idx, s in s_var.items():
            vol = s.solution_value()
            if vol <= 1e-5:
                continue
            (orig, dest), _ = lanes[l_idx]
            dist = problem.distance_km(orig, dest)
            all_legs.append(
                RouteLegResult(
                    day_index=day,
                    vehicle_type_code="ADHOC",
                    vehicle_instance_idx=len(all_legs),
                    is_adhoc=True,
                    origin_code=orig,
                    dest_code=dest,
                    distance_km=dist,
                    load_volume=vol,
                    leg_cost=vol * adhoc_rate,
                    sequence_order=0,
                )
            )

        elapsed_ms = int((time.perf_counter() - start) * 1000)
        gap = (
            max(0.0, (cumulative_obj - cumulative_bound) / cumulative_obj)
            if cumulative_obj > 1e-6
            else 0.0
        )
        convergence_log.append(
            ConvergencePoint(
                elapsed_ms=elapsed_ms,
                objective_cost=cumulative_obj,
                optimality_gap=gap,
            )
        )
        if progress_cb is not None:
            progress_cb(
                ProgressEvent(
                    stage="SOLVING",
                    elapsed_ms=elapsed_ms,
                    best_cost=cumulative_obj,
                    optimality_gap=gap,
                    message=f"Solved day {day}/{problem.horizon_days} via OR-Tools MIP.",
                )
            )

    elapsed_ms = int((time.perf_counter() - start) * 1000)
    total_cost, fixed_cost, variable_cost, adhoc_cost, total_km, util = _compute_metrics(
        all_legs, problem
    )
    final_gap = (
        max(0.0, (total_cost - cumulative_bound) / total_cost)
        if total_cost > 1e-6 and cumulative_bound > 0
        else 0.0
    )

    return SolverResult(
        status=SolverStatus.SUCCEEDED,
        strategy=SolverStrategy.ORTOOLS_MIP,
        legs=all_legs,
        total_cost=total_cost,
        fixed_cost=fixed_cost,
        variable_cost=variable_cost,
        adhoc_cost=adhoc_cost,
        total_km=total_km,
        utilization_pct=util,
        optimality_gap=final_gap,
        runtime_ms=elapsed_ms,
        convergence_log=convergence_log,
    )
