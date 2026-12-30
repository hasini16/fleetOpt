"""CPU-isolated Celery tasks for executing FleetOpt optimization solves."""

from __future__ import annotations

import logging
import uuid
from datetime import datetime, timezone

from sqlalchemy import delete, select

from app.config import get_settings
from app.core.cache import get_sync_redis, publish_run_event
from app.core.geo import build_distance_matrix
from app.core.metrics import (
    ACTIVE_WORKERS,
    CONSTRAINT_VIOLATIONS_CAUGHT,
    DISTANCE_CACHE_HITS,
    DISTANCE_CACHE_MISSES,
    RUNS_COMPLETED,
    SOLVER_DURATION_SECONDS,
)
from app.db.models import Demand, Hub, Network, OptimizationRun, RouteLeg, VehicleType
from app.db.session import SyncSessionLocal
from app.solver.dispatcher import run_solver
from app.solver.types import (
    DemandSpec,
    HubSpec,
    ProgressEvent,
    SolverInput,
    SolverStatus,
    SolverStrategy,
    VehicleTypeSpec,
)
from app.workers.celery_app import celery_app

logger = logging.getLogger(__name__)


def _load_solver_input(
    session,
    run: OptimizationRun,
) -> SolverInput:
    """Hydrate pure SolverInput dataclass from PostgreSQL inside worker process."""
    network = session.get(Network, run.network_id)
    if network is None:
        raise ValueError(f"Network {run.network_id} not found.")

    hub_rows = list(
        session.execute(select(Hub).where(Hub.network_id == network.id)).scalars().all()
    )
    vt_rows = list(
        session.execute(select(VehicleType).where(VehicleType.network_id == network.id))
        .scalars()
        .all()
    )
    demand_rows = list(
        session.execute(select(Demand).where(Demand.network_id == network.id)).scalars().all()
    )

    hub_code_by_id = {h.id: h.code for h in hub_rows}
    hubs = [
        HubSpec(
            code=h.code,
            name=h.name,
            lat=h.lat,
            lon=h.lon,
            capacity=h.capacity,
            is_depot=h.is_depot,
        )
        for h in hub_rows
    ]
    vehicle_types = [
        VehicleTypeSpec(
            code=vt.code,
            capacity=vt.capacity,
            owned_count=vt.owned_count,
            fixed_daily_cost=vt.fixed_daily_cost,
            cost_per_km=vt.cost_per_km,
            max_distance_km=vt.max_distance_km,
            adhoc_cost_per_unit=vt.adhoc_cost_per_unit,
        )
        for vt in vt_rows
    ]
    demands = [
        DemandSpec(
            day_index=d.day_index,
            origin_code=hub_code_by_id[d.origin_hub_id],
            dest_code=hub_code_by_id[d.dest_hub_id],
            volume=d.volume,
            priority=d.priority,
        )
        for d in demand_rows
        if d.origin_hub_id in hub_code_by_id and d.dest_hub_id in hub_code_by_id
    ]

    cache_client = None
    try:
        cache_client = get_sync_redis()
    except Exception:
        cache_client = None

    dist_matrix = build_distance_matrix(
        hubs=hubs,
        cache=cache_client,
        ttl_seconds=get_settings().distance_matrix_ttl_seconds,
        on_cache_hit=DISTANCE_CACHE_HITS.inc,
        on_cache_miss=DISTANCE_CACHE_MISSES.inc,
    )

    return SolverInput(
        horizon_days=network.horizon_days,
        hubs=hubs,
        vehicle_types=vehicle_types,
        demands=demands,
        distance_matrix_km=dist_matrix,
        time_limit_seconds=run.time_limit_seconds,
        optimality_gap_target=run.optimality_gap_target,
        allow_adhoc=run.allow_adhoc,
    )


