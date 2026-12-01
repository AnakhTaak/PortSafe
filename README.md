# PortSafe

## Containerized MVP

The complete local application is designed to run with Docker Compose. Docker Desktop is the supported build and runtime environment on macOS when native Node.js or Python is unavailable.

PortSafe is a map-first maritime operations demo. Vessel positions and port-activity statistics are fictional and explicitly simulated; the project does not use live AIS data. An optional Official Data mode separately retrieves attributed Canadian weather and water-level information from ECCC and DFO.

## Architecture

```text
backend/
  app/
    api/           Versioned FastAPI routes
    core/          Settings, database lifecycle, and dependency wiring
    data/          Fictional demonstration records
    models/        Pydantic API models and SQLAlchemy tables
    providers/     Vessel, simulation, ECCC weather, and DFO tide adapters
    repositories/  Analytics, environmental snapshots, and PostgreSQL/mock repositories
    scripts/       Idempotent demonstration-data seeder
    services/      Analytics, environmental data, simulation, and WebSocket operations
  migrations/      Alembic PostGIS and official-source snapshot migrations
  tests/           API, configuration, and opt-in database integration tests
src/
  components/      Layout, dashboard, map, analytics, and UI components
  data/            Local fallback records and vessel styling
  hooks/           Dashboard state, date filters, and analytics data loading
  pages/           Lazy-loaded Analytics, Port Operations, Reports, and Weather pages
  services/        Typed API clients and offline demo fallback
  types/           Frontend data contracts
docs/              Provider and data-source research
docker-compose.yml PostgreSQL/PostGIS development and test databases
```

FastAPI routes depend on repository interfaces. The default `mock` repository keeps the Phase 2 API behavior; explicit `database` mode selects SQLAlchemy/PostgreSQL repositories without changing the existing port, vessel, statistics, or error response contracts. Vessel reads use each vessel's latest recorded position. The frontend continues to use its explicitly labelled offline demonstration data if the API is unavailable or reports a degraded database.

The simulation engine advances fictional vessels along predefined demonstration water routes and writes each tick to the PostGIS `vessel_positions` table. Deterministic UUIDs make retrying a tick idempotent. Anchored and moored vessels remain stationary. A provider interface separates current and recorded data from REST and WebSocket routes; the scenario provider contains only local fictional paths and leaves room for future authorized providers.

Simulation analytics are calculated by separate services and repository interfaces. Database mode aggregates simulated `vessel_positions` and `port_statistics` rows in PostgreSQL; mock mode does not invent a historical series. The optional 30-day history seeder creates deterministic, explicitly simulated records with insert-only conflict handling.

Official environmental data follows a separate path: ECCC provides nearby current weather and marine forecasts, and DFO IWLS provides observed water levels, predictions, and high/low predictions for configured stations. Provider adapters normalize source payloads, a service applies caching and freshness rules, and a repository stores the latest normalized snapshots and provider status in database mode. Mock mode uses an in-memory cache. Provider outages never fall back to simulated conditions; cached official data is returned only with an explicit stale status and source timestamp. The `external_data_snapshots` and `external_provider_status` tables are introduced by migration `20261201_0002`.

## Requirements

- Node.js 20.19+ or 22.12+ and npm
- Python 3.10+
- Docker Engine with Docker Compose v2 for PostgreSQL/PostGIS

## Docker Compose deployment

The supported Apple Silicon MVP workflow requires Docker Desktop and Docker Compose v2. Native Node.js and npm are not required.

```bash
cp .env.example .env
# Replace change-me-local-only in .env with a local-only password.
docker compose up -d --build
```

Open `http://127.0.0.1:4173`. The frontend Nginx container serves the SPA and proxies `/api/` and `/api/v1/ws/` traffic to FastAPI. The backend is not published on a host port.

Compose applies migrations and idempotent demonstration seeds once the existing development database becomes healthy. It preserves named volumes and existing observations:

