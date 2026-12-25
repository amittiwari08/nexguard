# Experiment: traditional ML on UNSW-NB15

Full numbers: [classical_ml.json](classical_ml.json). Reproduce with
`python -m ml.training.train_classical`.

## Setup

- Train: flows before 08:00 UTC on 18 February 2015 (67,909 attacks plus 250,000
  sampled normal flows, weighted back to their true share).
- Validation: 08:00 to 10:00. Test: 10:00 onwards, with 17,001 attacks among
  212,446 flows. Neither is resampled.
- Exact duplicates (480,633 rows), IP addresses, ports and timestamps are removed.
- The alert threshold gives the best validation recall with at most 1% false alarms.

## Test results

| Model | Recall | Precision | False-alarm rate | PR-AUC | Macro F1 (10 classes) |
| --- | --- | --- | --- | --- | --- |
| Always predict "normal" | 0.0% | 0.0% | 0.00% | 0.080 | 0.096 |
| Random Forest | 90.5% | 90.3% | 0.85% | 0.979 | 0.486 |
| Random Forest, no TTL | 90.2% | 90.2% | 0.86% | 0.977 | 0.476 |
| XGBoost | 90.5% | 90.5% | 0.82% | 0.979 | 0.594 |
| XGBoost, no TTL | 90.6% | 90.2% | 0.86% | 0.979 | 0.570 |
| Isolation Forest | 18.8% | 62.0% | 1.00% | 0.571 | - |
| Isolation Forest, no TTL | 5.2% | 33.0% | 0.92% | 0.404 | - |

## Findings

- **Accuracy misleads.** The useless baseline scores 92.0%; XGBoost scores 97.1%.
- **Random Forest and XGBoost tie at detection**, but XGBoost names the attack type
  better. Random Forest never identifies Worms correctly; XGBoost reaches an F1 of
  0.56 on them, though from only 27 test examples.
- **Fuzzers are the weak spot.** XGBoost flags 62% of them, against 81% of Analysis
  and at least 97% of every other category.
- **Analysis, Backdoor and DoS are detected but mislabelled**, mostly as each other
  or as Exploits. Their F1 scores are 0.12, 0.21 and 0.33.
- **TTL is not carrying the supervised models**: recall changes by about 0.3 points
  without it. Isolation Forest does depend on it.
- **An anomaly is not an attack.** Isolation Forest finds unusual flows, and most
  attacks here look ordinary to it.

## Fixing XGBoost's overconfidence

The first XGBoost model gave raw scores in the hundreds, so its probabilities claimed a
certainty it did not have. Five settings were compared on **validation data only**
([xgboost_tuning.json](xgboost_tuning.json), `python -m ml.training.tune_xgboost`). The
rule was the lowest log loss averaged over the models with and without TTL:

| Setting | Log loss | Calibration error | Largest raw score |
| --- | --- | --- | --- |
| Original | 0.1146 | 0.81% | 303 |
| `max_delta_step=1` | 0.0725 | 0.23% | 12.9 |
| **`max_delta_step=0.5`** | **0.0718** | **0.16%** | **13.5** |
| `min_child_weight=10` | 0.0754 | 0.32% | 17.8 |
| `max_delta_step=1`, `min_child_weight=10` | 0.0725 | 0.17% | 12.7 |

- Every limit helped, and the four limited settings are close. The gain comes from having
  a limit at all, not from the exact value.
- On the test set, calibration error is 0.19% (0.17% without TTL). Recall barely moves and
  macro F1 rises from 0.581 to 0.594 (0.549 to 0.570 without TTL).
- The original setting is also unstable: changing only the number of CPU threads moved its
  validation log loss from 0.109 to 0.113. All five settings above used three threads.
- Calibration is measured on this lab's traffic. On another network, the probabilities
  could be wrong again.

## Limitations

- **The overall false-alarm rate is flattering.** On the attacker machines' normal
  traffic, false alarms are 23-24%, against about 0% on other machines. See the
  [host check](deep_learning.md#main-finding-the-scores-are-flattered-by-the-lab-setup).
- This is simulated lab traffic from two days. The attack schedule repeats, so the
  test period resembles training more than a real network's future would.
- One seed per model. Only XGBoost's confidence settings were compared, and only five
  of them; nothing else was searched.
