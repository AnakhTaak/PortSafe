# PortSafe

PortSafe is a map-first maritime operations demo. Port, vessel, position, and statistics records are fictional and explicitly simulated; the project does not use live AIS data.

## Architecture

```text
backend/
  app/
    api/           Versioned FastAPI routes
    core/          Settings, database lifecycle, and dependency wiring
    data/          Fictional demonstration records
    models/        Pydantic API models and SQLAlchemy tables
    providers/     Vessel-data and simulation-scenario provider interfaces
    repositories/  Analytics, vessel, and PostgreSQL/mock repository implementations
    scripts/       Idempotent demonstration-data seeder
    services/      Analytics, port, vessel, simulation, and WebSocket operations
  migrations/      Alembic PostGIS migrations
  tests/           API, configuration, and opt-in database integration tests
src/
  components/      Layout, dashboard, map, analytics, and UI components
  data/            Local fallback records and vessel styling
  hooks/           Dashboard state, date filters, and analytics data loading
  pages/           Lazy-loaded Analytics, Port Operations, and Reports pages
  services/        Typed API client and offline demo fallback
  types/           Frontend data contracts
docker-compose.yml PostgreSQL/PostGIS development and test databases
```

FastAPI routes depend on repository interfaces. The default `mock` repository keeps the Phase 2 API behavior; explicit `database` mode selects SQLAlchemy/PostgreSQL repositories without changing the existing port, vessel, statistics, or error response contracts. Vessel reads use each vessel's latest recorded position. The frontend continues to use its explicitly labelled offline demonstration data if the API is unavailable or reports a degraded database.

The simulation engine advances fictional vessels along predefined demonstration water routes and writes each tick to the existing PostGIS `vessel_positions` table. Deterministic UUIDs make retrying a tick idempotent. Anchored and moored vessels remain stationary. The existing schema already supports these observations, so Phase 4 adds no migration. A provider interface separates current and recorded data from REST and WebSocket routes; the scenario provider contains only local fictional paths and leaves room for future authorized providers.

Phase 5 analytics are implemented as a separate service and repository interface. Database mode aggregates simulated `vessel_positions` and `port_statistics` rows in PostgreSQL; mock mode derives a current-day snapshot from the existing fictional repositories and does not invent a historical series. The existing `(port_id, recorded_at)` indexes support the date-filtered queries, so no additional migration or index is needed.

## Requirements

- Node.js 20.19+ or 22.12+ and npm
- Python 3.10+
- Docker Engine with Docker Compose v2 for PostgreSQL/PostGIS

## Configuration

Copy both examples and replace the local-only placeholder password before starting the database:

```bash
cp .env.example .env
cp backend/.env.example backend/.env
```

The root `.env` configures Vite and the Compose services. `backend/.env` configures FastAPI. `DATABASE_URL` must use the `postgresql+psycopg://` driver, and its password must match `POSTGRES_PASSWORD`. `REPOSITORY_MODE` defaults to `mock`; set it to `database` to opt in to persistent storage. Database mode requires `DATABASE_URL`; connection errors are reported as degraded/unavailable and never trigger a mock-data fallback.

Compose publishes database ports only on `127.0.0.1` by default. The upstream PostGIS tag currently publishes amd64 images; on Apple Silicon, Compose uses Docker Desktop's amd64 emulation. The example password is a placeholder for local development, not a production credential. Do not commit populated `.env` files.

`SIMULATION_INTERVAL_SECONDS` sets the database-mode update interval (default `5`, valid range greater than zero through `60` seconds). `SIMULATION_AUTO_START` controls whether the simulation starts with the API (default `true`). The simulation can also be started, paused, and reset through the API or map overlay. Resetting returns vessels to the original demonstration positions and preserves recorded history.

## Backend

Install the API dependencies:

```bash
cd backend
python3 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
```

### Mock mode

With `REPOSITORY_MODE=mock` in `backend/.env`, run:

```bash
cd backend
source .venv/bin/activate
uvicorn app.main:app --reload
```

### PostgreSQL/PostGIS mode

From the repository root, start the local database:

```bash
docker compose up -d --wait db
```

In `backend/.env`, set `REPOSITORY_MODE=database` and configure `DATABASE_URL` to match the local user, password, and port. Then apply the schema and seed fictional data:

```bash
cd backend
source .venv/bin/activate
alembic upgrade head
python -m app.scripts.seed_demo_data
uvicorn app.main:app --reload
```

The seed command is idempotent and marks all inserted rows as simulated. The default migration creates PostGIS and the initial `ports`, `vessels`, `vessel_positions`, and `port_statistics` tables.

Alembic commands run from `backend/`:

```bash
alembic current
alembic upgrade head
alembic downgrade -1
```

`alembic downgrade base` removes the PortSafe schema and data. Only run destructive migration commands against a database you intend to reset.

The API listens at `http://127.0.0.1:8000`; interactive OpenAPI documentation is available at `http://127.0.0.1:8000/docs`.

### API endpoints

All data-bearing responses include `simulated: true`; collection and item endpoints wrap records in `data`.