```bash
docker compose ps
docker compose logs -f backend frontend
docker compose exec backend alembic current
docker compose exec backend python -m app.scripts.seed_demo_data
docker compose exec backend python -m app.scripts.seed_demo_analytics
```

Database ports remain loopback-only:

- Development PostgreSQL/PostGIS: `127.0.0.1:54329`
- Isolated test PostgreSQL/PostGIS: `127.0.0.1:54330`

The test database profile is separate:

```bash
docker compose --profile test up -d --build test-db
docker compose exec test-db pg_isready -U portsafe -d portsafe_test
```

Stop containers without deleting data:

```bash
docker compose stop
docker compose stop test-db
```

Remove containers while retaining named volumes:

```bash
docker compose down
```

Do not run `docker compose down -v` or otherwise delete the `portsafe_postgres_data` and `portsafe_postgres_test_data` volumes.

## Configuration

Copy both examples and replace the local-only placeholder password before starting the database:

```bash
cp .env.example .env
cp backend/.env.example backend/.env
```

The root `.env` configures Vite and the Compose services. `backend/.env` configures FastAPI. `DATABASE_URL` must use the `postgresql+psycopg://` driver, and its password must match `POSTGRES_PASSWORD`. `REPOSITORY_MODE` defaults to `mock`; set it to `database` to opt in to persistent storage. Database mode requires `DATABASE_URL`; connection errors are reported as degraded/unavailable and never trigger a mock-data fallback.

Compose publishes database ports only on `127.0.0.1` by default. The upstream PostGIS tag currently publishes amd64 images; on Apple Silicon, Compose uses Docker Desktop's amd64 emulation. The example password is a placeholder for local development, not a production credential. Do not commit populated `.env` files.

`SIMULATION_INTERVAL_SECONDS` sets the database-mode update interval (default `5`, valid range greater than zero through `60` seconds). `SIMULATION_AUTO_START` controls whether the simulation starts with the API (default `true`). The simulation can also be started, paused, and reset through the API or map overlay. Resetting returns vessels to the original demonstration positions and preserves recorded history.

`OFFICIAL_DATA_ENABLED` controls requests to ECCC and DFO (default `true`). `OFFICIAL_DATA_CACHE_SECONDS` sets the normalized snapshot cache lifetime (default `300`, valid range `30`–`3600` seconds), and `OFFICIAL_DATA_TIMEOUT_SECONDS` sets each source request timeout (default `8`). The adapters use public endpoints and require no API keys.

`AISHUB_ENABLED` enables the optional licensed aggregate-current-traffic adapter (default `false`). `AISHUB_API_KEY` is a backend-only AISHub member key and must not be exposed to Vite or committed. `CURRENT_TRAFFIC_CACHE_SECONDS` defaults to `60`, matching AISHub's documented one-request-per-minute API limit. AISHub requires the operator to share a qualifying receiver feed and grant the account API-key access.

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

The seed command is idempotent and marks all inserted rows as simulated. The initial migration creates PostGIS and the `ports`, `vessels`, `vessel_positions`, and `port_statistics` tables. Apply the latest migration before starting database mode; it adds tables for official-source snapshots and health.

To add the reproducible 30-day simulated analytics sample after the base demo seed:

```bash
cd backend
source .venv/bin/activate
python -m app.scripts.seed_demo_analytics
# Optional deterministic anchor date:
python -m app.scripts.seed_demo_analytics --as-of 2026-12-01
```

The script requires `REPOSITORY_MODE=database`. It uses deterministic IDs and `ON CONFLICT DO NOTHING`; it does not overwrite existing positions or statistics. All generated records use `data_source=portsafe-demo-history` and `is_simulated=true`.

Alembic commands run from `backend/`:

```bash
alembic current
alembic upgrade head
alembic downgrade -1
```

`alembic downgrade base` removes the PortSafe schema and data. Only run destructive migration commands against a database you intend to reset.

The API listens at `http://127.0.0.1:8000`; interactive OpenAPI documentation is available at `http://127.0.0.1:8000/docs`.

