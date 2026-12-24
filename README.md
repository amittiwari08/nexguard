# NexGuard

A network intrusion detection, anomaly detection and threat forecasting platform,
under active development.

**Current state:** the machine learning pipeline downloads UNSW-NB15, splits it by time,
trains and compares six
detection models, and forecasts attack volume. They are not connected to the API or dashboard yet;
the dashboard still displays sample metrics. See
[development progress](docs/DEVELOPMENT_PROGRESS.md),
[traditional ML results](docs/experiments/classical_ml.md) and
[deep learning results](docs/experiments/deep_learning.md) and
[forecasting results](docs/experiments/forecasting.md), including an important
limitation of the dataset.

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
see `services/api/.env.example`.

Dashboard, from `apps/web`:

```powershell
npm ci
npm run dev
```

## Train the models

From the repository root. The dataset (about 590 MB) is saved in `~/nexguard-data`; set
`NEXGUARD_DATA_DIR` to change that.

```powershell
$py = ".\services\api\.venv\Scripts\python"
& $py -m pip install -r ml/requirements.txt --extra-index-url https://download.pytorch.org/whl/cpu
& $py -m ml.data.download
& $py -m ml.data.prepare
& $py -m ml.training.train_classical
& $py -m ml.training.train_deep ann cnn lstm_autoencoder
& $py -m ml.evaluation.host_check
& $py -m ml.forecasting.train
```

## Test

ML tests run from the repository root with
`.\services\api\.venv\Scripts\python -m pytest`. API tests run from `services/api`:

```powershell
.\.venv\Scripts\python -m pytest
.\.venv\Scripts\python -m ruff check .
```
