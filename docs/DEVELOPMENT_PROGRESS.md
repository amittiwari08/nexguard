# Development progress

Last updated: 2026-12-24

## Status

| Phase | State |
| --- | --- |
| 0. Repository audit | Done: [REPOSITORY_AUDIT.md](REPOSITORY_AUDIT.md) |
| 1. Project foundation | In progress: API foundation done |
| 2. Dataset engineering | Not started |
| 3. Traditional ML | Not started |
| 4. Deep learning | Not started |
| 5. Threat forecasting | Not started |
| 6. Explainable AI | Not started |
| 7. Model-serving API and database | Not started |
| 8. Dashboard | Prototype only; its metrics are hardcoded samples |
| 9. Integration testing | Not started |
| 10. Docker | Not started |
| 11. Final documentation | Not started |

No model has been trained yet, so there are no accuracy figures to report.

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
| UNSW-NB15 raw CSVs first (provisional) | Expected to suit chronological splits; must be confirmed from the data |

## Known gaps

- Flows with zero duration get a rate of 0, which looks like "idle" when the rate
  is really unknown. To be settled in Phase 2.
- Duplicate flows are neither removed nor reported.
- The dashboard calls `/ingest/csv` only, never `/process/csv`.

## Next step

Phase 2, first milestone: download the UNSW-NB15 raw CSVs, record provenance and
SHA-256 checksums, and profile them in chunks (time coverage, class counts per
hour, missing values, duplicates). The profile decides the split strategy.
