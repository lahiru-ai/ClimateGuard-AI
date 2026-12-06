# ClimateGuard AI — FastAPI Research API Container (Day 14)
FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    CG_ENV=production

WORKDIR /app

COPY backend/requirements.txt ./backend/requirements.txt
RUN pip install --no-cache-dir --retries 10 --timeout 120 -r backend/requirements.txt

COPY backend/config.py ./backend/config.py
COPY backend/src ./backend/src

# Copy only runtime-required datasets (excludes ~1.33 GB of raw/offline research archives)
COPY data/weather.db ./data/weather.db
COPY data/geo/kalu_ganga_basin.geojson ./data/geo/kalu_ganga_basin.geojson
COPY data/geo/boundaries/lka_admin0_simplified.geojson ./data/geo/boundaries/lka_admin0_simplified.geojson
COPY data/reference/official_thresholds.json ./data/reference/official_thresholds.json
COPY data/geo/rivers/kalu_ganga_hydrorivers_candidate.geojson ./data/geo/rivers/kalu_ganga_hydrorivers_candidate.geojson
COPY data/geo/watersheds/kalu_ganga_hydrobasins_l08_candidate.geojson ./data/geo/watersheds/kalu_ganga_hydrobasins_l08_candidate.geojson
COPY data/geo/dem/kalu_ganga_copernicus_glo30_clipped.asc ./data/geo/dem/kalu_ganga_copernicus_glo30_clipped.asc
COPY data/geo/dem/kalu_ganga_copernicus_glo30_clipped.asc.meta.json ./data/geo/dem/kalu_ganga_copernicus_glo30_clipped.asc.meta.json
COPY data/geo/dem/kalu_ganga_copernicus_glo30_clipped.tif ./data/geo/dem/kalu_ganga_copernicus_glo30_clipped.tif
COPY data/geo/dem/kalu_ganga_terrain_summary.json ./data/geo/dem/kalu_ganga_terrain_summary.json

EXPOSE 8000

CMD ["sh", "-c", "uvicorn backend.src.api.main:app --host 0.0.0.0 --port ${PORT:-8000}"]
