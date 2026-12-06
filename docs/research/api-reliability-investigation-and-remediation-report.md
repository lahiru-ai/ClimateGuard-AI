# ClimateGuard AI: Intermittent Backend API Failure Investigation and Remediation Report

## 1. Executive Summary

An end-to-end investigation of the ClimateGuard AI FastAPI backend (`D:\ClimateGuard AI`) on Windows identified **multiple interacting root causes** behind intermittent API connection drops, unresponsive periods, port 8000 bind conflicts, and `503 Service Unavailable` errors:

1. **Orphaned Uvicorn `--reload` Worker & Windows Socket Inheritance**: Closing a terminal or launcher session without terminating the full process tree left a `multiprocessing.spawn` child worker (`PID 29512`) holding port `8000` while its `StatReload` parent (`PID 29488`) was dead. Subsequent launches either failed with `[WinError 10048]` or—in `start.ps1`—skipped starting a new backend because port `8000` was already open, leaving a stale process running with outdated `.env` state (causing `POST /api/v1/journey/report` to return `HTTP 503` even when `OPENROUTESERVICE_API_KEY` was configured).
2. **Unscoped `--reload` Watching the Entire Repository Root**: Running `uvicorn ... --reload` without `--reload-dir` watched `D:\ClimateGuard AI`, causing non-runtime file changes (e.g., `backend\tests\test_weather_explorer.py` recorded in `backend.out.log`) to trigger mid-session server reloads and transient connection drops.
3. **Synchronous Blocking I/O & CPU Work Inside `async def` Route Handlers**: Endpoints such as `POST /api/v1/assistant/chat` (up to `180s` synchronous `urllib.request` to Ollama), `POST /api/v1/weather/collect` (up to `9 × 8s = 72s` sequential synchronous `urllib.request` calls + SQLite writes), GIS DEM/river endpoints, and SQLite weather/notification routes were declared `async def`, blocking the entire FastAPI asyncio event loop—including `/api/v1/health`—during execution.
4. **Per-Request `httpx.AsyncClient` Construction**: External async clients (`OpenMeteoGeocodingClient`, `OpenMeteoExplorerClient`, `OpenRouteServiceClient`) created and closed a new `httpx.AsyncClient` on every uncached request instead of reusing an application-scoped connection pool.
5. **Silent Unhandled Exceptions & Stale Empty API Key Caching**: `unhandled_exception_handler` in `backend/src/api/main.py` did not log server-side exceptions, and `OpenRouteServiceClient` cached an empty `OPENROUTESERVICE_API_KEY` at import time.
6. **Terminal Session Dependency for Background Launches**: Launching `uvicorn` via PowerShell `Start-Process` bound the child to the caller's terminal/Job Object on Windows, causing `-Background` launches to terminate when the parent shell exited.

All identified issues have been fixed and verified, and a dedicated Windows PowerShell startup script (`scripts/start-backend.ps1`) has been added.

---

## 2. Evidence & Reproduction

### 2.1 Live Process & Port 8000 State Observed at Investigation Start
- `Get-NetTCPConnection -LocalPort 8000` reported `127.0.0.1:8000` in `Listen` state with `OwningProcess = 29488`.
- `Get-CimInstance Win32_Process -Filter "ProcessId = 29488 OR ProcessId = 29512"` confirmed `PID 29488` no longer existed, while child `PID 29512` (`C:\Python314\python.exe ... spawn_main(parent_pid=29488, pipe_handle=2768) --multiprocessing-fork`) remained alive holding the inherited socket.
- `C:\Users\lahir\AppData\Local\Temp\climateguard-ai-logs\backend.out.log` showed:
  - `INFO: Will watch for changes in these directories: ['D:\\ClimateGuard AI']`
  - `WARNING: StatReload detected changes in 'backend\tests\test_weather_explorer.py'. Reloading...`
  - Repeated `POST /api/v1/journey/report HTTP/1.1" 503 Service Unavailable` entries.
- Probing the live orphaned process (`PID 29512`) reproduced:
  - `POST /api/v1/journey/report -> HTTP 503 {"detail":"OPENROUTESERVICE_API_KEY is not configured on the backend."}` (despite `OPENROUTESERVICE_API_KEY` being set in `.env`).
  - Attempting to start `python -m uvicorn backend.src.api.main:app --port 8000` failed with:
    `ERROR: [Errno 10048] error while attempting to bind on address ('127.0.0.1', 8000): [winerror 10048] only one usage of each socket address (protocol/network address/port) is normally permitted`.