| Method and path | Description |
| --- | --- |
| `GET /api/v1/health` | Health and simulation/repository mode |
| `GET /api/v1/status` | Service status and database connectivity |
| `GET /api/v1/ports` | Fictional port collection |
| `GET /api/v1/ports/{port_id}` | Port by identifier |
| `GET /api/v1/vessels` | Fictional vessels; supports `port_id`, `search`, and `limit` |
| `GET /api/v1/vessels/{vessel_id}` | Vessel by identifier |
| `GET /api/v1/statistics?port_id=halifax` | Simulated statistics for a port |
| `GET /api/v1/simulation/status` | Simulation availability, lifecycle, interval, and last update |
| `POST /api/v1/simulation/start` | Start or resume dynamic simulation (database mode) |
| `POST /api/v1/simulation/pause` | Pause dynamic simulation (database mode) |
| `POST /api/v1/simulation/reset` | Reset fictional routes without deleting history |
| `GET /api/v1/vessels/history?port_id=halifax&limit=2000` | Recorded simulated position frames for playback |
| `GET /api/v1/analytics/overview` | Aggregate vessel activity, port statistics, and prior-period comparisons |
| `GET /api/v1/analytics/activity` | Daily position and port-statistic aggregates |
| `GET /api/v1/analytics/vessel-types` | Unique observed vessel counts by vessel type |
| `GET /api/v1/analytics/turnaround` | Turnaround estimate and sample sufficiency |
| `GET /api/v1/analytics/congestion` | Relative demonstration congestion index |
| `GET /api/v1/analytics/report` | Aggregate report preview |
| `GET /api/v1/analytics/report.csv` | Download aggregate CSV; contains no vessel trajectories |

Unknown resources return `404`, invalid request parameters return `422`, and database query failures return a credential-safe `503` error. Health and status report database-mode connectivity without exposing connection details.

Analytics routes accept `port_id`, `start_date`, and `end_date` (`YYYY-MM-DD`). Dates are inclusive UTC calendar days; omitted dates default to the most recent 30 days through today. Reversed, future-ending, and longer-than-366-day periods return `422`. Unknown ports return `404`.

### Analytics metric definitions

- **Vessels observed** counts distinct simulated vessels with at least one stored position in the selected period. **Position observations** counts those stored position rows.
- **Arrivals and departures** sum the latest simulated `port_statistics` snapshot for each recorded UTC day. Days without a stored statistics snapshot are omitted, not assumed to be zero.
- **Vessel type distribution** groups distinct vessels with stored positions by the corresponding simulated vessel record's type.
- **Average turnaround** is the arithmetic mean of available daily `average_turnaround_hours` snapshots. It is returned only with at least three daily samples; no turnaround durations are inferred from vessel tracks.
- **Congestion index** is mean daily active vessels divided by the busiest daily active-vessel count in the selected period, expressed as a percentage of that period's peak. It requires at least three daily snapshots and is explicitly not a port-capacity measure.
- **Period comparison** compares the selected period with the immediately preceding period of equal length. Percent change is omitted when either period lacks data or the previous value is zero.
- Metrics that do not meet their sample requirements return `value: null`, `sufficientData: false`, and an explanatory note. Every response and CSV explicitly identifies the data as simulated.

### WebSocket updates and playback

The dashboard subscribes to the selected port at:

```text
ws://127.0.0.1:8000/api/v1/ws/vessels?port_id=halifax
```

Use `wss://` when the API is served over HTTPS. A connection receives an initial simulated snapshot followed by port-filtered `vessel_update` messages after each persisted simulation tick. The frontend reconnects with backoff and polls the existing vessels REST endpoint while the stream is unavailable. WebSocket failure therefore does not prevent the map from rendering.

The map's compact **Playback** overlay loads stored observation frames and provides play/pause, timeline scrubbing, `0.5×`/`1×`/`2×`/`4×` playback, and a return-to-current action. History is recorded only while the database-mode simulation runs. All positions are fictional; no AIS feed or live vessel location is used.

## Frontend

From the repository root:

```bash
npm install
cp .env.example .env
npm run dev
```

`VITE_API_BASE_URL` sets the API root and defaults to `http://127.0.0.1:8000/api/v1`. The dashboard continues in labelled offline demo mode when the backend is unreachable or degraded. An internet connection is required for Carto/OpenStreetMap basemap tiles.

Analytics, Port Operations, and Reports are separate lazy-loaded workspaces; Recharts is loaded only when one of the analytics pages is visited. The map component and MapLibre code are also dynamically imported. The entry bundle is smaller, but the map remains the default primary view and must load its MapLibre chunk to render.

## Tests and verification

Frontend:

```bash
npm run lint
npm run typecheck
npm run build
```

Backend, from `backend/` with its virtual environment active:

```bash
pytest
```

API and configuration tests run without PostgreSQL. Database integration tests are skipped unless `PORTSAFE_TEST_DATABASE_URL` points to a dedicated local PostgreSQL database whose name ends in `_test`. The integration tests refuse remote or non-test databases; they cover migrations and rollback, connectivity, persistence, repository retrieval, foreign keys, PostGIS coordinate serialization, seed idempotency, analytics aggregates, and API compatibility.

To run those tests using Compose's separate test database:

```bash
# From the repository root
docker compose --profile test up -d --wait test-db

# From backend/, with the virtual environment active
PORTSAFE_TEST_DATABASE_URL=postgresql+psycopg://portsafe:change-me-local-only@127.0.0.1:54330/portsafe_test pytest tests/test_database_integration.py
```

Use the password configured in the root `.env` in that test URL. The test service has a separate named volume and loopback-only port. Stop services without deleting their persistent data:

```bash
docker compose stop db
docker compose --profile test stop test-db
```
