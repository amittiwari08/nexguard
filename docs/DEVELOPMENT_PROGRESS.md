# Development progress

Last updated: 2026-12-29

## Status

| Phase | State |
| --- | --- |
| 0. Repository audit | Done: [REPOSITORY_AUDIT.md](REPOSITORY_AUDIT.md) |
| 1. Project foundation | Done |
| 2. Dataset engineering | Done for UNSW-NB15 |
| 3. Traditional ML | Done: [results](experiments/classical_ml.md) |
| 4. Deep learning | Done: [results](experiments/deep_learning.md) |
| 5. Threat forecasting | Done: [results](experiments/forecasting.md) |
| 6. Explainable AI | Done for XGBoost: [results](experiments/explainability.md) |
| 7. Model-serving API and database | Done: SQLite by default, PostgreSQL in Docker |
| 8. Dashboard | Done: ten pages, all fed by the API |
| 9. Integration testing | Done: CI tests each part, then checks the web app, API and database together |
| 10. Docker | Done: CI builds the images and tests the stack; not yet tried with the real models |
| 11. Final documentation | Done: [architecture](ARCHITECTURE.md) and [interview guide](INTERVIEW_GUIDE.md) |

The dashboard shows results from the API and contains no sample numbers. Read the
[host check](experiments/deep_learning.md) before quoting any score.

## Milestone 1: API foundation

- Settings come from `NEXGUARD_*` environment variables.
- Routes, schemas and services are separate; endpoint URLs are unchanged.
- CSV parsing and processing run in worker threads, not on the event loop.
- Timestamps: epoch seconds were read as 1970, and day-first dates had day and
  month swapped. Both are fixed, and ambiguous dates now return HTTP 422 unless
  `date_order` is given.
- First automated tests, covering timestamps, flow processing and the API.

## Decisions

| Decision | Reason |
| --- | --- |
| Reject ambiguous dates | A swapped date corrupts chronological splits without any error |
| Tests treat warnings as errors | Library deprecations surface before they break an upgrade |
| UNSW-NB15 raw CSVs first | Profiling confirmed all attack types in train, validation and test periods |
| Zenodo mirror | The official site returned HTTP 503. Attack counts match the figures recalled from the UNSW paper; still to be checked against the official page |
| Validation and test each cover at least two hours | The lab's attack schedule repeats every two hours |
| Raw data and models stay outside the repository | They are large, and the repository folder is synced by OneDrive |
| XGBoost uses `max_delta_step=0.5` | Lowest validation log loss of five settings; raw scores had reached the hundreds |
| Training uses three CPU threads | Six ran out of memory on the 8 GB laptop when other programs were busy |
| API serves XGBoost without TTL | Same recall as with TTL, without the lab shortcut, and it is the model SHAP explains |
| API loads two models at startup | Requests stay fast, and unused models take no memory |
| API reuses the `ml` package for cleaning and SHAP | One shared code path, so live flows are treated exactly as in training |
| Explanations follow the alert, not the most likely class | The two can disagree near the threshold, which would explain the wrong verdict |
| The API runs the forecasting LSTM in NumPy | Loading PyTorch for one tiny model would waste memory; a test proves both give the same answer |
| SQLite by default, through SQLAlchemy | Needs no setup, and `NEXGUARD_DATABASE_URL` can later name PostgreSQL |
| A verdict is returned even if storing it fails | An alert matters more than its record; the `stored` field tells the truth |
| Replay of recorded test traffic instead of "live" data | There is no live network; replayed verdicts are always labelled `replay` |
| The dashboard polls for replay steps, without WebSockets | The browser sets the pace, so a push channel would add complexity for nothing |
| Compose opens ports on this computer only | The API has no login |
| Models and data are mounted read-only, not copied into images | Images stay small, and no dataset or model is published by accident |
| CI runs the API tests on both SQLite and PostgreSQL | The two databases differ, for example in how strictly they check text lengths |
| CI's Docker check uses a tiny model made from synthetic flows | The real models are not in Git; this checks the wiring, not accuracy |
| Dashboard tests run in happy-dom, not a real browser | Fast and light enough for the 8 GB laptop; the trade-off is that layout is not checked |

## Known gaps

- Flows with zero duration get a rate of 0, which looks like "idle" when the rate
  is really unknown.
- The upload endpoint neither removes nor reports duplicate flows; the ML pipeline does.
- Uploaded CSVs have 9 columns, while the models need UNSW-NB15's flow features.
- Dashboard tests use a simulated browser and a fake API. They do not check layout or
  charts, or notice if the real API changes its response format.
- The API has no login or rate limit, so it must not be exposed to a network.
- Detection history grows without limit; there is no clean-up rule or schema migration yet.
- Docker was not running on the development laptop, so the images have only been built
  by CI. They have not been tried there with the real models.
- Forecasts need per-minute counts from the caller; they are not yet built from history.

## Next milestones

In order, one commit each:

1. Done: XGBoost's overconfidence, fixed with `max_delta_step` chosen on validation data.
2. Done: the API loads the saved models and has model information and comparison endpoints.
3. Done: flow prediction, batch prediction and SHAP explanation endpoints.
4. Done: anomaly and forecast endpoints, plus stored detection history in a database.
5. Done: dashboard with separate pages, and sample metrics replaced by API data.
6. Done: Docker Compose for the web app, API and PostgreSQL, plus continuous integration.
7. Done: architecture, SHAP learning notes, and the resume and interview guide.
8. Done: automated dashboard tests, run by CI.