### 2.2 Python Environment State
- `.venv\Scripts\python.exe` exists in the workspace but lacks `uvicorn` (`ModuleNotFoundError: No module named 'uvicorn'`).
- `C:\Python314\python.exe` (Python `3.14.7`) has `uvicorn 0.54.0` and `fastapi 0.165.0` installed and is the active backend interpreter.

---

## 3. Root Causes & Fixes Implemented

### 3.1 Files Changed
- `backend/src/api/main.py`
- `backend/src/api/schemas.py`
- `backend/src/api/v1/routes.py`
- `backend/src/api/v1/weather_routes.py`
- `backend/src/api/v1/assistant_routes.py`
- `backend/src/api/v1/notifications_routes.py`
- `backend/src/data/weather_repository.py`
- `backend/src/data/geocoding_client.py`
- `backend/src/data/open_meteo_explorer_client.py`
- `backend/src/data/openrouteservice_client.py`
- `start.ps1`
- `scripts/start-backend.ps1` (new)
- `backend/tests/test_api_v1.py` (`_asgi_request` updated to run on an `asyncio` event loop)
- `backend/tests/test_notifications.py` (`_asgi_with_user` updated to run on an `asyncio` event loop)
- `backend/tests/test_weather_explorer.py` (added `start_dt` parameter to `_build_mock_open_meteo_payload` and anchored `test_locations_search_and_explore_endpoints` to the current Asia/Colombo hour)
- `backend/tests/test_api_reliability.py` (new)

### 3.2 Summary of Fixes
1. **Event-Loop Non-Blocking Concurrency**:
   - Converted synchronous-I/O and CPU-bound route handlers in `routes.py`, `weather_routes.py`, `assistant_routes.py`, and `notifications_routes.py` from `async def` to `def` so FastAPI executes them in AnyIO's worker threadpool without blocking `/api/v1/health` or async routes.
   - Kept genuinely async routes (`weather_explorer_routes.py`, `journey_routes.py`) as `async def`.
2. **Application-Scoped `httpx.AsyncClient` & Graceful Lifespan**:
   - Added a shared `httpx.AsyncClient` with bounded connection limits (`max_connections=50`, `max_keepalive_connections=20`) and explicit connect/read/write/pool timeouts in `create_app()`'s `lifespan`, attached to `OpenMeteoExplorerClient`, `OpenMeteoGeocodingClient`, and `OpenRouteServiceClient`, and cleanly closed on shutdown (`aclose()`).
   - Added `httpx.NetworkError` retry alongside `httpx.TimeoutException` in `OpenMeteoExplorerClient`.
   - Wrapped `WeatherBackgroundScheduler.stop()` in defensive exception handling during shutdown.
3. **Health Diagnostics & Server-Side Exception Logging**:
   - Extended `HealthResponse` with optional backward-compatible fields: `pid`, `uptime_seconds`, `database_reachable` (via non-destructive `SQLiteWeatherRepository.ping()`), and `scheduler_active`.
   - Added `logger.exception(...)` in `unhandled_exception_handler` in `backend/src/api/main.py` while keeping client-facing 500 responses free of stack traces or secrets.
4. **Late `.env` / Key Pickup in `OpenRouteServiceClient`**:
   - If `OPENROUTESERVICE_API_KEY` was not explicitly passed as `api_key=""` and was empty at import time, `_require_api_key()` calls `load_local_env()` and re-reads `os.environ`.
5. **Scoped `--reload` & Reliable Windows PowerShell Startup (`scripts/start-backend.ps1`)**:
   - Updated `start.ps1` to pass `--reload-dir backend/src` so tests, logs, frontend edits, and SQLite WAL files do not trigger reloads.
   - Created `scripts/start-backend.ps1` which:
     - Changes to `D:\ClimateGuard AI` and resolves the Python interpreter with `uvicorn` and `fastapi`.
     - Inspects port `8000` occupants, including orphaned `uvicorn` `--multiprocessing-fork` child processes whose parent PID has exited (filtering out `conhost.exe`).
     - Refuses to kill unrelated processes; supports `-Restart` to cleanly stop existing ClimateGuard Uvicorn process trees.
     - Supports `-NoReload` (recommended for long-running Windows stability) and `-Background` (using `Win32_Process.Create` so the process is detached from the launching terminal/Job Object).
     - Waits for `GET http://127.0.0.1:8000/api/v1/health` to return HTTP 200 and prints log tails on failure.

