<p align="center">
  <img src="docs/assets/banner.svg" width="100%" alt="NexGuard finds attacks in network flows and shows its reasons. Out of every 1,000 test flows, 72 attacks are caught, 8 are missed, 8 normal flows raise a false alarm and 912 are left alone.">
</p>

<p align="center">
  <a href="https://github.com/amittiwari08/nexguard/actions/workflows/ci.yml"><img src="https://github.com/amittiwari08/nexguard/actions/workflows/ci.yml/badge.svg?branch=main" alt="CI status"></a>
</p>

<p align="center">
  <a href="#quick-start">Quick start</a> |
  <a href="#what-it-does">What it does</a> |
  <a href="#results">Results</a> |
  <a href="#the-catch">The catch</a> |
  <a href="#api">API</a> |
  <a href="docs/ARCHITECTURE.md">Architecture</a>
</p>

NexGuard is a network intrusion detection, anomaly detection and threat forecasting
platform, under active development. The picture above shows 1,000 flows in the same
proportions as the test results, so you are looking at the detector's real scores,
mistakes included.

It learns from [UNSW-NB15](https://research.unsw.edu.au/projects/unsw-nb15-dataset), a
public lab dataset, and can replay recorded test traffic through the detector. **No live
network is connected.**

## What it does

| Question | How NexGuard answers it |
| --- | --- |
| Is this flow an attack, and which type? | XGBoost, chosen from six detection models, sorts it into normal or one of nine attack types |
| Why did you say that? | SHAP values show which features drove the verdict |
| Does this look unusual, even without labels? | Isolation Forest flags outliers |
| How many attacks are coming? | An LSTM estimates the volume for the next 5 minutes |

```mermaid
flowchart TB
    flow([Network flow<br/>39 features]) --> clean[Clean]
    clean --> detect{XGBoost}
    detect -->|normal| store[(Detection<br/>history)]
    detect -->|attack| type[Name the<br/>attack type]
    type --> store
    detect -.-> why[Explain<br/>with SHAP]
    store --> dash[Dashboard]
    why --> dash
```

### The dashboard

Ten pages, and every number comes from the API.

![Model comparison page, listing every detection model with its recall, precision and false alarms](docs/assets/dashboard-models.png)

Pick an attack type to see what gives it away. For Fuzzers, it is mostly how fast the
replies come back:

![SHAP chart for Fuzzers, where the reply bits per second matter most](docs/assets/dashboard-shap.png)

## Results

Models train on the past and are tested on later traffic: 212,446 flows, 17,001 of them
attacks.

| Detection model | Attacks caught | Alerts that were right | False alarms |
| --- | --- | --- | --- |
| **XGBoost, no TTL** (used by the API) | **90.6%** | **90.2%** | **0.86%** |
| Random Forest | 90.5% | 90.3% | 0.85% |
| Neural network (ANN) | 88.9% | 90.3% | 0.83% |
| 1D CNN | 85.9% | 90.7% | 0.77% |
| Isolation Forest, trained without labels | 18.8% | 62.0% | 1.00% |

The sixth model, an LSTM autoencoder, judges ten flows at a time, so its scores are
[reported separately](docs/experiments/deep_learning.md#lstm-autoencoder).

For forecasting, the LSTM is off by 86.5 attacks per 5 minutes on average. Assuming the
next 5 minutes will repeat the last 5 is off by 204.8.

Full reports: [traditional ML](docs/experiments/classical_ml.md),
[deep learning](docs/experiments/deep_learning.md),
[forecasting](docs/experiments/forecasting.md) and
[explainability](docs/experiments/explainability.md).

## The catch

Those scores are flattered by the lab, and NexGuard measures by how much. Every attack in
the dataset comes from the same four machines, which also send normal traffic. Here is
how often the detector wrongly flags 100 normal flows from each group:

![About 24 in 100 normal flows from the four attacker machines raise a false alarm, against almost none from other machines](docs/assets/host-check.svg)

So the model has partly learned to recognise the machines, not only the attacks. Its low
overall false-alarm rate would not carry over to a real network. The forecaster has a
similar problem, because the lab's attack schedule repeats about every 118 minutes.
[Read the full finding](docs/experiments/deep_learning.md#main-finding-the-scores-are-flattered-by-the-lab-setup).

## Quick start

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

Trained models are not in the repository. Without them the dashboard still opens and
shows the reported scores; to judge flows, [train the models](#train-the-models) first.

## Run it yourself

<details>
<summary><b>Run without Docker (Windows PowerShell)</b></summary>

<br>

Requires Python 3.11 and Node.js 22.

API, from `services/api`:

```powershell
py -3.11 -m venv .venv
.\.venv\Scripts\python -m pip install -r requirements-dev.txt
.\.venv\Scripts\python -m uvicorn app.main:app --reload
```

API documentation is served at http://127.0.0.1:8000/docs. Settings are optional;
see `services/api/.env.example`.

Dashboard, from `apps/web`:

```powershell
npm ci
npm run dev
```

It opens at http://localhost:3000 and expects the API at http://127.0.0.1:8000. Set
`NEXT_PUBLIC_API_URL` in `apps/web/.env.local` to change that.

</details>

### Train the models

<details>
<summary><b>Download the data and train everything</b></summary>

<br>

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

</details>

### Test

<details>
<summary><b>Run the tests and checks</b></summary>

<br>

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

</details>

## API

Interactive documentation is served at http://127.0.0.1:8000/docs.

<details>
<summary><b>All endpoints, and what gets stored</b></summary>

<br>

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

</details>

## Learn from it

- [How the system fits together](docs/ARCHITECTURE.md), and
  [how it was built, with the reasons](docs/DEVELOPMENT_PROGRESS.md)
- Learning notes: [traditional ML](docs/learning/classical-ml.md),
  [deep learning](docs/learning/deep-learning.md),
  [forecasting](docs/learning/forecasting.md) and [SHAP](docs/learning/explainability.md)
- [Resume and interview guide](docs/INTERVIEW_GUIDE.md)

The project is inspired by problem statement SIH26153. It is not affiliated with
or endorsed by NTRO.
