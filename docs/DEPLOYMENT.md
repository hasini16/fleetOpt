# FleetOpt Engine — Deployment Guide

## Render (Backend + Worker + PostgreSQL + Redis)

1. Connect the repository to Render and choose **Blueprint** (`render.yaml`).
2. Render provisions:
   - `fleetopt-db` (Managed PostgreSQL)
   - `fleetopt-redis` (Managed Redis)
   - `fleetopt-api` (Web Service, runs `alembic upgrade head` on pre-deploy, health check `/health/ready`)
   - `fleetopt-worker` (Background Worker running Celery with `--concurrency=2`)
3. Set `CORS_ALLOWED_ORIGINS` on `fleetopt-api` to your deployed Vercel URL (e.g. `https://fleetopt.vercel.app`).

## Vercel (React + Leaflet Frontend)

1. Import the repo in Vercel with **Root Directory** set to `frontend`.
2. `frontend/vercel.json` configures SPA rewrites and `npm run build` → `dist`.
3. Configure environment variables:
   - `VITE_API_BASE_URL=https://fleetopt-api.onrender.com`
   - `VITE_WS_BASE_URL=wss://fleetopt-api.onrender.com`