---

## 4. Verification & Test Results

### 4.1 Live Endpoint, Concurrency & Restart Verification
- `scripts/start-backend.ps1` (without `-Restart`) detected orphaned `PID 29512` and exited with code `1` without killing anything.
- `scripts/start-backend.ps1 -Restart -Background` stopped `PID 29512`, launched Uvicorn cleanly, and verified HTTP `200` on `/api/v1/health`.
- In a **new** command session after the launcher exited, live HTTP probes confirmed:
  - `GET /api/v1/health` -> `200` (`pid=14368`, `database_reachable=true`, `scheduler_active=false`)
  - `GET /api/v1/info` -> `200`
  - `GET /api/v1/locations/search?q=Colombo&limit=3` -> `200`
  - `GET /api/v1/weather/explore?latitude=6.9271&longitude=79.8612&forecast_hours=6` -> `200`
  - `POST /api/v1/journey/report` (Colombo -> Ratnapura) -> `200` (`44,542` bytes)
  - `GET /api/v1/weather/summary` -> `200`
  - `GET /api/v1/gis/terrain` -> `200`
  - 24 concurrent `GET /api/v1/health` and `/api/v1/info` requests -> `{200}` (`24/24` succeeded).
- Repeated `-Restart -Background` cycles succeeded cleanly with zero port conflicts.

### 4.2 Automated Test Suite
- `backend/tests/test_api_reliability.py`: **4 passed in 2.20s**.
- `backend/tests/test_notifications.py`: **6 passed in 0.99s**.
- `backend/tests/test_weather_explorer.py`: **11 passed in 2.06s** (after fixing the time-of-day hardcoded `10:00` anchor in `_build_mock_open_meteo_payload` for `test_locations_search_and_explore_endpoints`).
- Complete backend `pytest` suite (`backend/tests`): **165 passed, 0 failed in 57.11s**.

### 4.3 Final Stability, Restart Recovery & Frontend Reconnection Verification
- **Detached `-Background` Persistence**: Launched `scripts/start-backend.ps1 -Restart -Background` from a subshell that exited immediately (`Win32_Process.Create` with `ShowWindow = 0`). Subsequent checks confirmed port `8000` remained healthy (`HTTP 200`) with exactly one reloader (`PID 12916`) and one child worker (`PID 12280`), and zero duplicate or orphaned processes.
- **Intentional Restart & Frontend Reconnection**: Verified `http://127.0.0.1:3000` connected to `PID 12280`, ran `scripts/start-backend.ps1 -Restart -Background` (reloader `PID 14016`, worker `PID 21864`), and verified in the browser that the frontend reconnected cleanly (`API Connected`, `/api/v1/health` `200 OK` with `pid: 21864`) and both Weather Explorer (`/locations/search`, `/weather/explore`) and Journey Weather (`/journey/report`, Colombo -> Kandy, `121.5 km`, `7` checkpoints) functioned without connection errors.
- **30-Minute Health Monitoring Test**: Polled `GET http://127.0.0.1:8000/api/v1/health` every `10s` for `1800.0s` (`30` minutes):
  - **Total requests**: `180` (`180` HTTP `200`, `0` failures)
  - **PID stability**: `["21864"]` (single worker PID throughout; zero unexpected reloads or restarts)
  - **Latency**: min `4.34 ms`, avg `16.28 ms`, p95 `27.35 ms`, max `32.20 ms`

---

## 5. Remaining Limitations & Recommended Startup Procedure

- **`.venv` Interpreter**: `.venv\Scripts\python.exe` does not have `uvicorn`/`fastapi` installed; `C:\Python314\python.exe` is used.

### Recommended Startup Procedure (Windows)
- **Dedicated Backend (Detached Background, Recommended)**:
  ```powershell
  powershell -NoProfile -ExecutionPolicy Bypass -File "scripts/start-backend.ps1" -Restart -Background
  ```
- **Dedicated Backend (Maximum Stability, No Reloader)**:
  ```powershell
  powershell -NoProfile -ExecutionPolicy Bypass -File "scripts/start-backend.ps1" -Restart -NoReload -Background
  ```
- **Full Stack (Backend + Frontend + Optional Ollama)**:
  ```powershell
  .\start.ps1
  ```
