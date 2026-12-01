# PortSafe local container deployment

This guide describes the supported local MVP deployment. It does not configure public hosting or internet-facing credentials.

## Container architecture

```text
127.0.0.1:4173
  |
  +-- frontend (Nginx) --> static SPA, /healthz
       |
       +-- /api/* --> backend:8000
       +-- /api/v1/ws/* --> backend:8000 (WebSocket upgrade)

backend:8000
  |
  +-- db:5432 (PostgreSQL/PostGIS)

127.0.0.1:54329 --> db:5432
127.0.0.1:54330 --> test-db:5432 (test profile)
```

Only the frontend and development database listen on host loopback addresses. The backend listens only inside the Compose network. Docker Compose publishes the test database only when the `test` profile is selected.

## Images

- `frontend`: multi-stage Node 22 build followed by an Nginx Alpine runtime.
- `backend`: Python 3.13 slim runtime with dependencies, the FastAPI application, migrations, and a non-root `portsafe` user.
- `db`: PostGIS/PostgreSQL 16/3.5.
- `test-db`: the same PostGIS image with a separate named volume and loopback port.

The frontend image contains static assets only. The backend image contains no `.env`, virtual environment, Node modules, or host credentials.

## Environment

Copy `.env.example` to `.env`. Set a local-only `POSTGRES_PASSWORD` and keep the backend and Compose database credentials aligned. Never commit a populated `.env`.

Backend container variables are set by Compose. AISHub remains disabled. Do not set `AISHUB_API_KEY` unless the operator has authorized contributor access and a permitted aggregate-only use.

The frontend is built with `VITE_API_BASE_URL=/api/v1`, so REST and WebSocket requests use the Nginx same-origin proxy.

## Startup

```bash
docker compose up -d --build
docker compose ps
docker compose logs -f frontend backend db
```

Open `http://127.0.0.1:4173`. The database initialization service waits for `db` health, applies Alembic to head, runs the base fictional seed, and runs the 30-day history seed. Seeds use deterministic IDs or conflict-do-nothing behavior and do not overwrite existing observations.

## Restart and recovery

```bash
docker compose restart backend
docker compose restart frontend
docker compose restart db
docker compose ps
```

Restart policies recover containers after Docker Desktop restarts. Named volumes retain records and migrations.

To verify persistence:

```bash
docker compose exec db psql -U portsafe -d portsafe -c \
  "select count(*) from vessel_positions;"
docker compose restart backend frontend
docker compose exec db psql -U portsafe -d portsafe -c \
  "select count(*) from vessel_positions;"
```

## Health and troubleshooting

- Frontend: `http://127.0.0.1:4173/healthz`
- Backend through Nginx: `http://127.0.0.1:4173/api/v1/health`
- Database container: `docker compose exec db pg_isready -U portsafe -d portsafe`

The backend health response accurately reports database connectivity and repository mode without exposing credentials.

For stale or failed provider responses, the API returns structured unavailable or stale states and attribution. It never substitutes fictional weather or traffic for an official provider failure.

If port 4173 is occupied, set `FRONTEND_HOST_PORT` in `.env`. If port 54329 or 54330 is occupied, set the corresponding host-port variable. Do not change container database ports.

## Test database

```bash
docker compose --profile test up -d --build test-db
docker compose exec test-db pg_isready -U portsafe -d portsafe_test
```

Run integration tests only with `PORTSAFE_TEST_DATABASE_URL` pointed to the local `_test` database. The test suite refuses remote or non-test databases.

## Shutdown

```bash
docker compose stop
docker compose down
```

This stops containers and preserves all named volumes. Do not use `docker compose down -v`.

## Hosted deployment boundary

This configuration is for a loopback-only personal-project deployment. Public hosting would additionally require a real domain and TLS certificate, secret-manager-backed credentials, an externally managed PostgreSQL/PostGIS service or restricted network service, explicit CORS policy, log shipping, backups, resource limits, provider entitlement review, and a privacy/security review.
