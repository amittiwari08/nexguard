# NexGuard

A network intrusion detection, anomaly detection and threat forecasting platform,
under active development.

**Current state:** the API validates and preprocesses network-flow CSV files, and
the dashboard is a prototype that displays sample metrics. No machine learning
models exist yet. See [development progress](docs/DEVELOPMENT_PROGRESS.md) and the
[repository audit](docs/REPOSITORY_AUDIT.md).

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

## Test

From `services/api`:

```powershell
.\.venv\Scripts\python -m pytest
.\.venv\Scripts\python -m ruff check .
```
