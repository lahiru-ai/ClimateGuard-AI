# ClimateGuard AI (ශ්‍රී ලංකා ආපදා අවදානම් බුද්ධි වේදිකාව)

**ClimateGuard AI** is an open-source, AI-powered disaster risk intelligence platform for Sri Lanka, focusing on the high-risk **Kalu Ganga (කළු ගඟ)** basin in Ratnapura and Kalutara districts.

---

## Key Features

- **Automated Weather Data Integration**: Periodically collects Open-Meteo NWP forecast/analysis estimates (`precipitation`, `rain`, 4-depth soil moisture, `temperature_2m`) for 9 Kalu Ganga reference locations, persists validated records in SQLite (`WeatherRepository` abstraction), computes causal rolling rainfall accumulations (`1h`, `3h`, `6h`, `24h`, `72h`, `api_7d`), and feeds automatic flood and landslide assessments.
- **Flood & Landslide Risk Assessment**: Evaluates catchment rainfall, slope steepness, elevation, and soil saturation against official NBRO and Irrigation Department thresholds.
- **Strict Data Lineage & Provenance**: Enforces a 4-tier data classification (Measured, Remote Estimate, Model Prediction, Official Advisory) with SHA-256 audit hashes to prevent fabricated data.
- **Trilingual AI Assistant**: Powered by local Ollama (configurable via `OLLAMA_MODEL`, default `qwen3.5:9b`) supporting **Sinhala (සිංහල)**, **Tamil (தமிழ்)**, and **English**.
- **Official Disaster Warning Information Centre**: Displays government-verified advisories from the Disaster Management Centre (DMC) and National Building Research Organisation (NBRO).
- **Interactive GIS Map**: Interactive Leaflet interface featuring basin boundaries, river gauge stations, and risk choropleths.

---

## Getting Started

### Prerequisites
- Python 3.10+
- Node.js 18+ (Node 20+ recommended)
- Git
- Optional for local AI assistant: [Ollama](https://ollama.com/) with `OLLAMA_MODEL=qwen3.5:9b` (or any installed Ollama model)

### Setup Instructions

1. **Clone repository**:
   ```bash
   git clone https://github.com/your-username/ClimateGuard-AI.git
   cd ClimateGuard-AI
   ```

2. **Backend Setup**:
   ```bash
   # Navigate to backend
   cd backend

   # Run tests
   python -m unittest discover -s tests -v
   # or with pytest:
   python -m pytest tests
   ```

3. **Local LLM Setup (Ollama for Multilingual Assistant)**:
   ```bash
   # Install Ollama from https://ollama.com/
   ollama serve
   ollama pull qwen3.5:9b
   # Configure OLLAMA_BASE_URL, OLLAMA_MODEL, and OLLAMA_TIMEOUT_SECONDS in .env
   ```
   *(If Ollama is offline, the assistant automatically uses a grounded, verified-context FAQ fallback without fabricating AI completions.)*

4. **Run FastAPI Backend** (from repository root):
   ```bash
   python -m uvicorn backend.src.api.main:app --host 127.0.0.1 --port 8000 --reload
   ```

5. **Frontend Setup**:
   ```bash
   cd frontend
   copy .env.example .env.local
   npm install
   npm run dev
   ```
   Open `http://127.0.0.1:3000` (with FastAPI running on `http://127.0.0.1:8000`).

---

## Important Safety & Ethics Notice

> [!IMPORTANT]
> **ClimateGuard AI provides experimental computational decision-support estimates. It does NOT replace official emergency directives, flood alerts, or landslide evacuation orders issued by the Sri Lankan Disaster Management Centre (DMC), the National Building Research Organisation (NBRO), or the Department of Meteorology.**
