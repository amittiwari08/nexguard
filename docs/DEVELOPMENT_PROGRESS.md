# Development progress

Last updated: 2026-12-24

## Status

| Phase | State |
| --- | --- |
| 0. Repository audit | Done: [REPOSITORY_AUDIT.md](REPOSITORY_AUDIT.md) |
| 1. Project foundation | In progress: API foundation done |
| 2. Dataset engineering | Done for UNSW-NB15 |
| 3. Traditional ML | Done: [results](experiments/classical_ml.md) |
| 4. Deep learning | Done: [results](experiments/deep_learning.md) |
| 5. Threat forecasting | Not started |
| 6. Explainable AI | Not started |
| 7. Model-serving API and database | Not started |
| 8. Dashboard | Prototype only; its metrics are hardcoded samples |
| 9. Integration testing | Not started |
| 10. Docker | Not started |
| 11. Final documentation | Not started |

Models are trained but not yet connected to the API or dashboard. Read the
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

## Known gaps

- Flows with zero duration get a rate of 0, which looks like "idle" when the rate
  is really unknown. To be settled in Phase 2.
- The upload endpoint neither removes nor reports duplicate flows; the ML pipeline does.
- Uploaded CSVs have 9 columns, while the models need UNSW-NB15's flow features.
- The dashboard calls `/ingest/csv` only, never `/process/csv`.

## Next step

Phase 5: forecast attack volume from per-minute history, compared with persistence,
moving-average and "same time two hours ago" baselines.
