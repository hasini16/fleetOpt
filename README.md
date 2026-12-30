# FleetOpt Engine

**Distributed Multi-Constraint Vehicle Routing & Line-Haul Optimization Platform** built with **FastAPI**, **Google OR-Tools**, **Celery/Redis**, **PostgreSQL**, **WebSockets**, **React + Leaflet**, **Docker**, **Prometheus/Grafana**, and **GitHub Actions CI**.

## Highlights

- **Pure, Isolated Solver Core (`backend/app/solver/`)** — zero web, ORM, or broker imports. Supports `greedy_baseline`, `ortools_mip` (HiGHS/SCIP/CBC), and `ortools_vrp_gls` (Guided Local Search).
- **Independent Verification & Pre-Solve Diagnostics** — catches impossible capacity/range inputs before solving and independently verifies every route leg before marking a run `SUCCEEDED`.
- **Event-Loop Safe Async Execution** — CPU-bound OR-Tools solves run inside isolated Celery worker processes and stream live incumbent cost convergence over Redis Pub/Sub → WebSockets.
- **Multi-Tenant Isolation** — JWT authentication with strict `tenant_id` scoping across networks, runs, route plans, and comparisons.
- **Interactive React + Leaflet Frontend** — 50-hub India-corridor sample loader, day-by-day route scrubber, live convergence chart, infeasibility panel, and stacked cost comparator.

## Quick Start (Docker Compose)

```bash
cp .env.example .env
docker compose up --build
```

Services started:
- FastAPI API & Swagger Docs: `http://localhost:8000/docs`
- Health Checks: `/health/live`, `/health/ready`, Prometheus `/metrics`
- Prometheus: `http://localhost:9090`
- Grafana: `http://localhost:3000` (password from `.env`)

Seed the 50-hub India-corridor sample dataset:

```bash
docker compose exec api python -m scripts.seed_sample_network
```

Run the React + Leaflet frontend locally:

```bash
cd frontend
cp .env.example .env
npm install && npm run dev
```

## Testing & Benchmarks

```bash
make test
make lint
make bench
```

## Benchmarks

[Run `python benchmarks/bench_solvers.py` to populate `docs/BENCHMARKS.md` with hardware-specific results.]

## Documentation

- [Architecture](docs/ARCHITECTURE.md)
- [REST & WebSocket API](docs/API.md)
- [Deployment (Render + Vercel + Docker)](docs/DEPLOYMENT.md)
- [Benchmarks Template](docs/BENCHMARKS.md)
