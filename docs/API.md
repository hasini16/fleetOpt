# FleetOpt Engine — API Reference

All endpoints under `/api/v1/*` (except `/auth/register`, `/auth/login`, and `/ws/runs/{run_id}`) require `Authorization: Bearer <jwt>`.

## Observability

- `GET /health/live` — Liveness probe
- `GET /health/ready` — Readiness probe (PostgreSQL + Redis)
- `GET /metrics` — Prometheus scrape endpoint

## Auth

- `POST /api/v1/auth/register` — Create tenant account, returns JWT
- `POST /api/v1/auth/login` — Authenticate tenant, returns JWT
- `GET /api/v1/auth/me` — Current tenant info

## Networks

- `GET /api/v1/networks` — List tenant networks
- `POST /api/v1/networks` — Create empty network
- `POST /api/v1/networks/sample?hub_count=50&horizon_days=15` — One-click India corridor sample loader
- `GET /api/v1/networks/{network_id}` — Fetch full hubs, fleets, and demands
- `POST /api/v1/networks/{network_id}/import` — Bulk replace dataset JSON
- `DELETE /api/v1/networks/{network_id}` — Delete tenant network

## Optimization Runs & WebSocket

- `POST /api/v1/runs` — Returns `202 Accepted` with `{ run_id, status, ws_path }`
- `GET /api/v1/runs` — List recent runs
- `GET /api/v1/runs/{run_id}` — Full KPIs, diagnostics, convergence log, and route legs
- `POST /api/v1/runs/{run_id}/cancel` — Revoke active Celery task and mark `CANCELLED`
- `WS /api/v1/ws/runs/{run_id}` — Streams live JSON progress events

## Scenario Comparisons

- `POST /api/v1/comparisons` — Launch Greedy, MIP, and GLS against the same network
- `GET /api/v1/comparisons/{comparison_group_id}` — Fetch delta table vs. `greedy_baseline`
