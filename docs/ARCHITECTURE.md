# FleetOpt Engine — Architecture

## System Overview

```mermaid
flowchart LR
  UI["React + Leaflet Frontend (Vercel)"] -->|REST + JWT| API["FastAPI API (Render Web)"]
  UI <-->|WebSocket Progress| API
  API -->|SQLAlchemy Async| DB[("PostgreSQL")]
  API -->|Enqueue Task| REDIS[("Redis Broker & Pub/Sub")]
  REDIS -->|Consume Job| WORKER["Celery Solver Worker (CPU-Isolated)"]
  WORKER -->|OR-Tools Solve| SOLVER["solver/ (Greedy · MIP · GLS)"]
  SOLVER -->|Verify Legs| VERIFIER["verifier.py"]
  WORKER -->|Persist Legs & KPIs| DB
  WORKER -->|Publish Incumbents| REDIS
  PROM["Prometheus"] -->|Scrape /metrics| API
  GRAF["Grafana"] --> PROM
```

## Key Design Decisions

1. **Process Isolation**: CPU-bound OR-Tools optimization runs exclusively inside Celery worker processes (`--concurrency=2`), never inside FastAPI `async def` handlers.
2. **Pre-Solve Validation & Post-Solve Verification**: `validator.py` fails fast on impossible capacity/range inputs with concrete remediation text. `verifier.py` independently re-checks demand coverage, vehicle capacity, max daily distance, fleet count, and hub capacity before saving `SUCCEEDED`.
3. **Redis Distance-Matrix Caching**: Haversine matrices are keyed by SHA-256 hash of sorted hub coordinates so repeated solves avoid recomputation.
4. **Live Progress Bridge**: Workers emit `ProgressEvent` payloads to Redis Pub/Sub channel `fleetopt:runs:{run_id}:events`; FastAPI relays them to connected WebSocket clients until a terminal status arrives.
