# Architecture Specification: ClimateGuard AI

## 1. System Vision
ClimateGuard AI is an AI-powered disaster risk intelligence platform for Sri Lanka, focusing on the flood- and landslide-vulnerable **Kalu Ganga (කළු ගඟ)** basin spanning Ratnapura and Kalutara districts.

## 2. Core Modules
1. **Environmental Data Collection & Preprocessing**:
   - Live & historical precipitation and soil moisture via Open-Meteo API.
   - Fallback offline calibrated baselines.
   - Rigorous data catalog with SHA-256 audit hashes and 4-tier data classification.
2. **Geographical Data Processing**:
   - Digital Elevation Models (Copernicus DEM GLO-30 / SRTM).
   - Topographic Wetness Index (TWI), Slope gradient, aspect, and river distance.
   - Vector catchment boundary and gauge locations.
3. **Flood Risk Assessment Engine**:
   - Hydrological accumulation proxy modeling upstream-to-downstream.
   - River gauge threshold comparison (Minor, Major, Critical).
4. **Landslide Risk Assessment Engine**:
   - Integration of official National Building Research Organisation (NBRO) rainfall criteria (75mm/100mm/150mm/200mm).
   - Combined slope susceptibility and multi-depth antecedent soil moisture index.
5. **Model Evaluation & Uncertainty Reporting**:
   - Quantified prediction intervals and explicit confidence metrics.
   - Zero fabricated accuracy claims; explicit separation of measured vs estimated vs predicted vs official advisory data.
6. **FastAPI Backend**:
   - Clean modular REST API servicing spatial layers, risk evaluations, and advisory feeds.
7. **Interactive GIS Dashboard**:
   - Leaflet + OpenStreetMap client with layer toggling, risk choropleths, and gauge status.
8. **Multilingual AI Assistant**:
   - Local Ollama LLM (Qwen 2.5 3B) providing localized conversational intelligence in Sinhala, Tamil, and English.
9. **Official Disaster Warning Information Centre**:
   - Dedicated panel showing official DMC / NBRO / Met Dept bulletins.
   - Clear advisory disclaimers.
10. **Notification Interface**:
    - Threshold-based alert simulation for community preparedness.
