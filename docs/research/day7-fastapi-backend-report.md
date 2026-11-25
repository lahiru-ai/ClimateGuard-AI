# ClimateGuard AI — Day 7 FastAPI Core Backend Report

**Date**: 2026-11-25  
**Base Commit**: `5ab34f7`  
**Status**: Complete (73/73 tests passing; awaiting approval for Day 8)  

---

## 1. Modular Architecture

- **[backend/src/api/config.py](file:///d:/ClimateGuard%20AI/backend/src/api/config.py)**: Environment-driven `APISettings` (`CG_ENV`, `CG_CORS_ORIGINS`, `CG_APP_NAME`) with restrictive production CORS defaults (`[]` unless explicitly configured).
- **[backend/src/api/schemas.py](file:///d:/ClimateGuard%20AI/backend/src/api/schemas.py)**: Pydantic v2 request/response schemas with `extra="forbid"`, WGS84 coordinate bounds, rainfall unit validation (`mm`, `cm`, `m`, `inch`, `in`), numeric bounds, and `is_official_warning: Literal[False]`. Clients cannot inject arbitrary file paths, URLs, or server-side verification flags.
- **[backend/src/services/assessment_service.py](file:///d:/ClimateGuard%20AI/backend/src/services/assessment_service.py)**: Service layer orchestrating `DataQualityValidator`, `FloodRiskEngine`, `LandslideRiskEngine`, `UncertaintyReporter`, `HistoricalBaselinePipeline`, `StudyAreaValidator`, and `global_catalog`.
- **[backend/src/api/v1/routes.py](file:///d:/ClimateGuard%20AI/backend/src/api/v1/routes.py)**: Thin async FastAPI routes (`/api/v1/health`, `/api/v1/info`, `/api/v1/assessments/flood`, `/api/v1/assessments/landslide`, `/api/v1/assessments/combined`, `/api/v1/data/availability`).
- **[backend/src/api/main.py](file:///d:/ClimateGuard%20AI/backend/src/api/main.py)**: FastAPI entry point configuring Swagger UI (`/docs`), ReDoc (`/redoc`), CORS, and safe exception handlers (400/422/500) that never leak internal stack traces.
- **[.env.example](file:///d:/ClimateGuard%20AI/.env.example)**: Environment variable template with placeholders only.

---

## 2. Local Execution Instructions

1. **Python Environment & Dependencies**:
   Use your existing Python environment (or a dedicated Python 3.11/3.12 virtual environment):
   ```bash
   cd "d:/ClimateGuard AI/backend"
   python -m pip install -r requirements.txt
   ```
2. **Environment Variables**:
   Copy `.env.example` to `.env` in the repository root and adjust `CG_ENV` / `CG_CORS_ORIGINS` if needed.
3. **Run the FastAPI Server**:
   From the repository root (`d:\ClimateGuard AI`):
   ```bash
   python -m uvicorn backend.src.api.main:app --host 127.0.0.1 --port 8000 --reload
   ```
4. **Access Interactive Documentation**:
   - Swagger UI: `http://127.0.0.1:8000/docs`
   - ReDoc: `http://127.0.0.1:8000/redoc`
   - OpenAPI JSON: `http://127.0.0.1:8000/openapi.json`
5. **Run All Automated Tests**:
   ```bash
   python -m pytest backend/tests
   python -m unittest discover -s backend/tests -v
   ```

---

## 3. Automated Test Results

Added 7 Day 7 ASGI integration tests in [test_api_v1.py](file:///d:/ClimateGuard%20AI/backend/tests/test_api_v1.py):

- `python -m pytest backend/tests`: **73 passed in 0.93s**
- `python -m unittest discover -s backend/tests -v`: **Ran 73 tests in 0.135s — OK**
