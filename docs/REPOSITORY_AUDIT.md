# Repository audit

Audited on 2026-12-24 at commit `db1ff74`, before any changes.

## What existed

- `services/api`: FastAPI app with health, CSV validation and CSV processing
  endpoints, and a flow processor (column aliases, validation, derived features).
- `apps/web`: Next.js 16 dashboard in a single 1,195-line page. Type-check and
  lint passed. CSV upload was connected to the API.
- `ml/`, `infra/`, `docs/`, `datasets/`: empty local folders, not in Git.
- No tests, models, database, Docker files, CI or environment template.

## Findings

| Severity | Finding | Status |
| --- | --- | --- |
| High | Epoch-second timestamps parsed as 1970 | Fixed in milestone 1 |
| High | `03/07/2017` (3 July) parsed as 7 March | Fixed in milestone 1 |
| High | Dashboard metrics, events and risk scores are hardcoded (labelled as samples) | Fixed in milestone 5 |
| Medium | CPU-bound parsing blocked the API event loop | Fixed in milestone 1 |
| Medium | All seven navigation items show the same page; search, notifications and the 1H/24H/7D filter do nothing | Fixed in milestone 5 |
| Medium | No automated tests | Started in milestone 1 |
| Medium | Zero-duration flows get a rate of 0 | Open |
| Low | Page title is still "Create Next App" | Fixed in milestone 5 |

## Reused

The flow processor's validation and features, all endpoint URLs, the dashboard's
visual design and its upload flow.

## Target architecture

```text
raw CSV -> ml/ (ingest, clean, split, train, evaluate) -> versioned artifacts
                                                                |
Next.js dashboard <-> FastAPI (inference, explanations) <-------+
                          |
                      PostgreSQL (detections, forecasts)
```

Training is offline and the API only loads finished artifacts. Preprocessing is
shared by training and inference so the two cannot drift apart.

## Hardware constraints

About 7.3 GB of usable RAM, with 0.8 GB free when measured. Datasets must be read
in chunks, and training must work on samples on the CPU.
