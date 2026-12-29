# Architecture

NexGuard has two halves. **Training** happens offline and writes model files and reports.
**Serving** only loads those files, so no request ever trains a model.

```mermaid
flowchart LR
    subgraph Offline["Training (offline)"]
        raw[UNSW-NB15 CSVs] --> prepare[Clean and split by time]
        prepare --> train[Train and evaluate]
    end
    subgraph Online["Serving (Docker Compose)"]
        web[Next.js dashboard] -->|HTTP from the browser| api[FastAPI]
        api --> db[(PostgreSQL)]
    end
    train --> models[Model files, outside Git]
    train --> reports[Reports in docs/experiments]
    prepare --> replay[Recorded test traffic]
    models --> api
    reports --> api
    replay --> api
```

Without Docker, the API uses a SQLite file instead of PostgreSQL.

## What happens to one flow

1. `POST /api/v1/predict` receives 39 flow features. Invalid values get HTTP 422.
2. The API cleans them with the same `ml` code that prepared the training data.
3. XGBoost gives a probability for "normal" and for each of nine attack types.
4. If `1 - P(normal)` reaches the saved threshold, the flow is an attack. Its type is the
   most likely attack class.
5. The verdict is stored and returned. If storing fails, the verdict is still returned,
   with `stored: false`.

`POST /api/v1/explain` also returns the features that drove the verdict (SHAP).

## Where things live

| Folder | Content |
| --- | --- |
| `ml/data`, `ml/features` | Download, cleaning, time split and feature preparation |
| `ml/training`, `ml/forecasting` | Model training |
| `ml/evaluation`, `ml/explain` | Metrics, host check and SHAP |
| `services/api/app` | Routes in `api`, contracts in `schemas`, logic in `services` |
| `apps/web/src` | Dashboard pages in `app`, shared code in `components` and `lib` |
| `docs/experiments` | Reports, which are also the source of the dashboard's scores |
| `infra`, `.github/workflows` | Stack smoke test and CI |

The reasons behind these choices are in the
[decision log](DEVELOPMENT_PROGRESS.md#decisions).

## Not built

- No live packet capture: the dashboard replays recorded test traffic.
- No login, rate limit or HTTPS, so ports open on the local computer only.
- No database migrations or clean-up of old detections.