@celery_app.task(bind=True, name="fleetopt.execute_optimization_run")
def execute_optimization_run(self, run_id_str: str) -> dict[str, str]:
    """Execute validation, solving, verification, and persistence for a run."""
    run_uuid = uuid.UUID(run_id_str)
    ACTIVE_WORKERS.inc()

    try:
        with SyncSessionLocal() as session:
            run = session.get(OptimizationRun, run_uuid)
            if run is None:
                logger.warning("Optimization run not found", extra={"run_id": run_id_str})
                return {"status": "NOT_FOUND"}

            if run.status == "CANCELLED":
                publish_run_event(
                    run_id_str, {"stage": "CANCELLED", "message": "Run was cancelled."}
                )
                return {"status": "CANCELLED"}

            run.status = "VALIDATING"
            session.commit()

            strategy = SolverStrategy(run.solver_strategy)
            problem = _load_solver_input(session, run)

            def on_progress(event: ProgressEvent) -> None:
                session.refresh(run)
                if run.status == "CANCELLED":
                    return
                if event.stage == "SOLVING" and run.status != "SOLVING":
                    run.status = "SOLVING"
                    session.commit()
                publish_run_event(run_id_str, event.to_dict())

            result = run_solver(strategy, problem, progress_cb=on_progress)

            session.refresh(run)
            if run.status == "CANCELLED":
                publish_run_event(
                    run_id_str, {"stage": "CANCELLED", "message": "Run cancelled."}
                )
                return {"status": "CANCELLED"}

            run.status = result.status.value
            run.total_cost = round(result.total_cost, 4)
            run.fixed_cost = round(result.fixed_cost, 4)
            run.variable_cost = round(result.variable_cost, 4)
            run.adhoc_cost = round(result.adhoc_cost, 4)
            run.total_km = round(result.total_km, 4)
            run.utilization_pct = round(result.utilization_pct, 2)
            run.optimality_gap = result.optimality_gap
            run.runtime_ms = result.runtime_ms
            run.diagnostics = [d.to_dict() for d in result.diagnostics]
            run.convergence_log = [c.to_dict() for c in result.convergence_log]
            run.completed_at = datetime.now(timezone.utc)

            if result.status == SolverStatus.FAILED and result.diagnostics:
                CONSTRAINT_VIOLATIONS_CAUGHT.labels(solver_strategy=strategy.value).inc(
                    len(result.diagnostics)
                )

            session.execute(delete(RouteLeg).where(RouteLeg.run_id == run.id))
            for leg in result.legs:
                session.add(
                    RouteLeg(
                        run_id=run.id,
                        day_index=leg.day_index,
                        vehicle_type_code=leg.vehicle_type_code,
                        vehicle_instance_idx=leg.vehicle_instance_idx,
                        is_adhoc=leg.is_adhoc,
                        origin_code=leg.origin_code,
                        dest_code=leg.dest_code,
                        distance_km=round(leg.distance_km, 4),
                        load_volume=round(leg.load_volume, 4),
                        leg_cost=round(leg.leg_cost, 4),
                        sequence_order=leg.sequence_order,
                    )
                )
            session.commit()

            RUNS_COMPLETED.labels(
                solver_strategy=strategy.value, status=result.status.value
            ).inc()
            SOLVER_DURATION_SECONDS.labels(solver_strategy=strategy.value).observe(
                result.runtime_ms / 1000.0
            )
            publish_run_event(
                run_id_str,
                {
                    "stage": result.status.value,
                    "elapsed_ms": result.runtime_ms,
                    "best_cost": run.total_cost,
                    "optimality_gap": run.optimality_gap,
                    "message": f"Run completed with status {result.status.value}.",
                },
            )
            return {"status": result.status.value}
    except Exception as exc:
        logger.exception("Solver task failed", extra={"run_id": run_id_str})
        with SyncSessionLocal() as session:
            run = session.get(OptimizationRun, run_uuid)
            if run is not None:
                run.status = "FAILED"
                run.diagnostics = [
                    {
                        "code": "WORKER_EXCEPTION",
                        "severity": "error",
                        "message": str(exc),
                        "remediation": "Inspect worker logs and retry the optimization run.",
                        "context": {},
                    }
                ]
                run.completed_at = datetime.now(timezone.utc)
                session.commit()
        publish_run_event(
            run_id_str, {"stage": "FAILED", "message": f"Worker error: {exc}"}
        )
        return {"status": "FAILED"}
    finally:
        ACTIVE_WORKERS.dec()
