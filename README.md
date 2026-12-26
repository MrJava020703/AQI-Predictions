# AeroSense AI — Intelligent Air Quality Monitoring & Prediction System

A production-grade environmental intelligence web platform featuring live air quality telemetry, official **CPCB India National AQI** calculations, genuine **Open-Meteo** atmospheric & weather data integration (zero dummy data as live readings), chronological **multi-horizon machine learning forecasting** (+1h, +6h, +12h, +24h, +48h), interactive GIS mapping, multi-city benchmarking, and CPCB-aligned health recommendations.

---

## Key Capabilities

1. **Real-Time Air Quality Telemetry** — Live pollutant concentrations (`PM2.5`, `PM10`, `NO₂`, `SO₂`, `CO`, `O₃`) and weather data (`temperature`, `humidity`, `wind speed/direction`, `pressure`) fetched from Open-Meteo Air Quality & Weather APIs (no API key required), with optional OpenWeather adapter support. Includes 5-minute TTL caching, HTTP timeouts, exponential retries, and API call logging.
2. **Official CPCB India National AQI Engine** — Implements the exact published CPCB breakpoints, linear interpolation formula `Ip = [(IHI - ILO) / (BHI - BLO)] * (Cp - BLO) + ILO`, official averaging periods (24-hr for particulates/NO₂/SO₂/NH₃/Pb; 8-hr for CO/O₃), unit conversions (`CO µg/m³ → mg/m³`), and strict minimum pollutant validation (at least 3 valid pollutants including PM2.5 or PM10; missing values are never treated as zero).
3. **Chronological Multi-Horizon ML Forecasting** — Direct forecasting models trained on **21,660 genuine hourly Open-Meteo observations across 10 major Indian cities** (90-day window). Evaluates **Random Forest**, **XGBoost**, **Gradient Boosting**, and **HistGradientBoosting** using strictly chronological **70% Train / 15% Validation / 15% Held-Out Test** splits (no shuffling, zero leakage). Exposes calibrated 80% empirical prediction intervals from held-out residual quantiles.
4. **7 Complete Application Pages** — Overview Dashboard, Live Monitoring (configurable auto-refresh), ML Forecast (actual vs predicted with uncertainty band + model metrics), Historical Analytics (24h/7d/30d + pollutant comparison + exposure distribution), City Comparison (up to 4 cities side-by-side), Interactive Leaflet AQI Map (search + GPS geolocation), and Health Recommendations (5 vulnerable groups + official CPCB table).
5. **Light & Dark Themes** — Responsive desktop, tablet, and mobile layout styled with Tailwind CSS, Recharts, Lucide icons, and subtle Framer Motion transitions.
6. **Database Architecture** — SQLAlchemy ORM with SQLite (local dev) and PostgreSQL (production) support across normalized tables: `users`, `user_preferences`, `locations`, `aqi_readings`, `pollutant_readings`, `prediction_models`, `aqi_predictions`, `historical_analytics`, `api_logs`, `favorite_cities`, and `alerts`, with unique constraints for reading deduplication.

---

## Model Evaluation Summary (Held-Out Chronological Test Set)

Dataset: `backend/datasets/india_air_quality_history.csv` (21,660 hourly observations, 10 Indian cities, Open-Meteo CAMS).

| Horizon | Selected Algorithm | Test RMSE | Persistence Baseline RMSE | Test R² |
| :--- | :--- | :---: | :---: | :---: |
| **+1h** | Random Forest | **7.40** | 8.78 | **0.9944** |
| **+6h** | HistGradientBoosting | **17.00** | 40.79 | **0.9704** |
| **+12h** | XGBoost | **27.59** | 53.62 | **0.9223** |
| **+24h** | XGBoost | **44.31** | 47.42 | **0.8043** |
| **+48h** | Random Forest | **72.08** | 66.74 | **0.5004** |

> Offline evaluation plots are saved in `backend/trained_models/evaluation_metrics.png` and `backend/trained_models/actual_vs_predicted_h24.png`. Note that longer horizons (+48h) naturally carry wider uncertainty because future weather shifts and sudden local emission events are unobserved at prediction time.

