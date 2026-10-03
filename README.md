# AirPulse AI — Real-Time AQI Prediction & Environmental Intelligence

Production-style full-stack AQI platform with a responsive React dashboard, FastAPI REST API, SQLAlchemy persistence, secure JWT authentication, provider abstraction, transparent fallback mode, and a real time-aware ML training pipeline.

## Stack

- Frontend: React, Vite, Bootstrap 5, Chart.js, Lucide
- Backend: FastAPI, Pydantic, SQLAlchemy, JWT/password hashing
- ML: Pandas, NumPy, scikit-learn, Joblib
- Database: SQLite by default; switch `DATABASE_URL` to MySQL for deployment

## Structure

`frontend/` UI · `backend/app/` API/services/models · `ml/` training · `database/` MySQL schema and development seed data.

## Configure

Copy `.env.example` to `backend/.env` and set `JWT_SECRET`. Add `AQI_API_KEY` for OpenWeather live AQI + weather (`DATA_MODE=auto`). Without it, the application clearly displays deterministic **Development fallback (not live)** data. Never put API keys in `frontend/.env`.

For MySQL, set e.g. `DATABASE_URL=mysql+pymysql://user:password@localhost/airpulse` and install `pymysql`; run [database/schema.sql](database/schema.sql) and [database/seed.sql](database/seed.sql).

## Run locally

Backend (from `backend`):

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
uvicorn app.main:app --reload
```

Frontend (from `frontend`; use `npm.cmd` if PowerShell blocks `npm.ps1`):

```powershell
npm.cmd install
npm.cmd run dev
```

Open `http://localhost:5173`; FastAPI Swagger is at `http://localhost:8000/docs`.

## Deploy on Render

1. Push this repository to GitHub, then create a Render Blueprint from `render.yaml`. It deploys the FastAPI backend from `backend/` and generates `JWT_SECRET` automatically.
2. When the backend deployment completes, copy its public URL, for example `https://your-api.onrender.com`.
3. Create a Render **Static Site** for the `frontend/` directory with build command `npm install && npm run build` and publish directory `dist`.
4. Add the static site's build-time environment variable `VITE_API_URL` with value `https://your-api.onrender.com/api`.
5. In the backend Render service, set `CORS_ORIGINS` to the static site's URL, for example `https://your-site.onrender.com`, then redeploy the backend.

The default SQLite database is suitable for a demo, but its data can reset on redeployment. Use a managed database for persistent production data.

## ML training

The model does not invent forecasts. Collect at least 40 timestamped readings, then from the repository root run:

```powershell
py -3.12 ml/train_model.py
```

It uses a time-ordered 80/20 holdout (no shuffle), evaluates Linear Regression, Random Forest, and Gradient Boosting, then writes `backend/app/ml/models/aqi_model.pkl` and `model_evaluation.json`. Before training, the UI labels its persistence forecast as a baseline.

## API overview

`GET /api/health`, `/api/aqi/current/{city}`, `/api/aqi/history/{city}`, `/api/aqi/prediction/{city}`, `/api/cities/search?q=`, `/api/model/performance`, authentication and favorites endpoints. Swagger documents request and response details.

## Notes and next improvements

OpenWeather is the configured provider adapter; it can be swapped in `backend/app/services/data_provider.py`. Scheduled ingestion, persistent user-configurable alert thresholds, WebSockets, map tiles, email delivery, and a production migration tool are intended deployment extensions. The fallback is deliberately labelled and must not be treated as live environmental data.

## Screenshots

Add dashboard screenshots here for product documentation.
