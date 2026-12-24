# Experiment: forecasting attack volume

Full numbers: [forecasting.json](forecasting.json). Reproduce with
`python -m ml.forecasting.train`.

**Task:** each minute, estimate how many attack flows will occur in the next 5 minutes,
from past counts only. This is an estimate of volume. It does not predict individual
attacks, unlike classification (what is this flow?) or anomaly detection (is this flow
unusual?).

**Data:** the 18 February session, using the same train, validation and test times as
the classifiers. No training target reaches into validation, or validation into test.
"High risk" means at least 715 attacks in 5 minutes, the top quarter of training.

## Test results

| Method | Mean error (MAE) | RMSE | High-risk precision | High-risk recall |
| --- | --- | --- | --- | --- |
| Persistence: same as the last 5 minutes | 204.8 | 411.5 | 41% | 42% |
| 30-minute moving average | 184.3 | 361.5 | 37% | 42% |
| Seasonal: same as 118 minutes ago | 125.9 | 240.0 | 44% | 39% |
| Gradient boosting | 123.0 | 220.1 | 64% | 62% |
| Gradient boosting with schedule | 109.2 | 214.6 | 59% | 50% |
| LSTM (seed 42) | 86.5 | 123.8 | 71% | 65% |

Across five random seeds, the LSTM's test MAE averages 84.5 and ranges from 70.2 to
100.1. Its worst seed still beats every other method. Seed 42 was fixed in advance and
is the one saved; choosing the best test seed would be cheating.

## Why this would not transfer to a real network

- **The lab replays a script.** Attack volume repeats about every 118 minutes. The LSTM
  is not told this, but training covers about four cycles, so it has probably learned to
  recognise its place in the script. Real attackers do not follow one.
- **The test is small:** 137 overlapping forecasts over about 2 hours 20 minutes, or
  roughly 28 independent 5-minute periods.
- The counts use the dataset's true labels. In production they would come from the
  detector, with its mistakes.

The pipeline and its evaluation method are reusable. The accuracy is specific to this
dataset.