---

## Project Structure

```text
├── backend/
│   ├── app/
│   │   ├── api/routes/v1.py          # REST API endpoints (/api/v1/*)
│   │   ├── core/                     # Config, logging, security, exceptions
│   │   ├── database/session.py       # SQLAlchemy engine & session management
│   │   ├── models/models.py          # Normalized database schema
│   │   ├── schemas/schemas.py        # Pydantic v2 request/response contracts
│   │   ├── repositories/             # DB persistence & deduplication layer
│   │   ├── services/
│   │   │   ├── aqi_calculator.py     # Official CPCB National AQI engine
│   │   │   ├── data_provider.py      # Open-Meteo (+ optional OpenWeather) client
│   │   │   └── health_recommendations.py
│   │   ├── ml/
│   │   │   ├── preprocessing/features.py
│   │   │   ├── training/fetch_dataset.py
│   │   │   ├── training/train_pipeline.py
│   │   │   └── inference/predictor.py
│   │   └── utils/cache.py            # Thread-safe TTL cache
│   ├── datasets/                     # Genuine historical CSV dataset
│   ├── trained_models/               # Joblib models, manifest & eval plots
│   ├── tests/                        # Pytest unit & integration suite
│   ├── Dockerfile
│   └── requirements.txt
├── frontend/
│   ├── src/
│   │   ├── components/               # Charts, Gauge, Map, SearchBar, States
│   │   ├── context/AppContext.tsx    # Active location, theme, geolocation
│   │   ├── layouts/AppLayout.tsx     # Responsive sidebar & top bar
│   │   ├── pages/                    # All 7 application pages
│   │   ├── services/api.ts           # Typed Axios API client
│   │   ├── types/aqi.ts              # TypeScript domain contracts
│   │   ├── utils/aqi.ts              # CPCB colors, labels, formatting
│   │   └── test/App.test.tsx         # Vitest + React Testing Library tests
│   ├── Dockerfile
│   └── package.json
├── docker-compose.yml
├── render.yaml
└── .env.example
```

---

## Local Development Setup

### 1. Backend (FastAPI)

```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\Activate.ps1   # Linux/macOS: source .venv/bin/activate
pip install -r requirements.txt
uvicorn app.main:app --reload --port 8000
```

Interactive Swagger docs: `http://127.0.0.1:8000/docs`

### 2. Fetch Historical Data & Retrain ML Models

```powershell
python backend/app/ml/training/fetch_dataset.py 90
python backend/app/ml/training/train_pipeline.py
```

### 3. Frontend (React + TypeScript + Vite)

```powershell
cd frontend
npm.cmd install   # Linux/macOS: npm install
npm.cmd run dev   # Opens http://localhost:5173
```

### 4. Docker Compose (Full Stack with PostgreSQL)

```bash
docker compose up --build
```

---

## Automated Testing

```powershell
# Backend (75 tests: CPCB breakpoints, conversions, missing data, API, DB dedup, ML inference)
python -m pytest backend/tests -v

# Frontend (Vitest + React Testing Library)
cd frontend
npm.cmd run test
npm.cmd run build
```

---

## Deployment

- **Frontend (Vercel):** Set root directory to `frontend/`, build command `npm run build`, output directory `dist/`, and env var `VITE_API_URL=https://your-backend-url/api/v1`.
- **Backend (Render):** Use `render.yaml` Blueprint. Set `DATABASE_URL` to a managed PostgreSQL instance and `CORS_ORIGINS` to your deployed frontend URL.

---

## Data Transparency & Disclaimer

- Current air quality and historical observations are sourced from the **Open-Meteo Air Quality API (CAMS atmospheric model)** and converted to **CPCB India National AQI** using official CPCB breakpoints. They are clearly distinguished from **model-forecasted future AQI** values and from physical CPCB ground monitoring stations.
- Health recommendations are general informational guidance aligned with CPCB AQI categories and are **not medical diagnoses**.
