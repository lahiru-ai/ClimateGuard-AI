# 14-Day MVP Implementation Roadmap

| Day | Focus Area | Key Deliverables | Status |
|:---:|:---|:---|:---:|
| **Day 01** | **Foundation & Environmental Ingestion** | Project structure, Data catalog, Open-Meteo collector, Provenance audit, Unit test suite | **DONE** |
| **Day 02** | **Geographical Data Processing** | DEM clipping, Topographic Wetness Index (TWI), Slope rasters, Vector basin boundary | *Next* |
| **Day 03** | **Feature Engineering Pipeline** | Lagged rainfall accumulators ($R_{24}, R_{72}$), Soil saturation indices, Hydrological basin graph | Pending |
| **Day 04** | **Flood Risk Assessment Engine** | Catchment accumulation model, Flood severity scoring, Gauge alert matching | Pending |
| **Day 05** | **Landslide Susceptibility Engine** | NBRO rule-based threshold evaluator + Slope-Soil Susceptibility matrix | Pending |
| **Day 06** | **Uncertainty & Calibration Module** | Prediction intervals, Brier score calibration, Provenance audit export | Pending |
| **Day 07** | **FastAPI Core REST API** | `/api/v1/risk`, `/api/v1/gis`, `/api/v1/advisories`, `/api/v1/provenance` endpoints | Pending |
| **Day 08** | **Next.js Frontend Foundation** | Next.js 14, Tailwind CSS, Trilingual layout (Sinhala, Tamil, English), Accessible design | Pending |
| **Day 09** | **Interactive GIS Dashboard** | Leaflet map with Kalu Ganga basin, gauge overlays, risk polygons, layer controls | Pending |
| **Day 10** | **Official Warning Information Centre** | Verified NBRO / DMC bulletin feed, alert level badges, official disclaimer display | Pending |
| **Day 11** | **Notification Interface** | Alert threshold triggers, simulated SMS/WhatsApp alert dispatch, siren status | Pending |
| **Day 12** | **Multilingual AI Assistant** | Local Ollama integration (configurable via `OLLAMA_MODEL`), prompt templates (SI/TA/EN), advisory RAG | Complete |
| **Day 13** | **End-to-End Integration & E2E Testing** | Integration tests, safety remediation, SI/TA template-only guard, 9-route browser QA | Complete |
| **Day 14** | **Deployment & Release Hardening** | Vercel + Render/Docker zero-cost configs, `CG_ENV=production` security hardening, Deployment & Completion docs | Complete |