### API endpoints

Simulation and analytics endpoints identify records with `simulated: true`; collection and item endpoints wrap records in `data`. Official environmental endpoints use `dataMode: "official"` and `simulated: false`, and include provider status and attribution.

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
| `GET /api/v1/environmental/weather/{port_id}` | ECCC current local conditions, forecast, marine outlook, and warnings |
| `GET /api/v1/environmental/tides/{port_id}?days=7` | DFO observed water levels and predictions (`days` 1–7) |
| `GET /api/v1/environmental/providers/status` | Provider availability, last check, source freshness, and attribution |
| `GET /api/v1/environmental/traffic/{port_id}` | Licensed aggregate commercial vessel counts; no individual positions |
| `GET /api/v1/environmental/report.csv?port_id=halifax&days=7` | Official environmental observations and predictions with attribution; no vessel tracks |

Unknown resources return `404`, invalid request parameters return `422`, and database query failures return a credential-safe `503` error. Health and status report database-mode connectivity without exposing connection details.

### Official Data mode and source limitations

The top-bar mode selector switches Analytics, Port Operations, Reports, and Weather between the existing simulated records and public environmental data. The Overview map and its traffic statistics remain simulated in both modes. The official endpoints are separate and do not call an AIS or commercial vessel feed.

- ECCC observations come from its public, marked experimental `citypageweather-realtime` collection; the closest returned station with a timestamp is displayed with its distance from the port. Marine forecasts, wave summaries, and warning names/statuses come from `marineweather-realtime`. Warning wording/status is shown as supplied by ECCC. See the [Canadian Open Government Licence](https://open.canada.ca/en/open-government-licence-canada) and preserve ECCC attribution.
- DFO station IDs are resolved from official station metadata: Halifax `00490`, Saint John `00065`, and Vancouver `07735`. The API returns `wlo` official observations, `wlp` water-level predictions, and `wlp-hilo` high/low predictions in metres. The source's available history for the selected time series limits the interface to seven days.
- Current commercial counts are available only through the optional AISHub aggregate adapter. The provider request is area-bounded for Halifax, Saint John, or Vancouver, and the backend immediately deduplicates and aggregates ship-type/navigation categories. Individual MMSI values, names, coordinates, and tracks are discarded and never returned or persisted. The source is rate-limited to one request per minute, and the backend caches aggregate snapshots for at least 60 seconds.
- DFO's API documents its [API licence](https://www.tides.gc.ca/en/licence-agreement) and [terms of service](https://www.dfo-mpo.gc.ca/terms-avis/terms-conditions-avis-eng.htm); review those terms before redistributing source data.
- Provider status distinguishes `not_checked`, `available`, `partial`, `stale`, and `unavailable`. Weather/tide observations older than six hours are marked stale. Each response includes retrieval time, source observation time, provider status, and attribution. Snapshot cache lifetime is configurable; database mode persists the latest normalized snapshots and provider health, while mock mode caches in memory.
- When a source fails, PortSafe shows a structured unavailable response or explicitly stale cached source data. It never substitutes simulated weather/tides or labels a stale observation as current.
- Official public APIs do not provide a comparable real-time port-call, berth occupancy, arrival/departure, or turnaround dataset for these three ports. Those activity metrics are therefore omitted in Official Data mode; simulation mode remains explicitly simulated. No annual cargo throughput is shown until a consistently scoped, licensed official data source is verified for each selected port.
- Current commercial provider research and procurement caveats are in [docs/commercial-provider-comparison.md](./docs/commercial-provider-comparison.md).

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

Analytics, Port Operations, Reports, and Weather are separate lazy-loaded workspaces; Recharts and official environmental views are loaded only when needed. The map component and MapLibre code are also dynamically imported. The entry bundle remains smaller than the original build; MapLibre itself is still a large on-demand dependency and is reported as a build chunk warning rather than hidden by increasing the warning threshold.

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
