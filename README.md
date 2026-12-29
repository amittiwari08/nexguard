# NexGuard

A network intrusion detection, anomaly detection and threat forecasting platform,
under active development.

**Current state:** the machine learning pipeline downloads UNSW-NB15, splits it by time,
trains and compares six detection models, explains predictions with SHAP and forecasts
attack volume. The API compares these models, detects attacks and unusual
traffic in UNSW-NB15-style flows, explains and stores its verdicts, and forecasts attack
volume. The dashboard shows these real results on ten pages, and can replay recorded test
traffic through the detector. No live network is connected.

- [Architecture](docs/ARCHITECTURE.md) and [development progress](docs/DEVELOPMENT_PROGRESS.md)
- [Resume and interview guide](docs/INTERVIEW_GUIDE.md), and learning notes on
  [traditional ML](docs/learning/classical-ml.md),
  [deep learning](docs/learning/deep-learning.md),
  [forecasting](docs/learning/forecasting.md) and
  [SHAP](docs/learning/explainability.md)
- Results: [traditional ML](docs/experiments/classical_ml.md),
  [deep learning](docs/experiments/deep_learning.md), including an important limitation of
  the dataset, [forecasting](docs/experiments/forecasting.md) and
  [explainability](docs/experiments/explainability.md)

The project is inspired by problem statement SIH26153. It is not affiliated with
or endorsed by NTRO.

## Run locally (Windows PowerShell)

Requires Python 3.11 and Node.js 22.

API, from `services/api`:

```powershell
py -3.11 -m venv .venv
.\.venv\Scripts\python -m pip install -r requirements-dev.txt
.\.venv\Scripts\python -m uvicorn app.main:app --reload
```

API documentation is served at http://127.0.0.1:8000/docs. Settings are optional;
see `services/api/.env.example`. Main endpoints:

| Endpoint | Purpose |
| --- | --- |
| `GET /api/v1/health` | Is the API running? |
| `GET /api/v1/models` | Every detection model, and which ones are loaded |
| `GET /api/v1/models/comparison` | Test scores side by side, with forecasting models |
| `GET /api/v1/models/{name}` | One model's scores for every attack type |
| `POST /api/v1/predict` | Is this flow an attack, and which type? |
| `POST /api/v1/predict/batch` | The same for up to 1,000 flows |
| `POST /api/v1/explain` | The verdict, plus the features that drove it (SHAP) |
| `POST /api/v1/anomalies` | Which flows look unusual, without using attack labels? |
| `POST /api/v1/forecast` | How many attacks are likely in the next 5 minutes? |
| `GET /api/v1/detections` | Stored verdicts, newest first, with filters |
| `GET /api/v1/detections/summary` | Stored totals and attack types |
| `GET /api/v1/replay/flows`, `POST /api/v1/replay/step` | Recorded test traffic, unjudged or judged |
| `GET /api/v1/replay/forecast` | Forecasts next to what then happened |
| `GET /api/v1/explain/summary`, `GET /api/v1/dataset` | Global SHAP values and dataset facts |
| `POST /api/v1/ingest/csv`, `POST /api/v1/process/csv` | Validate or summarise a CSV |

Predictions need the 39 flow features of UNSW-NB15, not the simpler 9-column CSVs. The
API documentation has a ready-made example flow to try.

`/predict` and `/predict/batch` store each verdict with a few flow details, but no IP
addresses. Send `origin=replay` for recorded dataset traffic, so it is never mistaken for
live traffic. History is kept in a SQLite file in the data folder, or in PostgreSQL with Docker. The API has no login
yet, so keep it on your own computer.

Scores come from the reports in `docs/experiments`. Trained models are optional: without
them the API still runs and shows them as not loaded. Model files are pickles, which can
run code when opened, so only use files you trained yourself.

Dashboard, from `apps/web`:

```powershell
npm ci
npm run dev
```

It opens at http://localhost:3000 and expects the API at http://127.0.0.1:8000. Set
`NEXT_PUBLIC_API_URL` in `apps/web/.env.local` to change that.

## Run with Docker

Starts the dashboard, the API and a PostgreSQL database together. Docker Desktop must be
running. From the repository root:

```powershell
Copy-Item .env.example .env   # then set the password and data folder in .env
docker compose up --build --detach --wait
```

Open http://localhost:3000, or another port if you set `WEB_PORT`. The API uses port 8000,
so stop a locally started one first. Both can only be reached from your own computer.

`docker compose down` stops everything and keeps the detection history. Adding `--volumes`
also deletes that history. PostgreSQL keeps its first password, so changing it in `.env`
later has no effect on an existing database.

## Train the models

From the repository root. The dataset (about 590 MB) is saved in `~/nexguard-data`; set
`NEXGUARD_DATA_DIR` to change that.

```powershell
$py = ".\services\api\.venv\Scripts\python"
& $py -m pip install -r ml/requirements.txt --extra-index-url https://download.pytorch.org/whl/cpu
& $py -m ml.data.download
& $py -m ml.data.prepare
& $py -m ml.training.tune_xgboost  # optional: repeats the settings comparison
& $py -m ml.training.train_classical
& $py -m ml.training.train_deep ann cnn lstm_autoencoder
& $py -m ml.evaluation.host_check
& $py -m ml.forecasting.train
& $py -m ml.explain.report
```

## Test

ML tests run from the repository root with
`.\services\api\.venv\Scripts\python -m pytest`. API tests run from `services/api`:

```powershell
.\.venv\Scripts\python -m pytest
.\.venv\Scripts\python -m ruff check .
```

Dashboard tests run from `apps/web` with `npm test`. They use a simulated browser and a
fake API, so nothing else needs to be running.

GitHub Actions runs these checks on every push. It repeats the API tests on PostgreSQL,
then starts the Docker stack with a tiny synthetic model and tests it from outside with
`infra/smoke_test.py`.
