# PortSafe

PortSafe is a map-first maritime operations demo. Its vessel positions, port statistics, and API responses are fictional and explicitly simulated; the project does not use live AIS data.

## Project architecture

```text
backend/
  app/
    api/           Versioned FastAPI routes
    core/          Settings and dependency wiring
    data/          Fictional demonstration records
    models/        Pydantic domain and response models
    repositories/  Repository interfaces and mock implementations
    services/      Port, vessel and statistics operations
  tests/
src/
  components/      Layout, dashboard, map and UI components
  data/            Local fallback records and vessel styling
  hooks/           Dashboard state and data loading
  services/        Typed API client and offline demo fallback
  types/           Shared frontend data contracts
```

The API depends on repository interfaces, not the mock-data module. Replace the repository implementations with PostgreSQL-backed implementations in a later phase without changing the route contracts. The frontend calls the typed API service; if the API is unreachable or returns invalid data, it uses the local fictional dataset and clearly labels the experience **OFFLINE DEMO**.

## Requirements

- Node.js 20.19+ or 22.12+ and npm
- Python 3.10+

## Backend setup

From the repository root:

```bash
cd backend
python3 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
cp .env.example .env
uvicorn app.main:app --reload
```

The API listens at `http://127.0.0.1:8000`. Interactive OpenAPI documentation is available at `http://127.0.0.1:8000/docs`.

### Backend environment

`backend/.env.example` contains development defaults:

- `APP_NAME`: API title.
- `API_PREFIX`: versioned route prefix (`/api/v1`).
- `CORS_ORIGINS`: comma-separated allowed frontend origins.

The development CORS defaults permit Vite at `localhost:5173` and `127.0.0.1:5173`. No credentials or secrets are required.

### API endpoints

All data-bearing responses include `simulated: true`. Collection and item endpoints wrap records in a `data` property.

| Method and path | Description |
| --- | --- |
| `GET /api/v1/health` | Health check and simulation mode |
| `GET /api/v1/status` | Service status and data-source mode |
| `GET /api/v1/ports` | Fictional port collection |
| `GET /api/v1/ports/{port_id}` | Port by identifier |
| `GET /api/v1/vessels` | Fictional vessel collection; supports `port_id`, `search`, and `limit` query parameters |
| `GET /api/v1/vessels/{vessel_id}` | Vessel by identifier |
| `GET /api/v1/statistics?port_id=halifax` | Simulated statistics for a port |

Unknown resources return `404`; invalid request parameters return `422`, with a consistent JSON error envelope.

## Frontend setup

From the repository root:

```bash
npm install
cp .env.example .env
npm run dev
```

`VITE_API_BASE_URL` sets the API root and defaults to `http://127.0.0.1:8000/api/v1`. When running the frontend without the backend, the app continues in explicitly marked offline demo mode. An internet connection is required for Carto/OpenStreetMap basemap tiles.

## Run both services

Run the backend and frontend commands in separate terminals. Start the API first for API-connected simulation mode; otherwise the dashboard remains usable with local demo data.

## Verification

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
